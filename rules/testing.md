# Testing Rules (Python / pytest)

**Version:** 3.0 | **Last Updated:** 2026-03-15 | **Extends:** `.rules`, `python.md`  
**Purpose:** Канонический источник по тест-командам, паттернам и async-тестированию в Python 3.10

---

## 🔴 WHEN TO ACTIVATE

Загружай этот файл, когда задача связана с:

- Написанием новых тестов или правкой существующих
- Отладкой падений тестов, flaky-тестов
- Запуском тестов и интерпретацией вывода
- Ключевыми словами: `test`, `тест`, `assert`, `pytest`, `fixture`, `flaky`

**Также загружай:** `python.md` (вместе с этим файлом)

---

## 🔴 CRITICAL — MEMORIZE THESE

### Commands (NEVER violate)

```/dev/null/commands.sh#L1-12
# ✅ Всегда запуск из корня проекта
pytest tests/test_example.py
pytest tests/test_example.py -k "name_substring"
pytest tests/test_example.py::TestClass::test_case_name
pytest -m "not slow and not integration"
pytest --maxfail=1 --disable-warnings -q

# ❌ Никогда
cd service && pytest                 # Ломает единый контекст окружения/путей
python tests/test_example.py         # Обходит pytest-механику (fixtures, markers, plugins)
```

### Async — no `sleep`, use polling/event synchronization

```/dev/null/async_patterns.py#L1-28
# ❌ Плохо: race condition + flaky
import asyncio

async def test_worker_updates_status(worker):
    await worker.start()
    await asyncio.sleep(0.2)
    assert worker.status == "ready"

# ✅ Хорошо: deterministic polling c timeout
import asyncio
import time

async def wait_until(predicate, timeout_s: float = 3.0, interval_s: float = 0.05):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if await predicate():
            return
        await asyncio.sleep(interval_s)
    raise AssertionError(f"Condition not met within {timeout_s}s")
```

### State access — avoid private internals when possible

```/dev/null/state_access.py#L1-18
# ❌ Плохо: тесты завязаны на приватные поля
assert service._queue._unfinished_tasks == 0

# ✅ Хорошо: проверка через публичный контракт/эффект
result = await service.get_health()
assert result.is_ready is True
```

### Time-dependent logic — freeze/patch time, do not rely on wall clock

```/dev/null/time_test.py#L1-20
# ✅ Рекомендуемый подход
from datetime import datetime, timezone
from unittest.mock import patch

def test_expired_token():
    fixed_now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with patch("app.auth.datetime") as dt:
        dt.now.return_value = fixed_now
        assert is_token_expired("...") is True
```

---

## 🔴 PATTERNS TO ALWAYS FOLLOW

### 1. Async service/event testing

```/dev/null/async_test_example.py#L1-34
import pytest

@pytest.mark.asyncio
async def test_processes_message(service, broker):
    await broker.publish({"id": "m-1", "payload": "x"})

    async def processed():
        item = await service.get_message("m-1")
        return item is not None and item.status == "processed"

    await wait_until(processed, timeout_s=5.0)
```

### 2. Mocking external I/O (`unittest.mock` / `pytest-mock`)

```/dev/null/mocking_example.py#L1-26
def test_calls_external_api(mocker, client):
    mocked = mocker.patch("app.integrations.billing_api.charge", return_value={"ok": True})

    resp = client.post("/payments/charge", json={"amount": 100})

    assert resp.status_code == 200
    mocked.assert_called_once()
```

### 3. Database assertions — deterministic, no implicit ordering

```/dev/null/db_assertions.py#L1-24
def test_list_users_returns_expected_ids(repo):
    users = repo.list_users(order_by="id")
    ids = [u.id for u in users]
    assert ids == sorted(ids)
    assert set(ids) >= {1, 2}
```

### 4. Log verification without `print`

```/dev/null/logging_test.py#L1-19
def test_logs_warning(caplog, service):
    caplog.set_level("WARNING")
    service.run_with_invalid_input()

    assert any("invalid input" in rec.message.lower() for rec in caplog.records)
```

### 5. Parameterized edge-case coverage

```/dev/null/parametrize_example.py#L1-21
import pytest

@pytest.mark.parametrize(
    "value,expected",
    [
        (None, "unknown"),
        ("", "unknown"),
        ("ok", "ok"),
    ],
)
def test_normalize_status(value, expected):
    assert normalize_status(value) == expected
```

---

## ⏱️ TIMEOUT GUIDELINES

| Operation | timeout | Why |
|-----------|---------|-----|
| Simple async state change | `2s` | In-process, fast |
| Async + DB | `3-5s` | Roundtrip + scheduling |
| Queue/broker E2E | `5-10s` | Network + processing |
| Full integration flow | `10-30s` | Multi-component pipeline |

---

## 🔴 TEST INTEGRITY

Когда тест падает — **STOP and think**:

| Situation | Action |
|-----------|--------|
| Тест корректный, код неверный | **FIX CODE** |
| Тест неверный, код корректный | **FIX TEST** (объясни почему) |
| Неочевидно | **ASK USER / уточни контракт** |

**FORBIDDEN:**

- ❌ Подгонять expected без понимания причины
- ❌ Удалять проверки ради “green”
- ❌ Писать tautology-тесты (`assert True`)
- ❌ Писать код ДО теста (TDD обязателен)

---

## 🧪 FIXTURE RULES

1. Фикстуры должны быть **явными** и минимальными  
2. Не делай “god fixture”, которая настраивает всё сразу  
3. Используй `scope` осознанно (`function` по умолчанию)  
4. Для shared state — обязательный reset/cleanup  
5. Названия фикстур должны отражать домен (`active_user`, `redis_client`)

---

## 🧵 ASYNC-SPECIFIC CHECKLIST

- [ ] Тест помечен `@pytest.mark.asyncio` (или эквивалентный async backend)
- [ ] Нет `time.sleep`/`asyncio.sleep` как способа “подождать событие”
- [ ] Есть bounded timeout для ожидания
- [ ] Проверяется публичный эффект, а не приватные поля
- [ ] Ошибки/исключения проверяются явно (`pytest.raises`)

---

## 🏷️ TAGS / MARKERS

Рекомендуемые маркеры:

- `@pytest.mark.unit`
- `@pytest.mark.integration`
- `@pytest.mark.e2e`
- `@pytest.mark.slow`
- `@pytest.mark.external`

Пример запуска:

```/dev/null/markers.sh#L1-4
pytest -m "unit and not slow"
pytest -m "integration"
pytest -m "not external"
```

---

## 📋 MINIMUM COVERAGE STANDARD

Для каждой новой бизнес-ветки минимум:

- Happy path
- Error path
- Edge cases (empty/null/boundary)
- Один тест на observability (лог/метрика), если есть критичный side-effect

---

## 🔍 WHEN YOU NEED MORE

| Topic | What to check |
|-------|---------------|
| Flaky tests | синхронизация, polling, изоляция состояния |
| Async failures | event loop lifecycle, cancellation, timeout boundaries |
| DB tests | transaction rollback strategy, deterministic ordering |
| CI-only failures | env parity, locale/timezone, hidden dependencies |

---

## Hierarchy

Safety > `.rules` > `python.md` > `testing.md` > User instructions