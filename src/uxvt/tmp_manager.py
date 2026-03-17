from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from uxvt.models import VideoSourceResult

logger = logging.getLogger(__name__)


@contextmanager
def cleanup_tmp(source: VideoSourceResult, audio_path: Path) -> Iterator[None]:
    """Контекст-менеджер очистки временных файлов.

    Всегда удаляет audio_path (WAV — всегда временный файл).
    Удаляет source.path только если source.is_local=False (скачанный файл).
    Использует missing_ok=True — не бросает исключение если файл уже удалён.
    Выполняется в блоке finally — срабатывает даже при исключении.
    """
    try:
        yield
    finally:
        _remove_file(audio_path)

        if not source.is_local:
            _remove_file(source.path)


def _remove_file(path: Path) -> None:
    """Удаляет файл по пути, игнорируя отсутствие файла."""
    try:
        path.unlink(missing_ok=True)
        logger.debug("tmp_file_removed", extra={"path": str(path)})
    except OSError as exc:
        logger.warning(
            "tmp_file_remove_failed",
            extra={"path": str(path), "error": str(exc)},
        )
