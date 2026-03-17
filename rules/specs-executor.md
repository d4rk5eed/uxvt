# Specification Execution Rules (Python)

**Version:** 7.0 | **Last Updated:** 2026-03-15 | **Extends:** `specs.md`, `tasks.md`, `python.md`  
**Purpose:** Правила для любой модели-исполнителя спецификаций (Haiku, Sonnet, Opus и др.) в Python-стеке

---

## 🔴 WHEN TO LOAD THIS FILE

### If you are the EXECUTOR (any model implementing a spec):

**Trigger:** You received a task from `TASKS-*.md`, a spec from `.ai/specs/OMNI-*`, or user said "implement", "сделай", "реализуй".

**Load chain (ALL of these, in order):**
1. `project.md` — stack, environment config, production constraints
2. `python.md` — TDD, Python patterns, logging
3. `tasks.md` — Definition of Done, workflow phases
4. **this file** (`specs-executor.md`) — self-check, data contracts, cross-component, prod readiness
5. `testing.md` — pytest commands, async patterns, flaky-test prevention

**Don't guess conventions. Read the rules. Then code.**

### If you are the SPEC WRITER (writing a spec for someone else to implement):

**Trigger:** User said "write spec", "напиши спеку", or you're creating `.ai/specs/OMNI-*` files.

**Use this file to know what the executor needs.** Your spec MUST include:
- §QUICK SELF-CHECK items as acceptance criteria
- §DATA CONTRACT VALIDATION section if multi-component
- §PRODUCTION READINESS concerns addressed
- `## 📊 OBSERVABILITY & METRICS` section (see `specs.md`)
- Reference files for the executor to study
- Anti-patterns specific to this task

**Template for your spec:** See §SPEC TEMPLATE at the bottom of this file.

---

## ⚡ QUICK SELF-CHECK (RUN BEFORE EVERY COMMIT!)

> **Read this list EVERY TIME before showing code to the user.**  
> If ANY item is ❌, STOP and fix it before proceeding.

```/dev/null/specs_executor_checklist.txt#L1-16
 1. [ ] Test written FIRST? (TDD — see python.md §TDD Workflow)
 2. [ ] API/event field names EXACTLY match spec? (char-by-char)
 3. [ ] Key format stable and documented? (snake_case / camelCase mapping explicit)
 4. [ ] ORM update flow uses fresh DB state where needed (no stale-object updates)
 5. [ ] All magic values moved to settings/env?
 6. [ ] New env keys documented in `.env.example` / `.env.test.example`?
 7. [ ] Sender and receiver use SAME payload contract? (check BOTH ends)
 8. [ ] Enum values EXACT from spec? (no invented variants)
 9. [ ] Queue/topic/subscription creation options align with production needs?
10. [ ] ruff/mypy/pytest checks passed for changed scope?
11. [ ] Edge cases handled? (None, empty list, count < threshold, all nulls)
12. [ ] Validation rules actually exist in chosen framework/library?
13. [ ] E2E tests check business outcome (DB/API/event), not only transport side effects
14. [ ] Logging built in with context fields (request_id/entity_id/operation)?
15. [ ] No secrets/PII in code or logs?
16. [ ] Timeouts/retries are bounded for all external calls?
```

---

## 🔴 DATA CONTRACT VALIDATION

> Mismatch between components = silent production bug.

### Key Naming Convention

| Component | Format | Example |
|-----------|--------|---------|
| Python internal models | snake_case | `has_threat`, `is_complaint` |
| JSON / WebSocket | camelCase strings | `"hasThreat"`, `"isComplaint"` |
| DB JSON/JSONB | snake_case strings | `"has_threat"`, `"is_complaint"` |
| Queue payload | agreed explicit format | `"activityId"` / `"activity_id"` (must be consistent) |

> Any snake_case ↔ camelCase conversion MUST be explicit in one mapping layer.

### Enum Values — Use EXACT from spec

| ❌ Invented | ✅ From spec |
|------------|-------------|
| `"ml_model"` | `"model"` |
| `"preprocessor_fallback"` | `"rules"` |
| `"positive_v2"` | `"positive"` |

### Cross-Component Data Flow — Verify BOTH ends

```/dev/null/data_flow_example.md#L1-8
Publisher emits payload["hasThreat"]  ← producer contract
    ↓ JSON serialize → queue/topic → JSON deserialize
Consumer reads payload["hasThreat"]   ← must match producer exactly
```

### Algorithm — Implement EXACTLY as specified

Every computed field MUST have: **formula**, **edge cases**, **numeric example**.

| Condition | Expected behavior |
|-----------|-------------------|
| count = 0 | Return `null`/`None` per contract |
| count < minimum (e.g. 3) | Return `null`/`None` |
| Some values null | Compute on non-null values, set `reliability: "medium"` |
| All values null | Return `null`/`None` |

