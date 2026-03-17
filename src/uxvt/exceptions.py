from __future__ import annotations


class UXVTError(Exception):
    """Базовый класс для всех исключений приложения."""


class DownloadError(UXVTError):
    """Ошибка скачивания видео по URL."""


class LocalFileNotFoundError(UXVTError):
    """Локальный видеофайл не найден по указанному пути."""


class AudioExtractionError(UXVTError):
    """ffmpeg завершился с ненулевым кодом возврата."""


class TranscriptionError(UXVTError):
    """Ошибка при транскрипции через Whisper."""


class LLMClassificationError(UXVTError):
    """Исчерпаны все retry-попытки к MiniMax API."""
