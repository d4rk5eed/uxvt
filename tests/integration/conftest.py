from __future__ import annotations

from pathlib import Path

import pytest

from uxvt.settings import Settings


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    """Тестовые настройки приложения — используют tmp_path для output и tmp директорий."""
    return Settings(
        minimax_api_key="test-key-integration",
        minimax_api_url="https://api.minimax.chat/v1/text/chatcompletion_v2",
        minimax_model="MiniMax-Text-01",
        minimax_max_retries=3,
        minimax_retry_base_delay_sec=0.01,
        minimax_retry_max_delay_sec=1.0,
        minimax_max_prompt_chars=8000,
        minimax_batch_size=50,
        whisper_model="base",
        output_dir=tmp_path / "output",
        tmp_dir=tmp_path / "tmp",
        verbose=False,
    )


@pytest.fixture()
def video_file_path():
    """Фабрика путей к тестовым видеофайлам из папки videos/.

    Пропускает тест с сообщением если файл не найден.

    Использование::

        def test_something(video_file_path):
            path = video_file_path("5_galina_wildberries.MP4")
    """

    def _get(filename: str) -> Path:
        path = Path("videos") / filename
        if not path.exists():
            pytest.skip(f"video file not found in videos/: {filename}")
        return path

    return _get
