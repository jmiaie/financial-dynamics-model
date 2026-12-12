# Do the 2.0 Risk-Off labels warn of drawdowns on assets never used to build them? — frozen protocol

Status: **frozen before any result was computed.** The commit that adds this file, the code in
this directory, `configs/experiments/fdm_validation_v2.yaml` and `tests/test_validation_v2.py` is
the design freeze; its push time is the freeze time. The price files of the 20 assets named below
had not been requested or opened by anyone working on this design when it was frozen. Any later
change is recorded under *Amendments*, dated, with its reason.

Scope: new files only (`research/validation_v2/`, `research/forecast_ledger_v2/`,
`configs/experiments/fdm_validation_v2.yaml`, the two new test files, the new workflow and
`results/validation_v2/`). The 1.x study, its frozen configuration, its results and the existing
forecast ledger are untouched; they run on `PipelineConfig.legacy_v1()`.

## 1. Question

`docs/VALIDATION.md` reports that, on nine assets, a 5% drawdown within a month followed the
2.0 Risk-Off label about 1.7 times as often as it followed an average day. That result was found
on the same assets, and over the same dates, that were used to choose the 2.0 defaults. This study
asks whether it holds on assets that played no part in choosing them.

**Primary question.** On 20 assets not used to build the 2.0 defaults, is a drawdown of more than 5%
within the next 21 sessions more frequent after days labelled Risk-Off than after other days?

## 2. Classification

**DEVELOPMENT DATA (fully inspected).** SPY, QQQ, IWM, EFA, EEM, TLT, GLD, HYG and BTC-USD, every
date from the start of each history to 2026-11-30. These were used to choose full-history
normalization, to fit the default centroids (without labels, on the first 40% of each history,
pooled), to choose the held Risk-Off label, and to report results. Nothing in them is a holdout, and
the 2.0 defaults must not be tuned against them again.

**CONFIRMATORY DATA, part A (unseen assets, historical dates).** The 20 assets in section 3, from
2019-08-06. No price from them has been opened. The primary claim itself was suggested by the
development results, so this is a confirmation of a finding, not an independent discovery.

**CONFIRMATORY DATA, part B (prospective).** Weekly forecasts written down before the outcome
exists, under `research/forecast_ledger_v2/PROTOCOL.md`.

**What part A can and cannot show.** The unseen assets share market-wide shocks (2020, 2022) with
the development assets, so a result in part A is evidence about *other assets*, not about *other
times*. Part B exists for time.

## 3. Data

- 20 US-listed ETFs, daily, adjusted, from Yahoo Finance via
  `scripts/acquire_yf_fd_etfs_daily.py` (`--start 2004-01-01`, end = the acquisition date plus one
  day): sector SPDRs XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY; other equity DIA, MDY, EWJ, EWG,
  EWZ; rates, credit and real assets LQD, IEF, TIP, VNQ; commodities SLV, DBC.
- The list was fixed by the author from general knowledge of liquid ETFs with histories reaching
  back before 2007, before any of their data was seen. **No substitution.** An asset whose file is
  missing or unusable, or that has fewer than 504 bars before 2019-08-06, is reported as excluded
  and the study continues without it.
- The files are acquired once, after the freeze. The results record the sha256 of every file and
  the first and last date of each. Yahoo restates adjusted prices, so a later acquisition will not
  hash-match.

## 4. Model and labels

- **Configuration.** The 2.0 defaults, as written out in `configs/experiments/fdm_validation_v2.yaml`
  (`model.pipeline_config`). The runner builds the configuration from that file, not from whatever
  the package defaults later become. Single-asset mode: no reference assets.
- **Label.** `risk_adjusted_regime` from `FinancialDynamicsPipeline`, run once over each asset's
  whole history, so features are normalized against all history up to each day. A day is
  **Risk-Off** if the label is `RISK_OFF`.
- **Comparator.** `vol_bucket`: the trailing 20-day volatility quartile of
  `vol_benchmark.causal_volatility_bucket`. A day is **top-quartile** if the bucket is `VOL_Q4`.
- **Outcome.** For day t, the event is 1 if any of the next 21 closes is below 0.95 times the close
  at t, and 0 otherwise. The comparison is on prices and strict, so a fall of exactly 5% is not an
  event. Days with fewer than 21 later closes have no outcome and are not scored.

