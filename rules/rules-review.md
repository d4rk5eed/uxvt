# Rules Review & Refactoring Meta-Rule

**Version:** 3.2 | **Last Updated:** 2026-03-15 | **Extends:** `.rules`
**Purpose:** Universal algorithm for periodic self-review and optimization of `.ai/` rules — technology-agnostic

---

## 🔴 WHEN TO ACTIVATE

Activate this rule when user says:
- "review rules", "ревью правил", "проверь правила"
- "refactor rules", "рефакторинг правил", "почисти правила"
- "rules audit", "аудит правил"
- "навести порядок в правилах"

Also activate **automatically** when:
- Creating or significantly editing any file in `.ai/rules/`
- Adding a new domain extension to `.rules`
- Noticing inconsistencies during normal work (flag them, fix later)

---

## 🔴 REVIEW PROTOCOL

### Step 1: Load Progress Tracker

```
read_file .ai/RULES-CLEANUP-PROGRESS.md
```

If tracker doesn't exist — create it from the template at the bottom of this file.

### Step 2: Full Scan

Read ALL files in order:

1. `.rules` (root)
2. `.ai/rules/INDEX.md` (if exists)
3. Every file in `.ai/rules/`
4. `.ai/README.md` (if exists)
5. Spot-check other `.ai/` subdirectories

### Step 3: Run Checklist

Evaluate each item below. Mark findings in progress tracker.

### Step 4: Report & Fix

- Report findings to user in a summary table
- If user says "fix" / "исправь" — proceed with fixes
- Update progress tracker after each fix

---

## 📋 REVIEW CHECKLIST

### A. Consistency Checks

| # | Check | How to verify |
|---|-------|---------------|
| A1 | Language/runtime version matches across all rule files AND project config (`pyproject.toml`, `requirements*.txt`, `poetry.lock`, `package.json`, `mise.toml`, etc.) | `grep -ri` version patterns in `.ai/` vs project config |
| A2 | No deprecated API/pattern references in rules | Search for known deprecated patterns from the project's domain rules |
| A3 | Tool commands consistent (test runner, linter, formatter) across all files | `grep -r` for test/build/lint commands in `.ai/` |
| A4 | `.rules` domain extension table matches `rules/INDEX.md` (if INDEX exists). **Note:** child files (loaded on demand by parent, e.g. `specs-templates.md` via `specs.md`) — must be listed in both or explicitly marked as child | Compare both tables side by side |
| A5 | All files referenced in INDEX.md actually exist | Check each link |
| A6 | All files in `.ai/rules/` are listed in INDEX.md | Compare directory listing vs INDEX |
| A7 | Hierarchy declarations consistent across files | `grep -r "^## Hierarchy" .ai/rules/` |
| A8 | Each file's `§WHEN TO LOAD` section matches its Loading Chain(s) in `.rules` — all chain members mentioned | Compare §WHEN TO LOAD in each file vs `.rules` §LOADING CHAINS |

### B. Duplication Checks

| # | Check | Threshold |
|---|-------|-----------|
| B1 | Same table/checklist appears in 2+ files | → Keep ONE canonical, others link |
| B2 | Same code example in 2+ files | → Keep ONE, others reference |
| B3 | Same "CRITICAL RULES" block in 2+ files | → Single source of truth |
| B4 | Same command reference (test, build, lint, etc.) in 2+ files | → Canonical in one place |

**Golden rule (from §3.6 of Vibe Engineering):** _"10 critical rules work better than 100 recommendations."_ If content is >5 lines and duplicated → extract to canonical location, replace with `> See [canonical](path) §Section`.

**Exception:** `❌ NEVER` / `🔴 CRITICAL` one-liners (1-2 строки) SHOULD be repeated in high-traffic files (`python.md`, `.rules`), even if canonical source is elsewhere. Guardrails work best at the point of decision, not behind a link.

### C. Freshness Checks

| # | Check | Action |
|---|-------|--------|
| C1 | Files with "Last Updated" older than 6 months | Flag for review |
| C2 | References to completed tickets or resolved issues | Archive or delete |
| C3 | Empty directories | Delete |
| C4 | Files not referenced from any INDEX or other file | Flag as orphans |
| C5 | Language/tool versions in rules match actual project config | Update if stale — **Context Rot** (§3.9) |

### D. Quality Checks

| # | Check | Standard |
|---|-------|----------|
| D1 | Every rule file has `## Hierarchy` at bottom | Required |
| D2 | Every rule file has version and "Extends" | Required |
| D3 | Rule files stay under 300 lines | Ideal; 500 max |
| D4 | README.md stays under 80 lines | Directory map + links only |
| D5 | INDEX files are navigation-only (no knowledge content) | Move knowledge to dedicated files |
| D6 | Cross-references use relative paths | No absolute paths |
| D7 | `.rules` uses **Sandwich method** — critical info at top AND bottom | Reminder line before HIERARCHY |

