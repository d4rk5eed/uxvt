# Python Backend Development Rules

**Version:** 1.0 | **Extends:** `.rules` | Python 3.10+ | **Last Updated:** 2026-03-15

---

## 🔴 CRITICAL

1. **NEVER commit/push** without explicit command
2. **NEVER fit tests to code** — сначала анализируй intent теста
3. **ALWAYS verify** before claiming facts
4. **ALWAYS run from project root** (если не оговорено иное)
5. **TDD MANDATORY** — test first, then code, then verify
6. **NEVER hardcode** — configurable values через settings/env
7. **ALWAYS run formatting/lint/type checks** before final handoff

---

## 🔴 Commands (from project root)

### Quick Reference

```/dev/null/commands.sh#L1-12
# Tests
pytest tests/path/test_file.py -k "test_name"

# Formatting
ruff format .

# Linting
ruff check .

# Type checking
mypy .

# Recommended pre-handoff sequence
ruff format . && ruff check . && mypy . && pytest -q
```

### ⚠️ Terminal timeout guideline

- For single test file: ~60s
- For full test suite or static analysis: ~120–300s

---

## 🔴 Testing

> Полные правила: `testing.md`

Ключевые напоминания:
- Не использовать `time.sleep()` в тестах для синхронизации
- Для async-тестов использовать `pytest.mark.asyncio` и явное ожидание условий
- Для моков — `unittest.mock` / `pytest-mock`
- Фикстуры должны быть минимальными и читаемыми
- После изменения общих фикстур прогонять связанные тестовые наборы

---

## 🔴 Language Rules

| What | Language |
|------|----------|
| Test names, class/function names | **English** |
| Comments and docstrings | **Russian** |
| Logger messages, error keys, metric names | **English** |

---

## 🔴 TDD Workflow

1. **Write test FIRST** — зафиксировать ожидаемое поведение
2. **Run test** — убедиться, что тест падает (red)
3. **Write minimal code** — получить green
4. **Refactor** — улучшить код без регресса
5. **Run checks** — format → lint → type-check → tests

---

## 🔴 Module Structure

| Rule | Threshold |
|------|-----------|
| Group by domain/package | when 3+ related modules |
| Max flat files per directory | ~10, then split by domain |
| Max function size | ~50 lines ideal, 80+ propose split |
| Max class/module size | ~300 lines ideal, 500+ propose split |

**Проверка размера проактивно:**
- До реализации — оценить размер
- После реализации — если вышли за лимиты, предложить рефакторинг
- Большие функции делить на именованные private helpers
- Большие классы делить на cohesive components/services

---

## Python Patterns

### Error handling — explicit and narrow

```/dev/null/patterns.py#L1-18
def load_user(repo, user_id: int) -> User:
    try:
        return repo.get_user(user_id)
    except UserNotFoundError as exc:
        raise DomainError(f"user_not_found:{user_id}") from exc
```

- Не использовать `except Exception` без необходимости
- Не глотать ошибки без логирования и контекста

### Database queries — deterministic ordering

```/dev/null/patterns.py#L20-35
stmt = (
    select(User)
    .where(User.is_active.is_(True))
    .order_by(User.id.asc())
)
users = session.execute(stmt).scalars().all()
```

- Любой list-like запрос должен иметь явный `order_by`

### SQL safety

- Только параметризованные запросы
- Любой raw SQL — через bind params
- Валидация внешнего input до попадания в DB layer

### Dict/JSON keys

- Для внешних контрактов ключи должны быть стабильными и явно описанными
- Не смешивать snake_case/camelCase без явного mapping layer

---

## 🔴 Logging

- Использовать стандартный `logging` или `structlog` по конвенции проекта
- Не использовать `print` для production/debug-логики
- Логи должны содержать контекст (`request_id`, `entity_id`, `operation`)
- Не логировать секреты/PII
- Добавлять debug/info логи во время реализации, а не «потом»

```/dev/null/logging.py#L1-12
logger.info(
    "user_sync_started",
    extra={"user_id": user_id, "source": source_name}
)
```

---

## 🔴 Configuration Patterns

### Avoid hardcoding

```/dev/null/settings.py#L1-16
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    batch_size: int = 50
    request_timeout_sec: float = 5.0
```

- Значения по умолчанию в settings
- Runtime values через env
- Новые env-переменные документировать в `.env.example`

### Runtime config access

- Не вычислять конфиг один раз на импорт, если значение должно быть runtime-dynamic
- Для feature flags и env-dependent поведения использовать централизованный config layer

---

## 🔴 Common Mistakes

| Mistake | Correct Pattern |
|---------|-----------------|
| Query without ordering | Always add `order_by` |
| Broad exception handling | Catch specific exceptions |
| Hardcoded constants in business flow | Move to settings/config |
| `time.sleep()` in tests | Polling/event-based wait |
| Mutable default args (`[]`, `{}`) | Use `None` + init inside |
| Silent fallback on critical failures | Explicit error + contextual logging |
| Missing typing on public APIs | Add type hints + mypy check |

---

## Resources

| Topic | Location |
|-------|----------|
| Testing rules | `rules/testing.md` |
| Task execution | `rules/tasks.md` |
| Local CI simulation | `rules/local-ci.md` |
| Architecture docs | `rules/arch.md` |

---

## Hierarchy

Safety > `.rules` > `python.md` > User instructions