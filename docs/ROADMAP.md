# Roadmap

Tracked plan for the Financial Dynamics Model. Update the status column and the checkboxes as work lands; each sprint ends with a rerun of `scripts/run_real_data_validation.py` so progress is measured, not asserted.

**Positioning:** a transparent regime and risk-monitoring tool. The validation ([VALIDATION.md](VALIDATION.md)) shows the labels carry risk information but no trading edge, so nothing on this roadmap sells signals or implies returns.

**Status key:** ✅ done · 🔄 in progress · ⏳ planned · ❓ decision needed

## Scoreboard

The numbers every sprint is judged against. Out-of-sample means across nine assets.

| Metric | 1.2 default | 2.0 default | Baseline to beat (vol. quartile) | Target |
|---|---|---|---|---|
| Next-month volatility explained | 5% | 15% | 27% | ≥ 27% |
| Drawdown warning lift | 1.4 | 1.7 (development); not confirmed on unseen assets | 1.8 | ≥ 2.0 |
| Label changes per year | 55 | 8 ✅ | 23 | ≤ 12 |

## Phase 1 — Trustworthy core ✅

Goal: the library is correct, honest about what it can do, and usable on real data out of the box.

| Sprint | Item | Status |
|---|---|---|
| 1.1 Audit | Fix import, forecast, signal-index, persistence, alignment and dashboard-state bugs (v1.2.1) | ✅ |
| 1.1 Audit | README states validation status; not-investment-advice notice | ✅ |
| 1.2 Validation | Real-data validation script with volatility and HMM baselines | ✅ |
| 1.2 Validation | Published report and per-asset results | ✅ |
| 1.3 Defaults (v2.0) | Full-history normalization by default, constant memory | ✅ |
| 1.3 Defaults (v2.0) | Default centroids fitted on pooled real history | ✅ |
| 1.3 Defaults (v2.0) | Final label follows the stabilized regime with a held Risk-Off | ✅ |
| 1.3 Defaults (v2.0) | Label-free per-asset calibration (`calibrate_unsupervised`) | ✅ |
| 1.3 Defaults (v2.0) | Dashboard off the deprecated Streamlit width option | ✅ |
| 1.3 Defaults (v2.0) | Retire the in-sample 80.6% synthetic figure from the English README | ✅ |

## Phase 2 — Close the gap to the baseline ⏳

Goal: match or beat a trailing-volatility quartile on the scoreboard. If Sprint 2.3 ends without that, stop model work and move to Phase 3 with the model positioned as descriptive.

### Sprint 2.1 — Cross-asset information

- [x] Test VIX and credit (HYG) as reference assets in the validation script — small gain (volatility information 15.6% to 17.0%, drawdown lift 1.61 to 1.74)
- [ ] Replace the correlation-stress feature with direct reference levels (VIX percentile, credit-spread proxy) and rerun
- [ ] Decide: keep, replace or drop the cross-asset feature based on the scoreboard

### Sprint 2.2 — Features that carry the level

- [ ] Add a volatility-level feature on a longer horizon (60-day) alongside the 20-day one
- [ ] Make trend signed, so a calm downtrend is not labelled Calm Trend
- [ ] Ablation: score the pipeline with each feature removed, and drop any that add nothing
- [ ] Refit pooled default centroids after the feature changes

### Sprint 2.3 — Statistical rigour

- [x] Re-register the validation on the 2.0 defaults: frozen protocol on 20 unseen assets (`research/validation_v2/`) and a prospective weekly ledger (`research/forecast_ledger_v2/`)
- [x] Report the unseen-asset result: **not confirmed** (+6.6 points, 95% interval −2.4 to +14.5; `research/validation_v2/REPORT.md`)
- [ ] Prospective scoring on 2027-12-31
- [ ] Walk-forward splits instead of one split per asset
- [ ] Block-bootstrap confidence intervals on every scoreboard metric
- [ ] Wider universe (sector ETFs, FX, rates) to reduce the correlation between test assets
- [ ] Go / no-go review against the scoreboard targets

### Sprint 2.4 — Regime semantics

- [x] First check on SPY: Risk-Off behaves as named; Volatile Trend has the lowest volatility and Chop is almost never selected
- [x] Repeat the check per asset and publish the table (`docs/validation/v2_regime_profile.csv`): Risk-Off separates on every asset; Volatile Trend and Chop do not
- [x] Dashboard leads with Risk-Off / not, shades only Risk-Off periods, and keeps the four-way analysis in a labelled experimental section (`risk_status` helpers in the library)
- [x] Present the output as Risk-Off / not: `risk_state` output column, risk-first dashboard and CLI, Risk-Off-only alerts
- [ ] Decide whether to merge Volatile Trend and Chop inside the library (breaking change to the `Regime` enum, transition matrix and charts)
- [ ] Make labels stable on short histories (the label depends on how much history is supplied; see VALIDATION.md)
- [ ] Replace or retire the synthetic labelled benchmark, on which the 2.0 defaults score at chance
- [ ] Transition matrix learned from the final label rather than the raw per-bar label

## Phase 3 — Product ⏳

Goal: something a risk-conscious investor, advisor or small fund would use weekly. Starts once Phase 2 reaches its go / no-go.

### Sprint 3.1 — Dashboard as a risk monitor

- [ ] Watchlist view: current regime, days in regime and Risk-Off status for many tickers at once
- [ ] Per-asset calibration from the dashboard, with the calibration date shown
- [ ] Plain-language regime summary and the validation caveats in the UI
- [ ] Cached data layer so the demo does not depend on Yahoo Finance rate limits

### Sprint 3.2 — Alerts and API

- [ ] Email or webhook alert on Risk-Off entry and exit
- [ ] Small REST API: regime, probabilities and history for a ticker
- [ ] Scheduled daily run with persisted pipeline state

### Sprint 3.3 — Distribution

- [ ] Publish v2 to PyPI
- [ ] Documentation site with the validation report as the centrepiece
- [ ] Bring the five translated READMEs in line with the English one

## Phase 4 — Commercial test ⏳

Goal: find out whether anyone will pay, before building more.

- [ ] Ten conversations with target users (independent advisors, small funds, active individual investors) using the dashboard as the demo
- [ ] Pricing test: hosted monitoring and alerts as a subscription; the library stays free
- [ ] Legal review of wording and disclaimers before any paid launch
- [ ] Decide: continue as product, open-source toolkit with paid calibration and support, or research portfolio piece

## Decisions needed

| Decision | Context | Owner |
|---|---|---|
| ❓ Merge Volatile Trend and Chop inside the library | The validation shows they do not separate on real data. Merging changes the `Regime` enum, the transition matrix and the charts, so it is a breaking change | Maintainers |

## Log

| Date | Release | What changed |
|---|---|---|
| 2026-12-04 | 1.2.1 | Audit fixes |
| 2026-12-05 | 1.3.0 | Real-data validation, label-free calibration, full-history normalization option |
| 2026-12-05 | 2.0.0 | New defaults: full-history normalization, pooled centroids, held Risk-Off label; Apache-2.0; `legacy_v1()` |
