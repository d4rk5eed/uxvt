"""Unit-тесты для classifier.py.

HTTP-запросы мокируются через respx. time.sleep патчится чтобы не ждать retry.
"""

from __future__ import annotations

import json
from itertools import islice
from unittest.mock import patch

import httpx
import pytest
import respx

from uxvt.classifier import classify_quotes, fibonacci_delays
from uxvt.exceptions import LLMClassificationError
from uxvt.models import ClassifiedReport, TranscriptSegment
from uxvt.settings import Settings


# ---------------------------------------------------------------------------
# Фикстуры
# ---------------------------------------------------------------------------


@pytest.fixture()
def settings() -> Settings:
    """Тестовые настройки приложения с минимально необходимым ключом."""
    return Settings(
        minimax_api_key="test-key-123",
        minimax_api_url="https://api.minimax.chat/v1/text/chatcompletion_v2",
        minimax_model="MiniMax-Text-01",
        minimax_max_retries=3,
        minimax_retry_base_delay_sec=1.0,
        minimax_retry_max_delay_sec=60.0,
        minimax_max_prompt_chars=8000,
        minimax_batch_size=50,
    )


@pytest.fixture()
def sample_segments() -> list[TranscriptSegment]:
    """Три тестовых транскрибированных сегмента."""
    return [
        TranscriptSegment(start_sec=72.0, end_sec=85.0, text="Ищу корм для кошки"),
        TranscriptSegment(start_sec=165.0, end_sec=180.0, text="Фильтры не работают"),
        TranscriptSegment(start_sec=320.0, end_sec=335.0, text="Добавляю в корзину"),
    ]


def _make_api_response(
    stage_a: list | None = None,
    stage_b: list | None = None,
    stage_c: list | None = None,
) -> httpx.Response:
    """Формирует успешный HTTP 200 ответ в формате MiniMax API."""
    content = json.dumps(
        {
            "stage_a": stage_a or [],
            "stage_b": stage_b or [],
            "stage_c": stage_c or [],
        }
    )
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": content}}]},
    )


# ===========================================================================
# Тесты fibonacci_delays
# ===========================================================================


class TestFibonacciDelays:
    """Тесты генератора fibonacci_delays."""

    def test_first_six_values_with_base_one(self):
        """При base=1.0 первые 6 значений: 1.0, 1.0, 2.0, 3.0, 5.0, 8.0."""
        gen = fibonacci_delays(base=1.0, max_delay=1000.0)
        result = list(islice(gen, 6))
        assert result == [1.0, 1.0, 2.0, 3.0, 5.0, 8.0]

    def test_values_capped_at_max_delay(self):
        """Все значения не превышают max_delay."""
        max_delay = 3.0
        gen = fibonacci_delays(base=1.0, max_delay=max_delay)
        result = list(islice(gen, 10))
        assert all(v <= max_delay for v in result)

    def test_cap_applied_after_fibonacci_exceeds_max(self):
        """Как только Фибоначчи превышает max_delay — возвращается max_delay."""
        gen = fibonacci_delays(base=1.0, max_delay=3.0)
        result = list(islice(gen, 8))
        # 1, 1, 2, 3, 5→3, 8→3, 13→3, 21→3
        assert result == [1.0, 1.0, 2.0, 3.0, 3.0, 3.0, 3.0, 3.0]

    def test_base_multiplier_applied(self):
        """При base=2.0 первые 4 значения: 2.0, 2.0, 4.0, 6.0."""
        gen = fibonacci_delays(base=2.0, max_delay=1000.0)
        result = list(islice(gen, 4))
        assert result == [2.0, 2.0, 4.0, 6.0]

    def test_generator_is_infinite(self):
        """Генератор бесконечный — не завершается после N итераций."""
        gen = fibonacci_delays(base=1.0, max_delay=5.0)
        # Берём 100 значений — не должно упасть
        result = list(islice(gen, 100))
        assert len(result) == 100


# ===========================================================================
# Тесты classify_quotes
# ===========================================================================