### E. Structure Checks

| # | Check | Standard |
|---|-------|----------|
| E1 | One canonical location per concept | No concept defined in 2+ places |
| E2 | `rules/` = prescriptive (HOW to work) | Not knowledge base |
| E3 | Root `.ai/*.md` = descriptive (WHAT exists) | Knowledge base, reference |
| E4 | Language-specific patterns live in their dedicated domain file | Not scattered across multiple files |
| E5 | TDD / testing rules have single canonical source | Not repeated in every rule file |
| E6 | Security rules are concrete, not generic | Specific to project domain (PII, auth, etc.) |

### F. Vibe Engineering Patterns

> Check that `.rules` and `.ai/` contain key patterns. Missing pattern → propose adding it.

| # | Pattern | What to check | Why |
|---|---------|---------------|-----|
| F1 | **Memento** | Memento template in `.rules` + «read at start / update at end» + `.ai/memento/` dir | AI forgets everything between sessions |
| F2 | **Degradation Triggers** | Concrete trigger list (repeating mistakes, contradictions, circles) + action phrase | Without triggers AI degrades silently |
| F3 | **Context Anchor** | ✅/🔄/⏳ checklist template for multi-step tasks | Agent forgets start after 20+ min |
| F4 | **Loading Chains** | §LOADING CHAINS with triggers + ordered file lists per workflow | Without chains AI loads random rules |
| F5 | **Forbidden Words** | Uncertainty words banned (usually, probably, likely...) | Forces verification instead of guessing |
| F6 | **Sandwich** | Critical rules at TOP + REMINDER at BOTTOM before HIERARCHY | LLM attention is U-shaped |
| F7 | **Rules Evolution** | «Mistake 2+ times → new rule» | Rules grow from real errors |
| F8 | **Session Preamble** | Pre-work questions: goal? done criteria? risks? rollback? | Prevents coding before understanding |

**Scoring:** Count how many F-checks pass.
- 7-8: Excellent — mature Vibe Engineering setup
- 5-6: Good — cover the gaps for critical workflows
- 3-4: Basic — prioritize F1 (Memento), F2 (Degradation), F4 (Chains)
- 0-2: Minimal — recommend full Vibe Engineering bootstrap

---

## 🔧 COMMON FIXES

| Issue | Fix |
|-------|-----|
| Duplicated content | Non-canonical file → `> See [canonical-file.md §Section](path)` |
| Orphaned file | Relevant → add to INDEX. Irrelevant → delete (git preserves history) |
| Oversized file (>300 lines) | Extract independent sections → dedicated file + link + 1-line summary |
| Stale version refs | `grep -rn "version" .ai/` → compare with project config → update rules |
| Missing Sandwich | Add `# 🔴 REMINDER: [top 3-5 rules]` before `# HIERARCHY` at bottom of `.rules` |

---

## 📊 REPORT TEMPLATE

After completing review, produce:

```markdown
## 🧹 Rules Review Report — YYYY-MM-DD

### Summary
- Files scanned: N
- Issues found: N (X critical, Y medium, Z low)
- Auto-fixable: N
- Total lines before / after: N / M

### Findings

| # | Severity | File | Issue | Fix |
|---|----------|------|-------|-----|
| 1 | 🔴 | `file.md` | Description | Proposed fix |
| 2 | 🟡 | `file.md` | Description | Proposed fix |

### Token Budget Impact
- Lines removed (deduplication): N
- Lines added (new rules): M
- Net change: ±K

### Recommendations
1. ...
2. ...

### Next Review
Suggested: YYYY-MM-DD (in ~2-4 weeks or after next major rules change)
```

---

## ⏰ REVIEW CADENCE

| Trigger | Scope |
|---------|-------|
| Every 2-4 weeks (user request) | Full review (all checks) |
| After adding new rule file | Quick: A4, A6, B1-B4, D1-D3 |
| After major feature completion | Quick: C1-C5 (freshness) |
| When noticing inconsistency during work | Flag in progress tracker, fix if <2 min |

---

## 📝 PROGRESS TRACKER TEMPLATE

If `.ai/RULES-CLEANUP-PROGRESS.md` doesn't exist, create from: `# 🧹 Rules Cleanup Progress Tracker` + `## 📋 Task List` (checkboxes) + `## 📊 Progress Summary` (category table) + `## 📝 Session Log`.

---

## Hierarchy

Safety > `.rules` > `rules-review.md` > User instructions