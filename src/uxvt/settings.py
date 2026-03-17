from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Конфигурация приложения — загружается из env-переменных или .env файла."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # MiniMax API — обязательный параметр
    minimax_api_key: str

    # MiniMax API — опциональные параметры
    minimax_api_url: str = "https://api.minimax.chat/v1/text/chatcompletion_v2"
    minimax_model: str = "MiniMax-Text-01"
    minimax_max_retries: int = 5
    minimax_retry_base_delay_sec: float = 1.0
    minimax_retry_max_delay_sec: float = 60.0
    minimax_max_prompt_chars: int = 8000
    minimax_batch_size: int = 50

    # Whisper — транскрипция (локально)
    whisper_model: str = "base"
    whisper_language: str = "ru"

    # Управление временными файлами
    keep_tmp: bool = False  # если True — не удалять tmp видео и WAV после обработки

    # Пути
    output_dir: Path = Path("./output")
    tmp_dir: Path = Path("./tmp")
    videos_dir: Path = Path("./videos")

    # Логирование и вывод
    log_level: str = "INFO"
    verbose: bool = True
