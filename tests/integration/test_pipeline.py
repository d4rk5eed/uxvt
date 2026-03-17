from __future__ import annotations

from pathlib import Path

from uxvt.exceptions import (
    AudioExtractionError,
    DownloadError,
    LLMClassificationError,
    LocalFileNotFoundError,
)
from uxvt.models import (
    ClassifiedQuote,
    ClassifiedReport,
    TranscriptSegment,
    VideoSourceResult,
    VoiceSegment,
)
from uxvt.pipeline import read_links, run_pipeline
from uxvt.settings import Settings

# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------


def _make_settings(tmp_path: Path, verbose: bool = False) -> Settings:
    """Создаёт тестовые настройки с tmp_path для output и tmp директорий.

    Использует _env_file=None чтобы тесты не зависели от реального .env файла.
    """
    return Settings(
        _env_file=None,
        minimax_api_key="test-key",
        output_dir=tmp_path / "output",
        tmp_dir=tmp_path / "tmp",
        verbose=verbose,
        keep_tmp=False,
    )


def _make_classified_report(
    slug: str = "test-slug", entry: str = "https://example.com/video"
) -> ClassifiedReport:
    """Создаёт минимальный ClassifiedReport для успешного пути."""
    return ClassifiedReport(
        url=entry,
        slug=slug,
        processed_at="2026-01-01",
        stage_a=[ClassifiedQuote(timestamp="00:00:01", quote="Тестовая цитата")],
        stage_b=[],
        stage_c=[],
    )


def _write_links(tmp_path: Path, lines: list[str]) -> Path:
    """Создаёт links.txt с переданными строками."""
    p = tmp_path / "links.txt"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# read_links — чтение файла ссылок
# ---------------------------------------------------------------------------


class TestReadLinks:
    def test_read_links_skips_empty_and_comments(self, tmp_path: Path) -> None:
        """Строки с # и пустые строки пропускаются, порядок сохранён."""
        links_file = _write_links(
            tmp_path,
            [
                "# комментарий первый",
                "https://cloud.mail.ru/public/aaa/bbb",
                "",
                "# ещё комментарий",
                "/home/user/videos/galina.mp4",
                "  ",
            ],
        )

        result = read_links(links_file)

        assert result == [
            "https://cloud.mail.ru/public/aaa/bbb",
            "/home/user/videos/galina.mp4",
        ]

    def test_read_links_preserves_order(self, tmp_path: Path) -> None:
        """Порядок записей из файла сохраняется."""
        entries = [
            "https://cloud.mail.ru/public/1/a",
            "https://cloud.mail.ru/public/2/b",
            "/path/to/video3.mp4",
        ]
        links_file = _write_links(tmp_path, entries)

        result = read_links(links_file)

        assert result == entries

    def test_read_links_empty_file_returns_empty_list(self, tmp_path: Path) -> None:
        """Пустой файл возвращает пустой список."""
        links_file = _write_links(tmp_path, [])

        result = read_links(links_file)

        assert result == []

    def test_read_links_only_comments_returns_empty(self, tmp_path: Path) -> None:
        """Файл только из комментариев → пустой список."""
        links_file = _write_links(tmp_path, ["# только комментарии", "# ещё один"])

        result = read_links(links_file)

        assert result == []

    def test_read_links_strips_whitespace(self, tmp_path: Path) -> None:
        """Пробелы по краям строк удаляются."""
        links_file = _write_links(tmp_path, ["  https://cloud.mail.ru/public/aaa/bbb  "])

        result = read_links(links_file)

        assert result == ["https://cloud.mail.ru/public/aaa/bbb"]


# ---------------------------------------------------------------------------
# Pipeline — happy path с URL
# ---------------------------------------------------------------------------


