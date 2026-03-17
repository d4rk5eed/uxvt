from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class VoiceSegment:
    """Голосовой сегмент, обнаруженный Silero VAD."""

    start_sec: float  # начало сегмента в секундах
    end_sec: float  # конец сегмента в секундах


@dataclass
class TranscriptSegment:
    """Результат транскрипции одного голосового сегмента."""

    start_sec: float  # начало в секундах
    end_sec: float  # конец в секундах
    text: str  # распознанный текст


@dataclass
class ClassifiedQuote:
    """Одна классифицированная цитата с меткой времени."""

    timestamp: str  # формат "hh:mm:ss"
    quote: str  # текст цитаты


@dataclass
class ClassifiedReport:
    """Результат классификации всех цитат видео по этапам пути пользователя."""

    url: str  # исходный URL или путь к файлу
    slug: str  # slug для именования report-файла
    processed_at: str  # дата обработки в формате YYYY-MM-DD

    stage_a: list[ClassifiedQuote] = field(default_factory=list)  # поиск и выбор
    stage_b: list[ClassifiedQuote] = field(default_factory=list)  # изучение карточки
    stage_c: list[ClassifiedQuote] = field(default_factory=list)  # оформление заказа

    no_speech: bool = False  # True если голосовых комментариев не обнаружено
    classification_error: str | None = None  # сообщение если LLM недоступен

    # цитаты без классификации — используются при ошибке LLM
    raw_quotes: list[ClassifiedQuote] = field(default_factory=list)


@dataclass
class VideoSourceResult:
    """Результат разрешения источника видео (URL или локальный файл)."""

    path: Path  # путь к видеофайлу
    slug: str  # slug для именования report-файла
    is_local: bool  # True — локальный файл (не удалять), False — скачанный tmp


@dataclass
class PipelineSummary:
    """Итоговая сводка по всему запуску pipeline."""

    total: int  # всего записей в links-файле
    succeeded: int  # успешно обработано
    failed: int  # завершилось с ошибкой
    skipped: int  # пропущено (пустые строки, комментарии)
