# Project Context (Python 3.10)

**Version:** 2.0 | **Last Updated:** 2026-03-15 | **Extends:** `.rules`  
**Location:** `.ai/rules/project.md`

---

## Stack

| Technology | Version | Notes |
|------------|---------|-------|
| **Python** | 3.10+ | Primary language |
| **FastAPI / Django (project-specific)** | latest compatible | Web/API framework |
| **PostgreSQL** | 14+ | Primary relational database |
| **RabbitMQ / Redis (if used)** | project-specific | Messaging / caching / queueing |
| **Pytest** | latest compatible | Testing framework |
| **Ruff** | latest compatible | Formatter + linter |
| **Mypy** | latest compatible | Static type checking |

**Architecture:** Monorepo or package-based backend (`src/`, `app/`, `services/` — depends on repository layout).

---

## Key Directories

```/dev/null/tree.txt#L1-8
.ai/           → LLM context (core.md, patterns.md, testing/)
.ai/rules/     → Domain extensions
src/ or app/   → Application source code
tests/         → Test suites
docs/          → Documentation
config/        → Configuration templates (if present)
scripts/       → Automation/utility scripts
```

---

## 🔴 Production Configuration

**Primary principle:** production settings must come from environment/runtime config, not hardcoded values.

Recommended hierarchy:

```/dev/null/config_hierarchy.txt#L1-4
defaults in code (Settings class) 
→ .env / environment variables
→ deployment-level secret/config manager (last wins)
```

### Required config hygiene

When adding ANY new runtime option:

| # | File / Location | Purpose | Required |
|---|------------------|---------|----------|
| 1 | `Settings`/config module in code | Typed default + validation | ✅ Always |
| 2 | `.env.example` | Developer/CI documentation | ✅ Always |
| 3 | Deployment config (K8s/Compose/systemd/etc.) | Real runtime value | ✅ If used in prod |
| 4 | Docs section (if feature-impacting) | Operational clarity | ✅ Recommended |

> ⚠️ `.env.example` must never contain real secrets.  
> ⚠️ Secrets must not be committed to git.

---

## Pre-Work Consultation

| Task Type | Read First |
|-----------|------------|
| Architecture changes | `.ai/core.md` |
| Code patterns | `.ai/patterns.md` |
| Writing tests | `.ai/testing/INDEX.md` |
| Debugging | `.ai/tracing/cheat-sheet.md` |

---

## Commands (Project Root)

> **Test commands:** See [`testing.md`](testing.md)

```/dev/null/commands.sh#L1-10
# Format
ruff format .

# Lint
ruff check .

# Type check
mypy .

# Tests
pytest -q
```

Recommended pre-handoff sequence:

```/dev/null/commands.sh#L12-13
ruff format . && ruff check . && mypy . && pytest -q
```

---

## Code Style

- Formatter: `ruff format` (or `black`, if repository standard says so)
- Linter: `ruff check` (optionally `pylint` if configured)
- Types: `mypy` (public APIs must be typed)
- Docstrings/comments: **Russian**
- Identifiers/log keys/messages: **English**

---

## Environment & Secrets

- Use `.env.example` as source of required variable names.
- Never commit real secrets (`.env`, keys, tokens, passwords).
- For local development, use `.env.local` / local env export.
- For production, use deployment secret manager or platform env settings.

---

## Observability Baseline

Every production-facing feature should define:

- Structured logging fields (`request_id`, `entity_id`, `operation`)
- Error classification (recoverable vs non-recoverable)
- Basic metrics (latency, error count, throughput) where relevant

Avoid:

- `print()` in application flow
- Logging PII/secrets
- Silent exception swallowing

---

## Definition of Ready (before coding)

- [ ] Scope and acceptance criteria are explicit
- [ ] Required config keys identified
- [ ] Data contracts identified (API/events/DB)
- [ ] Test strategy outlined (unit/integration/e2e as needed)

---

## Definition of Done (project-level)

- [ ] Code matches acceptance criteria
- [ ] `ruff format .` passed
- [ ] `ruff check .` passed
- [ ] `mypy .` passed (or scoped equivalent)
- [ ] Relevant `pytest` suites passed
- [ ] New config keys documented in `.env.example`
- [ ] No secrets/PII leaked in code or logs

---

## Hierarchy

Safety > `.rules` > `project.md` > User instructions