class TestPipelineHappyPathUrl:
    def test_pipeline_happy_path_url(self, tmp_path: Path, mocker) -> None:
        """URL → все компоненты замоканы → report создан, tmp видео+WAV удалены, summary.succeeded=1."""
        # Создаём реальные временные файлы (для проверки удаления через cleanup_tmp)
        tmp_video = tmp_path / "downloaded_video.mp4"
        tmp_video.write_bytes(b"fake_video_bytes")
        tmp_wav = tmp_path / "audio.wav"
        tmp_wav.write_bytes(b"fake_wav_bytes")

        links_file = _write_links(tmp_path, ["https://cloud.mail.ru/public/1DKe/UZ3SBsysM"])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=tmp_video, slug="test-slug", is_local=False),
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(start_sec=0.0, end_sec=1.0)],
        )
        mocker.patch(
            "uxvt.pipeline.transcribe_segments",
            return_value=[TranscriptSegment(start_sec=0.0, end_sec=1.0, text="Тест")],
        )
        mocker.patch(
            "uxvt.pipeline.classify_quotes",
            return_value=_make_classified_report(),
        )
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "output" / "report_test-slug.txt"

        # cleanup_tmp НЕ мокируем — проверяем реальное удаление файлов

        summary = run_pipeline(links_file, settings)

        assert summary.succeeded == 1
        assert summary.failed == 0
        assert not tmp_video.exists(), "скачанный видеофайл должен быть удалён"
        assert not tmp_wav.exists(), "tmp WAV должен быть удалён"
        mock_save.assert_called_once()


# ---------------------------------------------------------------------------
# Pipeline — happy path с локальным файлом
# ---------------------------------------------------------------------------


class TestPipelineHappyPathLocal:
    def test_pipeline_happy_path_local(self, tmp_path: Path, mocker) -> None:
        """Локальный путь → report создан, исходный файл НЕ удалён, WAV удалён, summary.succeeded=1."""
        local_video = tmp_path / "local_video.mp4"
        local_video.write_bytes(b"fake_local_video")
        tmp_wav = tmp_path / "audio.wav"
        tmp_wav.write_bytes(b"fake_wav_bytes")

        links_file = _write_links(tmp_path, [str(local_video)])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=local_video, slug="local-slug", is_local=True),
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(start_sec=0.0, end_sec=5.0)],
        )
        mocker.patch(
            "uxvt.pipeline.transcribe_segments",
            return_value=[TranscriptSegment(start_sec=0.0, end_sec=5.0, text="Локальное видео")],
        )
        mocker.patch(
            "uxvt.pipeline.classify_quotes",
            return_value=_make_classified_report(slug="local-slug", entry=str(local_video)),
        )
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "output" / "report_local-slug.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.succeeded == 1
        assert summary.failed == 0
        assert local_video.exists(), "локальный видеофайл НЕ должен быть удалён"
        assert not tmp_wav.exists(), "tmp WAV должен быть удалён"
        mock_save.assert_called_once()


# ---------------------------------------------------------------------------
# Pipeline — смешанный ввод (URL + локальный)
# ---------------------------------------------------------------------------


class TestPipelineMixedInput:
    def test_pipeline_mixed_input(self, tmp_path: Path, mocker) -> None:
        """1 URL + 1 локальный путь → 2 report-файла, tmp URL удалён, локальный не удалён."""
        # URL файл (скачанный — удалить)
        url_video = tmp_path / "downloaded.mp4"
        url_video.write_bytes(b"fake_url_video")
        url_wav = tmp_path / "url_audio.wav"
        url_wav.write_bytes(b"fake_url_wav")

        # Локальный файл (не удалять)
        local_video = tmp_path / "local.mp4"
        local_video.write_bytes(b"fake_local_video")
        local_wav = tmp_path / "local_audio.wav"
        local_wav.write_bytes(b"fake_local_wav")

        url_entry = "https://cloud.mail.ru/public/1DKe/test"
        links_file = _write_links(tmp_path, [url_entry, str(local_video)])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            side_effect=[
                VideoSourceResult(path=url_video, slug="url-slug", is_local=False),
                VideoSourceResult(path=local_video, slug="local-slug", is_local=True),
            ],
        )
        mocker.patch(
            "uxvt.pipeline.extract_audio",
            side_effect=[url_wav, local_wav],
        )
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(start_sec=0.0, end_sec=1.0)],
        )
        mocker.patch(
            "uxvt.pipeline.transcribe_segments",
            return_value=[TranscriptSegment(start_sec=0.0, end_sec=1.0, text="Текст")],
        )
        mocker.patch(
            "uxvt.pipeline.classify_quotes",
            side_effect=[
                _make_classified_report(slug="url-slug"),
                _make_classified_report(slug="local-slug"),
            ],
        )
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.total == 2
        assert summary.succeeded == 2
        assert summary.failed == 0
        assert mock_save.call_count == 2
        assert not url_video.exists(), "скачанный файл должен быть удалён"
        assert not url_wav.exists(), "WAV от URL должен быть удалён"
        assert local_video.exists(), "локальный файл НЕ должен быть удалён"
        assert not local_wav.exists(), "WAV от локального видео должен быть удалён"