> Don't simplify algorithms. If spec says "first vs last third", do exactly that.

### Field Definitions — Must be unambiguous

```/dev/null/field_definition_examples.md#L1-4
❌ BAD:  | messages_analyzed | integer | Number of messages |
✅ GOOD: | messages_analyzed | integer >= 0 | CUSTOMER messages with sentiment_grade IS NOT NULL |
```

Separate total from filtered counters: `total_customer_messages` + `messages_analyzed`.

---

## 🔴 QUEUES / BROKER PRODUCTION REQUIREMENTS

> Tests often prepare infrastructure implicitly. Production does not.

### Durable declarations and explicit startup behavior

```/dev/null/broker_example.py#L1-20
# ❌ Wrong: assumes queue/topic exists
channel.basic_publish(exchange="events", routing_key="task.created", body=payload)

# ✅ Better: ensure infra provisioning strategy is defined
# - via startup bootstrap
# - via IaC
# - or explicit declaration with durable settings where library supports it
```

### Connection config — from settings, not ad-hoc env reads in business logic

```/dev/null/broker_config_example.py#L1-20
# ✅ Centralized settings object
class Settings(BaseSettings):
    broker_url: str
    broker_prefetch: int = 20
```

| Test env | Production |
|----------|-----------|
| Local defaults, permissive setup | Real credentials + hardened settings |
| Sequential-ish execution | Concurrent load |
| Broker always available (often) | Broker may be down/unavailable |
| Short-lived test data | Durable queues/topics and retention policies |

---

## 🔴 CROSS-COMPONENT INTEGRATION CHECKLIST

- [ ] Key format matches — sender and receiver use SAME names
- [ ] Key type matches — both strings/objects as expected
- [ ] Enum values match spec exactly
- [ ] Algorithm matches spec (no simplifications)
- [ ] Field definitions unambiguous
- [ ] Edge cases handled (None/empty/minimum/all-null)
- [ ] Broker/resources created with production-safe strategy
- [ ] Config comes from centralized settings/env layer
- [ ] External calls have timeout/retry/idempotency strategy

---

## 🔴 PRODUCTION READINESS CHECKLIST

> Code works in tests ≠ code works in production.

### Configuration
- [ ] All magic values in settings with defaults where appropriate
- [ ] New env keys documented in `.env.example` and (if needed) `.env.test.example`
- [ ] No secrets in repository
- [ ] Required env vars validated at startup

### Broker / Async Workers (if applicable)
- [ ] Queue/topic durability/retention strategy defined
- [ ] Connection settings from centralized config
- [ ] Graceful degradation when broker unavailable
- [ ] Retries bounded + DLQ/parking strategy (if required)

### Error Handling
- [ ] Missing/null/bad input handled gracefully
- [ ] Errors logged with context (`request_id`, `entity_id`)
- [ ] No infinite retry loops
- [ ] Failures are observable (logs/metrics/alerts)

### Database
- [ ] Migration is reversible (or rollback plan documented)
- [ ] Indexes aligned with query patterns
- [ ] JSON/JSONB schema documented
- [ ] Input validation + DB constraints both present

### Common Production Failures

| Symptom | Cause | Fix |
|---------|-------|-----|
| Message loss / reorder surprises | Missing delivery semantics | Define ack/retry/idempotency |
| Connection refused | Wrong broker/db credentials | Centralize and validate config |
| Retry storm | Unbounded retry policy | Add bounded retries + backoff |
| Works locally, fails in prod | Hidden env assumptions | Explicit env parity checks |
| Slowdowns under load | Blocking I/O in hot path | Async/background execution + batching |

---

## 📋 SPEC TEMPLATE (executor-extended)

> **Base template:** See `specs-templates.md` §Spec File Template  
> Add these sections when spec targets any model-executor:

```/dev/null/spec_template_additions.md#L1-22
## PREREQUISITES
- Reference files to study: [paths]
- Verify baseline quality gate:
  - `ruff format --check .`
  - `ruff check .`
  - `mypy .`
  - `pytest -q`
- External dependencies: [DB, Redis, Broker, APIs]

## 🚫 ANTI-PATTERNS (WHAT NOT TO DO!)
[Task-specific mistakes to avoid]

## 📋 DATA CONTRACTS
### Key naming (sender ↔ receiver)
### Enum values (EXACT list)
### Algorithm with edge cases + numeric examples

## IMPLEMENTATION STAGES
### Stage N: [Name]
- Goal, files, unit test (TDD), acceptance criteria
- Verification commands: [scoped ruff/mypy/pytest commands]

## REFERENCE FILES
| What | Example to study |
|------|------------------|

## COMMIT HISTORY (expected)
feat(TICKET): stage N - description
```

---

## Hierarchy

Safety > `.rules` > `specs.md` > `tasks.md` > `specs-executor.md` > User instructions