# Specification Rules (CARE Framework, Python 3.10)

**Version:** 9.0 | **Extends:** `.rules` | **Last Updated:** 2026-03-15

---

## 🔴 WHEN TO LOAD

- **Writing a spec:** Load `specs.md` (this file) + `project.md` + `python.md` (Python patterns to reference in spec)
- **Writing a spec that someone else will implement:** Also read `specs-executor.md` — it defines what executor needs from your spec (self-check, data contracts, prod readiness, template)
- **Implementing a spec yourself:** Load chain from `.rules` §Chain 1 instead

> 💡 **Full chain:** See `.rules` §Chain 2 for complete loading order.

---

## 🔴 CRITICAL

1. **STOP after EVERY stage** — wait for user confirmation
2. **NEVER skip/combine stages** — each stage is separate
3. **Verify before describing** — use `[CODE: file:line]` tags
4. **TDD order:** EVALUATION before RESULT
5. **Specs = WHAT**, Code = HOW
6. **Unambiguous field definitions** — each field has one clear meaning
7. **Algorithm edge cases** — MUST define behavior for missing/insufficient data
8. **E2E tests in Gherkin** — scenarios in Given/When/Then format
9. **Observability from day one** — metrics & logging plan MUST be in spec
10. **Executor-ready** — include sections required by `specs-executor.md` §SPEC TEMPLATE
11. **Python-ready artifacts** — include expected modules, function signatures, typing, config keys

---

## CARE Structure

| Section | Purpose | Key Content |
|---------|---------|-------------|
| **C**ONTEXT | WHY, WHO, WHAT problem | Business + Technical context with `[CODE:]` tags |
| **A**CTION | WHAT to build (high-level) | SudoLang design, scenarios, stages |
| **O**BSERVABILITY | HOW to measure & debug | Business metrics, technical metrics, logging plan |
| **R**ESULT | Expected deliverables | Files, signatures, usage examples (NO full code) |
| **E**VALUATION | Acceptance criteria | Test descriptions, edge cases, checklist |

---

## Staged Workflow

| Stage | Deliverable | Checkpoint |
|-------|-------------|------------|
| 0 | Context study (existing code/docs) | ⛔ STOP |
| 1 | CONTEXT + ACTION | ⛔ STOP |
| 2 | ARCHITECTURAL DECISIONS (if needed) | ⛔ STOP |
| 3 | API/PAYLOAD SPECIFICATION (if API/events) | ⛔ STOP |
| 3.5 | FRONTEND INTEGRATION (if UI changes) | ⛔ STOP |
| 3.7 | OBSERVABILITY & METRICS | ⛔ STOP |
| 4 | EVALUATION (tests first — TDD) | ⛔ STOP |
| 5 | RESULT (expected artifacts) | ⛔ STOP |
| 6 | Test code generation (if requested) | ⛔ STOP |
| 7 | Implementation code (if requested) | ⛔ STOP |
| 8 | Final review (C.L.E.A.R.) | ⛔ STOP |

After each stage, output:

```/dev/null/stage-checkpoint.md#L1-7
## ✅ STAGE X: [Name] - COMPLETED
- ✓ Deliverable 1
- ✓ Deliverable 2

**Ready to proceed to STAGE X+1?** (yes/changes/back to stage Y)
⛔ WAITING FOR CONFIRMATION
```

---

## CONTEXT Section

Before writing:

1. Read project context docs (`project.md`, relevant domain rules)
2. Inspect existing code and add `[CODE: path:Lx-Ly]`
3. Verify dependencies and references with explicit tags `[VERIFIED: source]`
4. Mark unknown assumptions as `[UNVERIFIED]`

Must include:

- Business context (problem, impact, target users)
- Technical context (current flow, constraints, dependencies)
- Current state vs desired state
- Dependencies map (SudoLang)

```/dev/null/context-dependencies.sudo#L1-11
Dependencies = {
  "module_or_service": {
    path: "src/app/module.py",
    functions: ["function_a", "function_b"],
    verified: "[CODE: src/app/module.py:L10-L48]"
  }
}
```

---

## ACTION Section

```/dev/null/action-template.sudo#L1-12
FeatureName = {
  scope: "constraints and boundaries",
  scenarios: {
    main: { trigger: "...", condition: "..." },
    edge: { trigger: "...", condition: "..." }
  },
  steps: ["1. ...", "2. ...", "3. ..."],
  data_flow: { source -> transform -> destination }
}
```

---

## RESULT Section

Specify (NO full implementation code):

- Files to create/modify
- Function/class signatures with typing
- Data contracts and schemas
- Config keys and defaults
- Usage examples

