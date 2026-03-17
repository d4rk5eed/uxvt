from __future__ import annotations

import hashlib
import logging
import urllib.parse
from pathlib import Path

import httpx
from slugify import slugify

from uxvt.exceptions import DownloadError, LocalFileNotFoundError
from uxvt.models import VideoSourceResult
from uxvt.settings import Settings

logger = logging.getLogger(__name__)

# Базовый URL cloud.mail.ru API
_CLOUD_API_BASE = "https://cloud.mail.ru/api/v2"

# Размер чанка при стриминговой загрузке (байты)
_CHUNK_SIZE = 1024 * 1024  # 1 МБ


def is_url(entry: str) -> bool:
    """Возвращает True если запись является HTTP/HTTPS URL."""
    return entry.startswith("http://") or entry.startswith("https://")


def extract_weblink_id(url: str) -> str:
    """Извлекает идентификатор weblink из URL вида https://cloud.mail.ru/public/{owner}/{id}.

    Raises:
        ValueError: если URL не соответствует ожидаемому формату cloud.mail.ru.
    """
    parsed = urllib.parse.urlparse(url)
    if "cloud.mail.ru" not in parsed.netloc:
        raise ValueError(f"URL не является ссылкой cloud.mail.ru: {url!r}")

    # Путь вида /public/OWNER/ID — нужны последние два сегмента
    parts = [p for p in parsed.path.split("/") if p]
    # Ожидаем: ["public", "owner", "id"] или ["public", "combined_id"]
    if len(parts) < 2:
        raise ValueError(f"Не удалось извлечь weblink из URL: {url!r}")

    # Убираем первый сегмент "public", остальное — weblink
    weblink_parts = parts[1:]
    if not weblink_parts:
        raise ValueError(f"Пустой weblink в URL: {url!r}")

    return "/".join(weblink_parts)


def extract_slug_from_url(final_url: str, original_url: str = "") -> str:
    """Извлекает slug из финального URL после цепочки редиректов.

    Декодирует URL-encoding, транслитерирует кириллицу через python-slugify.
    Fallback: md5(original_url)[:8] если имя файла не извлечено.
    """
    try:
        parsed = urllib.parse.urlparse(final_url)
        # Берём последний сегмент пути и убираем расширение
        raw_name = Path(urllib.parse.unquote(parsed.path)).stem
        if raw_name and raw_name not in ("no", "get", "public"):
            slug = slugify(raw_name, allow_unicode=False, separator="-")
            if slug:
                return slug
    except Exception as exc:
        logger.debug("slug_from_url_failed", extra={"url": final_url, "error": str(exc)})

    # Fallback: хеш исходного URL
    fallback_source = original_url or final_url
    return hashlib.md5(fallback_source.encode()).hexdigest()[:8]


def extract_slug_from_path(local_path: str) -> str:
    """Извлекает slug из имени локального файла.

    Применяет slugify с транслитерацией кириллицы к Path(local_path).stem.
    """
    stem = Path(local_path).stem
    slug = slugify(stem, allow_unicode=False, separator="-")
    if slug:
        return slug
    # Fallback если имя файла не транслитерируется
    return hashlib.md5(local_path.encode()).hexdigest()[:8]


def resolve_local_video(path_str: str) -> VideoSourceResult:
    """Валидирует локальный путь к видеофайлу и формирует slug из имени файла.

    Разрешает относительные пути через Path.resolve().

    Raises:
        LocalFileNotFoundError: если файл не существует по указанному пути.
    """
    path = Path(path_str).resolve()
    if not path.exists():
        raise LocalFileNotFoundError(f"Локальный файл не найден: {path_str!r}")

    slug = extract_slug_from_path(str(path))
    logger.debug(
        "local_video_resolved",
        extra={"path": str(path), "slug": slug},
    )
    return VideoSourceResult(path=path, slug=slug, is_local=True)


