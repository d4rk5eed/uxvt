from __future__ import annotations

from pathlib import Path

from uxvt.models import PipelineSummary

# Разделитель итоговой сводки
_SUMMARY_SEP = "═" * 40


def print_step(index: int, total: int, icon: str, message: str) -> None:
    """Выводит строку прогресса в stdout: '[N/M] {icon} {message}'."""
    print(f"[{index}/{total}] {icon} {message}", flush=True)


def print_summary(summary: PipelineSummary, output_dir: Path) -> None:
    """Выводит итоговую сводку после завершения всех записей."""
    print("", flush=True)
    print(_SUMMARY_SEP, flush=True)
    print(
        f"✅ Обработано: {summary.succeeded}  "
        f"❌ Ошибок: {summary.failed}  "
        f"⏭  Пропущено: {summary.skipped}",
        flush=True,
    )
    print(f"Результаты сохранены в: {output_dir}", flush=True)


def print_download_progress(index: int, total: int, downloaded_mb: float, total_mb: float) -> None:
    """Выводит текущий прогресс скачивания файла."""
    if total_mb > 0:
        percent = int(downloaded_mb / total_mb * 100)
        print(
            f"[{index}/{total}] ⬇  {downloaded_mb:.1f} МБ / {total_mb:.1f} МБ ({percent}%)",
            flush=True,
        )
    else:
        print(f"[{index}/{total}] ⬇  {downloaded_mb:.1f} МБ", flush=True)
