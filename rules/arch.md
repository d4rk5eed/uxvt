# Architecture Documentation Rules

**Version:** 3.1 | **Last Updated:** 2026-03-05 | **Extends:** `.rules`

> 📖 **Project architecture (WHAT):** See [`architecture.md`](../architecture.md) — actual system architecture, layers, patterns, caching, concurrency.
> This file defines **HOW** to write architecture documentation (arc42, C4, ADRs, NFRs).

---

## 🔴 CRITICAL

1. **VERIFY versions** — `web_search` for current versions, NEVER training data
2. **CHECK project stack** — read existing files before recommending tech
3. **CONSIDER team skills** — ask if unknown, adapt complexity
4. **NEVER invent APIs** — verify via official docs
5. **NO orphan docs** — clear audience and purpose required

---

## Workflow

```
1. Read project structure (grep/read_file existing configs)
2. web_search "[tech] latest LTS version [current year]"
3. Ask: team skills? constraints? existing standards?
4. Choose detail level based on audience
5. Start with Context (L1) diagram
```

---

## Document Structure (arc42)

**Required sections:**
- Introduction & Goals | Constraints | Context & Scope
- Solution Strategy | Building Blocks (C4 containers)
- Cross-cutting Concepts | Architecture Decisions
- Quality Requirements (measurable!) | Risks & Technical Debt | Glossary

**Header:**
```
# [System] — [Doc Type]
Version: X.Y | Date: YYYY-MM-DD | Status: Draft|Review|Approved
```

> 📖 https://arc42.org/overview

---

## Version Verification

| Ecosystem | Check Command |
|-----------|---------------|
| Python | `pip list --outdated` / "PyPI [pkg]" |
| JS/TS | `npm outdated` / "npm [pkg]" |
| Go | `go list -m -u all` |
| Rust | `cargo outdated` |

**Tech recommendation format:**
| Technology | Version | Purpose | Why Chosen |

---

## C4 Diagrams

| Level | When | Content |
|-------|------|---------|
| L1 Context | Always | Executive summary |
| L2 Container | Always | Technical overview |
| L3 Component | Complex only | Internal structure |
| L4 Code | Rarely | Critical parts |

**Format:** Mermaid (`.mmd` files)

**Generate PNG:**
```bash
mmdc -i diagram.mmd -o diagram.png -s 5 -b white
```

> 📖 https://c4model.com

---

## ADRs (Architecture Decision Records)

**When:** tech selection, pattern choice, integration approach, hard-to-reverse decisions

**Structure:**
- Status: Proposed | Accepted | Deprecated | Superseded
- Context: why decide?
- Decision: what?
- Consequences: +/-/neutral
- Alternatives: with rejection reasons

> 📖 https://adr.github.io/madr/

---

## Quality Requirements (NFRs)

**MUST be measurable:**

| Attribute | Metric | Target |
|-----------|--------|--------|
| Performance | p95 latency | < 200ms |
| Availability | Monthly SLA | 99.9% |
| Scalability | Concurrent users | 10,000 |

---

## Team Adaptation

| Audience | Detail Level |
|----------|--------------|
| Expert | Decisions only, skip basics |
| Familiar | Key concepts + links |
| New | Explanatory sections, analogies |
| Mixed | Layered: summary → details → deep-dive |

---

## Checklist

- [ ] Versions verified via web_search
- [ ] Team competencies considered
- [ ] Stack compatibility checked
- [ ] Code examples compilable
- [ ] NFRs measurable
- [ ] Risks documented
- [ ] Glossary complete

---

**Principle:** Architecture docs are communication tools. Optimize for reader.

---

## Hierarchy

Safety > `.rules` > `arch.md` > User instructions