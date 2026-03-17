from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Iterator
from datetime import datetime

import httpx

from uxvt.exceptions import LLMClassificationError
from uxvt.models import ClassifiedQuote, ClassifiedReport, TranscriptSegment
from uxvt.reporter import format_timestamp
from uxvt.settings import Settings

logger = logging.getLogger(__name__)

# Системный промпт для классификации цитат по этапам пути пользователя
_SYSTEM_PROMPT = (
    "Ты — аналитик UX-исследований. Классифицируй голосовые комментарии "
    "респондента по этапам пути пользователя в интернет-магазине зоотоваров:\n"
    "A — Поиск и выбор (поисковая строка, каталог, фильтры, сортировка, листинг)\n"
    "B — Изучение (просмотр карточки товара)\n"
    "C — Оформление (выбор точки получения, дата/время, способ оплаты)\n\n"
    "Верни ТОЛЬКО валидный JSON строго в следующем формате без пояснений:\n"
    '{"stage_a": [{"timestamp": "00:00:00", "quote": "текст цитаты"}, ...], '
    '"stage_b": [...], '
    '"stage_c": [...]}\n\n'
    "Правила:\n"
    "- Каждая цитата попадает ровно в один этап (A, B или C)\n"
    "- Цитаты не относящиеся ни к одному этапу — не включай\n"
    "- timestamp берётся из входных данных без изменений\n"
    "- Никаких пояснений, только JSON"
)

# HTTP-статусы при которых выполняется retry
_RETRY_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

# HTTP-статусы при которых retry не выполняется (клиентская ошибка)
_NO_RETRY_STATUS_CODES: frozenset[int] = frozenset({400, 401, 403, 422})


def fibonacci_delays(base: float, max_delay: float) -> Iterator[float]:
    """Генератор задержек перед повторными попытками по схеме Фибоначчи.

    Первые значения при base=1.0: 1.0, 1.0, 2.0, 3.0, 5.0, 8.0, ...
    Все значения ограничены сверху max_delay.

    Args:
        base: множитель базовой задержки в секундах.
        max_delay: максимальная задержка в секундах (cap).

    Yields:
        Очередная задержка в секундах.
    """
    a, b = 1, 1
    while True:
        yield min(a * base, max_delay)
        a, b = b, a + b


def _build_user_message(segments: list[TranscriptSegment], start_index: int = 1) -> str:
    """Формирует текст user-сообщения для MiniMax API из списка сегментов.

    Формат каждой строки: ``[N] [hh:mm:ss] текст``
    """
    lines: list[str] = []
    for i, seg in enumerate(segments, start=start_index):
        ts = format_timestamp(seg.start_sec)
        lines.append(f"[{i}] [{ts}] {seg.text}")
    return "\n".join(lines)


