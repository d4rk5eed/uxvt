"""Unit-тесты для vad.py и transcriber.py.

ML-модели (Silero VAD, Whisper) не загружаются — всё мокируется через pytest-mock.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
import torch

from uxvt.models import TranscriptSegment, VoiceSegment


def _whisper_segments(*items: tuple[float, float, str]) -> dict:
    """Формирует ответ model.transcribe() в формате Whisper: {"segments": [...], "text": "..."}."""
    segments = [{"start": s, "end": e, "text": t} for s, e, t in items]
    full_text = " ".join(t for _, _, t in items)
    return {"segments": segments, "text": full_text}


# ---------------------------------------------------------------------------
# Общие вспомогательные фикстуры
# ---------------------------------------------------------------------------


@pytest.fixture()
def dummy_audio_path(tmp_path: Path) -> Path:
    """Несуществующий путь к WAV — используется как аргумент; реальная загрузка не нужна."""
    return tmp_path / "audio.wav"


@pytest.fixture()
def mono_waveform_16k():
    """Моно WAV-тензор 16 кГц, 1 сек — используется в тестах VAD."""
    sample_rate = 16_000
    waveform = torch.zeros(1, sample_rate)
    return waveform, sample_rate


# ===========================================================================
# Тесты vad.py
# ===========================================================================


class TestDetectVoiceSegments:
    """Тесты функции detect_voice_segments."""

    def test_returns_list_of_voice_segments(self, mocker, dummy_audio_path, mono_waveform_16k):
        """Silero VAD возвращает два сегмента — функция возвращает список VoiceSegment."""
        waveform, sample_rate = mono_waveform_16k
        mocker.patch("torchaudio.load", return_value=(waveform, sample_rate))

        raw = [{"start": 1.0, "end": 3.5}, {"start": 5.0, "end": 7.2}]
        mocker.patch("uxvt.vad._get_model", return_value=MagicMock())
        mocker.patch("uxvt.vad.get_speech_timestamps", return_value=raw)

        from uxvt.vad import detect_voice_segments

        result = detect_voice_segments(dummy_audio_path)

        assert len(result) == 2
        assert isinstance(result[0], VoiceSegment)
        assert result[0].start_sec == pytest.approx(1.0)
        assert result[0].end_sec == pytest.approx(3.5)
        assert result[1].start_sec == pytest.approx(5.0)
        assert result[1].end_sec == pytest.approx(7.2)

    def test_returns_empty_list_when_no_speech(self, mocker, dummy_audio_path, mono_waveform_16k):
        """Если речь не обнаружена — возвращается пустой список."""
        waveform, sample_rate = mono_waveform_16k
        mocker.patch("torchaudio.load", return_value=(waveform, sample_rate))
        mocker.patch("uxvt.vad._get_model", return_value=MagicMock())
        mocker.patch("uxvt.vad.get_speech_timestamps", return_value=[])

        from uxvt.vad import detect_voice_segments

        result = detect_voice_segments(dummy_audio_path)

        assert result == []

    def test_multichannel_audio_converted_to_mono(self, mocker, dummy_audio_path):
        """Стерео-аудио (2 канала) приводится к моно перед передачей в Silero VAD."""
        sample_rate = 16_000
        stereo = torch.ones(2, sample_rate)
        mocker.patch("torchaudio.load", return_value=(stereo, sample_rate))
        mocker.patch("uxvt.vad._get_model", return_value=MagicMock())

        captured_shapes: list[torch.Size] = []

        def fake_get_timestamps(audio, model, **kwargs):
            captured_shapes.append(audio.shape)
            return []

        mocker.patch("uxvt.vad.get_speech_timestamps", side_effect=fake_get_timestamps)

        from uxvt.vad import detect_voice_segments

        detect_voice_segments(dummy_audio_path)

        assert len(captured_shapes) == 1
        # shape должен быть одномерным — (N,)
        assert len(captured_shapes[0]) == 1

    def test_get_speech_timestamps_called_with_return_seconds(
        self, mocker, dummy_audio_path, mono_waveform_16k
    ):
        """get_speech_timestamps вызывается с return_seconds=True."""
        waveform, sample_rate = mono_waveform_16k
        mocker.patch("torchaudio.load", return_value=(waveform, sample_rate))
        mocker.patch("uxvt.vad._get_model", return_value=MagicMock())
        mock_get_ts = mocker.patch("uxvt.vad.get_speech_timestamps", return_value=[])

        from uxvt.vad import detect_voice_segments

        detect_voice_segments(dummy_audio_path)

        _, kwargs = mock_get_ts.call_args
        assert kwargs.get("return_seconds") is True

    def test_voice_segment_count_matches_raw_output(
        self, mocker, dummy_audio_path, mono_waveform_16k
    ):
        """Количество VoiceSegment точно соответствует количеству сырых записей VAD."""
        waveform, sample_rate = mono_waveform_16k
        mocker.patch("torchaudio.load", return_value=(waveform, sample_rate))
        mocker.patch("uxvt.vad._get_model", return_value=MagicMock())

        raw = [{"start": float(i), "end": float(i) + 0.5} for i in range(5)]
        mocker.patch("uxvt.vad.get_speech_timestamps", return_value=raw)

        from uxvt.vad import detect_voice_segments

        result = detect_voice_segments(dummy_audio_path)

        assert len(result) == 5
        for i, seg in enumerate(result):
            assert seg.start_sec == pytest.approx(float(i))
            assert seg.end_sec == pytest.approx(float(i) + 0.5)


# ===========================================================================
# Тесты transcriber.py
# ===========================================================================


@pytest.fixture()
def three_voice_segments() -> list[VoiceSegment]:
    """Три голосовых сегмента для тестов транскрибера."""
    return [
        VoiceSegment(start_sec=0.5, end_sec=2.0),
        VoiceSegment(start_sec=3.0, end_sec=5.5),
        VoiceSegment(start_sec=6.0, end_sec=8.0),
    ]


class TestTranscribeSegments:
    """Тесты функции transcribe_segments.

    Новое поведение: Whisper получает полный WAV-файл и сам разбивает на сегменты.
    VAD-сегменты используются только как флаг наличия голоса.
    """

    def test_happy_path_returns_transcript_segments(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Whisper возвращает три сегмента — возвращаются три TranscriptSegment."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = _whisper_segments(
            (0.5, 2.0, " Ищу корм для кошки"),
            (3.0, 5.5, " Фильтры не работают"),
            (6.0, 8.0, " Добавляю в корзину"),
        )
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        result = transcribe_segments(dummy_audio_path, three_voice_segments, "base")

        assert len(result) == 3
        assert all(isinstance(r, TranscriptSegment) for r in result)
        assert result[0].text == "Ищу корм для кошки"
        assert result[1].text == "Фильтры не работают"
        assert result[2].text == "Добавляю в корзину"

    def test_empty_vad_segments_skips_whisper(self, mocker, dummy_audio_path):
        """Пустой список VAD-сегментов — Whisper не вызывается, возвращается []."""
        mock_get_model = mocker.patch("uxvt.transcriber._get_model")

        from uxvt.transcriber import transcribe_segments

        result = transcribe_segments(dummy_audio_path, [], "base")

        assert result == []
        mock_get_model.assert_not_called()

    def test_whisper_called_once_with_full_path(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Whisper вызывается ровно один раз с путём к полному файлу."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = _whisper_segments((0.0, 1.0, " Текст"))
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        transcribe_segments(dummy_audio_path, three_voice_segments, "base")

        mock_model.transcribe.assert_called_once()
        call_args = mock_model.transcribe.call_args
        # Первый позиционный аргумент — строковый путь к файлу
        assert call_args.args[0] == str(dummy_audio_path)

    def test_whisper_called_with_language(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Whisper вызывается с переданным language."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = _whisper_segments((0.0, 1.0, " Привет"))
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        transcribe_segments(dummy_audio_path, three_voice_segments, "base", language="ru")

        call_kwargs = mock_model.transcribe.call_args.kwargs
        assert call_kwargs.get("language") == "ru"

    def test_timestamps_from_whisper_segments(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Временны́е метки берутся из Whisper-сегментов, а не из VAD."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = _whisper_segments(
            (1.5, 3.7, " Тестовый текст"),
        )
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        result = transcribe_segments(dummy_audio_path, three_voice_segments, "base")

        assert result[0].start_sec == pytest.approx(1.5)
        assert result[0].end_sec == pytest.approx(3.7)

    def test_ignores_whisper_segments_with_empty_text(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Whisper-сегменты с пустым текстом не включаются в результат."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = {
            "segments": [
                {"start": 0.0, "end": 1.0, "text": ""},
                {"start": 1.0, "end": 2.0, "text": "   "},
                {"start": 2.0, "end": 3.0, "text": " Корзина"},
            ],
            "text": " Корзина",
        }
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        result = transcribe_segments(dummy_audio_path, three_voice_segments, "base")

        assert len(result) == 1
        assert result[0].text == "Корзина"

    def test_text_stripped_of_whitespace(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Whisper часто добавляет ведущий пробел — он убирается."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = _whisper_segments(
            (0.0, 2.0, "  Текст с пробелами  "),
        )
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        result = transcribe_segments(dummy_audio_path, three_voice_segments, "base")

        assert result[0].text == "Текст с пробелами"

    def test_no_whisper_segments_returns_empty(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Whisper вернул пустой список сегментов — результат пустой."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = {"segments": [], "text": ""}
        mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        result = transcribe_segments(dummy_audio_path, three_voice_segments, "base")

        assert result == []

    def test_model_name_passed_to_get_model(
        self,
        mocker,
        dummy_audio_path,
        three_voice_segments,
    ):
        """Имя модели передаётся в _get_model без изменений."""
        mock_model = MagicMock()
        mock_model.transcribe.return_value = _whisper_segments((0.0, 1.0, " Текст"))
        mock_get_model = mocker.patch("uxvt.transcriber._get_model", return_value=mock_model)

        from uxvt.transcriber import transcribe_segments

        transcribe_segments(dummy_audio_path, three_voice_segments, "small")

        mock_get_model.assert_called_once_with("small")