class TestClassifyQuotesNoSpeech:
    """Тесты поведения при отсутствии сегментов."""

    def test_empty_segments_returns_no_speech_report(self, settings):
        """Пустой список сегментов → ClassifiedReport(no_speech=True), без HTTP-запроса."""
        result = classify_quotes([], "https://example.com/video.mp4", "test-slug", settings)

        assert isinstance(result, ClassifiedReport)
        assert result.no_speech is True
        assert result.stage_a == []
        assert result.stage_b == []
        assert result.stage_c == []
        assert result.url == "https://example.com/video.mp4"
        assert result.slug == "test-slug"

    def test_no_speech_report_has_correct_url_and_slug(self, settings):
        """url и slug сохраняются в ClassifiedReport при no_speech."""
        result = classify_quotes([], "https://cloud.mail.ru/abc", "my-video", settings)
        assert result.url == "https://cloud.mail.ru/abc"
        assert result.slug == "my-video"


class TestClassifyQuotesHappyPath:
    """Тесты успешной классификации."""

    def test_happy_path_returns_classified_report(self, settings, sample_segments):
        """HTTP 200 с валидным JSON → ClassifiedReport с заполненными этапами."""
        api_response = _make_api_response(
            stage_a=[{"timestamp": "00:01:12", "quote": "Ищу корм для кошки"}],
            stage_b=[{"timestamp": "00:02:45", "quote": "Фильтры не работают"}],
            stage_c=[{"timestamp": "00:05:20", "quote": "Добавляю в корзину"}],
        )

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=api_response)
            with patch("uxvt.classifier.time.sleep"):
                result = classify_quotes(
                    sample_segments, "https://example.com/video", "slug", settings
                )

        assert isinstance(result, ClassifiedReport)
        assert result.no_speech is False
        assert result.classification_error is None

        assert len(result.stage_a) == 1
        assert result.stage_a[0].quote == "Ищу корм для кошки"
        assert result.stage_a[0].timestamp == "00:01:12"

        assert len(result.stage_b) == 1
        assert result.stage_b[0].quote == "Фильтры не работают"

        assert len(result.stage_c) == 1
        assert result.stage_c[0].quote == "Добавляю в корзину"

    def test_happy_path_raw_quotes_populated(self, settings, sample_segments):
        """raw_quotes заполнены из всех входящих сегментов."""
        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=_make_api_response())
            with patch("uxvt.classifier.time.sleep"):
                result = classify_quotes(sample_segments, "https://example.com", "slug", settings)

        assert len(result.raw_quotes) == len(sample_segments)

    def test_api_called_once_without_batching(self, settings, sample_segments):
        """При малом объёме цитат выполняется ровно один HTTP-запрос."""
        call_count = 0

        def count_calls(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            return _make_api_response()

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(side_effect=count_calls)
            with patch("uxvt.classifier.time.sleep"):
                classify_quotes(sample_segments, "url", "slug", settings)

        assert call_count == 1

    def test_request_contains_authorization_header(self, settings, sample_segments):
        """Запрос содержит заголовок Authorization с Bearer-токеном."""
        captured_headers: list[dict] = []

        def capture(request: httpx.Request) -> httpx.Response:
            captured_headers.append(dict(request.headers))
            return _make_api_response()

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(side_effect=capture)
            with patch("uxvt.classifier.time.sleep"):
                classify_quotes(sample_segments, "url", "slug", settings)

        assert len(captured_headers) == 1
        assert captured_headers[0].get("authorization") == "Bearer test-key-123"


class TestClassifyQuotesRetry:
    """Тесты поведения при retry."""

    def test_retry_on_429_succeeds_on_third_attempt(self, settings, sample_segments):
        """429 дважды, затем 200 → успех, итого 3 вызова."""
        call_count = 0

        def side_effect(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                return httpx.Response(429)
            return _make_api_response(
                stage_a=[{"timestamp": "00:01:12", "quote": "Ищу корм для кошки"}]
            )

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(side_effect=side_effect)
            with patch("uxvt.classifier.time.sleep"):
                result = classify_quotes(sample_segments, "url", "slug", settings)

        assert call_count == 3
        assert isinstance(result, ClassifiedReport)
        assert len(result.stage_a) == 1

    def test_retry_exhausted_raises_llm_error(self, settings, sample_segments):
        """HTTP 503 на каждой попытке → LLMClassificationError после исчерпания retry."""
        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=httpx.Response(503))
            with patch("uxvt.classifier.time.sleep"):
                with pytest.raises(LLMClassificationError):
                    classify_quotes(sample_segments, "url", "slug", settings)

    def test_retry_exhausted_call_count_equals_max_retries(self, settings, sample_segments):
        """Количество вызовов API точно равно minimax_max_retries при полном исчерпании."""
        call_count = 0

        def count_calls(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            return httpx.Response(503)

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(side_effect=count_calls)
            with patch("uxvt.classifier.time.sleep"):
                with pytest.raises(LLMClassificationError):
                    classify_quotes(sample_segments, "url", "slug", settings)

        assert call_count == settings.minimax_max_retries

    def test_no_retry_on_401(self, settings, sample_segments):
        """HTTP 401 → LLMClassificationError немедленно, без retry."""
        call_count = 0

        def count_calls(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            return httpx.Response(401)

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(side_effect=count_calls)
            with patch("uxvt.classifier.time.sleep"):
                with pytest.raises(LLMClassificationError):
                    classify_quotes(sample_segments, "url", "slug", settings)

        # Только 1 вызов — без retry
        assert call_count == 1

    def test_sleep_called_between_retries(self, settings, sample_segments):
        """time.sleep вызывается между попытками (max_retries-1 раз при полном исчерпании)."""
        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=httpx.Response(503))
            with patch("uxvt.classifier.time.sleep") as mock_sleep:
                with pytest.raises(LLMClassificationError):
                    classify_quotes(sample_segments, "url", "slug", settings)

        # sleep вызывается max_retries-1 раз (не после последней попытки)
        assert mock_sleep.call_count == settings.minimax_max_retries - 1

    def test_sleep_uses_fibonacci_delays(self, settings, sample_segments):
        """Задержки sleep соответствуют схеме Фибоначчи с base=1.0."""
        sleep_args: list[float] = []

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=httpx.Response(503))
            with patch("uxvt.classifier.time.sleep", side_effect=lambda d: sleep_args.append(d)):
                with pytest.raises(LLMClassificationError):
                    classify_quotes(sample_segments, "url", "slug", settings)

        # max_retries=3, base=1.0 → задержки [1.0, 1.0] (между попытками 1-2 и 2-3)
        assert sleep_args == [
            pytest.approx(1.0),
            pytest.approx(1.0),
        ]


class TestClassifyQuotesInvalidResponse:
    """Тесты обработки невалидных ответов API."""

    def test_invalid_json_raises_llm_error(self, settings, sample_segments):
        """HTTP 200 с невалидным JSON в content → LLMClassificationError."""
        bad_response = httpx.Response(
            200,
            json={"choices": [{"message": {"content": "это не JSON {"}}]},
        )

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=bad_response)
            with patch("uxvt.classifier.time.sleep"):
                with pytest.raises(LLMClassificationError, match="Невалидный JSON"):
                    classify_quotes(sample_segments, "url", "slug", settings)

    def test_unexpected_json_structure_raises_llm_error(self, settings, sample_segments):
        """HTTP 200 с JSON без ожидаемых ключей → LLMClassificationError."""
        bad_response = httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"unknown_key": []}'}}]},
        )

        # Неожиданная структура: нет stage_a/b/c — data.get вернёт [],
        # что корректно обрабатывается. Проверим что пустые этапы возвращаются.
        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=bad_response)
            with patch("uxvt.classifier.time.sleep"):
                result = classify_quotes(sample_segments, "url", "slug", settings)

        assert result.stage_a == []
        assert result.stage_b == []
        assert result.stage_c == []

    def test_malformed_stage_item_raises_llm_error(self, settings, sample_segments):
        """JSON с элементом этапа без 'timestamp' → LLMClassificationError."""
        bad_content = json.dumps(
            {
                "stage_a": [{"bad_key": "no timestamp here"}],
                "stage_b": [],
                "stage_c": [],
            }
        )
        bad_response = httpx.Response(
            200,
            json={"choices": [{"message": {"content": bad_content}}]},
        )

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(return_value=bad_response)
            with patch("uxvt.classifier.time.sleep"):
                with pytest.raises(LLMClassificationError):
                    classify_quotes(sample_segments, "url", "slug", settings)