def _parse_llm_response(
    content: str,
) -> tuple[list[ClassifiedQuote], list[ClassifiedQuote], list[ClassifiedQuote]]:
    """Парсит JSON-ответ LLM и возвращает (stage_a, stage_b, stage_c).

    Args:
        content: строка с JSON из choices[0].message.content.

    Returns:
        Кортеж из трёх списков ClassifiedQuote: stage_a, stage_b, stage_c.

    Raises:
        LLMClassificationError: если JSON невалиден или структура неожиданная.
    """
    stripped = content.strip()

    # Шаг 1: вырезаем <think>...</think> блок — reasoning-модели (MiniMax-M2.5 и др.)
    # помещают всё размышление в этот тег, а JSON идёт после него.
    # ВАЖНО: применяем результат всегда (даже если пустой) — иначе json.loads получит
    # сырой <think>...</think> текст и упадёт с "Expecting value: line 1 column 1"
    if "<think>" in stripped:
        think_stripped = re.sub(r"<think>.*?</think>\s*", "", stripped, flags=re.DOTALL).strip()
        logger.debug(
            "llm_think_strip | original_len=%d | after_len=%d | after[:300]: %s",
            len(stripped),
            len(think_stripped),
            think_stripped[:300],
        )
        stripped = think_stripped

    # Шаг 2: убираем markdown code-fences если модель обернула JSON в ```json ... ```
    # Выполняется ПОСЛЕ think-strip — модель может вложить фенсы внутрь <think> блока
    fenced = re.match(r"^```(?:json)?\s*\n(.*?)\n```\s*$", stripped, re.DOTALL)
    if fenced:
        stripped = fenced.group(1).strip()

    if not stripped:
        raise LLMClassificationError(
            "LLM вернул пустой ответ после удаления <think> блока — "
            "модель не сгенерировала JSON после размышлений"
        )

    try:
        data = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise LLMClassificationError(f"Невалидный JSON в ответе LLM: {exc}") from exc

    def _parse_stage(key: str) -> list[ClassifiedQuote]:
        items = data.get(key, [])
        return [ClassifiedQuote(timestamp=item["timestamp"], quote=item["quote"]) for item in items]

    try:
        stage_a = _parse_stage("stage_a")
        stage_b = _parse_stage("stage_b")
        stage_c = _parse_stage("stage_c")
    except (KeyError, TypeError) as exc:
        raise LLMClassificationError(f"Неожиданная структура JSON ответа LLM: {exc}") from exc

    return stage_a, stage_b, stage_c


def _call_api_with_retry(messages: list[dict], settings: Settings) -> str:
    """Выполняет запрос к MiniMax API с fibonacci retry.

    Повторяет запрос при HTTP 429/500/502/503/504 и сетевых ошибках.
    Не повторяет при 400/401/403/422.

    Args:
        messages: список сообщений для API (system + user).
        settings: конфигурация приложения.

    Returns:
        Текст из ``choices[0].message.content``.

    Raises:
        LLMClassificationError: если исчерпаны все попытки или получен
            неповторяемый HTTP-статус.
    """
    delays = fibonacci_delays(
        base=settings.minimax_retry_base_delay_sec,
        max_delay=settings.minimax_retry_max_delay_sec,
    )

    last_error: str = "неизвестная ошибка"

    with httpx.Client(timeout=60.0) as client:
        for attempt in range(1, settings.minimax_max_retries + 1):
            try:
                response = client.post(
                    settings.minimax_api_url,
                    headers={
                        "Authorization": f"Bearer {settings.minimax_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.minimax_model,
                        "messages": messages,
                    },
                )

                if response.status_code == 200:
                    body = response.json()
                    message = body["choices"][0]["message"]
                    # У reasoning-моделей MiniMax (MiniMax-M1 и др.) content может быть
                    # пустой строкой или пробелами — в таком случае пробуем reasoning_content
                    content: str = (message.get("content") or "").strip()
                    if not content:
                        content = (message.get("reasoning_content") or "").strip()
                    logger.debug(
                        "llm_raw_response | content_len=%d | content[:400]: %s",
                        len(content),
                        content[:400],
                    )
                    if not content:
                        logger.warning(
                            "llm_empty_content | keys=%s | body: %s",
                            list(message.keys()),
                            str(body)[:400],
                        )
                        raise LLMClassificationError(
                            "LLM вернул пустой content и reasoning_content. "
                            f"Ключи message: {list(message.keys())}"
                        )
                    return content

                if response.status_code in _NO_RETRY_STATUS_CODES:
                    raise LLMClassificationError(
                        f"MiniMax API вернул {response.status_code} — retry не выполняется"
                    )

                if response.status_code in _RETRY_STATUS_CODES:
                    last_error = f"HTTP {response.status_code}"
                    logger.warning(
                        "LLM retry %d/%d, статус %d",
                        attempt,
                        settings.minimax_max_retries,
                        response.status_code,
                    )
                else:
                    raise LLMClassificationError(
                        f"MiniMax API неожиданный статус {response.status_code}"
                    )

            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                last_error = str(exc)
                logger.warning(
                    "LLM retry %d/%d, ошибка соединения: %s",
                    attempt,
                    settings.minimax_max_retries,
                    exc,
                )

            # Ждём перед следующей попыткой, если не последняя
            if attempt < settings.minimax_max_retries:
                delay = next(delays)
                logger.debug("Ожидание %.1f сек перед повторной попыткой", delay)
                time.sleep(delay)

    raise LLMClassificationError(
        f"Исчерпаны все {settings.minimax_max_retries} попытки к MiniMax API. "
        f"Последняя ошибка: {last_error}"
    )


