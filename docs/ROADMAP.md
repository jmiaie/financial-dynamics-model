# Roadmap

Tracked plan for the Financial Dynamics Model. Update the status column and the checkboxes as work
lands. Last revised 2026-12-08, after the unseen-asset re-test.

**Positioning.** A transparent research and risk-monitoring toolkit with a public validation
record. It is not a trading signal: the evidence ([VALIDATION.md](VALIDATION.md),
[`research/validation_v2/REPORT.md`](../research/validation_v2/REPORT.md)) shows a steadier label
than a volatility rule, an unconfirmed drawdown warning, and no trading edge. Nothing on this
roadmap sells signals or implies returns.

**Status key:** ✅ done · 🔄 in progress · ⏳ planned · ⏸ on hold · ❓ decision needed

## Operating rules until the ledger is scored

1. **Model freeze.** The 2.0 defaults, the Risk-Off label and the features do not change before
   the prospective scoring on 2027-12-31. A change made in response to the validation results
   would spend the confirmatory data.
2. **New model ideas go through a new pre-registration.** Frozen protocol first, fresh unseen data
   second, as in `research/validation_v2/`.
3. **No performance claims.** Public wording quotes the validation record, with its limits.
4. **No paid product build before the commercial test (M4) says there is demand.**

## Scoreboard

| Measure | Development assets (9) | Unseen assets (20) | Target |
|---|---|---|---|
| Label changes per year (Risk-Off flag) | 8 | 2, lower than a volatility rule on 20 of 20 | ≤ 12 ✅ |
| Drawdown warning (Risk-Off minus other days) | about +10 points | +6.6 (95% interval −2.4 to +14.5): not confirmed | Confirmed prospectively |
| Next-month volatility explained | 15%, against 27% for a volatility rule | 20%, against 25% | Match the volatility rule |
| Trading edge | None | None (7 of 20 assets) | Not a goal |

## Milestone schedule

| # | Milestone | Target date | Owner | Status |
|---|---|---|---|---|
| M1 | Release 2.0.0: merge `claude/port-2.0`, confirm the PyPI trusted publisher, publish the `v2.0.0` GitHub release | 2026-12-15 | Maintainer | ⏳ |
| M2 | First prospective ledger entry written and verified (`research/forecast_ledger_v2/entries/`) | First Saturday after M1 | Automated; maintainer checks | ⏳ |
| M3 | Positioning pass: one native-speaker read of each translated README; hosted dashboard shows the 2.0 wording | 2027-01-15 | Maintainer | ⏳ |
| M4 | Commercial test: ten conversations with advisors, small funds or active investors, using the dashboard as the demo | 2027-02-28 | Maintainer | ⏳ |
| M5 | Go / no-go on any paid offering, from M4 notes | 2027-03-15 | Maintainer | ❓ |
| M6 | Ledger health check: entries present for each week, chain verifies, timestamps upgrade | 2027-03-31, then quarterly | Maintainer | ⏳ |
| M7 | Interim counts (no estimate, no decision) | 2027-06-30 | Automated (`forecast-ledger-v2-score.yml`) | ⏳ |
| M8 | Decide whether to pre-register a next model study, and freeze its protocol if so | 2027-07-31 | Maintainer | ❓ |
| M9 | Prospective scoring, once | 2027-12-31 | Automated | ⏳ |
| M10 | Scoring report and decision: keep, change or retire the Risk-Off claim | 2028-01-31 | Maintainer | ⏳ |
| M11 | Fallback scoring, only if M9 reports an insufficient sample | 2028-12-31 | Automated | ⏳ |

## Phase 1 — Trustworthy core ✅ (2026-12)

- [x] Audit fixes: import, forecast, signal indexing, persistence, alignment, dashboard state
- [x] Real-data validation with volatility and hidden-Markov baselines; in-sample 80.6% figure retired
- [x] 2.0 defaults: full-history normalization, centroids fitted to real data, held Risk-Off label
- [x] `PipelineConfig.legacy_v1()` so the frozen 1.x study and ledger do not move
- [x] Risk-first output: `risk_state`, `risk_status`, Risk-Off-only alerts, dashboard and CLI
- [x] Short-history warning; five-year default in the dashboard and CLI
- [x] Apache-2.0 alignment across both repositories

## Phase 2 — Honest record ✅ / 🔄 (2026-12 to 2027-12)

- [x] Pre-registration frozen before any unseen price was opened (`research/validation_v2/PROTOCOL.md`)
- [x] Unseen-asset result reported: **not confirmed** (`research/validation_v2/REPORT.md`)
- [x] Every document that quoted the drawdown figure as validated corrected
- [x] Prospective ledger registered (`research/forecast_ledger_v2/PROTOCOL.md`), with scheduled scoring
- [ ] M2: first ledger entry
- [ ] M6: quarterly ledger health checks
- [ ] M7: interim counts
- [ ] M9, M10: scoring and report

## Phase 3 — Release and positioning 🔄 (2026-12 to 2027-01)

- [ ] M1: 2.0.0 on PyPI
- [ ] Hosted dashboard redeployed from `main` and checked
- [ ] M3: translations reviewed by native speakers
- [ ] Short write-up of the validation story (what was claimed, what was tested, what held) for the project page

## Phase 4 — Commercial test ⏳ (2027-01 to 2027-03)

Goal: find out whether anyone would pay for monitoring and reporting, before building anything.

- [ ] Interview guide: what they monitor today, what a regime or risk view would replace, what they would pay
- [ ] M4: ten conversations, notes kept
- [ ] M5: go / no-go. Go means a paid pilot of hosted monitoring and alerts; the library stays free. No-go means the project continues as open research and a portfolio piece
- [ ] Legal review of wording before any paid offer

## Phase 5 — Next model study ⏸ (not before 2027-07)

On hold under operating rule 1. Candidates, each needing its own frozen protocol and unseen data:

- A direct volatility-level feature alongside the five existing ones
- Merging Volatile Trend and Chop into one state, or a two-state model
- Signed trend, so a calm downtrend is not labelled Calm Trend
- Labels that are stable on short histories
- Cross-asset references (VIX, credit) as direct inputs

Product features that do not touch the model are allowed at any time if M5 is a go: watchlist view,
email or webhook alerts on Risk-Off entry and exit, a small REST API, a cached data layer.

## Decisions needed

| Decision | When | Owner |
|---|---|---|
| ❓ Paid pilot or not (M5) | 2027-03-15 | Maintainer |
| ❓ Pre-register a next model study (M8) | 2027-07-31 | Maintainer |
| ❓ Keep, change or retire the Risk-Off claim (M10) | 2028-01-31 | Maintainer |

## Log

| Date | Event |
|---|---|
| 2026-12-04 | 1.2.1 (internal): audit fixes |
| 2026-12-05 | 1.3.0 (internal): real-data validation, label-free calibration |
| 2026-12-05 | 2.0.0 prepared: new defaults, risk-first output, Apache-2.0, `legacy_v1()` |
| 2026-12-05 | Pre-registration frozen at commit `9299172` |
| 2026-12-06 | Unseen-asset result: not confirmed |
| 2026-12-08 | Roadmap revised: model freeze, milestone schedule, scheduled scoring automated |
