from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from uxvt.audio_extractor import check_ffmpeg_available, extract_audio
from uxvt.exceptions import AudioExtractionError


# ---------------------------------------------------------------------------
# check_ffmpeg_available
# ---------------------------------------------------------------------------


class TestCheckFfmpegAvailable:
    def test_success_when_ffmpeg_found(self, mocker) -> None:
        """Нет исключения если ffmpeg в PATH и вернул returncode=0."""
        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=["ffmpeg", "-version"],
                returncode=0,
                stdout=b"ffmpeg version 6.0",
                stderr=b"",
            ),
        )
        # не должно бросать исключение
        check_ffmpeg_available()

    def test_raises_system_exit_when_not_found(self, mocker) -> None:
        """SystemExit(1) если ffmpeg не найден в PATH."""
        mocker.patch("subprocess.run", side_effect=FileNotFoundError("ffmpeg not found"))
        with pytest.raises(SystemExit):
            check_ffmpeg_available()

    def test_system_exit_has_helpful_message(self, mocker) -> None:
        """Сообщение SystemExit содержит подсказку по установке."""
        mocker.patch("subprocess.run", side_effect=FileNotFoundError())
        with pytest.raises(SystemExit) as exc_info:
            check_ffmpeg_available()
        assert "ffmpeg" in str(exc_info.value).lower()

    def test_raises_system_exit_on_nonzero_returncode(self, mocker) -> None:
        """SystemExit если ffmpeg есть, но вернул ненулевой код."""
        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=["ffmpeg", "-version"],
                returncode=1,
                stdout=b"",
                stderr=b"error",
            ),
        )
        with pytest.raises(SystemExit):
            check_ffmpeg_available()


# ---------------------------------------------------------------------------
# extract_audio
# ---------------------------------------------------------------------------


class TestExtractAudio:
    def test_returns_wav_path(self, tmp_path: Path, mocker) -> None:
        """При успехе возвращает Path с суффиксом .wav."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake video")

        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
        )

        result = extract_audio(video_file, tmp_path / "out")
        assert result.suffix == ".wav"

    def test_output_named_after_video_stem(self, tmp_path: Path, mocker) -> None:
        """Имя WAV-файла соответствует имени видеофайла (без расширения)."""
        video_file = tmp_path / "galina_wildberries.mp4"
        video_file.write_bytes(b"fake")

        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
        )

        result = extract_audio(video_file, tmp_path / "out")
        assert result.stem == "galina_wildberries"

    def test_ffmpeg_called_with_correct_args(self, tmp_path: Path, mocker) -> None:
        """ffmpeg вызывается с параметрами 16kHz mono."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake")

        mock_run = mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
        )

        extract_audio(video_file, tmp_path / "out")

        call_args = mock_run.call_args[0][0]  # первый позиционный аргумент — список команды
        assert "ffmpeg" in call_args
        assert "-ar" in call_args
        assert "16000" in call_args
        assert "-ac" in call_args
        assert "1" in call_args

    def test_raises_audio_extraction_error_on_nonzero_returncode(
        self, tmp_path: Path, mocker
    ) -> None:
        """AudioExtractionError при returncode != 0."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake")

        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=1, stdout="", stderr="Invalid data found"
            ),
        )

        with pytest.raises(AudioExtractionError):
            extract_audio(video_file, tmp_path / "out")

    def test_error_message_contains_stderr(self, tmp_path: Path, mocker) -> None:
        """Сообщение AudioExtractionError содержит stderr от ffmpeg."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake")

        stderr_text = "No such file or directory: codec not found"
        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=1, stdout="", stderr=stderr_text
            ),
        )

        with pytest.raises(AudioExtractionError) as exc_info:
            extract_audio(video_file, tmp_path / "out")

        assert "codec not found" in str(exc_info.value)

    def test_creates_output_dir_if_missing(self, tmp_path: Path, mocker) -> None:
        """output_dir создаётся автоматически если не существует."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake")
        output_dir = tmp_path / "nested" / "audio"

        assert not output_dir.exists()

        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
        )

        extract_audio(video_file, output_dir)
        assert output_dir.exists()

    def test_output_path_is_inside_output_dir(self, tmp_path: Path, mocker) -> None:
        """WAV-файл создаётся внутри указанного output_dir."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake")
        output_dir = tmp_path / "audio_out"

        mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
        )

        result = extract_audio(video_file, output_dir)
        assert result.parent == output_dir

    def test_ffmpeg_overwrite_flag_present(self, tmp_path: Path, mocker) -> None:
        """Флаг -y (перезапись) присутствует в команде ffmpeg."""
        video_file = tmp_path / "video.mp4"
        video_file.write_bytes(b"fake")

        mock_run = mocker.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr=""),
        )

        extract_audio(video_file, tmp_path)
        call_args = mock_run.call_args[0][0]
        assert "-y" in call_args
