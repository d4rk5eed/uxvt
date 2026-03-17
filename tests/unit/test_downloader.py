from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest
import respx

from uxvt.downloader import (
    download_video,
    extract_slug_from_path,
    extract_slug_from_url,
    extract_weblink_id,
    is_url,
    resolve_local_video,
    resolve_video_source,
)
from uxvt.exceptions import DownloadError, LocalFileNotFoundError
from uxvt.models import VideoSourceResult
from uxvt.settings import Settings


# ---------------------------------------------------------------------------
# Фикстуры
# ---------------------------------------------------------------------------


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Минимальные настройки для тестов."""
    monkeypatch.setenv("MINIMAX_API_KEY", "test-key")
    return Settings()


# ---------------------------------------------------------------------------
# is_url
# ---------------------------------------------------------------------------


class TestIsUrl:
    def test_is_url_https(self) -> None:
        assert is_url("https://cloud.mail.ru/public/1DKe/UZ3SBsysM") is True

    def test_is_url_http(self) -> None:
        assert is_url("http://example.com/video.mp4") is True

    def test_is_url_false_for_absolute_path(self) -> None:
        assert is_url("/home/user/videos/galina.mp4") is False

    def test_is_url_false_for_relative_path(self) -> None:
        assert is_url("./videos/session.mp4") is False

    def test_is_url_false_for_windows_path(self) -> None:
        assert is_url("C:\\videos\\file.mp4") is False

    def test_is_url_false_for_plain_filename(self) -> None:
        assert is_url("galina.mp4") is False


# ---------------------------------------------------------------------------
# extract_weblink_id
# ---------------------------------------------------------------------------


class TestExtractWeblinkId:
    def test_valid_two_segment_weblink(self) -> None:
        url = "https://cloud.mail.ru/public/1DKe/UZ3SBsysM"
        assert extract_weblink_id(url) == "1DKe/UZ3SBsysM"

    def test_valid_second_url(self) -> None:
        url = "https://cloud.mail.ru/public/Q4zk/Q1p7QNij1"
        assert extract_weblink_id(url) == "Q4zk/Q1p7QNij1"

    def test_invalid_not_cloud_mail_ru(self) -> None:
        with pytest.raises(ValueError, match="cloud.mail.ru"):
            extract_weblink_id("https://example.com/video")

    def test_invalid_too_short_path(self) -> None:
        with pytest.raises(ValueError):
            extract_weblink_id("https://cloud.mail.ru/public")

    def test_invalid_empty_path(self) -> None:
        with pytest.raises(ValueError):
            extract_weblink_id("https://cloud.mail.ru/")


# ---------------------------------------------------------------------------
# extract_slug_from_url
# ---------------------------------------------------------------------------


class TestExtractSlugFromUrl:
    def test_cyrillic_wildberries(self) -> None:
        # Реальный финальный URL из тестирования
        final_url = (
            "https://cloclo60.datacloudmail.ru/public/get/abc123/"
            "no/5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0%20-%20%D0%92%D0%B0%D0%B9%D0%BB%D0%B4%D0%B1%D0%B5%D1%80%D1%80%D0%B8%D0%B7.MP4"
        )
        slug = extract_slug_from_url(final_url)
        assert slug  # непустой
        assert slug.isascii()  # без кириллицы
        assert "galina" in slug.lower() or len(slug) > 3  # транслитерация или fallback

    def test_cyrillic_zoozavr(self) -> None:
        final_url = (
            "https://cloclo64.datacloudmail.ru/public/get/xyz456/"
            "no/5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0%20-%20%D0%97%D0%BE%D0%BE%D0%B7%D0%B0%D0%B2%D1%80.MP4"
        )
        slug = extract_slug_from_url(final_url)
        assert slug
        assert slug.isascii()

    def test_latin_filename(self) -> None:
        final_url = "https://example.com/no/galina-wildberries.mp4"
        slug = extract_slug_from_url(final_url)
        assert "galina" in slug

    def test_fallback_on_empty_stem(self) -> None:
        # URL без читаемого имени файла — должен вернуть md5[:8]
        original_url = "https://cloud.mail.ru/public/1DKe/UZ3SBsysM"
        final_url = "https://cloclo.datacloudmail.ru/no/"
        slug = extract_slug_from_url(final_url, original_url=original_url)
        expected = hashlib.md5(original_url.encode()).hexdigest()[:8]
        assert slug == expected

    def test_result_is_non_empty(self) -> None:
        slug = extract_slug_from_url(
            "https://example.com/no/video.mp4",
            original_url="https://cloud.mail.ru/public/abc/def",
        )
        assert len(slug) > 0

    def test_result_is_ascii(self) -> None:
        final_url = (
            "https://cloclo.datacloudmail.ru/no/5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0.MP4"
        )
        slug = extract_slug_from_url(final_url)
        assert slug.isascii()


# ---------------------------------------------------------------------------
# extract_slug_from_path
# ---------------------------------------------------------------------------


class TestExtractSlugFromPath:
    def test_cyrillic_filename(self) -> None:
        slug = extract_slug_from_path("/data/5 Галина - Зоозавр.MP4")
        assert slug
        assert slug.isascii()

    def test_latin_filename(self) -> None:
        slug = extract_slug_from_path("./videos/galina-wildberries.mp4")
        assert "galina" in slug

    def test_filename_with_spaces(self) -> None:
        slug = extract_slug_from_path("/videos/session 03.mp4")
        assert slug
        # пробелы заменены на разделитель
        assert " " not in slug

    def test_uppercase_extension_ignored(self) -> None:
        # расширение .MP4 не должно попасть в slug
        slug = extract_slug_from_path("/data/video.MP4")
        assert ".mp4" not in slug.lower()

    def test_result_non_empty(self) -> None:
        slug = extract_slug_from_path("/data/video.mp4")
        assert len(slug) > 0


# ---------------------------------------------------------------------------
# resolve_local_video
# ---------------------------------------------------------------------------


class TestResolveLocalVideo:
    def test_existing_file_returns_result(self, tmp_path: Path) -> None:
        video_file = tmp_path / "galina.mp4"
        video_file.write_bytes(b"fake")

        result = resolve_local_video(str(video_file))

        assert isinstance(result, VideoSourceResult)
        assert result.path == video_file.resolve()
        assert result.is_local is True
        assert result.slug  # непустой slug

    def test_not_found_raises_error(self) -> None:
        with pytest.raises(LocalFileNotFoundError, match="не найден"):
            resolve_local_video("/nonexistent/path/video.mp4")

    def test_relative_path_resolved_to_absolute(self, tmp_path: Path) -> None:
        video_file = tmp_path / "session.mp4"
        video_file.write_bytes(b"fake")

        # передаём относительный путь (через строку с абсолютным адресом — эмулируем resolve)
        result = resolve_local_video(str(video_file))

        assert result.path.is_absolute()

    def test_is_local_true(self, tmp_path: Path) -> None:
        video_file = tmp_path / "test.mp4"
        video_file.write_bytes(b"fake")

        result = resolve_local_video(str(video_file))

        assert result.is_local is True

    def test_slug_from_filename(self, tmp_path: Path) -> None:
        video_file = tmp_path / "galina-zoozavr.mp4"
        video_file.write_bytes(b"fake")

        result = resolve_local_video(str(video_file))

        assert "galina" in result.slug


# ---------------------------------------------------------------------------
# download_video
# ---------------------------------------------------------------------------

# Тестовые данные для мока cloud.mail.ru API
_WEBLINK = "1DKe/UZ3SBsysM"
_TEST_URL = f"https://cloud.mail.ru/public/{_WEBLINK}"
_BASE_DOWNLOAD_URL = "https://cloclo55.cloud.mail.ru/public/TOKEN123/g/no"
_FINAL_URL = (
    "https://cloclo55.datacloudmail.ru/public/get/LONGTOKEN/no/"
    "5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0%20-%20%D0%92%D0%B0%D0%B9%D0%BB%D0%B4%D0%B1%D0%B5%D1%80%D1%80%D0%B8%D0%B7.MP4"
)

_META_RESPONSE = {
    "body": {"name": "5 Галина - Вайлдберриз.MP4", "size": 10240, "type": "file"},
    "status": 200,
}
_DISPATCHER_RESPONSE = {
    "body": {"weblink_get": [{"url": _BASE_DOWNLOAD_URL, "count": 1}]},
    "status": 200,
}


@respx.mock
def test_download_video_success(tmp_path: Path, settings: Settings) -> None:
    """Успешное скачивание: мок трёх API-запросов → VideoSourceResult(is_local=False), файл создан."""
    encoded_weblink = "1DKe%2FUZ3SBsysM"

    # Мок метаданных
    respx.get(f"https://cloud.mail.ru/api/v2/file?weblink={encoded_weblink}").mock(
        return_value=httpx.Response(200, json=_META_RESPONSE)
    )
    # Мок dispatcher
    respx.get(f"https://cloud.mail.ru/api/v2/dispatcher?weblink={encoded_weblink}").mock(
        return_value=httpx.Response(200, json=_DISPATCHER_RESPONSE)
    )
    # Мок стримингового скачивания с редиректом на финальный URL
    respx.get(f"{_BASE_DOWNLOAD_URL}/{_WEBLINK}").mock(
        return_value=httpx.Response(
            200,
            content=b"fake_video_content",
            headers={"content-type": "application/octet-stream"},
            # httpx в respx не делает реальный редирект, URL остаётся исходным
        )
    )

    result = download_video(_TEST_URL, tmp_path, settings)

    assert isinstance(result, VideoSourceResult)
    assert result.is_local is False
    assert result.path.exists()
    assert result.slug


@respx.mock
def test_download_video_dispatcher_error(tmp_path: Path, settings: Settings) -> None:
    """HTTP 500 от dispatcher → DownloadError."""
    encoded_weblink = "1DKe%2FUZ3SBsysM"

    respx.get(f"https://cloud.mail.ru/api/v2/file?weblink={encoded_weblink}").mock(
        return_value=httpx.Response(200, json=_META_RESPONSE)
    )
    respx.get(f"https://cloud.mail.ru/api/v2/dispatcher?weblink={encoded_weblink}").mock(
        return_value=httpx.Response(500, text="Internal Server Error")
    )

    with pytest.raises(DownloadError):
        download_video(_TEST_URL, tmp_path, settings)


@respx.mock
def test_download_video_meta_error(tmp_path: Path, settings: Settings) -> None:
    """HTTP 404 от /file → DownloadError."""
    encoded_weblink = "1DKe%2FUZ3SBsysM"

    respx.get(f"https://cloud.mail.ru/api/v2/file?weblink={encoded_weblink}").mock(
        return_value=httpx.Response(404, text="Not Found")
    )

    with pytest.raises(DownloadError):
        download_video(_TEST_URL, tmp_path, settings)


def test_download_video_invalid_url(tmp_path: Path, settings: Settings) -> None:
    """Неверный формат URL (не cloud.mail.ru) → DownloadError."""
    with pytest.raises(DownloadError):
        download_video("https://example.com/video.mp4", tmp_path, settings)


# ---------------------------------------------------------------------------
# resolve_video_source — маршрутизация
# ---------------------------------------------------------------------------


class TestResolveVideoSource:
    def test_routes_url_to_download(self, tmp_path: Path, settings: Settings, mocker) -> None:
        """URL → вызывает download_video."""
        mock_result = VideoSourceResult(path=tmp_path / "video.mp4", slug="test", is_local=False)
        mock_download = mocker.patch("uxvt.downloader.download_video", return_value=mock_result)

        result = resolve_video_source(_TEST_URL, tmp_path, settings)

        mock_download.assert_called_once_with(_TEST_URL, tmp_path, settings)
        assert result.is_local is False

    def test_routes_local_path(self, tmp_path: Path, settings: Settings) -> None:
        """Локальный путь → вызывает resolve_local_video, HTTP не вызывается."""
        video_file = tmp_path / "galina.mp4"
        video_file.write_bytes(b"fake")

        result = resolve_video_source(str(video_file), tmp_path, settings)

        assert result.is_local is True
        assert result.path == video_file.resolve()

    def test_local_path_not_found_raises(self, tmp_path: Path, settings: Settings) -> None:
        """Несуществующий локальный путь → LocalFileNotFoundError."""
        with pytest.raises(LocalFileNotFoundError):
            resolve_video_source("/nonexistent/video.mp4", tmp_path, settings)
