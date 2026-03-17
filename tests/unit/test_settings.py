from __future__ import annotations

import pytest
from pydantic import ValidationError

from uxvt.settings import Settings


def test_settings_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Отсутствие MINIMAX_API_KEY в env вызывает ValidationError при инициализации."""
    monkeypatch.delenv("MINIMAX_API_KEY", raising=False)
    with pytest.raises(ValidationError):
        # _env_file=None — отключаем чтение .env чтобы тест не зависел от реального файла
        Settings(_env_file=None)


def test_settings_missing_api_key_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Если MINIMAX_API_KEY не задан в env — ValidationError."""
    monkeypatch.delenv("MINIMAX_API_KEY", raising=False)
    with pytest.raises(ValidationError):
        # _env_file=None — отключаем чтение .env чтобы тест не зависел от реального файла
        Settings(_env_file=None)


def test_settings_verbose_default_true(monkeypatch: pytest.MonkeyPatch) -> None:
    """verbose=True по умолчанию."""
    monkeypatch.setenv("MINIMAX_API_KEY", "test-key")
    settings = Settings()
    assert settings.verbose is True


def test_settings_verbose_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """verbose можно отключить через env."""
    monkeypatch.setenv("MINIMAX_API_KEY", "test-key")
    monkeypatch.setenv("VERBOSE", "false")
    settings = Settings()
    assert settings.verbose is False


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """Проверяет дефолтные значения всех опциональных параметров."""
    monkeypatch.setenv("MINIMAX_API_KEY", "test-key")
    # Чистим env vars которые могут прийти из реального .env и перекрыть дефолты
    for key in [
        "MINIMAX_MODEL", "MINIMAX_MAX_RETRIES", "MINIMAX_RETRY_BASE_DELAY_SEC",
        "MINIMAX_RETRY_MAX_DELAY_SEC", "MINIMAX_MAX_PROMPT_CHARS", "MINIMAX_BATCH_SIZE",
        "WHISPER_MODEL", "WHISPER_LANGUAGE", "LOG_LEVEL",
    ]:
        monkeypatch.delenv(key, raising=False)
    # _env_file=None — отключаем чтение .env чтобы тест не зависел от реального файла
    settings = Settings(_env_file=None)

    assert settings.minimax_model == "MiniMax-Text-01"
    assert settings.minimax_max_retries == 5
    assert settings.minimax_retry_base_delay_sec == 1.0
    assert settings.minimax_retry_max_delay_sec == 60.0
    assert settings.minimax_max_prompt_chars == 8000
    assert settings.minimax_batch_size == 50
    assert settings.whisper_model == "base"
    assert settings.whisper_language == "ru"
    assert settings.log_level == "INFO"


def test_settings_custom_values(monkeypatch: pytest.MonkeyPatch) -> None:
    """Значения из env перекрывают дефолты."""
    monkeypatch.setenv("MINIMAX_API_KEY", "my-real-key")
    monkeypatch.setenv("WHISPER_MODEL", "tiny")
    monkeypatch.setenv("MINIMAX_MAX_RETRIES", "3")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    settings = Settings()

    assert settings.minimax_api_key == "my-real-key"
    assert settings.whisper_model == "tiny"
    assert settings.minimax_max_retries == 3
    assert settings.log_level == "DEBUG"


def test_settings_api_key_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    """API-ключ корректно сохраняется."""
    monkeypatch.setenv("MINIMAX_API_KEY", "secret-key-123")
    settings = Settings()
    assert settings.minimax_api_key == "secret-key-123"
