from __future__ import annotations

from pathlib import Path

import pytest

from uxvt.models import VideoSourceResult
from uxvt.tmp_manager import cleanup_tmp


def _make_source(tmp_path: Path, is_local: bool) -> tuple[VideoSourceResult, Path]:
    """Создаёт временные файлы и возвращает VideoSourceResult + audio_path."""
    video_file = tmp_path / "video.mp4"
    audio_file = tmp_path / "audio.wav"
    video_file.write_bytes(b"fake_video")
    audio_file.write_bytes(b"fake_audio")
    source = VideoSourceResult(path=video_file, slug="test-slug", is_local=is_local)
    return source, audio_file


def test_cleanup_removes_audio_always_when_local(tmp_path: Path) -> None:
    """WAV-файл удаляется даже если источник локальный."""
    source, audio_path = _make_source(tmp_path, is_local=True)

    with cleanup_tmp(source, audio_path):
        pass

    assert not audio_path.exists()


def test_cleanup_removes_audio_always_when_downloaded(tmp_path: Path) -> None:
    """WAV-файл удаляется когда источник скачанный."""
    source, audio_path = _make_source(tmp_path, is_local=False)

    with cleanup_tmp(source, audio_path):
        pass

    assert not audio_path.exists()


def test_cleanup_removes_video_if_not_local(tmp_path: Path) -> None:
    """Скачанный видеофайл (is_local=False) удаляется после выхода из контекста."""
    source, audio_path = _make_source(tmp_path, is_local=False)

    with cleanup_tmp(source, audio_path):
        pass

    assert not source.path.exists()


def test_cleanup_keeps_video_if_local(tmp_path: Path) -> None:
    """Локальный видеофайл (is_local=True) НЕ удаляется."""
    source, audio_path = _make_source(tmp_path, is_local=True)

    with cleanup_tmp(source, audio_path):
        pass

    assert source.path.exists()


def test_cleanup_on_exception(tmp_path: Path) -> None:
    """Файлы удаляются даже при исключении внутри блока контекста."""
    source, audio_path = _make_source(tmp_path, is_local=False)

    with pytest.raises(RuntimeError):
        with cleanup_tmp(source, audio_path):
            raise RuntimeError("test error")

    assert not audio_path.exists()
    assert not source.path.exists()


def test_cleanup_missing_ok_audio(tmp_path: Path) -> None:
    """Не бросает исключение если audio_path уже удалён до входа в finally."""
    source, audio_path = _make_source(tmp_path, is_local=False)
    # удаляем файлы заранее
    audio_path.unlink()
    source.path.unlink()

    # не должно бросать исключение
    with cleanup_tmp(source, audio_path):
        pass


def test_cleanup_missing_ok_video(tmp_path: Path) -> None:
    """Не бросает исключение если video_path уже удалён до входа в finally."""
    source, audio_path = _make_source(tmp_path, is_local=False)
    source.path.unlink()

    with cleanup_tmp(source, audio_path):
        pass

    assert not audio_path.exists()
