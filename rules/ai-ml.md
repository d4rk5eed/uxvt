# AI/ML Development Rules (Python 3.10)

**Version:** 3.0 | **Last Updated:** 2026-03-15 | **Extends:** `.rules`  
**Reference:** `.ai/ai-ml-stack.md`

---

## Stack

| Layer | Libraries/Tools | Purpose |
|-------|------------------|---------|
| Local ML | PyTorch, ONNX Runtime, scikit-learn | Inference, classical ML, model serving |
| LLM APIs | OpenAI SDK, Anthropic SDK, LangChain, LlamaIndex | Cloud LLM integration |
| Workflows | Celery, APScheduler, Prefect | Orchestration, background jobs, scheduling |
| Vector Search | pgvector, FAISS, Qdrant client | RAG, embeddings, similarity search |
| Data | pandas, polars, numpy | Data processing and feature engineering |
| Validation | pydantic, jsonschema, guardrails | Input/output contracts and schema validation |

---

## 🔴 Rules

### 1. Inference Path Must Be Production-Safe

```/dev/null/ai_ml_rule_1.py#L1-18
# ✅ Хорошо: модель загружена один раз, инференс через сервис-обёртку
class SentimentService:
    def __init__(self, model):
        self._model = model

    def predict_batch(self, items: list[str]) -> list[float]:
        return self._model.predict(items)

# ❌ Плохо: загрузка модели на каждый запрос / тяжёлый инференс прямо в handler
```

- Никакой тяжёлой инициализации модели в request handler
- Batch inference предпочтительнее single-item в hot path

### 2. Explicit Device/Runtime Configuration

```/dev/null/ai_ml_rule_2.py#L1-16
import torch

device = "cuda" if torch.cuda.is_available() else "cpu"
model = load_model().to(device)
model.eval()
```

- Явно задавай device/runtime (CPU/GPU)
- Не полагайся на «магические» дефолты окружения

### 3. Workflows for Multi-Step Pipelines

```/dev/null/ai_ml_rule_3.py#L1-20
# ✅ Хорошо: шаги изолированы и наблюдаемы
def run_pipeline(payload):
    text = preprocess(payload)
    emb = build_embedding(text)
    context = retrieve_context(emb)
    return generate_answer(text, context)
```

- Многошаговые цепочки должны быть разбиты на явные шаги
- Каждый шаг логируется и имеет чёткий контракт вход/выход

### 4. Tool/Agent Layer Must Wrap Domain Services

```/dev/null/ai_ml_rule_4.py#L1-16
# ✅ Хорошо: инструмент вызывает доменный сервис
def create_ticket_tool(args: dict) -> dict:
    return ticket_service.create_ticket(args)
```

- Нельзя дублировать бизнес-логику внутри AI tools
- Инструменты = тонкий адаптер к существующим сервисам

### 5. Background Jobs for Expensive AI Tasks

```/dev/null/ai_ml_rule_5.py#L1-18
# ✅ Хорошо: тяжёлая задача в фоне
@celery_app.task(bind=True, autoretry_for=(TimeoutError,), retry_backoff=True)
def run_ai_analysis(self, message_id: str) -> None:
    service.process_message(message_id)
```

- Долгие AI-операции не должны блокировать API thread/event loop
- Используй bounded retries + timeout + idempotency key

### 6. Local-First / Fallback Strategy

```/dev/null/ai_ml_rule_6.py#L1-24
def resolve_model_source() -> str:
    if local_model_exists():
        return "local"
    return "remote"

def infer(payload):
    source = resolve_model_source()
    if source == "local":
        return local_infer(payload)
    return remote_infer(payload)
```

- Приоритет локальным моделям, если это соответствует требованиям
- Fallback должен быть явным и наблюдаемым в логах/метриках

---

## 🔴 Data Contracts & Safety

1. Все входы/выходы AI-компонентов валидируются схемами (`pydantic/jsonschema`)
2. Любой внешний input санитизируется на границе
3. Запрещены:
   - `eval`, небезопасная десериализация
   - логирование полного prompt/PII без редактирования
4. Для LLM-ответов: строгий structured output (JSON schema) + fallback-обработка

```/dev/null/ai_ml_contracts.py#L1-22
from pydantic import BaseModel, Field

class ClassifyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)

class ClassifyResponse(BaseModel):
    label: str
    score: float
```

---

## 🔴 Observability

- Логируй:
  - `model_name`, `model_version`
  - latency (`ms`)
  - token usage (для LLM API)
  - retries/fallback events
  - error category
- Метрики:
  - throughput
  - p95/p99 latency
  - error rate
  - fallback rate
  - cache hit ratio (если есть кэш)

```/dev/null/ai_ml_observability.py#L1-18
logger.info(
    "llm_inference_completed",
    extra={
        "model": model_name,
        "latency_ms": latency_ms,
        "tokens_prompt": prompt_tokens,
        "tokens_completion": completion_tokens,
    },
)
```

---

## Runtime & Dependency Requirements

- Python: **3.10+**
- Воспроизводимые зависимости: lock-file обязателен (`poetry.lock` / `requirements.txt` + hashes)
- Для GPU-сценариев фиксируй:
  - CUDA version
  - torch/onnxruntime build variant
- Любые изменения версий ML-библиотек сопровождать sanity-тестами качества

---

## Quick Reference

| Task | Recommended Solution |
|------|----------------------|
| Text classification | scikit-learn / transformers pipeline |
| Embeddings | sentence-transformers / OpenAI embeddings |
| LLM chat | OpenAI/Anthropic SDK + structured output |
| Multi-step workflow | Celery chain / Prefect flow |
| Background AI job | Celery task queue |
| Vector search | pgvector / FAISS / Qdrant |
| Offline inference | ONNX Runtime / local transformers |

---

## Anti-Patterns

- ❌ Модель загружается на каждый запрос
- ❌ Блокирующий AI-вызов в sync API без timeout
- ❌ Нет схемы ответа от LLM (строка «как получится»)
- ❌ Нет fallback-плана при деградации внешнего API
- ❌ Нет метрик latency/error/fallback
- ❌ Prompt/response с PII в логах
- ❌ Хардкод API-ключей в коде

---

## Related

- Full stack reference: `.ai/ai-ml-stack.md`
- Testing rules: `rules/testing.md`
- Task execution: `rules/tasks.md`

---

## Hierarchy

Safety > `.rules` > `ai-ml.md` > User instructions