```/dev/null/result-example.md#L1-8
**File:** `src/billing/service.py`
**Function:** `def charge_user(user_id: int, amount: Decimal) -> ChargeResult`
**Config:** `PAYMENT_TIMEOUT_SEC` (float, default `5.0`)
**Usage:** `charge_user(42, Decimal("19.99")) -> ChargeResult(status="ok", ...)`
```

---

## EVALUATION Section (TDD — BEFORE RESULT)

Acceptance criteria format:

```/dev/null/acceptance.sudo#L1-9
AcceptanceCriteria = {
  "Feature Behavior": {
    given: "preconditions",
    when: "action",
    then: ["outcome 1", "outcome 2"]
  }
}
```

Test scenarios (describe, not full code):

```/dev/null/test-scenarios.md#L1-7
**Tests for:** `service.function_x`
1. Valid input -> expected output
2. Invalid input -> typed/domain error
3. Edge case (None/empty/boundary) -> defined fallback
```

### Algorithm Edge Cases (MANDATORY)

| Condition | Behavior |
|-----------|----------|
| No data (`count = 0`) | Return `null` / explicit empty result |
| Insufficient data (`count < N`) | Return `null` or partial result with reliability flag |
| Partial data (some nulls) | Compute from non-null and mark reliability |
| All values null | Return `null` |

Every computed field MUST include:

- Formula
- Edge-case behavior
- Worked numeric example

### Data Modeling Rules

- Complex computed results → structured object (JSON/JSONB), not ambiguous scalar
- Reliability indicator for partially reliable outputs
- Counters split clearly: total vs filtered (never ambiguous `count` name)

### E2E Scenarios (Gherkin mandatory)

```/dev/null/e2e.feature#L1-11
Feature: [Feature name]

  Scenario: [Happy path]
    Given [precondition]
    When [action]
    Then [expected outcome]

  Scenario: [Edge case]
    Given [edge case precondition]
    When [action]
    Then [expected behavior]
```

Checklist:

- [ ] Edge case: null handled
- [ ] Edge case: insufficient data handled
- [ ] Unit/integration scenarios described
- [ ] E2E scenarios in Gherkin format

---

## Python-Specific Requirements in Specs

1. **Typing expectations**  
   Define expected type hints for public API (functions/classes/schemas).

2. **Configuration contract**  
   List env/config keys, defaults, required/optional status, and validation rules.

3. **Error contract**  
   Specify exception classes or error payload schema (`code`, `message`, `details`).

4. **Async contract**  
   If async workflow exists, define timeouts, retry policy, and idempotency requirements.

5. **Determinism in data access**  
   For list/report outputs, specify ordering and pagination semantics.

---

## Section Templates (load on demand)

Templates for stages 2, 3, 3.5, 3.7 are in `specs-templates.md`.

| Stage | Template | When to load |
|-------|----------|-------------|
| 2 | ARCHITECTURAL DECISIONS | If architectural choices needed |
| 3 | API/PAYLOAD SPECIFICATION | If API/event contracts change |
| 3.5 | FRONTEND INTEGRATION | If UI changes |
| — | Field Definition Requirements | When defining schema fields |
| 3.7 | OBSERVABILITY & METRICS | **Always** |
| — | Spec File Template | New spec from scratch |

---

## Source Attribution

| Describing | Required | Tag |
|------------|----------|-----|
| Existing code | inspect first | `[CODE: path:Lx]` |
| Architecture/context docs | read first | `[DOCS: path]` |
| Dependencies/commands | verify explicitly | `[VERIFIED: source]` |
| Assumptions | no evidence | `[UNVERIFIED]` |

---

## Anti-Patterns

**Content:**

- ❌ Full implementation code in specs
- ❌ Full test code in specs
- ❌ Describing code without verification tags
- ❌ “usually/typically/probably” without proof
- ❌ RESULT before EVALUATION
- ❌ Ambiguous field definitions
- ❌ Algorithms without edge-case behavior
- ❌ Missing observability section
- ❌ No typing/config/error contract for Python artifacts

**Workflow:**

- ❌ Proceeding without stage confirmation
- ❌ Combining/skipping stages
- ❌ No backtracking option to previous stages

---

## C.L.E.A.R. Review (Stage 8)

1. **C**ontext — understood and verified?
2. **L**ayered — structure/scenarios/contracts coherent?
3. **E**xecute — can scenarios be mentally executed end-to-end?
4. **A**lternatives — key alternatives documented?
5. **R**ecommendations — prioritized and actionable?
6. **O**bservability — measurable business/technical outcomes defined?

---

## Hierarchy

Safety > `.rules` > `specs.md` > User instructions