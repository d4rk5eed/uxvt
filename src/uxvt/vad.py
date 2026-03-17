from __future__ import annotations

import logging
from pathlib import Path

import torchaudio
from silero_vad import get_speech_timestamps, load_silero_vad

from uxvt.models import VoiceSegment

logger = logging.getLogger(__name__)

# Кэш загруженной модели Silero VAD (загружается один раз при первом вызове)
_vad_model = None


def _get_model():
    """Ленивая загрузка модели Silero VAD — загружается один раз за процесс."""
    global _vad_model
    if _vad_model is None:
        logger.debug("Загрузка модели Silero VAD...")
        _vad_model = load_silero_vad()
        logger.debug("Модель Silero VAD загружена")
    return _vad_model


def detect_voice_segments(audio_path: Path) -> list[VoiceSegment]:
    """Определяет голосовые сегменты в аудиофайле с помощью Silero VAD.

    Args:
        audio_path: путь к WAV-файлу (моно, 16 кГц).

    Returns:
        Список голосовых сегментов. Пустой список если голос не обнаружен.
    """
    logger.debug("Детекция голоса в файле: %s", audio_path)

    # Загружаем аудио — torchaudio возвращает (waveform, sample_rate)
    waveform, sample_rate = torchaudio.load(str(audio_path))

    # Silero VAD ожидает одномерный тензор (моно)
    if waveform.shape[0] > 1:
        # Несколько каналов — берём среднее для получения моно
        waveform = waveform.mean(dim=0, keepdim=True)
    audio_tensor = waveform.squeeze(0)

    model = _get_model()

    # return_seconds=True — временны́е метки в секундах, а не во фреймах
    raw_segments = get_speech_timestamps(
        audio_tensor,
        model,
        sampling_rate=sample_rate,
        return_seconds=True,
    )

    segments = [VoiceSegment(start_sec=seg["start"], end_sec=seg["end"]) for seg in raw_segments]

    logger.debug("Найдено голосовых сегментов: %d", len(segments))
    return segments
