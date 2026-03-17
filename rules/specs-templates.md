# Specification Templates & Section Guides (Python 3.10)

**Version:** 2.0 | **Last Updated:** 2026-03-15 | **Extends:** `specs.md`  
**Purpose:** Шаблоны секций для спецификаций. Правила и workflow — в `specs.md`.

---

## 🔴 WHEN TO LOAD

Загружай этот файл **только** когда пишешь конкретную секцию спецификации и нужен шаблон.  
**Не загружай** при обычной работе — `specs.md` содержит правила и ссылается сюда.

---

## ARCHITECTURAL DECISIONS Template

> **Write BEFORE RESULT!** ADRs информируют реализацию.

```/dev/null/adr-template.md#L1-10
### ADR-1: [Decision Title]

**Решение:** Что выбрали

**Причины:**
- Причина 1
- Причина 2

**Альтернатива отклонена:** Что не выбрали и почему
```

---

## API/PAYLOAD SPECIFICATION Template

> Добавляй, если есть изменения API/WebSocket/events.

```/dev/null/api-template.md#L1-26
## 📋 [API/WEBSOCKET/EVENT] PAYLOAD SPECIFICATION

### Текущий формат (до изменений)
{ "field": "value" }

### Новый формат (после изменений)
{ "field": "value", "newField": "newValue" }

### Описание полей

| Поле | Тип | Описание | Использование |
|------|-----|----------|---------------|
| `field` | string | Description | How it's used |

### Валидация
- required/optional поля
- ограничения длины/диапазона
- поведение при невалидном input

### Что НЕ включаем

| Поле | Причина исключения |
|------|-------------------|
| `excluded` | Reason |
```

---

## 🎨 Frontend Integration Template

> Добавляй **только** если есть UI-изменения.

```/dev/null/frontend-template.md#L1-26
## 🎨 FRONTEND QUICK START

### What to call?
- GraphQL query / REST endpoint: `...`
- WebSocket topic/event: `...`

### When to call?
| Trigger | Action |
|---------|--------|
| Page load | Fetch initial data |
| Event received | Update state/UI |
| User action | Mutation / refetch |

### How to display?
| Field | Visualization | Notes |
|-------|---------------|-------|
| `score` | Color badge | 0-10 scale |
| `trend` | Arrow icon (↑ ↓ →) | show when present |

### What NOT to do
- ❌ Не считать бизнес-агрегаты на фронте
- ❌ Не вызывать API без debounce/throttle при частых событиях
- ❌ Не кэшировать критичные данные дольше допустимого окна
```

---

## Field Definition Requirements

Каждое поле должно иметь:

| Attribute | Description | Example |
|-----------|-------------|---------|
| Name | snake_case (DB) / camelCase (JSON) | `messages_analyzed` |
| Type | Тип + ограничения | `int >= 0` |
| Definition | Однозначное определение | "CUSTOMER messages with sentiment_score IS NOT NULL" |
| Nullable | Когда `null` допустим | "Null если данных недостаточно" |
| Computed | Формула расчёта | `COUNT(*) WHERE ...` |

```/dev/null/field-definition.md#L1-4
❌ | messages_analyzed | int | Number of messages |
✅ | messages_analyzed | int >= 0 | Count of CUSTOMER messages with sentiment_score assigned (not null), excludes operator messages |
```

---

## 📊 OBSERVABILITY & METRICS Section (Python)

> **Include in EVERY spec.** Если не измеряется — в проде этого «нет».

### Business Metrics (≥ 2-3 per feature)

Каждая метрика: **описание**, **как измеряется**, **целевое значение**.

```/dev/null/business-metrics.md#L1-6
| Metric | Description | How to measure | Target |
|--------|-------------|----------------|--------|
| Messages processed/min | Throughput | Counter in worker/service | > 100/min |
| Resolution quality | Outcome quality proxy | QA sampling / business KPI | > 85% |
```

### Technical Metrics

Counters, histograms, gauges.

```/dev/null/technical-metrics.md#L1-7
| Metric | Type | Where to emit | Alert threshold |
|--------|------|---------------|-----------------|
| `pipeline.process_time_ms` | Histogram | Service/worker | p95 > 500ms |
| `pipeline.error_count` | Counter | Service/worker | > 10/min |
| `queue.depth` | Gauge | Queue monitor | > 1000 |
```

### Logging Plan (Python logging / structlog)

Определяй logging-план **до** кода, не во время инцидента.

```/dev/null/logging-plan.md#L1-16
| Component | Level | What to log | Example |
|-----------|-------|-------------|---------|
| API handler | `info` | Request accepted | `"ticket_create_requested"` |
| Service | `debug` | Decision branch/context | `"scoring_branch_selected"` |
| Worker | `warning` | Retry attempt | `"retry_attempt"` |
| Worker | `error` | Final failure | `"processing_failed_permanently"` |

**Structured fields (required):**
- `request_id` / `correlation_id`
- `entity_id` (ticket_id/message_id/etc.)
- `operation`
- `error_type` (for failures)
```

Рекомендации:
- Используй стандартный `logging` или `structlog` по стандарту проекта.
- Не использовать `print()` в production flow.
- Не логировать секреты и PII.
- Проверить, что по debug-логам можно восстановить полный путь выполнения.

### Dashboards & Alerts (optional but recommended)

```/dev/null/alerts-template.md#L1-6
| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| Pipeline stalled | queue_depth > 1000 for 5m | 🔴 Critical | Check consumer/worker health |
| High error rate | errors > 50/min | 🟡 Warning | Inspect logs and recent deploy |
```

### Observability Checklist

```/dev/null/observability-checklist.md#L1-9
- [ ] Business metrics defined (≥ 2)
- [ ] Technical metrics defined (latency/errors/throughput)
- [ ] Logging plan covers success + failure + retries
- [ ] Structured fields defined (request_id/entity_id/operation)
- [ ] PII/secrets excluded from logs
- [ ] Dashboards/alerts specified for production-critical flow
- [ ] Debug logs sufficient for incident reconstruction
```

---

## Spec File Template

> Если спецификацию будет реализовывать другой исполнитель, добавь также секции из `specs-executor.md` (PREREQUISITES, ANTI-PATTERNS, DATA CONTRACTS, REFERENCE FILES).

```/dev/null/spec-template.md#L1-45
# Спецификация: [Название]

**Дата:** YYYY-MM-DD | **Статус:** Draft | **Сложность:** Medium

## CONTEXT
### Бизнес-контекст
### Технический контекст [CODE: tags]
### Зависимости

## ACTION
### High-level design / data flow

## ARCHITECTURAL DECISIONS (перед RESULT)
### ADR-1: ...

## API/PAYLOAD SPECIFICATION (если есть API/WebSocket/events)
### Формат данных
### Описание полей (с однозначными определениями)
### Валидация

## 🎨 FRONTEND QUICK START (если есть UI изменения)

## 📊 OBSERVABILITY & METRICS
### Бизнес-метрики
| Метрика | Описание | Как измерять | Целевое значение |
### Технические метрики
| Метрика | Тип | Где эмитировать | Порог алерта |
### Logging Plan
| Компонент | Уровень | Что логировать | Пример |
### Observability Checklist

## EVALUATION
### Acceptance Criteria
### Тестовые сценарии
### Edge Cases
### Чеклист

## RESULT
### Артефакты (файлы, сигнатуры, примеры использования)
```

---

## Hierarchy

Safety > `.rules` > `specs.md` > `specs-templates.md` > User instructions