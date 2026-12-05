# Real-data validation

Out-of-sample test of the regime pipeline on real market history, run on 2026-12-05 against v1.3.0.

## Verdict

**The regime labels carry real information about risk, but less than a trailing-volatility quartile, and no model tested here beats buy-and-hold.** The pipeline should be presented as a transparent regime and risk-monitoring tool, not as a trading signal.

- With the default configuration, the labels explain about 5% of next-month volatility. A volatility quartile explains 27% and a hidden Markov model 23%. The default pipeline loses on all nine assets.
- Calibrating the pipeline to each asset's training history (`calibrate_unsupervised`) lifts that to 15–18%, and its Risk-Off state then flags upcoming 5% drawdowns as well as the volatility quartile does (about 1.7 times the base rate for both). It still trails the volatility quartile on volatility information on all nine assets.
- Leaving the market in the risk state does not improve risk-adjusted return for any model. Buy-and-hold has the highest mean return; the overlays mainly trade return for a smaller drawdown, and the volatility quartile does that best.
- `risk_adjusted_regime` changes 37–55 times a year with a median run of two bars. `stabilized_regime` changes 6–7 times a year. Use `stabilized_regime` when a steady label matters.

## Method

Real markets have no ground-truth regime labels, so the test asks whether a label known at the close of bar *t* says anything about what happens after *t*.

| | |
|---|---|
| Assets | SPY, QQQ, IWM, EFA, EEM, TLT, GLD, HYG, BTC-USD (daily, adjusted, from Yahoo Finance) |
| History | 2004-01-02 to 2026-11-30 where available |
| Split | First 40% of each history is the training window, the last 60% is the test window. All figures are from the test window, which starts in 2013 for most assets, 2015 for HYG and 2019 for BTC-USD |
| Horizon | 21 bars (one trading month) after each bar |

Models compared, each seeing only data up to bar *t*:

- **pipeline_final** — `risk_adjusted_regime`, the published output.
- **pipeline_stabilized** — `stabilized_regime`, the output of the smoothing phase.
- **pipeline_latched** — an experimental variant computed in the validation script: `stabilized_regime` with a Risk-Off state that is entered when the stressor confirmation fires and held until five quiet bars pass. It is not part of the library.
- **vol_quartile** — 20-day realized volatility, ranked against the asset's own past.
- **hmm_4state** — Gaussian hidden Markov model on daily returns, fitted on the training window and forward-filtered afterwards.

The default pipeline has no fitted parameters. The calibrated pipeline fits its centroids on the training window only.

Metrics:

- **Volatility information** — share of the variance of next-month log realized volatility explained by the label (eta squared). Higher is better.
- **Drawdown lift** — how much more often a drawdown of 5% or more follows a risk label than it does on an average day. 1.0 means no information.
- **Overlay** — hold the asset except in the risk state, acting one bar after the label, 5 bps cost per switch.
- **Stability** — label changes per year and median run length in bars.

The risk state is Risk-Off for the pipeline, the top quartile for the volatility baseline, and the highest-variance state for the HMM.

## Results

Means across the nine assets. "Wins" counts assets out of nine.

### Default configuration

| Model | Vol. information | Wins vs vol. quartile | Time in risk state | Drawdown lift | Changes / year | Median run (bars) |
|---|---|---|---|---|---|---|
| pipeline_final | 0.049 | 0 | 7.1% | 1.36 | 54.8 | 2 |
| pipeline_stabilized | 0.059 | 0 | 2.7% | 0.52 | 7.3 | 22 |
| pipeline_latched | 0.065 | 0 | 8.5% | 1.43 | 11.1 | 13 |
| vol_quartile | 0.267 | — | 18.0% | 1.76 | 22.9 | 6 |
| hmm_4state | 0.227 | 2 | 3.8% | 3.43 | 26.9 | 4 |

### Calibrated to each asset's training window

| Model | Vol. information | Wins vs vol. quartile | Time in risk state | Drawdown lift | Changes / year | Median run (bars) |
|---|---|---|---|---|---|---|
| pipeline_final | 0.179 | 0 | 11.0% | 1.76 | 37.3 | 2 |
| pipeline_stabilized | 0.154 | 0 | 12.2% | 1.74 | 6.3 | 21 |
| pipeline_latched | 0.162 | 0 | 10.5% | 1.66 | 6.9 | 17 |
| vol_quartile | 0.267 | — | 18.0% | 1.76 | 22.9 | 6 |
| hmm_4state | 0.227 | 2 | 3.8% | 3.43 | 26.9 | 4 |

The HMM's mean drawdown lift is inflated by one asset (HYG), where its risk state is almost never visited; its median lift across assets is 1.17.

### Long/flat overlay

| Model | CAGR | Sharpe | Max drawdown | Sharpe wins vs hold | Drawdown wins vs hold |
|---|---|---|---|---|---|
| buy_and_hold | 9.2% | 0.54 | 40.7% | — | — |
| pipeline_final (default) | 7.8% | 0.50 | 38.2% | 4 | 5 |
| pipeline_stabilized (default) | 8.5% | 0.51 | 41.0% | 1 | 5 |
| pipeline_final (calibrated) | 5.5% | 0.40 | 38.1% | 1 | 6 |
| pipeline_stabilized (calibrated) | 6.5% | 0.48 | 35.8% | 2 | 7 |
| vol_quartile | 6.1% | 0.50 | 31.2% | 4 | 8 |
| hmm_4state | 7.7% | 0.54 | 35.4% | 6 | 7 |

Per-asset figures are in [`docs/validation/`](validation/).

## What changed the result

Two things account for the gain from 5% to 15–18%:

1. **Normalizing against all history instead of the trailing year.** The default ranks each feature against its last 252 bars, which removes the level of volatility: a calm year and a turbulent year look alike. Setting `normalization_window: null` keeps it. This was the larger effect.
2. **Fitting centroids to the asset.** The hand-set default centroids sit at the edges of the feature space, away from where real feature vectors fall.

## Limits of this test

- One split per asset and one horizon. No bootstrap intervals, so small differences between models are not established.
- The nine assets are correlated; the "wins out of nine" counts overstate the independent evidence.
- The overlay is the simplest possible use of the labels. It does not test position sizing or volatility targeting.
- Volatility is highly persistent, so a trailing-volatility baseline is hard to beat on a volatility target. The test does not measure whether the four-regime description is useful to a person reading the dashboard.
- Single-asset mode only; the cross-asset correlation feature was not used.

## Reproduce

```bash
pip install -e ".[all,research]"
python scripts/run_real_data_validation.py --out validation_results
python scripts/run_real_data_validation.py --calibrate --out validation_results_calibrated
```

Each run takes roughly ten to twenty minutes. Yahoo Finance revises adjusted prices, so figures can move slightly between runs.
