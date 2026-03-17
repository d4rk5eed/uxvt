from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from uxvt.exceptions import AudioExtractionError

logger = logging.getLogger(__name__)


def check_ffmpeg_available() -> None:
    """Проверяет наличие ffmpeg в PATH.

    Raises SystemExit(1) с понятным сообщением если ffmpeg не найден.
    """
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            timeout=10,
        )
        if result.returncode != 0:
            raise SystemExit(1)
    except FileNotFoundError:
        logger.error("ffmpeg_not_found", extra={"operation": "check_ffmpeg_available"})
        raise SystemExit(
            "Ошибка: ffmpeg не найден в PATH.\n"
            "Установите ffmpeg:\n"
            "  macOS:  brew install ffmpeg\n"
            "  Ubuntu: sudo apt install ffmpeg"
        )


def extract_audio(video_path: Path, output_dir: Path) -> Path:
    """Извлекает аудиодорожку из видеофайла через ffmpeg.

    Конвертирует в WAV 16kHz mono — формат, требуемый Silero VAD и Whisper.
    Создаёт output_dir если он не существует.

    Args:
        video_path: путь к исходному видеофайлу.
        output_dir: папка для сохранения WAV-файла.

    Returns:
        Path к созданному WAV-файлу.

    Raises:
        AudioExtractionError: если ffmpeg завершился с ненулевым кодом возврата.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_path = output_dir / f"{video_path.stem}.wav"

    cmd = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-ar",
        "16000",  # частота дискретизации 16kHz
        "-ac",
        "1",  # моно
        "-y",  # перезаписать если файл существует
        str(audio_path),
    ]

    logger.debug(
        "ffmpeg_executed",
        extra={"command": " ".join(cmd), "operation": "extract_audio"},
    )

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        logger.error(
            "ffmpeg_failed",
            extra={
                "returncode": result.returncode,
                "stderr": result.stderr[:500],
                "operation": "extract_audio",
            },
        )
        raise AudioExtractionError(
            f"ffmpeg завершился с кодом {result.returncode}: {result.stderr[:300]}"
        )

    logger.debug(
        "ffmpeg_success",
        extra={"output": str(audio_path), "operation": "extract_audio"},
    )
    return audio_path
