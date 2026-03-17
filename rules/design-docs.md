# Feature Design Document (FDD) Rules

**Version:** 1.0 | **Last Updated:** 2026-03-05 | **Extends:** `.rules`

---

## 🔴 WHEN TO LOAD

- Writing or reviewing a Feature Design Document / RFC / Design Doc
- Creating a new document in `.ai/specs/`
- Discussing document structure, lifecycle, or naming

---

## Document Taxonomy

> Choose the RIGHT type. Don't mix without awareness.

| Type | Focus | When to use | Output |
|------|-------|-------------|--------|
| **RFC** | Proposal for discussion | Decision NOT yet made, need team input | Decision (accept/reject/modify) |
| **FDD** | Full feature design | Decision made, need implementation plan | Spec for developers |
| **ADR** | Single decision record | Hard-to-reverse architectural choice | Immutable record |
| **PRD** | Product requirements | PM defines WHAT/WHY (no HOW) | Requirements for engineering |

**Naming convention in `.ai/specs/`:**
```
.ai/specs/OMNI-{feature}/
├── OMNI-{feature}-rfc.md          # If seeking feedback (DRAFT)
├── OMNI-{feature}-overview.md     # FDD (approved design)
├── TASKS-OMNI-{feature}.md        # Implementation tasks (staged)
└── ADR-{NNN}-{decision}.md        # Individual decisions
```

**Key rule:** An RFC becomes an FDD when approved. Never delete the RFC — mark it `Status: Accepted → see overview.md`.

---

## FDD Lifecycle

```
DRAFT → RFC (open for comments) → APPROVED → IN PROGRESS → IMPLEMENTED → DEPRECATED
```

| Status | Meaning | Who can change |
|--------|---------|----------------|
| `DRAFT` | Author still writing | Author |
| `RFC` | Open for feedback, NOT ready to build | Author publishes |
| `APPROVED` | Ready to implement | Team consensus / lead |
| `IN PROGRESS` | Being implemented | Auto (when TASKS started) |
| `IMPLEMENTED` | All phases shipped | Author closes |
| `DEPRECATED` | Superseded or abandoned | Anyone + reason |

---

## 🔴 FDD Required Sections

Minimum viable FDD — every section mandatory:

| # | Section | Purpose | Max size guide |
|---|---------|---------|----------------|
| 1 | **Header** | Meta: date, status, author, links | 5 lines |
| 2 | **TL;DR** | Executive summary, can stand alone | 10-15 lines |
| 3 | **Context & Problem** | WHY: business need, current state | 1 page |
| 4 | **Proposed Solution** | WHAT: high-level approach | 1-2 pages |
| 5 | **Technical Design** | HOW: architecture, data model, API | 2-5 pages |
| 6 | **Alternatives Considered** | What we rejected and why (→ ADRs) | 0.5-1 page |
| 7 | **Risks & Mitigations** | What can go wrong | 0.5 page |
| 8 | **Rollout Plan** | Phases, timeline, feature flags | 0.5-1 page |

**Optional sections** (add when relevant):
- Industry Research (competitors, benchmarks)
- UI/UX Plan
- Observability & Metrics (→ see `specs.md` §OBSERVABILITY)
- Glossary (if domain has >5 non-obvious terms)

---

## Header Template

```markdown
# [Feature Name] — [Document Type: RFC | FDD]

> **Date:** YYYY-MM-DD | **Status:** DRAFT | RFC | APPROVED
> **Author:** [Name / AI Research Pass]
> **Ticket:** OMNI-XXXX
> **Related:** [links to other specs, ADRs, code]
```

---

## Quality Criteria

### Content rules

1. **Verify before claiming** — `[CODE: path:line]`, `[VERIFIED: tool]`, `[SOURCE: name, date]`
2. **Formulas need examples** — every formula MUST have a worked numeric example
3. **Edge cases are mandatory** — "what if data = 0?", "what if service unavailable?"
4. **Industry claims need sources** — `[SOURCE: ContactBabel 2024]`, not "industry standard"
5. **Diagrams > prose** — use ASCII/Mermaid for data flows, architecture

### Structure rules

6. **TL;DR must stand alone** — reader gets 80% value from TL;DR + header
7. **Glossary early** — if >5 abbreviations, glossary before main content
8. **One decision per ADR** — don't bundle multiple decisions
9. **Alternatives are NOT optional** — "we considered X but rejected because Y"
10. **Rollout is phased** — MVP → Core → Advanced, each with clear scope

### Size rules

11. **FDD total: 5-20 pages** — shorter = better. Over 20 pages → split into sub-docs
12. **RFC total: 2-8 pages** — focus on decision, not implementation detail
13. **ADR total: 0.5-1 page** — decision + context + consequences only

---

## Hybrid Document Warning

> Your document covers PRD + TDD + ADR + Roadmap in one file?
> That's a **Feature Design Document (FDD)** — acceptable, but be aware:

**Signs of a healthy FDD:**
- ✅ Clear sections with distinct purposes
- ✅ TL;DR captures the essence
- ✅ Key decisions extracted as ADRs
- ✅ Implementation detail in TASKS-*.md, not in FDD

**Signs of an unhealthy FDD:**
- ❌ >25 pages (split it)
- ❌ Contains implementation code (move to TASKS)
- ❌ Decisions buried in prose (extract to ADRs)
- ❌ No alternatives section ("we just did X")
- ❌ Industry claims without sources

---

## Review Checklist

Before moving RFC → APPROVED:

- [ ] TL;DR is self-contained
- [ ] Problem is clear (not just solution)
- [ ] At least 2 alternatives considered
- [ ] Key decisions documented as ADRs
- [ ] Formulas have numeric examples
- [ ] Edge cases specified
- [ ] Industry claims sourced
- [ ] Risks have mitigations
- [ ] Rollout is phased (MVP first)
- [ ] Total length ≤ 20 pages

---

## Anti-Patterns

- ❌ RFC that already contains the "right answer" (that's an FDD, not RFC)
- ❌ FDD without alternatives ("we just picked X")
- ❌ ADR bundling 5 decisions in one record
- ❌ Industry claims without `[SOURCE:]` tags
- ❌ Formulas without worked examples
- ❌ Implementation code in design docs (belongs in TASKS)
- ❌ "Usually", "typically", "probably" without verification
- ❌ Documents without lifecycle status
- ❌ Orphan docs — no link from/to other docs

---

## Hierarchy

Safety > `.rules` > `design-docs.md` > User instructions