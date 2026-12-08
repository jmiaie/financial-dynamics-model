<div align="center">

# Financial Dynamics Model

### Bayesian System-Dynamics Pipeline for Market Regime Classification

[![PyPI version](https://img.shields.io/pypi/v/financial-dynamics?color=0d7377&style=flat-square)](https://pypi.org/project/financial-dynamics/)
[![Python](https://img.shields.io/pypi/pyversions/financial-dynamics?style=flat-square)](https://pypi.org/project/financial-dynamics/)
[![CI](https://img.shields.io/github/actions/workflow/status/jmiaie/financial-dynamics-model/ci.yml?style=flat-square&label=CI)](https://github.com/jmiaie/financial-dynamics-model/actions)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-0d7377.svg?style=flat-square)](LICENSE)
[![Downloads](https://img.shields.io/pypi/dm/financial-dynamics?color=0d7377&style=flat-square)](https://pypi.org/project/financial-dynamics/)
[![mypy](https://img.shields.io/badge/type%20checked-mypy-0d7377?style=flat-square)](https://mypy-lang.org/)
[![Streamlit](https://img.shields.io/badge/demo-live-0d7377?style=flat-square&logo=streamlit)](https://financial-dynamics-model.streamlit.app)

**Transforms raw OHLCV data into explainable market-regime probabilities for research and risk analysis.**

<sub>The pre-registered [historical regime study](publication/historical-regime-study/TECHNICAL-PAPER.md) (SPY 2015–2025, single-run 2025 holdout) reports descriptive regime differences and <strong>no evidence of a predictive or trading edge</strong>.</sub>

[Live Demo](https://financial-dynamics-model.streamlit.app) (or run locally: `streamlit run app.py`) &nbsp;|&nbsp; [Documentation](#documentation) &nbsp;|&nbsp; [Install](#installation) &nbsp;|&nbsp; [API Reference](#python-api)

**[English](README.md)** &nbsp;|&nbsp; [中文](docs/README_zh.md) &nbsp;|&nbsp; [日本語](docs/README_ja.md) &nbsp;|&nbsp; [한국어](docs/README_ko.md) &nbsp;|&nbsp; [Español](docs/README_es.md) &nbsp;|&nbsp; [Português](docs/README_pt.md)

<sub>Translations may be out of date; the English README is authoritative.</sub>

---

<table>
<tr>
<td align="center"><strong>Chronology-Safe</strong><br><sub>Validation</sub></td>
<td align="center"><strong>500</strong><br><sub>Tests</sub></td>
<td align="center"><strong>5</strong><br><sub>Pipeline Phases</sub></td>
<td align="center"><strong>4</strong><br><sub>Market Regimes</sub></td>
<td align="center"><strong>12</strong><br><sub>3D Viz Layers</sub></td>
</tr>
</table>

</div>

---

## Findings

Historical regime study (details: [technical paper](publication/historical-regime-study/TECHNICAL-PAPER.md),
[full report](research/historical-market-regime-study.md), artifacts in [`results/historical_regimes/`](results/historical_regimes/)).
Pre-registered, frozen configuration (the 1.x defaults, now `PipelineConfig.legacy_v1()`); SPY daily data over development/formation (2015–2023),
validation (2024), and a single-run 2025 holdout, against four simple benchmarks. This is a study of
subsequent **risk characteristics** by regime, **not** a forecasting or trading-alpha claim.

- **Persistence:** the pipeline's regime self-transition rate sits between the sticky simple
  benchmarks (persistence, volatility-bucket) and a noisy Gaussian-mixture baseline in 2024 and 2025;
  in development (no persistence model) the ordering holds versus volatility-bucket (0.923, FDM 0.736, GMM 0.365). This does not isolate the
  effect of the stabilization mechanism, since GMM is not an ablation of FDM.
- **2025 holdout (negative result):** the pipeline's mean 1-day forward return was −0.000293, the
  only negative model/period cell in the primary results. `CALM_TREND` was never selected in 2025.
- **Robustness (secondary, separate non-bit-identical dataset):** QQQ and IWM 2025 1-day means are
  also negative (−0.000439, −0.000528); TLT and GLD are positive (+0.001272, +0.002259).
- **Null result on significance:** QQQ's 2025 `RISK_OFF` mean 1-day return (n=29, −0.0043) has 90%
  block-bootstrap intervals that include zero (moving-block [−0.0100, +0.0014], stationary
  [−0.0096, +0.0011]). The study does not claim statistical significance.
- **Follow-up test against a volatility bucket (2026-11-14):** as a forecaster of next-day variance,
  the regime labels are worse than a simple quartile of trailing 20-day volatility (pooled five-ETF
  QLIKE difference +0.173, p = 0.012) and only slightly better than using no labels. Pre-specified
  comparison on previously inspected data; see the
  [report](research/vol_benchmark/REPORT.md) and [protocol](research/vol_benchmark/PROTOCOL.md).

Reproduce the tables/figures and check every cited hash offline in the pinned publication
environment:

```bash
python -m pip install -r publication/historical-regime-study/requirements.txt
python publication/historical-regime-study/scripts/verify_pack.py
```

The verifier requires the declared Matplotlib version before it touches the tracked figures, and
it restores the committed PNG bytes after every pass or failure. An environment mismatch is
therefore reported as such, not as a research-data or figure-generation regression.

The `results/synthetic/`, `results/benchmarks/`, `results/temporal_validation/` and
`results/walk_forward/` directories are empty placeholders: no results are committed there, and no
script in this repository currently writes to them. Only `results/historical_regimes/` holds
committed results.

---

## Out-of-sample validation of the 2.0 defaults

The study above characterizes the 1.x configuration. Version 2.0 changed three defaults (full-history normalization, centroids fitted to real data, and a final label that follows the stabilized regime), and this section reports how those defaults were validated. Full method and tables: [docs/VALIDATION.md](docs/VALIDATION.md). Plan: [docs/ROADMAP.md](docs/ROADMAP.md).

**The pre-registered study is unaffected.** It and the forecast ledger run on `PipelineConfig.legacy_v1()`, which reproduces the 1.x defaults exactly, so their frozen results do not move.

- **What it may be good for.** On the nine development assets the Risk-Off label preceded 5% drawdowns about 1.7 times as often as an average day, level with a trailing-volatility quartile, and it changes under 8 times a year against the quartile's 23. That is a development-sample result: see the re-test below.
- **What it is not.** It is not a trading signal: no model tested, baselines included, beat buy-and-hold on risk-adjusted return. A trailing-volatility quartile still explains more of next-month volatility (27% against 15%).
- **Re-tested on unseen assets: not confirmed.** On 20 ETFs that played no part in choosing the defaults, scored from 2019-08-06 under a protocol frozen beforehand, a 5% drawdown followed Risk-Off 6.6 percentage points more often than other days (95% interval −2.4 to +14.5), against about +10 on the development assets. The interval includes zero and the test could only detect an effect of about 12 points, so it neither confirms nor rules out the warning. Since 2022 the estimate is about zero. A trailing-volatility rule did about as well (+7.3). Report: [research/validation_v2/REPORT.md](research/validation_v2/REPORT.md).
- **The four regime names are not all reliable.** On real data Risk-Off behaves as named; Volatile Trend and Chop do not separate from Calm Trend in the way their names suggest. Read the output as "Risk-Off or not".
- **The synthetic benchmark no longer applies to the defaults.** The 2.0 defaults are fitted to real data and score at chance on the labelled synthetic series. Earlier releases quoted 80.6% on that series; it was an in-sample figure and has been retired.

Per-asset calibration is optional and adds about one point:

```python
from financial_dynamics import FinancialDynamicsPipeline, calibrate_unsupervised

config = calibrate_unsupervised(training_df)        # no labels needed
results = FinancialDynamicsPipeline(config).run(df)
```

Reproduce the real-data numbers with `python scripts/run_real_data_validation.py` (and `python scripts/run_regime_profile.py`).

**Re-registered, and re-tested.** The Risk-Off drawdown result was found on the assets used to choose the 2.0 defaults, so it was re-tested on 20 assets that were not, under a protocol frozen before any of their prices were opened ([`research/validation_v2/PROTOCOL.md`](research/validation_v2/PROTOCOL.md)). The result is in [`research/validation_v2/REPORT.md`](research/validation_v2/REPORT.md): not confirmed. A weekly timestamped ledger tests the label prospectively ([`research/forecast_ledger_v2/PROTOCOL.md`](research/forecast_ledger_v2/PROTOCOL.md)); its scoring date is 2027-12-31.

---

## Research Validation

- **Temporal separation is explicit.** `TemporalSplit` and `TemporalCalibrator` separate formation, validation, and final test windows so centroids and hyperparameters are fit before the final out-of-sample evaluation.
- **Walk-forward evaluation is prior-only.** `TemporalValidator.walk_forward()` uses expanding or rolling windows that fit on past data and evaluate the next unseen block. The legacy `Calibrator.calibrate()` and `BacktestEvaluator.evaluate_rolling()` APIs remain available, but they are documented as in-sample utilities.
- **Synthetic and historical claims are separated.** Labeled synthetic regime-recovery can report accuracy, balanced accuracy, macro F1, confusion matrices, log loss, Brier score, and calibration tables. Historical studies should use inferred-regime characterization (`historical_regime_statistics`) rather than fabricated ground-truth labels.
- **Benchmarks share the same out-of-sample periods.** The temporal benchmark workflow compares the pipeline against persistence, volatility-bucket, trend+volatility-grid, and Gaussian-mixture baselines on identical untouched evaluation windows.
- **Limitations are part of the report.** Reproducible historical results belong in the research report artifacts; until those runs are captured, headline claims should be treated as synthetic or pending rather than production OOS evidence.

---

## Disclaimer

**Not investment advice.** This repository is an engineering and research library for regime classification, risk characterization, and reproducible demos. It does **not** recommend trades, allocations, or securities. Synthetic recovery metrics and dashboard examples are pedagogical. Historical study artifacts characterize inferred regimes; they do **not** assert a statistically validated predictive edge or live-trading performance. Aligns with the Micap [quant research portfolio](https://github.com/jmiaie/quant-research-portfolio-public) honesty standard (null / negative results reported as found).

---

## Why Financial Dynamics?

Most regime detection tools are either black-box neural networks or simplistic threshold rules. Financial Dynamics sits in the sweet spot: **fully transparent Bayesian inference** with **tested, typed, chronology-safe research code**.

Every probability is traceable. Every transition is explainable. Every signal has a clear mathematical origin.

```
                         ┌─────────────────────────────────┐
                         │     Financial Dynamics Model     │
                         └────────────────┬────────────────┘
                                          │
              ┌───────────────────────────┼───────────────────────────┐
              │                           │                           │
     ┌────────▼────────┐        ┌────────▼────────┐        ┌────────▼────────┐
     │   Python API    │        │   Streamlit App  │        │    CLI Tools    │
     │                 │        │                  │        │                 │
     │ pipeline.run()  │        │  Interactive 3D  │        │  run_pipeline   │
     │ pipeline.step() │        │  Live Charts     │        │  run_backtest   │
     │ pipeline.fore-  │        │  Regime Alerts   │        │  run_calibrate  │
     │   cast()        │        │  Forecasts       │        │  run_benchmark  │
     └─────────────────┘        └──────────────────┘        └─────────────────┘
```

---

## Installation

```bash
# Core library
pip install financial-dynamics

# With live data (yfinance)
pip install financial-dynamics[data]

# Full dashboard (Streamlit + Plotly + yfinance)
pip install financial-dynamics[dashboard]

# Everything including dev tools
pip install financial-dynamics[all]
```

Or from source:

```bash
git clone https://github.com/jmiaie/financial-dynamics-model.git
cd financial-dynamics-model
pip install -e ".[all]"
```

---

## Quick Start

### Interactive Dashboard

```bash
streamlit run app.py
```

Load any ticker (SPY, QQQ, AAPL, BTC-USD) and watch regime classification in real-time. Charts update as data loads, forecasts recompute, and classification events are listed as the regime label changes. The dashboard is a research demonstration, not investment advice and not a trading signal service.

> **Try it now:** [financial-dynamics-model.streamlit.app](https://financial-dynamics-model.streamlit.app) — or run locally: `streamlit run app.py`

### Python API

```python
from financial_dynamics import FinancialDynamicsPipeline
from financial_dynamics.data_loader import fetch_ohlcv

# Fetch data & run pipeline
df = fetch_ohlcv("SPY", period="5y", interval="1d")  # supply at least 2 years of daily bars
pipeline = FinancialDynamicsPipeline()
results = pipeline.run(df)

# Current regime + confidence
current = results["risk_adjusted_regime"].iloc[-1]
confidence = results["post_prob_CALM_TREND"].iloc[-1]
print(f"Regime: {current} ({confidence:.1%} confidence)")
print(f"Risk state: {results['risk_state'].iloc[-1]}")  # RISK_OFF or NOT_RISK_OFF

# Forecast next 10 bars
forecast = pipeline.forecast(horizon=10)
print(f"Expected duration: {forecast.expected_duration:.1f} bars")
print(f"Path: {' → '.join(r.name for r in forecast.most_likely_path[:5])}")
```


### Notebook (synthetic, offline)

```bash
pip install -e ".[dev]"
jupyter notebook notebooks/regime_detection_quickstart.ipynb
```

See [`notebooks/regime_detection_quickstart.ipynb`](notebooks/regime_detection_quickstart.ipynb) for a no-network regime-detection walkthrough on synthetic OHLCV. Recovery rates printed there are **synthetic-only** and are not historical performance.

### CLI

```bash
# Installed command (after pip install)
fdm SPY --period 5y --forecast 20
fdm AAPL --period 2y --interval 1d

# Or via module
python -m financial_dynamics SPY
python -m financial_dynamics --version

# Advanced scripts
python scripts/run_backtest.py --data historical.csv --labels regimes.csv --rolling
python scripts/run_calibration.py --output calibrated.yaml
python scripts/run_benchmark.py --config config/default.yaml
```

`scripts/run_backtest.py --rolling` remains the legacy in-sample rolling summary. For chronology-safe research workflows, use the Python temporal-validation APIs documented in `docs/research/market-regime-temporal-validation.md`.

---

## Pipeline Architecture

<div align="center">

```
 ╔══════════════════════════════════════════════════════════════╗
 ║                     RAW OHLCV DATA                          ║
 ╚══════════════════════════╦═══════════════════════════════════╝
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  PHASE 0 │ Feature Engineering                              │
 │          │ 5D normalized: vol · trend · drawdown · corr · shock │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  PHASE 1 │ Centroid Classification                          │
 │          │ P(Sᵢ|Xₜ) = exp(−‖Xₜ − Cᵢ‖ / τ) / Z             │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  PHASE 2 │ Bayesian Markov Transitions                      │
 │          │ P_post = P_centroid × T[prev, :] / Z              │
 │          │ Dirichlet prior · online learning                 │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  PHASE 3 │ Temporal Stabilization                           │
 │          │ Hysteresis · persistence · majority vote          │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ┌──────────────────────────────────────────────────────────────┐
 │  PHASE 4 │ Risk Conditioning                                │
 │          │ Risk-Off confirmation · overextension · chop loop │
 └──────────────────────────┬───────────────────────────────────┘
                            ▼
 ╔══════════════════════════════════════════════════════════════╗
 ║              REGIME + CONFIDENCE + FORECAST                  ║
 ╚══════════════════════════════════════════════════════════════╝
```

</div>

---

## Market Regimes

| Regime | Intended meaning | What nine assets show (out of sample) | Status |
|---|---|---|---|
| **Calm Trend** | Low risk, directional | The default state, selected on 77% of days. Trailing volatility 16.5%, next-month volatility 17.6%. | Experimental |
| **Volatile Trend** | High energy, directional | Not distinguishable from Calm Trend: trailing volatility 16.2% against 16.5%, and higher on only four of nine assets. | Experimental |
| **Chop** | Low energy, directionless | Selected on at most 1.4% of days on every asset. | Experimental |
| **Risk-Off** | High risk, defensive | Trailing volatility 37.2%, 60-day return −6.8%. Next-month volatility is above Calm Trend on all nine assets, and a 5% drawdown follows within a month on 29% of days against 20%. | **Partly validated** |

Starting centroids are in [`config/default.yaml`](config/default.yaml). The output column `risk_state` (`RISK_OFF` or `NOT_RISK_OFF`) is the supported two-state view. Per-asset profiles: [docs/validation/v2_regime_profile.csv](docs/validation/v2_regime_profile.csv).

---

## 3D Phase-Space Attractor Field

The interactive 3D visualization projects the 5D feature space onto 3 principal components, revealing the geometric structure of market regimes:

<table>
<tr>
<td width="50%">

**Structural Layers**
- Regime basins of attraction (convex hulls)
- 1.5&sigma; covariance ellipsoids
- Markov transition flow arrows
- PCA loading vectors (feature axes)
- Centroid markers with labels

</td>
<td width="50%">

**Dynamic Layers**
- Velocity-encoded trajectory (teal &rarr; red)
- Regime shift markers at transition points
- Stationary-distribution halos
- Volatility danger-zone isosurface
- Exponential-decay comet trail

</td>
</tr>
</table>

> **10 interactive toggles** — enable/disable each layer independently. Drag to rotate, scroll to zoom, hover for details.

---

## Configuration

All parameters in [`config/default.yaml`](config/default.yaml). To reproduce 1.x results exactly, use `PipelineConfig.legacy_v1()`.

```yaml
features:
  volatility_span: 20          # EWMA lookback
  trend_window: 14             # Linear regression window
  drawdown_window: 60          # Rolling peak window
  normalization_method: zscore # zscore | minmax
  normalization_window: null   # null = all history seen so far; an integer = trailing bars

regimes:
  temperature: 1.0             # Softmax temperature (lower = sharper)

transitions:
  prior_strength: 10.0         # Dirichlet prior concentration
  learning_rate: 0.05          # Bayesian update speed

stabilization:
  hysteresis_threshold: 0.15   # Min probability gap to flip
  min_persistence_bars: 5      # Bars before confirming change
  majority_vote_window: 10     # Rolling vote window

risk:
  riskoff_confirmation_count: 3  # Stressors needed for Risk-Off
  overextension_decay: 0.02      # Regime fatigue rate
  label_mode: held               # held | overlay (pre-2.0 behaviour)
```

---

## Testing

**500 tests** across **34 test files** — 93% line coverage of `financial_dynamics` when last measured (90% minimum enforced in CI).

```bash
make test            # run full suite
make test-quick      # fast run
make coverage        # with HTML report
make lint            # ruff check
make typecheck       # mypy (zero errors)
make format          # auto-format
make all             # lint + typecheck + test + build
```

**Property-based testing** with [Hypothesis](https://hypothesis.readthedocs.io/) — 14 tests verify numerical invariants (probability normalization, transition matrix rows, feature bounds).

| Profile | Examples | Use case |
|---------|----------|----------|
| `dev` | 50 | Local iteration — fast feedback |
| `ci` | 500 | CI pipeline — thorough coverage |

```bash
HYPOTHESIS_PROFILE=ci pytest           # thorough run
pytest tests/test_phase0_features.py   # feature engineering
pytest tests/test_pipeline_integration.py  # end-to-end
pytest tests/test_stress.py            # numerical stability
pytest tests/test_visualization.py     # 3D rendering
```

**Code quality:** mypy type checking with zero errors, pre-commit hooks (ruff, formatting, type checks) for consistent quality on every commit.

<details>
<summary><strong>Test Coverage by Module</strong></summary>

| Module | Tests | Coverage |
|--------|------:|---------|
| Phase 0 — Features | 35 | Core pipeline |
| Phase 1 — Regimes | 20 | Core pipeline |
| Phase 2 — Transitions | 25 | Core pipeline |
| Phase 3 — Stabilization | 30 | Core pipeline |
| Phase 4 — Risk | 22 | Core pipeline |
| Pipeline Integration | 18 | End-to-end |
| Visualization | 16 | 2D + 3D |
| Signals | 12 | Detection |
| Stress / Numerical | 20 | Edge cases |
| Hypothesis (property) | 14 | Numerical invariants |
| Calibration + Others | 31 | Tooling |

</details>

---

## Project Structure

```
src/financial_dynamics/
├── pipeline.py                  # Orchestrator (batch + streaming)
├── types.py                     # Regime, FeatureVector, BarState
├── config.py                    # Typed config + YAML loader
├── phase0_features/             # EWMA vol, trend, drawdown, corr, shock
├── phase1_regimes/              # Softmax centroid classification
├── phase2_transitions/          # Dirichlet-Bayesian Markov learning
├── phase3_stabilization/        # Hysteresis, persistence, majority vote
├── phase4_risk/                 # Risk-Off confirmation, overextension
├── visualization/               # 2D/3D phase-space, dashboard, trajectory
├── calibration/                 # Centroid fitting, hyperparameter tuning
├── backtesting/                 # Rolling-window evaluation
├── benchmarks/                  # Baseline classifiers
├── forecasting/                 # k-step regime forecasts
├── signals/                     # Regime change / risk detection
├── data_loader.py               # yfinance integration
└── persistence/                 # State serialization

examples/
├── quickstart.py                # Basic regime classification
├── streaming.py                 # Real-time bar-by-bar processing
├── multi_asset.py               # Cross-asset stress detection
├── backtesting.py               # Accuracy evaluation with labeled data
├── forecasting.py               # k-step regime predictions
└── signals.py                   # Regime change & risk signal detection

notebooks/
└── regime_detection_quickstart.ipynb  # Synthetic offline regime demo

app.py                           # Streamlit interactive dashboard
config/default.yaml              # All tunable parameters
```

---

## Examples

```bash
python examples/quickstart.py                          # Classify SPY regimes
python examples/quickstart.py --symbol AAPL --period 2y
python examples/streaming.py                           # Bar-by-bar streaming
python examples/multi_asset.py --refs QQQ,IWM,TLT,GLD # Cross-asset stress
python examples/backtesting.py                         # Accuracy on synthetic data
python examples/forecasting.py --horizon 20            # Regime forecast
python examples/signals.py --symbol QQQ                # Signal detection
# Notebook (synthetic, offline):
#   notebooks/regime_detection_quickstart.ipynb
```

---

## Use Cases

<table>
<tr>
<td width="50%">

**Quant Researchers**
- Modular, testable regime detection
- Learned transition matrices
- Multi-asset backtesting

</td>
<td width="50%">

**Risk Analysis**
- Transparent regime forecasts for stress tests
- Multi-asset contagion signals
- Regime-change alerts (descriptive, not predictive)

</td>
</tr>
</table>

---

## Deployment

<details>
<summary><strong>Streamlit Cloud (2 minutes)</strong></summary>

```bash
git push origin main
```
Then: [share.streamlit.io](https://share.streamlit.io) &rarr; Connect repo &rarr; Deploy

</details>

<details>
<summary><strong>Docker</strong></summary>

```bash
docker build -t financial-dynamics .
docker run -d -p 8501:8501 --restart unless-stopped financial-dynamics
```

</details>

<details>
<summary><strong>Custom Domain (fdm.micapai.com)</strong></summary>

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for Porkbun DNS + Streamlit Cloud setup.

</details>

---

## API Reference

<details>
<summary><strong>Core Classes</strong></summary>

| Class | Import | Description |
|-------|--------|-------------|
| `FinancialDynamicsPipeline` | `financial_dynamics` | Main orchestrator — `.run(df)` for batch, `.step(bar)` for streaming |
| `PipelineConfig` | `financial_dynamics.config` | Typed configuration with YAML loading; `PipelineConfig.legacy_v1()` restores the 1.x defaults |
| `Regime` | `financial_dynamics.types` | `IntEnum`: CALM_TREND, VOLATILE_TREND, CHOP, RISK_OFF |
| `BarState` | `financial_dynamics.types` | Per-bar state flowing through all 5 phases |
| `FeatureVector` | `financial_dynamics.types` | 5D normalized feature vector (vol, trend, drawdown, corr, shock) |
| `RegimeProbabilities` | `financial_dynamics.types` | Probability distribution with `.dominant`, `.confidence` |
| `SignalDetector` | `financial_dynamics.signals` | Detects regime changes, Risk-Off warnings, confidence drops |
| `RegimeForecast` | `financial_dynamics.forecasting` | k-step-ahead regime predictions from transition matrix |

</details>

<details>
<summary><strong>Key Methods</strong></summary>

| Method | Returns | Description |
|--------|---------|-------------|
| `pipeline.run(df)` | `DataFrame` | Batch process OHLCV DataFrame through all 5 phases |
| `pipeline.step(bar)` | `BarState` | Process a single bar (streaming mode) |
| `pipeline.forecast(horizon)` | `RegimeForecast` | k-step regime probability forecast |
| `pipeline.get_state_report()` | `StateReport` | Current bar count, warmup status, transition matrix |
| `pipeline.reset()` | `None` | Reset all internal state for a fresh run |
| `fetch_ohlcv(symbol)` | `DataFrame` | Load OHLCV data from Yahoo Finance |
| `fetch_multi_asset(symbol, refs)` | `DataFrame` | OHLCV + cross-asset reference close prices |
| `detector.check(bar_state)` | `list[Signal]` | Check for actionable signals on a bar |
| `risk_status(results)` | `RiskStatus` | Current Risk-Off state and how long it has lasted |
| `risk_off_spans(results)` | `list` | Contiguous Risk-Off periods |
| `calibrate_unsupervised(df)` | `PipelineConfig` | Fit centroids to an asset's own history, no labels needed |
| `save_state(pipeline, path)` | `None` | Serialize pipeline state to JSON |
| `load_state(path)` | `Pipeline` | Restore pipeline from saved state |

</details>

<details>
<summary><strong>Output Columns</strong></summary>

`pipeline.run(df)` returns a DataFrame with these columns:

| Column | Type | Description |
|--------|------|-------------|
| `feat_volatility` | float | Normalized EWMA volatility |
| `feat_trend` | float | Normalized trend strength |
| `feat_drawdown` | float | Normalized drawdown pressure |
| `feat_corr_stress` | float | Normalized correlation stress |
| `feat_shock` | float | Normalized shock intensity |
| `raw_prob_{REGIME}` | float | Phase 1 centroid probabilities |
| `post_prob_{REGIME}` | float | Phase 2 Bayesian posterior probabilities |
| `stabilized_regime` | str | Phase 3 temporally stabilized regime |
| `risk_adjusted_regime` | str | Phase 4 final regime assignment |
| `risk_state` | str | `RISK_OFF` or `NOT_RISK_OFF`: the two-state view (Risk-Off or not) |
| `risk_overlays` | dict | Risk conditioning flags applied |

</details>

---

## Documentation

| Resource | Description |
|----------|-------------|
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Streamlit Cloud, Docker, custom domain |
| [STREAMLIT_QUICK_START.md](STREAMLIT_QUICK_START.md) | Run the dashboard locally |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Out-of-sample validation of the 2.0 defaults, with per-asset results |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Tracked sprint and phase plan |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup, code style, architecture |
| [CHANGELOG.md](CHANGELOG.md) | Release notes and version history |
| [notebooks/regime_detection_quickstart.ipynb](notebooks/regime_detection_quickstart.ipynb) | Synthetic offline regime-detection quickstart |
| [config/default.yaml](config/default.yaml) | All tunable parameters |

---

## Contributing

Contributions welcome. Please open an issue first to discuss major changes.

```bash
git clone https://github.com/jmiaie/financial-dynamics-model.git
cd financial-dynamics-model
pip install -e ".[all]"
pre-commit install
make all                # lint + typecheck + test + build
```

#### Reproducible install (development)

For an exact, repeatable dev environment, install from the resolved lock instead of the version ranges:

```bash
pip install -r requirements-lock.txt && pip install -e . --no-deps
```

The lock targets Python 3.12 and is a development convenience only; the published package still uses the ranges in `pyproject.toml`. Regenerate it (Python 3.12 + [uv](https://docs.astral.sh/uv/)) with the command in the header of `requirements-lock.txt`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for code style, architecture guide, and testing conventions.

---

## Related projects

| Project | Role |
|---------|------|
| This repo (`financial-dynamics-model`) | Public citeable library, tests, Streamlit Cloud demo |
| [quant-research-portfolio-public](https://github.com/jmiaie/quant-research-portfolio-public) | Portfolio index framing this library as descriptive regime/risk characterization (no predictive-edge claim) |


## License

Licensed under the [Apache License 2.0](LICENSE). Copyright 2025-2026 Micap AI LLC; see [NOTICE](NOTICE).
Releases up to and including 1.1.0 were published under the MIT License.

---

<div align="center">

**Built by [Micap.AI](https://micap.ai)**

<sub>Python · NumPy · Pandas · SciPy · scikit-learn · Streamlit · Plotly · yfinance · Bayesian inference · Markov chains</sub>

<br>

[![GitHub stars](https://img.shields.io/github/stars/jmiaie/financial-dynamics-model?style=social)](https://github.com/jmiaie/financial-dynamics-model)

</div>
