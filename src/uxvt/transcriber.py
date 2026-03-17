from __future__ import annotations

import logging
from pathlib import Path

from uxvt.models import TranscriptSegment, VoiceSegment

logger = logging.getLogger(__name__)

# Кэш загруженных моделей Whisper по имени (загружаются по требованию)
_whisper_models: dict[str, object] = {}


def _get_model(model_name: str):
    """Ленивая загрузка модели Whisper — каждое имя загружается один раз за процесс."""
    if model_name not in _whisper_models:
        import whisper  # noqa: PLC0415

        logger.debug("Загрузка модели Whisper '%s'...", model_name)
        _whisper_models[model_name] = whisper.load_model(model_name)
        logger.debug("Модель Whisper '%s' загружена", model_name)
    return _whisper_models[model_name]


def transcribe_segments(
    audio_path: Path,
    segments: list[VoiceSegment],
    model_name: str,
    language: str = "ru",
) -> list[TranscriptSegment]:
    """Транскрибирует аудиофайл целиком через Whisper.

    Параметр ``segments`` используется только для проверки наличия голоса:
    если VAD вернул пустой список — транскрипция пропускается.
    Сама транскрипция выполняется на **полном** файле без предварительной нарезки —
    это даёт значительно лучшее качество по сравнению с посегментной обработкой
    коротких чанков (Whisper оптимизирован под обработку длинных окон ~30 с).

    Временны́е метки в возвращаемых сегментах берутся из внутренней сегментации Whisper.

    Args:
        audio_path: путь к WAV-файлу (моно, 16 кГц).
        segments: голосовые сегменты от Silero VAD — используются только как флаг
            наличия речи; если пустые — Whisper не вызывается.
        model_name: название модели Whisper (например ``"base"`` или ``"small"``).
        language: код языка для Whisper (например ``"ru"``, ``"en"``). По умолчанию ``"ru"``.

    Returns:
        Список транскрибированных сегментов с временны́ми метками из Whisper.
        Сегменты с пустым или состоящим только из пробелов текстом игнорируются.
    """
    if not segments:
        logger.debug("Список сегментов VAD пуст — транскрипция не требуется")
        return []

    model = _get_model(model_name)

    logger.debug("Транскрипция полного файла: %s (модель: %s, язык: %s)", audio_path, model_name, language)

    # Передаём полный файл — Whisper сам разбивает на сегменты через 30-секундные окна.
    # result["segments"] содержит список {"start": float, "end": float, "text": str}
    raw = model.transcribe(str(audio_path), language=language)

    results: list[TranscriptSegment] = []

    for seg in raw.get("segments", []):
        text: str = seg.get("text", "").strip()

        if not text:
            logger.debug(
                "Whisper вернул пустой текст для сегмента [%.2f, %.2f] — пропускаем",
                seg.get("start", 0.0),
                seg.get("end", 0.0),
            )
            continue

        results.append(
            TranscriptSegment(
                start_sec=seg["start"],
                end_sec=seg["end"],
                text=text,
            )
        )
        logger.debug(
            "Сегмент [%.2f, %.2f] → %r",
            seg["start"],
            seg["end"],
            text[:80],
        )

    logger.debug("Транскрибировано сегментов: %d", len(results))
    return results
