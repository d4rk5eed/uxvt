from __future__ import annotations

from pathlib import Path

import pytest

from uxvt.models import PipelineSummary
from uxvt.progress import print_download_progress, print_step, print_summary


def test_print_step_format(capsys: pytest.CaptureFixture[str]) -> None:
    """Проверяет формат строки прогресса: [N/M] иконка сообщение."""
    print_step(1, 3, "✓", "тестовое сообщение")
    captured = capsys.readouterr()
    assert "[1/3]" in captured.out
    assert "✓" in captured.out
    assert "тестовое сообщение" in captured.out


def test_print_step_not_in_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    """Вывод прогресса идёт только в stdout, не в stderr."""
    print_step(2, 5, "⬇", "скачивание")
    captured = capsys.readouterr()
    assert "[2/5]" in captured.out
    assert captured.err == ""


def test_print_summary_format(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    """Проверяет что итоговая сводка содержит счётчики и путь."""
    summary = PipelineSummary(total=3, succeeded=2, failed=1, skipped=0)
    print_summary(summary, tmp_path)
    captured = capsys.readouterr()
    assert "2" in captured.out
    assert "1" in captured.out
    assert str(tmp_path) in captured.out


def test_print_summary_all_ok(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    """Сводка без ошибок корректно отображает нули."""
    summary = PipelineSummary(total=2, succeeded=2, failed=0, skipped=0)
    print_summary(summary, tmp_path)
    captured = capsys.readouterr()
    assert "0" in captured.out


def test_print_download_progress_with_total(capsys: pytest.CaptureFixture[str]) -> None:
    """Прогресс скачивания отображает МБ и процент."""
    print_download_progress(1, 3, 50.0, 200.0)
    captured = capsys.readouterr()
    assert "[1/3]" in captured.out
    assert "50.0" in captured.out
    assert "200.0" in captured.out
    assert "25%" in captured.out


def test_print_download_progress_zero_total(capsys: pytest.CaptureFixture[str]) -> None:
    """При total_mb=0 не делит на ноль — выводит только скачанное."""
    print_download_progress(1, 1, 10.5, 0.0)
    captured = capsys.readouterr()
    assert "10.5" in captured.out
