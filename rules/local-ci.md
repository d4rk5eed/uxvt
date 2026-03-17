# Local CI Testing Rules (Python)

**Version:** 2.0 | **Last Updated:** 2026-03-15 | **Extends:** `.rules`, `python.md`  
**Activation:** User asks to "run CI locally", "test like CI", "simulate CI", or "проверить CI локально"

---

## 🎯 Goal

Запускать локальные проверки максимально близко к CI-пайплайну, чтобы ловить проблемы до push.

---

## 📋 Pre-flight Checklist

Перед запуском:

1. **Проверь Python-версию (должна совпадать с проектом):**
   ```/dev/null/checks.sh#L1-2
   python --version
   ```

2. **Проверь зависимости:**
   ```/dev/null/checks.sh#L4-5
   pip list --format=columns | head -n 30
   ```

3. **Проверь, что переменные окружения для тестов заданы:**
   ```/dev/null/checks.sh#L7-10
   test -f .env.test && echo "OK: .env.test found" || echo "WARN: .env.test missing"
   ```

4. **Если есть внешние сервисы (DB/RabbitMQ/Redis) — проверь доступность:**
   ```/dev/null/checks.sh#L12-16
   # Пример для PostgreSQL
   psql -h localhost -U postgres -c "SELECT 1" 2>/dev/null || echo "PostgreSQL not available"
   ```

---

## 🚀 CI-like Command Pipeline (Recommended)

Запускай в таком порядке:

```/dev/null/ci_pipeline.sh#L1-8
# 1) Format check
ruff format --check .

# 2) Lint
ruff check .

# 3) Types
mypy .

# 4) Tests
pytest -q
```

---

## ⚡ Fast Validation (for changed scope)

### Только изменённые файлы (быстрый цикл)

```/dev/null/fast_validate.sh#L1-4
ruff check path/to/changed_file.py
mypy path/to/changed_file.py
pytest -q tests/path/test_changed_feature.py -k "target_case"
```

### Минимальная smoke-проверка перед коммитом

```/dev/null/smoke.sh#L1-4
ruff format --check .
ruff check .
pytest -q --maxfail=1
```

---

## 🧪 pytest Profiles

### Unit-only

```/dev/null/pytest_profiles.sh#L1-2
pytest -q -m "unit and not slow and not integration and not e2e"
```

### Integration

```/dev/null/pytest_profiles.sh#L4-5
pytest -q -m "integration"
```

### E2E / external

```/dev/null/pytest_profiles.sh#L7-8
pytest -q -m "e2e or external"
```

### Deterministic debug run

```/dev/null/pytest_profiles.sh#L10-11
pytest -q --maxfail=1 -vv
```

---

## 🔧 Environment Variables (Template)

| Variable | Local Typical Value | CI Typical Value |
|----------|---------------------|------------------|
| `APP_ENV` | `test` | `test` |
| `PYTHONUNBUFFERED` | `1` | `1` |
| `TZ` | `UTC` | `UTC` |
| `DATABASE_URL` | local test DB URL | CI service DB URL |
| `REDIS_URL` | local redis | CI service redis |
| `RABBITMQ_URL` | local rabbitmq | CI service rabbitmq |

> Значения должны быть задокументированы в `.env.example` / `.env.test.example` без секретов.

---

## 📊 Common pytest Markers

| Marker | Meaning | Default local run |
|--------|---------|-------------------|
| `unit` | Быстрые модульные тесты | Included |
| `integration` | Интеграционные тесты | Often excluded in quick run |
| `e2e` | Сквозные сценарии | Excluded in quick run |
| `slow` | Долгие тесты | Excluded in quick run |
| `external` | Требует внешних API/services | Excluded in quick run |

Пример quick-run без тяжёлых тестов:

```/dev/null/pytest_markers.sh#L1-2
pytest -q -m "not slow and not e2e and not external"
```

---

## ✅ Pre-push Checklist

Перед push проверь:

- [ ] `ruff format --check .` — OK
- [ ] `ruff check .` — OK
- [ ] `mypy .` — OK (или согласованный scope)
- [ ] `pytest -q` — все тесты зелёные
- [ ] Прогнаны тесты затронутых модулей и соседних зависимостей
- [ ] Нет debug-артефактов (`print`, временные фикстуры, отключённые asserts)

---

## 🐛 Troubleshooting

### 1) Локально зелёно, в CI красно
Проверь:
- разные версии Python/пакетов
- timezone/locale (`TZ`, `LANG`)
- скрытые зависимости от внешней среды
- порядок/изоляцию тестов

### 2) Flaky async tests
Проверь:
- отсутствие `sleep` как синхронизации
- bounded timeout + polling helper
- очистку shared state между тестами

### 3) mypy шумит слишком сильно
- начинай с критичных пакетов/директорий
- усиливай строгость постепенно
- не отключай ошибки глобально без причины

### 4) ruff конфликтует с форматированием
- сначала `ruff format`, затем `ruff check`
- не смешивай несколько форматтеров без явной конфигурации

---

## 🎯 One-liner (Full Local CI Simulation)

```/dev/null/local_ci_one_liner.sh#L1-2
ruff format --check . && ruff check . && mypy . && pytest -q && echo "✅ Local CI checks passed"
```

---

## Hierarchy

Safety > `.rules` > `python.md` > `local-ci.md` > User instructions