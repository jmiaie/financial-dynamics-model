# Real-data validation

Out-of-sample test of the regime pipeline on real market history, run on 2026-12-05 against v2.0.0.

## Verdict

**The Risk-Off label behaves as its name says and is much steadier than a volatility rule, but its drawdown warning did not confirm on unseen assets, and no model tested here beats buy-and-hold.** Present the pipeline as a transparent risk-monitoring tool, not as a trading signal or a four-way market classifier.

- **Re-test on unseen assets (2026-12-06): not confirmed.** The 1.7× drawdown figure below is a development-sample result. On 20 ETFs not used to build the defaults, scored from 2019-08-06 under a frozen protocol, the effect was +6.6 percentage points (95% interval −2.4 to +14.5; minimum detectable effect 12), against about +10 on the development assets. It neither confirms nor rules out the warning, and since 2022 it is about zero. See [`research/validation_v2/REPORT.md`](../research/validation_v2/REPORT.md).
- **2.0 defaults against 1.x defaults.** Volatility information rose from 5% to 15%, drawdown lift from 1.4 to 1.7, and label changes fell from 55 a year to under 8.
- **Against the baselines.** A trailing-volatility quartile still explains more of next-month volatility (27%) on all nine assets. On drawdown warning the two are level (median lift 1.7 for both), and the pipeline's label changes a third as often.
- **Per-asset calibration** (`calibrate_unsupervised`) adds about one point over the pooled defaults. The defaults are enough for most uses.
- **Cross-asset references** (VIX and HYG) add a little: volatility information 15.6% to 17.0% and drawdown lift 1.61 to 1.74 on the seven assets tested.
- **No trading edge.** Leaving the market in the risk state lowers return and risk-adjusted return for every model on average. Buy-and-hold has the highest mean return.
- **Regime names.** Checked per asset (table below): Risk-Off separates from the rest on every asset; Volatile Trend and Chop do not. In practice the label is "Risk-Off or not", and 2.0 exposes that directly as the `risk_state` output column.
- **Synthetic benchmark.** With the 2.0 defaults the pipeline scores about 27% on the labelled synthetic series, which is chance for four classes. The real-data clusters do not correspond to the synthetic generator's regime definitions, and a 240-bar series is too short for full-history normalization. The synthetic benchmark no longer measures what the defaults are built for.

## Method

Real markets have no ground-truth regime labels, so the test asks whether a label known at the close of bar *t* says anything about what happens after *t*.

| | |
|---|---|
| Assets | SPY, QQQ, IWM, EFA, EEM, TLT, GLD, HYG, BTC-USD (daily, adjusted, from Yahoo Finance) |
| History | 2004-01-02 to 2026-11-30 where available |
| Split | First 40% of each history is the training window, the last 60% is the test window. All figures are from the test window, which starts in 2013 for most assets, 2015 for HYG and 2019 for BTC-USD |
| Horizon | 21 bars (one trading month) after each bar |

Models compared, each seeing only data up to bar *t*:

- **pipeline_final** — `risk_adjusted_regime`, the published output. From 2.0 this is the stabilized regime with a Risk-Off state that is entered when the stressor confirmation fires and held until five quiet bars pass.
- **pipeline_stabilized** — `stabilized_regime`, the output of the smoothing phase.
- **vol_quartile** — 20-day realized volatility, ranked against the asset's own past.
- **hmm_4state** — Gaussian hidden Markov model on daily returns, fitted on the training window and forward-filtered afterwards.

The 2.0 default centroids were fitted, without labels, on the pooled training windows of these nine assets, so the test windows are unseen. The calibrated pipeline fits its centroids on each asset's own training window. The 1.x default had no fitted parameters.

Metrics:

- **Volatility information** — share of the variance of next-month log realized volatility explained by the label (eta squared). Higher is better.
- **Drawdown lift** — how much more often a drawdown of 5% or more follows a risk label than it does on an average day. 1.0 means no information.
- **Overlay** — hold the asset except in the risk state, acting one bar after the label, 5 bps cost per switch.
- **Stability** — label changes per year and median run length in bars.

The risk state is Risk-Off for the pipeline, the top quartile for the volatility baseline, and the highest-variance state for the HMM.

## Results

Means across the nine assets. "Wins" counts assets out of nine.

### Labels as risk information

| Model | Vol. information | Wins vs vol. quartile | Time in risk state | Drawdown lift (mean / median) | Changes / year | Median run (bars) |
|---|---|---|---|---|---|---|
| pipeline_final, 2.0 default | 0.151 | 0 | 10.1% | 1.72 / 1.73 | 7.6 | 15 |
| pipeline_stabilized, 2.0 default | 0.143 | 0 | 11.9% | 1.79 / 1.69 | 6.2 | 21 |
| pipeline_final, 2.0 calibrated per asset | 0.162 | 0 | 10.5% | 1.66 | 6.9 | 17 |
| pipeline_final, 1.x default | 0.049 | 0 | 7.1% | 1.36 | 54.8 | 2 |
| vol_quartile | 0.267 | — | 18.0% | 1.76 / 1.69 | 22.9 | 6 |
| hmm_4state | 0.227 | 2 | 3.8% | 3.43 / 1.17 | 26.9 | 4 |