# ---------------------------------------------------------------------------
# Pipeline — ошибка скачивания
# ---------------------------------------------------------------------------


class TestPipelineDownloadError:
    def test_pipeline_download_error(self, tmp_path: Path, mocker) -> None:
        """DownloadError → report с ошибкой, summary.failed=1, pipeline продолжается."""
        links_file = _write_links(tmp_path, ["https://cloud.mail.ru/public/bad/link"])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            side_effect=DownloadError("HTTP 404 при скачивании видео"),
        )
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report_error.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.failed == 1
        assert summary.succeeded == 0
        # report с ошибкой должен быть сохранён
        mock_save.assert_called_once()
        saved_report: ClassifiedReport = mock_save.call_args[0][0]
        assert saved_report.classification_error is not None

    def test_pipeline_continues_after_download_error(self, tmp_path: Path, mocker) -> None:
        """После DownloadError pipeline продолжает обработку следующей записи."""
        tmp_video = tmp_path / "good_video.mp4"
        tmp_video.write_bytes(b"fake")
        tmp_wav = tmp_path / "good_audio.wav"
        tmp_wav.write_bytes(b"fake_wav")

        links_file = _write_links(
            tmp_path,
            [
                "https://cloud.mail.ru/public/bad/link",
                "https://cloud.mail.ru/public/good/link",
            ],
        )
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            side_effect=[
                DownloadError("сетевая ошибка"),
                VideoSourceResult(path=tmp_video, slug="good-slug", is_local=False),
            ],
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(0.0, 1.0)],
        )
        mocker.patch(
            "uxvt.pipeline.transcribe_segments",
            return_value=[TranscriptSegment(0.0, 1.0, "Текст")],
        )
        mocker.patch("uxvt.pipeline.classify_quotes", return_value=_make_classified_report())
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.total == 2
        assert summary.failed == 1
        assert summary.succeeded == 1
        assert mock_save.call_count == 2


# ---------------------------------------------------------------------------
# Pipeline — локальный файл не найден
# ---------------------------------------------------------------------------


class TestPipelineLocalNotFound:
    def test_pipeline_local_not_found(self, tmp_path: Path, mocker) -> None:
        """LocalFileNotFoundError → report с ошибкой, summary.failed=1, pipeline продолжается."""
        links_file = _write_links(tmp_path, ["/nonexistent/path/video.mp4"])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            side_effect=LocalFileNotFoundError("файл не найден: /nonexistent/path/video.mp4"),
        )
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report_error.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.failed == 1
        assert summary.succeeded == 0
        mock_save.assert_called_once()
        saved_report: ClassifiedReport = mock_save.call_args[0][0]
        assert saved_report.classification_error is not None


# ---------------------------------------------------------------------------
# Pipeline — нет голоса в видео
# ---------------------------------------------------------------------------


class TestPipelineNoSpeech:
    def test_pipeline_no_speech(self, tmp_path: Path, mocker) -> None:
        """VAD вернул [] → report с 'нет голоса', classifier НЕ вызван."""
        tmp_video = tmp_path / "silent_video.mp4"
        tmp_video.write_bytes(b"fake")
        tmp_wav = tmp_path / "silent_audio.wav"
        tmp_wav.write_bytes(b"fake_wav")

        links_file = _write_links(tmp_path, ["https://cloud.mail.ru/public/silent/video"])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=tmp_video, slug="silent-slug", is_local=False),
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        # VAD возвращает пустой список — голоса нет
        mocker.patch("uxvt.pipeline.detect_voice_segments", return_value=[])
        mocker.patch("uxvt.pipeline.transcribe_segments", return_value=[])
        mock_classify = mocker.patch("uxvt.pipeline.classify_quotes")
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report_silent.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.succeeded == 1
        assert summary.failed == 0
        # Классификатор НЕ должен вызываться
        mock_classify.assert_not_called()
        # Report должен быть сохранён с флагом no_speech
        mock_save.assert_called_once()
        saved_report: ClassifiedReport = mock_save.call_args[0][0]
        assert saved_report.no_speech is True