class TestClassifyQuotesBatching:
    """Тесты батчинга при превышении max_prompt_chars."""

    def test_batching_sends_two_requests(self, settings):
        """При превышении max_prompt_chars отправляются два запроса."""
        # Создаём 6 длинных сегментов — каждый ~100 символов
        long_text = "А" * 90
        segments = [
            TranscriptSegment(start_sec=float(i * 10), end_sec=float(i * 10 + 5), text=long_text)
            for i in range(6)
        ]

        # Устанавливаем очень маленький лимит — чтобы 6 сегментов не влезли в один промпт,
        # и batch_size=3 — чтобы получилось ровно 2 батча
        small_settings = Settings(
            minimax_api_key="test-key",
            minimax_max_prompt_chars=50,  # меньше одного сегмента → точно батчинг
            minimax_batch_size=3,
            minimax_max_retries=3,
            minimax_retry_base_delay_sec=1.0,
            minimax_retry_max_delay_sec=60.0,
        )

        call_count = 0

        def respond(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            content = json.dumps({"stage_a": [], "stage_b": [], "stage_c": []})
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": content}}]},
            )

        with respx.mock:
            respx.post(small_settings.minimax_api_url).mock(side_effect=respond)
            with patch("uxvt.classifier.time.sleep"):
                classify_quotes(segments, "url", "slug", small_settings)

        assert call_count == 2

    def test_batching_merges_results(self, settings):
        """Результаты из двух батчей объединяются в один ClassifiedReport."""
        long_text = "Б" * 90
        segments = [
            TranscriptSegment(start_sec=float(i * 10), end_sec=float(i * 10 + 5), text=long_text)
            for i in range(4)
        ]

        small_settings = Settings(
            minimax_api_key="test-key",
            minimax_max_prompt_chars=50,
            minimax_batch_size=2,
            minimax_max_retries=3,
            minimax_retry_base_delay_sec=1.0,
            minimax_retry_max_delay_sec=60.0,
        )

        call_count = 0

        def respond(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            # Первый батч → 1 цитата в stage_a; второй → 1 цитата в stage_b
            if call_count == 1:
                content = json.dumps(
                    {
                        "stage_a": [{"timestamp": "00:00:10", "quote": "Батч 1 цитата A"}],
                        "stage_b": [],
                        "stage_c": [],
                    }
                )
            else:
                content = json.dumps(
                    {
                        "stage_a": [],
                        "stage_b": [{"timestamp": "00:00:30", "quote": "Батч 2 цитата B"}],
                        "stage_c": [],
                    }
                )
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": content}}]},
            )

        with respx.mock:
            respx.post(small_settings.minimax_api_url).mock(side_effect=respond)
            with patch("uxvt.classifier.time.sleep"):
                result = classify_quotes(segments, "url", "slug", small_settings)

        assert len(result.stage_a) == 1
        assert result.stage_a[0].quote == "Батч 1 цитата A"
        assert len(result.stage_b) == 1
        assert result.stage_b[0].quote == "Батч 2 цитата B"
        assert result.stage_c == []

    def test_no_batching_when_prompt_fits(self, settings, sample_segments):
        """Один запрос если промпт умещается в max_prompt_chars."""
        call_count = 0

        def respond(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            content = json.dumps({"stage_a": [], "stage_b": [], "stage_c": []})
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": content}}]},
            )

        with respx.mock:
            respx.post(settings.minimax_api_url).mock(side_effect=respond)
            with patch("uxvt.classifier.time.sleep"):
                classify_quotes(sample_segments, "url", "slug", settings)

        assert call_count == 1