## 5. Evaluation

- **Window.** From 2019-08-06 to the last date in the data, on the dates present for every
  included asset. The start is later than every day used to fit the default centroids.
- **Rate difference.** For each asset, P(event | flag) − P(event | not flag). Reported only if both
  groups have at least 20 scored days; otherwise the asset is excluded from that statistic and
  listed.
- **Pooling.** The mean of the per-asset rate differences, so each asset has the same weight.
- **Interval.** Moving-block bootstrap over dates, blocks of 63 sessions, 5,000 resamples, seed 0.
  Days are resampled together across assets, which preserves their dependence. Two-sided 95%
  percentile interval.
- **Minimum detectable effect.** 2.8 × the bootstrap standard error, reported with every interval.

## 6. Preconditions

**P1 (causality).** For each asset, the labels from running the pipeline on the first 1,500 rows
(or half the rows, if fewer) must equal the first rows of the full run. If any label differs, the
labels are not causal and the study stops at that finding.

## 7. Decision rule (primary)

Pooled over included assets, rate difference for the Risk-Off flag, two-sided 95% interval:

| Outcome | Reading |
|---|---|
| lower bound > 0 and estimate ≥ 0.03 | **Confirmed.** Risk-Off is followed by drawdowns more often on unseen assets. |
| lower bound > 0 and estimate < 0.03 | **Confirmed, small.** Detectable but under three percentage points. |
| interval contains 0 | **Not confirmed.** Reported with the minimum detectable effect. |
| upper bound < 0 | **Contradicted.** Risk-Off is followed by drawdowns less often. |

There is exactly one primary test. Everything below is secondary and is reported without a claim of
significance.

**Secondary results (pre-specified):**

- S1. The same rate difference for the top-quartile volatility flag, and the paired difference
  `fdm − volatility` (mean over assets, same bootstrap).
- S2. Volatility information: for each asset, the share of the variance of the log standard
  deviation of the next 21 returns explained by the four-way label (`fdm`) and by the four-way
  volatility bucket, and the number of assets where the volatility bucket explains more, with an
  exact two-sided sign test. **Expectation, stated now:** the volatility bucket explains more.
- S3. Label stability: label changes per year of the two-state flags, the median across assets, and
  the number of assets where `fdm` changes less often. **Expectation:** `fdm` changes less often.
- S4. Overlay: Sharpe ratio of holding the asset except on Risk-Off days (acting one bar after the
  label, 5 bps per switch) against buy-and-hold. **No edge is claimed.** An edge is claimed only if
  the overlay's Sharpe is higher on at least 75% of included assets. **Expectation:** it is not.
- S5. Each asset's own numbers, in `results/validation_v2/validation_v2.json`.

**Interpretation rules, fixed now.**

- I1. "Not confirmed" is reported with the minimum detectable effect. It is not reported as "the
  labels carry no information".
- I2. A detectable effect under 0.03 is called small, not confirmed.
- I3. A result is a statement about drawdowns within a month on about 20 liquid US-listed ETFs. It
  is not a statement about returns, trading value, other assets or other periods.
- I4. S2 or S3 going against the stated expectation is reported as such and does not change the
  primary outcome.
- I5. The development estimate (about +0.10 for the rate difference, from `docs/VALIDATION.md`) is
  context. It is not a threshold, and a smaller confirmed effect is still confirmed.

## 8. Sensitivity (secondary, pre-specified)

The primary statistic is recomputed (a) with the window starting 2022-01-01, and (b) with the event
threshold at 3% and at 8%. If the primary outcome differs from the main analysis in any of these,
the report gives all of them and treats the result as not robust.

## 9. Outputs

- `results/validation_v2/validation_v2.json`: every number in the report, with the code commit,
  the config hash and the input hashes.
- `research/validation_v2/REPORT.md`: the outcome under section 7, the secondary results, the
  precondition check, the exclusions and limits.

## 10. Prospective track

Part B is `research/forecast_ledger_v2/`: the same 20 assets, the same label and comparator,
written weekly and timestamped, scored once on 2027-12-31 with the statistic of section 5. It
becomes binding when merged to `main`.

## Amendments

None.