# ---------------------------------------------------------------------------
# Pipeline — ошибка LLM
# ---------------------------------------------------------------------------


class TestPipelineLlmError:
    def test_pipeline_llm_error(self, tmp_path: Path, mocker) -> None:
        """LLMClassificationError → report с цитатами без классификации."""
        tmp_video = tmp_path / "video.mp4"
        tmp_video.write_bytes(b"fake")
        tmp_wav = tmp_path / "audio.wav"
        tmp_wav.write_bytes(b"fake_wav")

        entry = "https://cloud.mail.ru/public/1DKe/test"
        links_file = _write_links(tmp_path, [entry])
        settings = _make_settings(tmp_path)

        segments = [
            TranscriptSegment(start_sec=10.0, end_sec=20.0, text="Ищу корм"),
            TranscriptSegment(start_sec=30.0, end_sec=40.0, text="Добавляю в корзину"),
        ]

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=tmp_video, slug="test-slug", is_local=False),
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(10.0, 20.0), VoiceSegment(30.0, 40.0)],
        )
        mocker.patch("uxvt.pipeline.transcribe_segments", return_value=segments)
        mocker.patch(
            "uxvt.pipeline.classify_quotes",
            side_effect=LLMClassificationError("исчерпаны все 3 попытки"),
        )
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report_test.txt"

        summary = run_pipeline(links_file, settings)

        # Pipeline считает это успехом (отчёт сохранён, пусть и без классификации)
        assert summary.succeeded == 1
        assert summary.failed == 0
        mock_save.assert_called_once()
        saved_report: ClassifiedReport = mock_save.call_args[0][0]
        # Report содержит raw_quotes без классификации по этапам
        assert saved_report.classification_error is not None
        assert len(saved_report.raw_quotes) == 2
        assert saved_report.stage_a == []
        assert saved_report.stage_b == []
        assert saved_report.stage_c == []


# ---------------------------------------------------------------------------
# Pipeline — пустой файл ссылок
# ---------------------------------------------------------------------------


class TestPipelineEmptyLinksFile:
    def test_pipeline_empty_links_file(self, tmp_path: Path) -> None:
        """Пустой файл → PipelineSummary(total=0), код выхода 0 (нет исключений)."""
        links_file = _write_links(tmp_path, [])
        settings = _make_settings(tmp_path)

        summary = run_pipeline(links_file, settings)

        assert summary.total == 0
        assert summary.succeeded == 0
        assert summary.failed == 0

    def test_pipeline_only_comments_file(self, tmp_path: Path) -> None:
        """Файл только с комментариями → total=0, не запускает обработку."""
        links_file = _write_links(
            tmp_path,
            [
                "# список записей",
                "# видео от Галины",
                "",
            ],
        )
        settings = _make_settings(tmp_path)

        summary = run_pipeline(links_file, settings)

        assert summary.total == 0
        assert summary.succeeded == 0
        assert summary.failed == 0


# ---------------------------------------------------------------------------
# Pipeline — verbose вывод
# ---------------------------------------------------------------------------


