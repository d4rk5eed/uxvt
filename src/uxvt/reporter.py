from __future__ import annotations

import logging
from pathlib import Path

from uxvt.models import ClassifiedQuote, ClassifiedReport

logger = logging.getLogger(__name__)

# Разделитель секций в report-файле
_SECTION_SEP = "=" * 60


def format_timestamp(seconds: float) -> str:
    """Конвертирует секунды в строку формата 'hh:mm:ss'."""
    total = int(seconds)
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def _format_quotes(quotes: list[ClassifiedQuote]) -> str:
    """Форматирует список цитат или возвращает заглушку если список пуст."""
    if not quotes:
        return "нет комментариев по этапу"
    lines = [f'[{q.timestamp}] "{q.quote}"' for q in quotes]
    return "\n".join(lines)


def _unique_report_path(output_dir: Path, slug: str) -> Path:
    """Возвращает уникальный путь report_{slug}.txt, добавляя суффикс _2, _3 при коллизии."""
    candidate = output_dir / f"report_{slug}.txt"
    if not candidate.exists():
        return candidate
    counter = 2
    while True:
        candidate = output_dir / f"report_{slug}_{counter}.txt"
        if not candidate.exists():
            return candidate
        counter += 1


def save_report(report: ClassifiedReport, output_dir: Path) -> Path:
    """Форматирует ClassifiedReport и записывает итоговый report_{slug}.txt.

    Создаёт output_dir если он не существует.
    При коллизии имени файла добавляет суффикс _2, _3 и т.д.
    Возвращает путь к созданному файлу.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = _unique_report_path(output_dir, report.slug)

    lines: list[str] = []

    # --- Заголовок ---
    lines.append(f"Видео: {report.slug}")
    lines.append(f"Источник: {report.url}")
    lines.append(f"Дата обработки: {report.processed_at}")
    lines.append("")

    # --- Нет голоса ---
    if report.no_speech:
        lines.append("голосовых комментариев не обнаружено")
        _write(report_path, lines)
        logger.info("report_saved", extra={"path": str(report_path), "slug": report.slug})
        return report_path

    # --- Ошибка классификации: цитаты без этапов ---
    if report.classification_error:
        lines.append(f"⚠ Классификация недоступна: {report.classification_error}")
        lines.append("")
        if report.raw_quotes:
            lines.append(_SECTION_SEP)
            lines.append("ВСЕ ЦИТАТЫ (без классификации по этапам)")
            lines.append(_SECTION_SEP)
            for q in report.raw_quotes:
                lines.append(f'[{q.timestamp}] "{q.quote}"')
        else:
            lines.append("голосовых комментариев не обнаружено")
        _write(report_path, lines)
        logger.info("report_saved", extra={"path": str(report_path), "slug": report.slug})
        return report_path

    # --- Нормальный отчёт с классификацией ---
    total_quotes = len(report.stage_a) + len(report.stage_b) + len(report.stage_c)

    lines.append(_SECTION_SEP)
    lines.append("ЭТАП A: Поиск и выбор")
    lines.append(_SECTION_SEP)
    lines.append(_format_quotes(report.stage_a))
    lines.append("")

    lines.append(_SECTION_SEP)
    lines.append("ЭТАП B: Изучение карточки товара")
    lines.append(_SECTION_SEP)
    lines.append(_format_quotes(report.stage_b))
    lines.append("")

    lines.append(_SECTION_SEP)
    lines.append("ЭТАП C: Оформление заказа")
    lines.append(_SECTION_SEP)
    lines.append(_format_quotes(report.stage_c))
    lines.append("")

    lines.append(_SECTION_SEP)
    lines.append(f"ИТОГО ЦИТАТ: {total_quotes}")

    _write(report_path, lines)
    logger.info("report_saved", extra={"path": str(report_path), "slug": report.slug})
    return report_path


def _write(path: Path, lines: list[str]) -> None:
    """Записывает строки в файл через newline, кодировка UTF-8."""
    path.write_text("\n".join(lines), encoding="utf-8")
