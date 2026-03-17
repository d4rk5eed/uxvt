# Domain Rules Index

**Last Updated:** 2026-03-15 | **Location:** `.ai/rules/`

---

## Extensions

| File | Domain | When to Load |
|------|--------|--------------|
| `project.md` | Project Context | **Load first** — stack, directories, environment/config |
| `python.md` | Python Backend | `.py` files, backend code changes, API/DB logic, logging, TDD |
| `testing.md` | Testing | Writing/editing/debugging tests, `test_*.py`, `*_test.py`, flaky tests |
| `tasks.md` | Task Execution | Implementing features, executing stages, checklists |
| `specs-executor.md` | Spec Execution | **Implementing** a spec (TASKS-*.md, OMNI-*). Self-check, data contracts, prod readiness |
| `specs.md` | Spec Writing | **Writing** specs, CARE framework, rules & workflow |
| `specs-templates.md` | Spec Templates | Section templates: ADR, API/Payload, Frontend, Observability, Field Definitions |
| `python-code-review.md` | Python Code Review | "code review", "ревью", "review this code", "проверь код", "CR" |
| `arch.md` | Architecture | ADRs, C4, system design |
| `ai-ml.md` | AI/ML | LLM, PyTorch, Transformers, orchestration pipelines |
| `research.md` | Research | Market analysis, forecasting |
| `local-ci.md` | Local CI Testing | "run CI locally", "test like CI", "проверить CI" |
| `rules-review.md` | Rules Review | "review rules", "ревью правил", "аудит правил" |
| `design-docs.md` | FDD / RFC / ADR | Writing or reviewing Feature Design Documents, RFCs, ADRs, `.ai/specs/` |
| `contact-center-qa.md` | Contact Center QA | Agent scoring, QA scorecards, sentiment-based evaluation, AQS/DQS |

> 🔗 **Loading chains:** See `.rules` §LOADING CHAINS for which files to load together per workflow.

---

## Related Docs

| Topic | Location |
|-------|----------|
| Project overview | `.ai/core.md` |
| Code patterns | `.ai/patterns.md` |
| Testing guides | `.ai/testing/INDEX.md` |
| Async testing patterns | `.ai/testing/async-testing.md` |
| Tracing/debugging | `.ai/tracing/cheat-sheet.md` |
| Database schema | `.ai/database.md` |
| AI/ML full stack | `.ai/ai-ml-stack.md` |
| GraphQL patterns | `.ai/graphql-patterns.md` |
| Quick Q&A | `.ai/quick-reference.md` |