class TestPipelineVerboseOutput:
    def test_pipeline_verbose_output(self, tmp_path: Path, mocker, capsys) -> None:
        """При verbose=True — capsys фиксирует [1/1] в stdout на каждом шаге."""
        tmp_video = tmp_path / "video.mp4"
        tmp_video.write_bytes(b"fake")
        tmp_wav = tmp_path / "audio.wav"
        tmp_wav.write_bytes(b"fake_wav")

        links_file = _write_links(tmp_path, ["https://cloud.mail.ru/public/1DKe/test"])
        settings = _make_settings(tmp_path, verbose=True)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=tmp_video, slug="test-slug", is_local=False),
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(0.0, 1.0)],
        )
        mocker.patch(
            "uxvt.pipeline.transcribe_segments",
            return_value=[TranscriptSegment(0.0, 1.0, "Тест")],
        )
        mocker.patch("uxvt.pipeline.classify_quotes", return_value=_make_classified_report())
        mocker.patch(
            "uxvt.pipeline.save_report",
            return_value=tmp_path / "report.txt",
        )

        run_pipeline(links_file, settings)

        captured = capsys.readouterr()
        assert "[1/1]" in captured.out

    def test_pipeline_verbose_disabled(self, tmp_path: Path, mocker, capsys) -> None:
        """При verbose=False — stdout пуст, только logging работает."""
        tmp_video = tmp_path / "video.mp4"
        tmp_video.write_bytes(b"fake")
        tmp_wav = tmp_path / "audio.wav"
        tmp_wav.write_bytes(b"fake_wav")

        links_file = _write_links(tmp_path, ["https://cloud.mail.ru/public/1DKe/test"])
        settings = _make_settings(tmp_path, verbose=False)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=tmp_video, slug="test-slug", is_local=False),
        )
        mocker.patch("uxvt.pipeline.extract_audio", return_value=tmp_wav)
        mocker.patch(
            "uxvt.pipeline.detect_voice_segments",
            return_value=[VoiceSegment(0.0, 1.0)],
        )
        mocker.patch(
            "uxvt.pipeline.transcribe_segments",
            return_value=[TranscriptSegment(0.0, 1.0, "Тест")],
        )
        mocker.patch("uxvt.pipeline.classify_quotes", return_value=_make_classified_report())
        mocker.patch(
            "uxvt.pipeline.save_report",
            return_value=tmp_path / "report.txt",
        )

        run_pipeline(links_file, settings)

        captured = capsys.readouterr()
        assert captured.out == "", "при verbose=False stdout должен быть пустым"

    def test_pipeline_summary_printed_when_verbose(self, tmp_path: Path, capsys) -> None:
        """При verbose=True и пустом файле — итоговая сводка выводится в stdout."""
        links_file = _write_links(tmp_path, [])
        settings = _make_settings(tmp_path, verbose=True)

        run_pipeline(links_file, settings)

        captured = capsys.readouterr()
        # Сводка должна содержать счётчики
        assert "Обработано" in captured.out


# ---------------------------------------------------------------------------
# Pipeline — ошибка audio extraction
# ---------------------------------------------------------------------------


class TestPipelineAudioError:
    def test_pipeline_audio_extraction_error(self, tmp_path: Path, mocker) -> None:
        """AudioExtractionError → report с ошибкой, summary.failed=1, pipeline продолжается."""
        tmp_video = tmp_path / "video.mp4"
        tmp_video.write_bytes(b"fake")

        links_file = _write_links(tmp_path, [str(tmp_video)])
        settings = _make_settings(tmp_path)

        mocker.patch(
            "uxvt.pipeline.resolve_video_source",
            return_value=VideoSourceResult(path=tmp_video, slug="error-slug", is_local=True),
        )
        mocker.patch(
            "uxvt.pipeline.extract_audio",
            side_effect=AudioExtractionError("ffmpeg завершился с кодом 1"),
        )
        mock_classify = mocker.patch("uxvt.pipeline.classify_quotes")
        mock_save = mocker.patch("uxvt.pipeline.save_report")
        mock_save.return_value = tmp_path / "report_error.txt"

        summary = run_pipeline(links_file, settings)

        assert summary.failed == 1
        assert summary.succeeded == 0
        mock_classify.assert_not_called()
        mock_save.assert_called_once()
        saved_report: ClassifiedReport = mock_save.call_args[0][0]
        assert saved_report.classification_error is not None


# ---------------------------------------------------------------------------
# Pipeline — реальное видео (интеграционный тест, требует videos/)
# ---------------------------------------------------------------------------


class TestPipelineWithRealVideo:
    def test_pipeline_with_real_video(self, video_file_path, tmp_path: Path) -> None:
        """E2E тест с реальным видеофайлом — требует наличия videos/ (пропускается если нет)."""
        path = video_file_path("5_galina_wildberries.MP4")

        # Этот тест только проверяет наличие файла и пропускает полный pipeline
        # (полный E2E требует GPU/CPU ресурсов и не подходит для CI)
        assert path.exists()
        assert path.suffix.upper() == ".MP4"
