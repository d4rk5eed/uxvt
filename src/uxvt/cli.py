from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from uxvt.audio_extractor import check_ffmpeg_available
from uxvt.pipeline import run_pipeline
from uxvt.settings import Settings

logger = logging.getLogger(__name__)


def _build_parser() -> argparse.ArgumentParser:
    """Создаёт и возвращает парсер аргументов командной строки."""
    parser = argparse.ArgumentParser(
        prog="python -m uxvt",
        description=(
            "UX-Research Video Transcriber — автоматическая транскрипция "
            "и классификация голосовых комментариев из UX-исследований."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            "  python -m uxvt links.txt\n"
            "  python -m uxvt links.txt --output-dir ./reports\n"
            "  WHISPER_MODEL=tiny python -m uxvt links.txt --no-verbose\n"
        ),
    )

    parser.add_argument(
        "links_file",
        type=Path,
        help=(
            "Путь к файлу со списком ссылок / локальных путей "
            "(одна запись на строку; пустые строки и # игнорируются)"
        ),
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="Папка для сохранения report-файлов (по умолчанию из настроек: ./output)",
    )

    parser.add_argument(
        "--whisper-model",
        default=None,
        metavar="MODEL",
        help="Название модели Whisper: tiny, base, small, medium, large (по умолчанию: base)",
    )

    parser.add_argument(
        "--verbose",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Включить / выключить verbose-вывод в консоль (по умолчанию: включён)",
    )

    parser.add_argument(
        "--keep-tmp",
        action="store_true",
        default=False,
        help="Не удалять временные файлы (видео и WAV) после обработки — полезно для отладки",
    )

    return parser


def main() -> None:
    """Точка входа CLI — парсит аргументы командной строки и запускает run_pipeline.

    Код выхода:
        0 — все записи обработаны без ошибок (или файл пустой)
        1 — одна или более записей завершились с ошибкой
    """
    parser = _build_parser()
    args = parser.parse_args()

    # ------------------------------------------------------------------
    # Загружаем конфигурацию из .env / переменных среды
    # ------------------------------------------------------------------
    try:
        settings = Settings()  # type: ignore[call-arg]
    except Exception as exc:
        print(f"❌ Ошибка конфигурации: {exc}", file=sys.stderr)
        print(
            "Убедитесь что MINIMAX_API_KEY задан в .env или переменных среды.",
            file=sys.stderr,
        )
        sys.exit(1)

    # ------------------------------------------------------------------
    # Перекрываем настройки из CLI-аргументов (CLI имеет приоритет над .env)
    # ------------------------------------------------------------------
    if args.output_dir is not None:
        settings.output_dir = args.output_dir

    if args.whisper_model is not None:
        settings.whisper_model = args.whisper_model

    if args.verbose is not None:
        settings.verbose = args.verbose

    if args.keep_tmp:
        settings.keep_tmp = True

    # ------------------------------------------------------------------
    # Настраиваем логирование
    # ------------------------------------------------------------------
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    logger.debug("cli_started", extra={"cli_args": vars(args)})

    # ------------------------------------------------------------------
    # Проверяем наличие ffmpeg в PATH до начала обработки
    # ------------------------------------------------------------------
    check_ffmpeg_available()

    # ------------------------------------------------------------------
    # Проверяем наличие links_file
    # ------------------------------------------------------------------
    links_file: Path = args.links_file
    if not links_file.exists():
        print(f"❌ Файл не найден: {links_file}", file=sys.stderr)
        sys.exit(1)

    if not links_file.is_file():
        print(f"❌ Указанный путь не является файлом: {links_file}", file=sys.stderr)
        sys.exit(1)

    # ------------------------------------------------------------------
    # Запускаем pipeline
    # ------------------------------------------------------------------
    logger.info("pipeline_launch", extra={"links_file": str(links_file)})

    summary = run_pipeline(links_file, settings)

    # Код выхода 1 если хотя бы одна запись завершилась с ошибкой
    sys.exit(0 if summary.failed == 0 else 1)
