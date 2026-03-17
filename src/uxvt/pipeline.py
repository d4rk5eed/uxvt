from __future__ import annotations

import logging
from contextlib import nullcontext, suppress
from datetime import datetime
from pathlib import Path

from uxvt.audio_extractor import extract_audio
from uxvt.classifier import classify_quotes
from uxvt.downloader import (
    extract_slug_from_path,
    extract_slug_from_url,
    is_url,
    resolve_video_source,
)
from uxvt.exceptions import (
    AudioExtractionError,
    DownloadError,
    LLMClassificationError,
    LocalFileNotFoundError,
    TranscriptionError,
)
from uxvt.models import ClassifiedQuote, ClassifiedReport, PipelineSummary
from uxvt.progress import print_step, print_summary
from uxvt.reporter import format_timestamp, save_report
from uxvt.settings import Settings
from uxvt.tmp_manager import cleanup_tmp
from uxvt.transcriber import transcribe_segments
from uxvt.vad import detect_voice_segments

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Чтение файла ссылок
# ---------------------------------------------------------------------------


def read_links(links_file: Path) -> list[str]:
    """Читает файл со ссылками, пропускает пустые строки и комментарии (#).

    Сохраняет исходный порядок записей. Удаляет пробелы по краям каждой строки.

    Args:
        links_file: путь к файлу со списком ссылок / локальных путей.

    Returns:
        Список не-пустых, не-комментарных записей в исходном порядке.
    """
    text = links_file.read_text(encoding="utf-8")
    result: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            result.append(stripped)
    return result


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------


def _slug_from_entry(entry: str) -> str:
    """Формирует slug из записи links-файла для именования error-отчёта.

    Для URL — короткий md5 хеш, для локального пути — slugify из имени файла.
    """
    if is_url(entry):
        # extract_slug_from_url вернёт md5 fallback т.к. entry не является финальным URL с именем
        return extract_slug_from_url(entry, entry)
    return extract_slug_from_path(entry)


def _now_date() -> str:
    """Возвращает текущую дату в формате YYYY-MM-DD."""
    return datetime.now().strftime("%Y-%m-%d")


def _make_error_report(entry: str, slug: str, error_msg: str) -> ClassifiedReport:
    """Создаёт ClassifiedReport с сообщением об ошибке.

    Используется когда pipeline не смог завершить обработку записи.
    """
    return ClassifiedReport(
        url=entry,
        slug=slug,
        processed_at=_now_date(),
        classification_error=error_msg,
    )


# ---------------------------------------------------------------------------
# Основной оркестратор
# ---------------------------------------------------------------------------


