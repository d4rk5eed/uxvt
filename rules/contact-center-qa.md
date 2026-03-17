# Contact Center Quality Management Rules

**Version:** 1.0 | **Last Updated:** 2026-03-05 | **Extends:** `.rules`

---

## 🔴 WHEN TO LOAD

- Implementing agent scoring / quality management features
- Working with sentiment analysis for operator evaluation
- Designing QA scorecards, dashboards, or coaching systems
- Any work in `operator_quality_scores`, AQS, or QA-related modules

---

## 🔴 CRITICAL

1. **Delta > Absolute** — measure sentiment CHANGE, never raw sentiment as agent quality proxy
2. **Composite score** — minimum 3 independent data sources; single-metric scoring is forbidden
3. **Critical errors** — define auto-fail criteria separately from weighted score
4. **Coaching, not punishment** — all UI copy, naming, and features must frame scores as development tool
5. **Channel isolation** — NEVER compare agents across different channels without normalization
6. **Minimum sample** — scores with insufficient data MUST be marked `reliability: "low"` and hidden from rankings
7. **Transparency** — operators MUST see score breakdown; black-box scoring is forbidden

---

## Industry Foundations

> Key sources informing these rules. Cite when referencing in specs.

| Source | Key Insight | Reference |
|--------|-------------|-----------|
| Airbnb Engineering, 2021 | Sentiment delta correlates with future revenue better than NPS; higher coverage + sensitivity | `[SOURCE: Airbnb Tech Blog, 2021-07-26]` |
| SupportLogic | Sentiment Score Delta = trend over time; Sentiment Score = % cases meeting target | `[SOURCE: SupportLogic KB]` |
| Amazon Connect Lens | Investigate contacts: negative→positive (agent skill) and positive→negative (failure) | `[SOURCE: AWS Connect Docs]` |
| ContactBabel/ICMI 2024 | Top metrics: abandonment (85%), AHT (84%), quality (77%), ASA (76%) | `[SOURCE: ICMI State of CC 2024]` |
| Calabrio VoA 2025 | 64% of centers don't prioritize EQ training; burnout = top attrition driver | `[SOURCE: Calabrio Voice of Agent 2025]` |
| MIT Sloan 2026 | Most large orgs use 50+ CX metrics; fewer mapped metrics = more actionable | `[SOURCE: MIT Sloan Review, 2026-02-26]` |
| NICE CXone | Weighted QA scorecard: points earned / points possible, configurable per team | `[SOURCE: NICE CXone Help Center]` |
| Observe.AI | 100% interaction coverage via Auto QA; scores: accuracy, empathy, compliance, resolution | `[SOURCE: Observe.AI Product Page]` |

---

## Scoring Architecture

### Composite Score Formula

Standard pattern (de-facto industry norm):

```
Score = Σ (Component_i × Weight_i), where Σ Weight_i = 1.0
```

**Each component: normalized to 0–10, one decimal place.**

### Required Components (minimum 3)

| Category | What it measures | Typical weight | Data source pattern |
|----------|-----------------|----------------|---------------------|
| **Customer Experience** | Sentiment delta, CSAT, NPS | 30–45% | sentiment_analytics, votes |
| **Efficiency** | Response speed, handle time | 20–30% | SLA metrics, activity_statistics |
| **Customer Voice** | Direct feedback (CSI/CSAT) | 20–30% | interactions_votes, surveys |
| **Critical Handling** | Crisis resolution, escalations | 5–15% | threat/escalation markers |
| **Process Adherence** | Script compliance, greeting | 10–25% | AI text analysis (Phase 3+) |
| **Communication Quality** | Empathy, tone, grammar | 10–20% | AI text analysis (Phase 3+) |

**Rule:** MVP must have ≥3 components from existing data. AI-dependent components are Phase 3+.

### Weight Calibration

1. **Initial weights:** based on industry benchmarks (table above)
2. **After 1–2 months:** correlate each component with CSAT/NPS → adjust weights
3. **Per channel group:** weights MAY differ (email vs chat vs voice)
4. **Per team/purpose:** support vs sales MAY have different weight profiles
5. **Store weights in DB** (JSONB) — never hardcode

---

## Sentiment Delta Rules

> The core differentiator of quality scoring. Based on Airbnb + SupportLogic research.

### Why delta, not absolute

| Scenario | Absolute sentiment | Delta | Correct assessment |
|----------|--------------------|-------|--------------------|
| Angry client (1) → satisfied (6) | avg = 3.5 ❌ | +5 ✅ | Excellent agent work |
| Easy query (5) → easy close (5) | avg = 5.0 | 0 | Neutral — nothing special |
| Happy client (6) → frustrated (3) | avg = 4.5 | -3 ❌ | Agent made it worse |

### Delta classification

| delta.trend | Condition | Interpretation |
|-------------|-----------|----------------|
| `"up"` | end > start by threshold | Agent improved situation |
| `"stable"` | \|end - start\| < threshold AND avg ≥ neutral | Agent maintained OK state |
| `"down"` | end < start by threshold | Situation worsened |

### Reliability gates