def _classify_batch(
    segments: list[TranscriptSegment],
    settings: Settings,
    start_index: int = 1,
) -> tuple[list[ClassifiedQuote], list[ClassifiedQuote], list[ClassifiedQuote]]:
    """Классифицирует один батч сегментов через MiniMax API.

    Args:
        segments: список транскрибированных сегментов батча.
        settings: конфигурация приложения.
        start_index: начальный номер сегмента для нумерации в промпте.

    Returns:
        Кортеж (stage_a, stage_b, stage_c).
    """
    user_message = _build_user_message(segments, start_index=start_index)
    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    content = _call_api_with_retry(messages, settings)
    return _parse_llm_response(content)


def classify_quotes(
    segments: list[TranscriptSegment],
    url: str,
    slug: str,
    settings: Settings,
) -> ClassifiedReport:
    """Классифицирует транскрибированные сегменты по этапам пути пользователя.

    Отправляет все цитаты одним запросом к MiniMax API. При превышении
    ``settings.minimax_max_prompt_chars`` разбивает на батчи по
    ``settings.minimax_batch_size`` и объединяет результаты.

    Args:
        segments: список транскрибированных сегментов.
        url: исходный URL или путь к видеофайлу (для отчёта).
        slug: slug для именования report-файла.
        settings: конфигурация приложения.

    Returns:
        ClassifiedReport с заполненными stage_a / stage_b / stage_c
        или no_speech=True если сегменты отсутствуют.

    Raises:
        LLMClassificationError: если API недоступен после всех retry.
    """
    processed_at = datetime.now().strftime("%Y-%m-%d")

    # Нет сегментов — голосовые комментарии не обнаружены
    if not segments:
        return ClassifiedReport(
            url=url,
            slug=slug,
            processed_at=processed_at,
            no_speech=True,
        )

    # Заготавливаем raw_quotes из всех сегментов (используются reporter-ом при ошибке LLM)
    raw_quotes = [
        ClassifiedQuote(timestamp=format_timestamp(seg.start_sec), quote=seg.text)
        for seg in segments
    ]

    # Проверяем не превышает ли один промпт лимит символов
    full_prompt = _build_user_message(segments)

    stage_a: list[ClassifiedQuote] = []
    stage_b: list[ClassifiedQuote] = []
    stage_c: list[ClassifiedQuote] = []

    if len(full_prompt) <= settings.minimax_max_prompt_chars:
        # Один запрос на все цитаты
        stage_a, stage_b, stage_c = _classify_batch(segments, settings)
    else:
        # Батчинг — разбиваем по minimax_batch_size и объединяем результаты
        batch_size = settings.minimax_batch_size

        logger.debug(
            "Батчинг: %d сегментов, размер батча %d",
            len(segments),
            batch_size,
        )

        for i in range(0, len(segments), batch_size):
            batch = segments[i : i + batch_size]
            a, b, c = _classify_batch(batch, settings, start_index=i + 1)
            stage_a.extend(a)
            stage_b.extend(b)
            stage_c.extend(c)

    return ClassifiedReport(
        url=url,
        slug=slug,
        processed_at=processed_at,
        stage_a=stage_a,
        stage_b=stage_b,
        stage_c=stage_c,
        raw_quotes=raw_quotes,
    )