def run_pipeline(links_file: Path, settings: Settings) -> PipelineSummary:
    """Последовательно обрабатывает все записи из links_file.

    Не прерывается при ошибке отдельного видео — записывает error-report и
    продолжает со следующей записью. При settings.verbose=True выводит
    прогресс на каждом шаге через progress.py.

    Шаги для каждой записи:
        1. Определение типа источника и получение video_file
           (URL → скачать через cloud.mail.ru; путь → проверить существование)
        2. Извлечение аудиодорожки (ffmpeg → tmp WAV 16kHz mono)
        3. Детекция голосовых сегментов (Silero VAD)
        4. Транскрипция сегментов (Whisper)
        5. Очистка tmp-файлов (видео + WAV)
        6. Классификация цитат по этапам UJ (MiniMax LLM)
        7. Сохранение report_{slug}.txt

    Args:
        links_file: путь к файлу со списком ссылок / локальных путей.
        settings: конфигурация приложения (API-ключи, пути, whisper модель и т.д.).

    Returns:
        PipelineSummary с итоговыми счётчиками (total, succeeded, failed, skipped).
    """
    entries = read_links(links_file)
    total = len(entries)
    succeeded = 0
    failed = 0

    logger.info(
        "pipeline_started",
        extra={"total": total, "links_file": str(links_file)},
    )

    for idx, entry in enumerate(entries, start=1):
        logger.info(
            "pipeline_entry_start",
            extra={"idx": idx, "total": total, "entry": entry[:120]},
        )

        # ------------------------------------------------------------------
        # Шаг 1: определяем тип источника и получаем video_file
        # ------------------------------------------------------------------
        if settings.verbose:
            icon = "🔗" if is_url(entry) else "📁"
            print_step(idx, total, icon, entry)

        try:
            source = resolve_video_source(entry, settings.tmp_dir, settings)
        except (DownloadError, LocalFileNotFoundError) as exc:
            error_msg = str(exc)
            logger.error(
                "pipeline_resolve_failed",
                extra={"idx": idx, "entry": entry[:120], "error": error_msg},
            )
            if settings.verbose:
                print_step(idx, total, "❌", f"Ошибка: {error_msg}")
            slug = _slug_from_entry(entry)
            save_report(_make_error_report(entry, slug, error_msg), settings.output_dir)
            failed += 1
            continue

        if settings.verbose:
            print_step(idx, total, "✓", f"Видео → {source.path.name}")

        # ------------------------------------------------------------------
        # Шаг 2: извлекаем аудиодорожку
        # ------------------------------------------------------------------
        if settings.verbose:
            print_step(idx, total, "🎵", "Извлечение аудио (ffmpeg)...")

        try:
            audio_path = extract_audio(source.path, settings.tmp_dir)
        except AudioExtractionError as exc:
            error_msg = str(exc)
            logger.error(
                "pipeline_audio_failed",
                extra={"idx": idx, "slug": source.slug, "error": error_msg},
            )
            if settings.verbose:
                print_step(idx, total, "❌", f"Ошибка ffmpeg: {error_msg}")
            # Удаляем скачанный видеофайл если он временный
            if not source.is_local:
                with suppress(OSError):
                    source.path.unlink(missing_ok=True)
            save_report(
                _make_error_report(entry, source.slug, error_msg),
                settings.output_dir,
            )
            failed += 1
            continue

        if settings.verbose:
            print_step(idx, total, "✓", f"Аудио готово → {audio_path.name}")

        # ------------------------------------------------------------------
        # Шаги 3-4: VAD + транскрипция (файлы удаляются при выходе если keep_tmp=False)
        # ------------------------------------------------------------------
        segments = []
        transcript = []
        transcription_ok = True

        # keep_tmp=True — сохраняем tmp-файлы для отладки (nullcontext ничего не удаляет)
        tmp_ctx = nullcontext() if settings.keep_tmp else cleanup_tmp(source, audio_path)

        try:
            with tmp_ctx:
                if settings.verbose:
                    print_step(idx, total, "🔊", "Детекция голоса (Silero VAD)...")

                segments = detect_voice_segments(audio_path)

                if settings.verbose:
                    print_step(idx, total, "✓", f"Найдено голосовых сегментов: {len(segments)}")
                    print_step(
                        idx,
                        total,
                        "📝",
                        f"Транскрипция (Whisper {settings.whisper_model})...",
                    )

                transcript = transcribe_segments(
                    audio_path, segments, settings.whisper_model, settings.whisper_language
                )

                if settings.verbose:
                    print_step(idx, total, "✓", f"Распознано цитат: {len(transcript)}")

        except TranscriptionError as exc:
            # cleanup_tmp отработал в finally — файлы уже удалены (если keep_tmp=False)
            error_msg = str(exc)
            logger.error(
                "pipeline_transcription_failed",
                extra={"idx": idx, "slug": source.slug, "error": error_msg},
            )
            if settings.verbose:
                print_step(idx, total, "❌", f"Ошибка транскрипции: {error_msg}")
            save_report(
                _make_error_report(entry, source.slug, error_msg),
                settings.output_dir,
            )
            failed += 1
            transcription_ok = False

        if not transcription_ok:
            continue

        if settings.verbose:
            if settings.keep_tmp:
                print_step(idx, total, "📦", f"Tmp-файлы сохранены: {settings.tmp_dir}")
            else:
                print_step(idx, total, "🗑", "Временные файлы удалены")

        # ------------------------------------------------------------------
        # Шаг 5: нет голосовых комментариев
        # ------------------------------------------------------------------
        if not transcript:
            if settings.verbose:
                print_step(idx, total, "🔇", "Голосовых комментариев не обнаружено")

            no_speech_report = ClassifiedReport(
                url=entry,
                slug=source.slug,
                processed_at=_now_date(),
                no_speech=True,
            )
            report_path = save_report(no_speech_report, settings.output_dir)

            if settings.verbose:
                print_step(idx, total, "💾", f"Сохранено → {report_path.name}")

            logger.info(
                "pipeline_entry_no_speech",
                extra={"idx": idx, "slug": source.slug},
            )
            succeeded += 1
            continue

        # ------------------------------------------------------------------
        # Шаг 6: классификация через MiniMax LLM
        # ------------------------------------------------------------------
        if settings.verbose:
            print_step(idx, total, "🤖", "Классификация по этапам UJ (MiniMax)...")

        try:
            report = classify_quotes(transcript, entry, source.slug, settings)

            if settings.verbose:
                a = len(report.stage_a)
                b = len(report.stage_b)
                c = len(report.stage_c)
                print_step(idx, total, "✓", f"Классификация готова (A:{a}, B:{b}, C:{c})")

        except LLMClassificationError as exc:
            error_msg = str(exc)
            logger.warning(
                "pipeline_llm_failed",
                extra={"idx": idx, "slug": source.slug, "error": error_msg},
            )
            if settings.verbose:
                print_step(idx, total, "⚠", f"LLM недоступен: {error_msg}")

            # Сохраняем цитаты без классификации по этапам
            raw_quotes = [
                ClassifiedQuote(
                    timestamp=format_timestamp(seg.start_sec),
                    quote=seg.text,
                )
                for seg in transcript
            ]
            report = ClassifiedReport(
                url=entry,
                slug=source.slug,
                processed_at=_now_date(),
                classification_error=error_msg,
                raw_quotes=raw_quotes,
            )

        # ------------------------------------------------------------------
        # Шаг 7: сохраняем report
        # ------------------------------------------------------------------
        if settings.verbose:
            print_step(idx, total, "💾", f"Сохраняем report_{source.slug}.txt...")

        report_path = save_report(report, settings.output_dir)
        succeeded += 1

        if settings.verbose:
            print_step(idx, total, "✓", f"Готово → {report_path.name}")

        logger.info(
            "pipeline_entry_done",
            extra={
                "idx": idx,
                "slug": source.slug,
                "report": str(report_path),
            },
        )

    # ------------------------------------------------------------------
    # Итоговая сводка
    # ------------------------------------------------------------------
    summary = PipelineSummary(
        total=total,
        succeeded=succeeded,
        failed=failed,
        skipped=0,
    )

    if settings.verbose:
        print_summary(summary, settings.output_dir)

    logger.info(
        "pipeline_finished",
        extra={"total": total, "succeeded": succeeded, "failed": failed},
    )

    return summary