def download_video(url: str, dest_dir: Path, settings: Settings) -> VideoSourceResult:
    """Скачивает видеофайл через cloud.mail.ru public API.

    Шаги:
        1. GET /api/v2/file?weblink={id}       — получить метаданные (имя, размер)
        2. GET /api/v2/dispatcher?weblink={id} — получить base download URL
        3. GET {base}/{weblink} (стриминг)     — скачать файл, slug из финального URL

    Временный файл сохраняется в dest_dir.

    Raises:
        DownloadError: при любой HTTP или сетевой ошибке.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)

    try:
        weblink_id = extract_weblink_id(url)
    except ValueError as exc:
        raise DownloadError(f"Неверный формат URL cloud.mail.ru: {exc}") from exc

    encoded_weblink = urllib.parse.quote(weblink_id, safe="")

    logger.info("download_started", extra={"url": url, "weblink_id": weblink_id})

    try:
        with httpx.Client(follow_redirects=True, timeout=30.0) as client:
            # --- Шаг 1: метаданные файла ---
            meta_url = f"{_CLOUD_API_BASE}/file?weblink={encoded_weblink}"
            meta_resp = client.get(meta_url)
            meta_resp.raise_for_status()
            meta_body = meta_resp.json().get("body", {})
            file_size_bytes: int = meta_body.get("size", 0)
            file_size_mb = file_size_bytes / (1024 * 1024)
            logger.debug(
                "download_metadata_received",
                extra={"size_mb": round(file_size_mb, 1), "weblink_id": weblink_id},
            )

            # --- Шаг 2: получить base download URL ---
            dispatcher_url = f"{_CLOUD_API_BASE}/dispatcher?weblink={encoded_weblink}"
            disp_resp = client.get(dispatcher_url)
            disp_resp.raise_for_status()
            disp_body = disp_resp.json().get("body", {})
            weblink_get_list = disp_body.get("weblink_get", [])
            if not weblink_get_list:
                raise DownloadError(f"dispatcher не вернул weblink_get для: {weblink_id!r}")
            base_download_url = weblink_get_list[0]["url"]
            download_url = f"{base_download_url}/{weblink_id}"

            logger.debug(
                "download_url_resolved",
                extra={"download_url": download_url},
            )

            # --- Шаг 3: стриминговая загрузка ---
            # Временный файл — до получения финального имени
            tmp_file = dest_dir / f"_tmp_{encoded_weblink[:16]}.part"
            final_url_str = download_url
            downloaded_bytes = 0

            with client.stream("GET", download_url) as stream_resp:
                stream_resp.raise_for_status()
                # Финальный URL после редиректов — содержит имя файла
                final_url_str = str(stream_resp.url)

                with tmp_file.open("wb") as f:
                    for chunk in stream_resp.iter_bytes(chunk_size=_CHUNK_SIZE):
                        f.write(chunk)
                        downloaded_bytes += len(chunk)
                        logger.debug(
                            "download_chunk",
                            extra={
                                "downloaded_mb": round(downloaded_bytes / 1024 / 1024, 1),
                                "total_mb": round(file_size_mb, 1),
                            },
                        )

    except DownloadError:
        _cleanup_partial(tmp_file if "tmp_file" in dir() else None)
        raise
    except httpx.HTTPStatusError as exc:
        _cleanup_partial(tmp_file if "tmp_file" in dir() else None)
        raise DownloadError(
            f"HTTP {exc.response.status_code} при скачивании {url!r}: {exc}"
        ) from exc
    except httpx.RequestError as exc:
        _cleanup_partial(tmp_file if "tmp_file" in dir() else None)
        raise DownloadError(f"Сетевая ошибка при скачивании {url!r}: {exc}") from exc

    # Определяем slug и переименовываем временный файл
    slug = extract_slug_from_url(final_url_str, original_url=url)
    # Сохраняем расширение из финального URL
    final_path_stem = Path(urllib.parse.unquote(urllib.parse.urlparse(final_url_str).path))
    suffix = final_path_stem.suffix.lower() or ".mp4"
    dest_file = dest_dir / f"{slug}{suffix}"

    # Если файл с таким именем уже есть — добавляем суффикс
    if dest_file.exists():
        counter = 2
        while dest_file.exists():
            dest_file = dest_dir / f"{slug}_{counter}{suffix}"
            counter += 1

    tmp_file.rename(dest_file)

    logger.info(
        "download_completed",
        extra={
            "url": url,
            "path": str(dest_file),
            "slug": slug,
            "size_mb": round(downloaded_bytes / 1024 / 1024, 1),
        },
    )

    return VideoSourceResult(path=dest_file, slug=slug, is_local=False)


def resolve_video_source(
    entry: str,
    dest_dir: Path,
    settings: Settings,
) -> VideoSourceResult:
    """Определяет тип входной записи и возвращает VideoSourceResult.

    Если entry начинается с http:// или https:// — скачивает через cloud.mail.ru API.
    Иначе — трактует как локальный путь к файлу.

    Raises:
        DownloadError: при ошибке скачивания URL.
        LocalFileNotFoundError: если локальный файл не существует.
    """
    if is_url(entry):
        return download_video(entry, dest_dir, settings)
    return resolve_local_video(entry)


def _cleanup_partial(path: Path | None) -> None:
    """Удаляет частично скачанный файл при ошибке."""
    if path is not None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