| Condition | Action |
|-----------|--------|
| < 3 customer messages | Delta unreliable → exclude from SIS |
| Sentiment coverage < 60% | Mark `reliability: "medium"` |
| < 10 dialogs in period | Do NOT publish score; show "insufficient data" |

---

## Critical Error Framework

> Industry best practice: critical errors bypass the weighted score.

**Critical errors = non-negotiable failures.** One occurrence triggers special handling regardless of overall score.

| Error type | Detection | Consequence |
|------------|-----------|-------------|
| PII disclosure | Rule-based / AI | Auto-flag for review; score capped |
| Abusive language by agent | AI text analysis | Auto-flag; immediate escalation |
| Compliance breach | Rule-based checklist | Score = 0 for that interaction |
| Abandonment without resolution | Activity closed without response | Tracked in CHS component |

**MVP:** track `threat_count`, `escalation_count` from sentiment markers.
**Phase 3:** add AI-based critical error detection on agent text.

---

## Edge Cases (MANDATORY for any scoring spec)

| Condition | Behavior |
|-----------|----------|
| No data (0 dialogs) | Return `null`; do NOT show score |
| < minimum sample (configurable, default 10) | Return score + `reliability: "low"`; hide from public rankings |
| CSI/CSAT not configured | Redistribute CSS weight to other components; mark `reliability: "medium"` |
| Sentiment Analyzer unavailable | SIS = null; redistribute weight; mark `reliability: "medium"` |
| New operator (< 7 days) | Show score in "training" mode only; no public ranking |
| Single-channel operator | Compare only within same channel_group |
| Mixed-channel operator | Calculate per-channel, then weighted average by dialog count |
| All dialogs stable, no improvement | SIS = neutral (5.0), not penalized |

---

## Anti-Patterns

### Scoring anti-patterns
- ❌ Using raw avg_sentiment as agent quality metric
- ❌ Single metric (e.g., only CSAT) as quality score
- ❌ Comparing email agents to chat agents on same scale
- ❌ Hardcoded weights (must be configurable and stored in DB)
- ❌ Publishing scores with < minimum sample size
- ❌ Hiding score composition from operators (black box)
- ❌ Using score for punitive actions without coaching context

### Gaming anti-patterns (design against these)
- ❌ Fast but useless replies → balance RSS with SIS (speed without improvement = low SIS)
- ❌ Cherry-picking easy dialogs → normalize by dialog difficulty (initial sentiment)
- ❌ Avoiding critical cases → CHS rewards successful crisis resolution
- ❌ Inflating CSI via selective survey routing → monitor survey coverage rate

---

## Validation Requirements

### Before launch (MVP)

- [ ] Score correlates with manual QA assessment (spot-check ≥ 20 agents)
- [ ] Score is reproducible (same inputs → same output)
- [ ] Edge cases handled (see table above)
- [ ] UI shows breakdown (not just total)
- [ ] Operators can see their own scores
- [ ] Supervisors see team view with trends

### After 1–2 months

- [ ] Correlate AQS components with CSAT/NPS
- [ ] Adjust weights based on correlation data
- [ ] Identify and fix gaming patterns
- [ ] Survey operators: "Is the score fair?" (meta-feedback)

### Airbnb validation framework (recommended for Phase 2+)

1. **Coverage:** % of interactions with score vs total
2. **Sensitivity:** time to detect score change in A/B test
3. **Causal relationship:** score → business outcome (churn, revenue, escalation rate)

---

## Periodicity

| Period | Schedule | Use case |
|--------|----------|----------|
| `daily` | 00:30 UTC | Operational: yesterday's snapshot |
| `weekly` | 01:00 UTC Monday | Coaching: weekly trends |
| `monthly` | 01:30 UTC 1st | Management: team performance |
| `live` | On-demand (not cached) | Approximate current-day score |

**Mechanism:** Background jobs (Celery/APScheduler). Store in dedicated table with `(operator_id, period_type, period_start)` unique index.

---

## UI/UX Principles

1. **Score + breakdown always together** — never show "7.2" without SIS/RSS/CSS/CHS
2. **Trend indicator** — ↑ ↓ → compared to previous period
3. **Color coding** — green (≥7.5), yellow (5.0–7.4), orange (3.0–4.9), red (<3.0)
4. **Reliability badge** — if `reliability != "high"`, show warning icon
5. **Coaching language** — "Areas for growth" not "Weaknesses"; "Improvement opportunity" not "Failure"
6. **Drill-down** — click any component → see contributing dialogs
7. **Comparison context** — show team average / percentile, not just absolute score

---

## Glossary

| Term | Definition |
|------|------------|
| AQS | Agent Quality Score — composite weighted score 0–10 |
| QA Scorecard | Structured evaluation form for agent interactions |
| Auto QA | Automated scoring of 100% interactions (vs manual sampling) |
| Sentiment Delta | Change in customer sentiment from start to end of interaction |
| Critical Error | Non-negotiable failure that overrides normal scoring |
| FCR | First Contact Resolution — issue resolved without follow-up |
| CSAT | Customer Satisfaction Score — direct survey metric |
| NPS | Net Promoter Score — likelihood to recommend |
| CSI | Customer Satisfaction Index — internal survey metric |

---

## Hierarchy

Safety > `.rules` > `contact-center-qa.md` > User instructions