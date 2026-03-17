# Research & Forecasting Rules

**Version:** 2.0 | **Last Updated:** 2026-03-05 | **Extends:** `.rules`

---

## 🔴 CRITICAL

1. **VERIFY every data point** — `web_search`, never training data
2. **DATE all research** — publication date + "last updated"
3. **CITE inline** — `[SOURCE: name, date]` for every stat
4. **DISTINGUISH fact vs forecast** — mark predictions with confidence %
5. **ACKNOWLEDGE uncertainty** — forecasts are hypotheses

---

## Source Hierarchy

| Priority | Source Type | Trust |
|----------|-------------|-------|
| 1 | Official reports (Gartner, McKinsey, IDC) | High |
| 2 | Government/regulatory data | High |
| 3 | Industry surveys (Stack Overflow, JetBrains) | Medium-High |
| 4 | Company announcements | Medium |
| 5 | Expert opinions, blogs | Low-Medium |
| 6 | Anonymous sources | Low |

**Minimum:** 3+ independent sources for key claims

---

## Confidence Levels

| Level | Basis | Language |
|-------|-------|----------|
| 90%+ | Official data, multiple sources | State as fact |
| 70-89% | Strong indicators, limited sources | "appears to" |
| 50-69% | Emerging trends, weak signals | "may/could" |
| <50% | Speculation | "hypothesis only" |

---

## Forecast Timeframes

| Period | Approach |
|--------|----------|
| 6-12 mo | Extrapolate with data |
| 1-3 yr | Scenario-based, cite methodology |
| 3+ yr | Multiple scenarios required |

**Forbidden:** Precise numbers without methodology, unqualified certainty

---

## Data Format

```markdown
| Metric | Value | Source | Date |
|--------|-------|--------|------|
```

**Required for:** market stats, salaries, adoption rates, comparisons

---

## RU/CIS Sources

- hh.ru — job market, salaries
- Хабр Карьера — IT salaries
- CNews, RBC — IT news
- Минцифры, Росстат — official stats

**Always:** specify currency (₽, $, €), note economic context

---

## Anti-Patterns

- ❌ Invent statistics
- ❌ Cite without verification
- ❌ Present old data as current
- ❌ Extrapolate without basis

---

## Checklist

- [ ] All stats dated and sourced
- [ ] Forecasts marked with confidence
- [ ] Contradictory data acknowledged
- [ ] Methodology transparent
- [ ] Sources categorized

---

## Hierarchy

Safety > `.rules` > `research.md` > User instructions