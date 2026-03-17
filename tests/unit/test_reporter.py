from __future__ import annotations

from pathlib import Path

import pytest

from uxvt.models import ClassifiedQuote, ClassifiedReport
from uxvt.reporter import format_timestamp, save_report


# ---------------------------------------------------------------------------
# Вспомогательные фикстуры
# ---------------------------------------------------------------------------


def _make_report(**kwargs) -> ClassifiedReport:
    """Создаёт минимальный ClassifiedReport с возможностью переопределения полей."""
    defaults = dict(
        url="https://cloud.mail.ru/public/1DKe/UZ3SBsysM",
        slug="test-video",
        processed_at="2026-03-15",
        stage_a=[],
        stage_b=[],
        stage_c=[],
        no_speech=False,
        classification_error=None,
        raw_quotes=[],
    )
    defaults.update(kwargs)
    return ClassifiedReport(**defaults)


# ---------------------------------------------------------------------------
# format_timestamp
# ---------------------------------------------------------------------------


class TestFormatTimestamp:
    def test_zero(self):
        assert format_timestamp(0.0) == "00:00:00"

    def test_minutes_and_seconds(self):
        # 72.5 секунды = 1 минута 12 секунд
        assert format_timestamp(72.5) == "00:01:12"

    def test_hours_minutes_seconds(self):
        # 3661 секунда = 1 час 1 минута 1 секунда
        assert format_timestamp(3661.0) == "01:01:01"

    def test_exactly_one_hour(self):
        assert format_timestamp(3600.0) == "01:00:00"

    def test_fractional_seconds_truncated(self):
        # дробная часть обрезается, не округляется
        assert format_timestamp(59.9) == "00:00:59"

    def test_large_hours(self):
        # 2 часа = 7200 секунд
        assert format_timestamp(7200.0) == "02:00:00"


# ---------------------------------------------------------------------------
# save_report — happy path
# ---------------------------------------------------------------------------


class TestSaveReport:
    def test_creates_file(self, tmp_path: Path):
        report = _make_report(
            slug="galina",
            stage_a=[ClassifiedQuote(timestamp="00:01:12", quote="Ищу корм")],
            stage_b=[],
            stage_c=[ClassifiedQuote(timestamp="00:08:03", quote="Буду забирать")],
        )
        path = save_report(report, tmp_path)
        assert path.exists()

    def test_file_named_by_slug(self, tmp_path: Path):
        report = _make_report(slug="my-slug")
        path = save_report(report, tmp_path)
        assert path.name == "report_my-slug.txt"

    def test_contains_all_three_stage_sections(self, tmp_path: Path):
        report = _make_report(slug="video")
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "ЭТАП A" in content
        assert "ЭТАП B" in content
        assert "ЭТАП C" in content

    def test_contains_header_fields(self, tmp_path: Path):
        report = _make_report(
            slug="galina",
            url="https://example.com/video",
            processed_at="2026-03-15",
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "galina" in content
        assert "https://example.com/video" in content
        assert "2026-03-15" in content

    def test_contains_quote_with_timestamp(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            stage_a=[ClassifiedQuote(timestamp="00:01:12", quote="Ищу корм для кошки")],
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "[00:01:12]" in content
        assert "Ищу корм для кошки" in content

    def test_total_quotes_count(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            stage_a=[ClassifiedQuote("00:00:01", "цитата 1")],
            stage_b=[ClassifiedQuote("00:00:02", "цитата 2")],
            stage_c=[ClassifiedQuote("00:00:03", "цитата 3")],
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "ИТОГО ЦИТАТ: 3" in content

    def test_returns_path(self, tmp_path: Path):
        report = _make_report(slug="video")
        result = save_report(report, tmp_path)
        assert isinstance(result, Path)


# ---------------------------------------------------------------------------
# save_report — пустой этап
# ---------------------------------------------------------------------------


class TestSaveReportEmptyStage:
    def test_empty_stage_shows_placeholder(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            stage_a=[ClassifiedQuote("00:01:00", "что-то")],
            stage_b=[],  # пустой
            stage_c=[],  # пустой
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "нет комментариев по этапу" in content

    def test_non_empty_stage_no_placeholder(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            stage_a=[ClassifiedQuote("00:01:00", "цитата")],
            stage_b=[],
            stage_c=[],
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        # секция A не должна содержать заглушку
        lines = content.split("\n")
        stage_a_idx = next(i for i, l in enumerate(lines) if "ЭТАП A" in l)
        stage_b_idx = next(i for i, l in enumerate(lines) if "ЭТАП B" in l)
        stage_a_block = "\n".join(lines[stage_a_idx:stage_b_idx])
        assert "нет комментариев по этапу" not in stage_a_block


# ---------------------------------------------------------------------------
# save_report — нет голоса
# ---------------------------------------------------------------------------


class TestSaveReportNoSpeech:
    def test_no_speech_flag_shows_message(self, tmp_path: Path):
        report = _make_report(slug="silent", no_speech=True)
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "голосовых комментариев не обнаружено" in content

    def test_no_speech_no_stage_sections(self, tmp_path: Path):
        report = _make_report(slug="silent", no_speech=True)
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "ЭТАП A" not in content
        assert "ЭТАП B" not in content
        assert "ЭТАП C" not in content


# ---------------------------------------------------------------------------
# save_report — ошибка классификации
# ---------------------------------------------------------------------------


class TestSaveReportClassificationError:
    def test_error_message_present(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            classification_error="503 Service Unavailable",
            raw_quotes=[ClassifiedQuote("00:01:00", "цитата без этапа")],
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "Классификация недоступна" in content
        assert "503 Service Unavailable" in content

    def test_raw_quotes_listed(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            classification_error="timeout",
            raw_quotes=[
                ClassifiedQuote("00:01:00", "первая цитата"),
                ClassifiedQuote("00:02:00", "вторая цитата"),
            ],
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "первая цитата" in content
        assert "вторая цитата" in content

    def test_no_stage_sections_on_error(self, tmp_path: Path):
        report = _make_report(
            slug="video",
            classification_error="error",
            raw_quotes=[ClassifiedQuote("00:01:00", "цитата")],
        )
        path = save_report(report, tmp_path)
        content = path.read_text(encoding="utf-8")
        assert "ЭТАП A" not in content
        assert "ЭТАП B" not in content
        assert "ЭТАП C" not in content


# ---------------------------------------------------------------------------
# save_report — создание output_dir
# ---------------------------------------------------------------------------


class TestSaveReportOutputDir:
    def test_creates_missing_output_dir(self, tmp_path: Path):
        output_dir = tmp_path / "nested" / "output"
        assert not output_dir.exists()
        report = _make_report(slug="video")
        save_report(report, output_dir)
        assert output_dir.exists()


# ---------------------------------------------------------------------------
# save_report — уникальность slug
# ---------------------------------------------------------------------------


class TestSaveReportSlugUniqueness:
    def test_second_report_gets_suffix(self, tmp_path: Path):
        report = _make_report(slug="galina")
        path1 = save_report(report, tmp_path)
        path2 = save_report(report, tmp_path)
        assert path1 != path2
        assert path1.name == "report_galina.txt"
        assert path2.name == "report_galina_2.txt"

    def test_third_report_gets_suffix_3(self, tmp_path: Path):
        report = _make_report(slug="galina")
        save_report(report, tmp_path)
        save_report(report, tmp_path)
        path3 = save_report(report, tmp_path)
        assert path3.name == "report_galina_3.txt"