The HMM's mean drawdown lift is inflated by one asset (HYG), where its risk state is almost never visited.

### Long/flat overlay

| Model | CAGR | Sharpe | Max drawdown | Sharpe wins vs hold | Drawdown wins vs hold |
|---|---|---|---|---|---|
| buy_and_hold | 9.2% | 0.54 | 40.7% | — | — |
| pipeline_final, 2.0 default | 6.5% | 0.48 | 37.1% | 2 | 7 |
| pipeline_stabilized, 2.0 default | 6.3% | 0.46 | 37.8% | 1 | 4 |
| pipeline_final, 1.x default | 7.8% | 0.50 | 38.2% | 4 | 5 |
| vol_quartile | 6.1% | 0.50 | 31.2% | 4 | 8 |
| hmm_4state | 7.7% | 0.54 | 35.4% | 6 | 7 |

### Cross-asset references

Seven assets (SPY, QQQ, IWM, EFA, EEM, TLT, GLD), 2.0 defaults, with and without ^VIX and HYG as reference assets.

| | Vol. information | Drawdown lift | Changes / year |
|---|---|---|---|
| pipeline_final, no references | 0.156 | 1.61 | 7.8 |
| pipeline_final, with ^VIX and HYG | 0.170 | 1.74 | 8.1 |
| vol_quartile | 0.262 | 1.52 | 24.1 |

### What each regime looks like (all nine assets, test window, 2.0 defaults)

Means across the nine assets; per-asset rows are in [`validation/v2_regime_profile.csv`](validation/v2_regime_profile.csv). Reproduce with `python scripts/run_regime_profile.py`.

| Regime | Share of days | Trailing 20-day vol. | Trailing 60-day return | Next-month vol. | 5% drawdown within a month |
|---|---|---|---|---|---|
| Calm Trend | 76.6% | 16.5% | +4.0% | 17.6% | 19.9% |
| Volatile Trend | 12.8% | 16.2% | +4.3% | 15.9% | 15.3% |
| Chop | 0.6% | 28.8% | +3.6% | 25.4% | 20.6% |
| Risk-Off | 10.1% | 37.2% | −6.8% | 28.1% | 29.3% |

- **Risk-Off** has the highest trailing volatility on all nine assets, a negative 60-day return on eight, and next-month volatility above Calm Trend on all nine. A 5% drawdown follows within a month more often than after Calm Trend on seven of nine.
- **Volatile Trend** has higher trailing volatility than Calm Trend on only four of nine assets, by at most 8%. Its next-month volatility and drawdown frequency are lower.
- **Chop** is selected on at most 1.4% of days on any asset, so its statistics rest on a handful of days.

Per-asset figures for every run are in [`docs/validation/`](validation/) (`v1_*` for the 1.x defaults, `v2_*` for 2.0).

## What changed the result

Three changes account for the move from 1.x to 2.0:

1. **Normalizing against all history instead of the trailing year.** The 1.x default ranked each feature against its last 252 bars, which removes the level of volatility: a calm year and a turbulent year look alike. This was the largest effect on volatility information.
2. **Centroids fitted to real data.** The hand-set 1.x centroids sat at the edges of the feature space, away from where real feature vectors fall.
3. **A final label that respects the smoothing.** The 1.x risk phase re-derived the label from per-bar probabilities, discarding the stabilization phase. The 2.0 label is the stabilized regime with a confirmed, held Risk-Off.

## Limits of this test

- One split per asset and one horizon. No bootstrap intervals, so small differences between models are not established.
- The nine assets are correlated; the "wins out of nine" counts overstate the independent evidence.
- The overlay is the simplest possible use of the labels. It does not test position sizing or volatility targeting.
- Volatility is highly persistent, so a trailing-volatility baseline is hard to beat on a volatility target. The test does not measure whether the four-regime description is useful to a person reading the dashboard.
- The pooled default centroids were fitted on the same nine assets they are tested on (earlier years only). Performance on unrelated assets is untested.
- The regime profile is descriptive. It shows what the labels coincide with, not that they predict it.
- **History length matters.** Features are normalized against all history seen, so short histories give unstable labels. On SPY, the labels for the last year agree with the 10-year-history labels 49% of the time when only one year is supplied, 96% from two years and 100% from five. `run()` warns below 504 bars; supply at least two years of daily data, ideally five or more.

## Reproduce

```bash
pip install -e ".[all,research]"
python scripts/run_real_data_validation.py --out validation_results
python scripts/run_real_data_validation.py --calibrate --out validation_results_calibrated
python scripts/run_regime_profile.py --out validation_results_profile
python scripts/run_real_data_validation.py --references ^VIX HYG --symbols SPY QQQ IWM EFA EEM TLT GLD --out validation_results_refs
```

To reproduce the 1.x figures, set `features.normalization_window: 252`, `risk.label_mode: overlay` and the 1.x centroids listed in the changelog.

Each run takes roughly ten minutes. Yahoo Finance revises adjusted prices, so figures can move slightly between runs.
