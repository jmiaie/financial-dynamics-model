# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-05

New defaults, chosen on out-of-sample real-data results (`docs/VALIDATION.md`). **Output changes for every user of the default configuration.**

### Changed (breaking)

- **Features are normalized against all history seen so far**, not the trailing 252 bars (`features.normalization_window: null`). Computed from running statistics, so memory stays constant on long streams.
- **Default centroids are fitted to real data**: clustered without labels on the pooled 2004–2013 training windows of nine liquid assets.
- **The final label follows the stabilized regime** (`risk.label_mode: held`). Risk-Off is entered as soon as the stressors confirm it and held until five quiet bars pass; an unconfirmed Risk-Off is demoted. The previous behaviour, which re-derived the label each bar and discarded the smoothing, is available as `risk.label_mode: overlay`.
- Effect on real data, out of sample: volatility information 5% → 15%, drawdown lift 1.4 → 1.7, label changes 55 → 8 a year.
- On the labelled synthetic benchmark the new defaults score at chance (about 27%). See `docs/VALIDATION.md`.
- Dashboard and CLI default to five years of history (was one year); the CLI and dashboard lead with Risk-Off status, the dashboard's alerts cover Risk-Off entries, exits and warnings only, and all other signals are in an experimental expander.
- README regime tables (English and translations) replaced: the old tables listed trading actions and 1.x feature signatures that do not match real-data behaviour.
- Dashboard requires `streamlit>=1.52` (replaces the deprecated `use_container_width`).

- **License is Apache-2.0** (was MIT; copyright holder Micap AI LLC). Releases up to and including 1.1.0 remain MIT. `NOTICE` added; package author is now Micap AI LLC.

### Migrating

To keep 1.x output, use `PipelineConfig.legacy_v1()`, which restores the three changed defaults exactly (checked against the 1.2.1 output on synthetic series: every numeric column equal to 1e-12 and every label identical). The equivalent settings are:

```yaml
features:
  normalization_window: 252
regimes:
  centroids:
    CALM_TREND:     [0.1, 0.8, 0.05, 0.1, 0.1]
    VOLATILE_TREND: [0.8, 0.7, 0.3,  0.5, 0.6]
    CHOP:           [0.4, 0.2, 0.15, 0.3, 0.3]
    RISK_OFF:       [0.9, 0.3, 0.8,  0.9, 0.9]
risk:
  label_mode: overlay
```

State files saved by 1.x resume in `overlay` mode with their saved configuration, so a running pipeline does not change behaviour on upgrade.

### Also changed since 1.1.0 (from the public repository)

- **Package metadata:** `pyproject.toml` author is now Micap AI LLC (contact@micap.pro); license expression and classifier updated to Apache-2.0. PyPI metadata changes only with the next published release.
- **README framing aligned with the historical study:** research/risk-analysis wording, "Trading Signal" column renamed "Indicative posture (illustrative)", hedge-fund/robo-advisor pitch removed, and a link to the study's no-predictive-edge finding under the title (translations mirrored minimally).

### Added

- **Regime detection quickstart notebook** — `notebooks/regime_detection_quickstart.ipynb` runs the public API on synthetic OHLCV (no network); labels recovery as synthetic-only pedagogy, not historical performance.
- **README honesty / citeability notes** — explicit no-investment-advice disclaimer; notebook quickstart link; public/private sibling framing for the richer Streamlit exploration work without private paths.
- **Streamlit quick-start path fix** — local run instructions use this repository (removed stale private checkout path).
- **Result of the re-test:** the Risk-Off drawdown warning was **not confirmed** on 20 unseen ETFs (+6.6 percentage points, 95% interval −2.4 to +14.5, minimum detectable effect 12). The 1.7× figure is a development-sample result. README, dashboard and validation report were changed accordingly. See `research/validation_v2/REPORT.md` in the public repository.
- Prospective ledger ignores the bar of a US session that has not finished, so a manual run during trading hours cannot record an intraday price as a close (protocol amendment of 2026-12-12, made before any entry existed).
- Scheduled scoring of the prospective ledger: `scripts/score_risk_ledger_when_due.py` and workflow `forecast-ledger-v2-score.yml` run the interim counts (2027-06-30) and the single scoring (2027-12-31, one fallback 2028-12-31) only when due and only once.
- **Re-registration of the validation.** `research/validation_v2/` (frozen protocol, config `configs/experiments/fdm_validation_v2.yaml`, analysis code, tests): a confirmatory test of the Risk-Off drawdown warning on 20 ETFs not used to build the 2.0 defaults. `research/forecast_ledger_v2/` (series `fdm-risk-v2`): the same test prospectively, weekly, OpenTimestamps-stamped, scored once on 2027-12-31. Workflow `forecast-ledger-v2.yml`.
- `PipelineConfig.legacy_v1()`: the 1.x defaults, used by the frozen historical study and the forecast ledger so their results do not move.
- `risk.label_mode`, `risk.riskoff_entry_probability`, `risk.riskoff_release_bars`.
- `risk_status(results)`, `risk_off_spans(results)` and `RiskStatus`: the two-state (Risk-Off or not) view of the output, with how long the current state has lasted.
- `risk_state` column in `pipeline.run()` output (`RISK_OFF` / `NOT_RISK_OFF`), the two-state view the validation supports. `risk_signals` and `describe_risk_signal` reduce signals to Risk-Off entries, exits and warnings.
- `scripts/run_regime_profile.py` and `docs/validation/v2_regime_profile.csv`: what each regime looks like on each of the nine assets.
- `run()` warns when given fewer than 504 bars with full-history normalization, because labels are unstable on short histories (on SPY a one-year history reproduces the 10-year-history labels only 49% of the time; five years, 100%).
- Dashboard leads with a Risk Status card and a price chart shading only Risk-Off periods. The four-regime charts, forecast and 3D view move into an expander marked experimental, because only Risk-Off is supported by the validation.
- Validation script: `--references` for cross-asset features.
- `docs/ROADMAP.md`: tracked sprint and phase plan with a scoreboard.
- Test count: 321 → 502 (34 test files), 93% line coverage.

### Fixed

- The dashboard's price chart added one shape per bar, which is quadratic in Plotly: about ten minutes at five years of daily data. Consecutive bars of the same regime are now merged into spans (0.1 seconds).
- Per-asset validation results were excluded from the repository by a `*.csv` ignore rule, so the links in the 1.3.0 report were dead.

## [1.3.0] - 2026-12-05

### Added

- **Real-data validation** — `scripts/run_real_data_validation.py` scores the regime labels out of sample on real market history against a trailing-volatility quartile and a forward-filtered hidden Markov model. Results and method are in `docs/VALIDATION.md`.
- **Label-free calibration** — `calibrate_unsupervised(df)` fits centroids to an asset's own history by clustering its feature vectors, with no ground-truth labels. `fit_centroids_unsupervised` exposes the fitting step.
- **Full-history normalization** — `features.normalization_window: null` normalizes features against all history seen so far instead of a trailing window, which keeps the level of volatility in the features.
- `research` extra with the dependencies the validation script needs.

### Changed

- README reports the real-data results and recommends calibrating before use on real data. Defaults are unchanged.
- Test count: 316 → 352 across 23 test files, 95% coverage (includes tests merged from main).

## [1.2.1] - 2026-12-04

Audit release. No change to how regimes are classified.

### Fixed

- **Base install could not be imported** — `import financial_dynamics` failed with `ModuleNotFoundError: plotly` unless the `[dashboard]` extra was installed, because 1.2.0 imported the chart builders eagerly. They now load on first access.
- **Forecast was one step late** — `pipeline.forecast()` seeded the projection with a transition-matrix row, so step *k* showed bar *k+1*. It now starts from the current posterior, and reports the final (risk-adjusted) regime rather than the raw per-bar one.
- **Signal `bar_index` was off by one** — indices were 1-based, so the signal timeline drew every marker one bar late and dropped a signal on the last bar. They are now 0-based row positions.
- **`REGIME_STABILIZED` signals reported the wrong `previous_regime`** — it always equalled the new regime.
- **Saved state lost reference-asset history** — `save_state` did not persist multi-asset buffers, so a resumed pipeline silently fell back to single-asset kurtosis for about 60 bars. State files are now version 2; version 1 files still load.
- **Reference assets on another exchange were silently dropped** — `fetch_multi_asset` matched on exact timestamps, which never line up across exchange time zones (SPY vs ^VIX). Bars are now matched by session date, or by instant for intraday data.
- **`pipeline.run()` crashed on non-numeric columns** — extra columns such as a ticker symbol are now ignored.
- **Dashboard shared one pipeline between all visitors** — concurrent sessions could overwrite each other's learned state. Each run now builds its own.
- Clean checkouts failed `make lint` and `make typecheck`: `ruff`, `pandas-stubs` and `pre-commit` were missing from the `dev` extra.

### Changed

- README states that the 80.6% accuracy figure is in-sample on synthetic data and reports the out-of-sample results; README and dashboard carry a not-investment-advice notice.
- Dashboard names the actual error when live data is unavailable.
- Test count: 301 → 316 across 25 test files, 94% coverage.

## [1.2.0] - 2026-05-22

### Added

- **Regime Duration Analysis** — 3-panel visualization (avg duration bars, distribution box plots, stacked timeline) with matplotlib and Plotly versions
- **Signal Timeline** — 2-panel signal event visualization (price/vol with signal markers, event scatter plot) with matplotlib and Plotly versions
- **Expanded Public API** — Top-level exports now include `PipelineConfig`, `BacktestEvaluator`, `Calibrator`, `HyperparameterTuner`, `SystemDashboard`, `build_phase_space_3d`, `build_regime_vol_map`, `fetch_ohlcv`, `fetch_multi_asset`
- **CLAUDE.md** — Project documentation for Claude Code with architecture overview, standards, and testing guidance

### Changed

- Version bumped to 1.2.0
- Test count: 283 → 301 across 24 test files
- Streamlit dashboard: added Regime Duration Analysis and Signal Timeline sections
- CLI version test uses dynamic `__version__` instead of hardcoded string
- Visualization `__init__.py` exports all chart builders

> **Versions 1.2.0, 1.2.1 and 1.3.0** below were internal releases made on the private dashboard
> repository. They were not published to PyPI, which carries 1.0.0 only, and no git tags for them
> exist in either repository. Their changes ship in 2.0.0.


## [1.1.0] - 2026-05-20

### Added

- **CLI Entry Point** — `fdm` command and `python -m financial_dynamics` with --version, --period, --forecast flags
- **Property-Based Testing** — 14 Hypothesis tests verifying numerical invariants (probability sums, stochastic matrices, feature vector round-trips, pipeline output guarantees)
- **mypy Type Checking** — zero errors, `disallow_untyped_defs` enabled, CI enforcement
- **Pre-commit Hooks** — ruff format/lint, trailing whitespace, merge conflict detection, large file guard
- **Packaging Tests** — verify `__all__` exports, `py.typed` marker, submodule imports, CLI entry point
- **API Reference** — collapsible README section documenting all public classes, methods, and output columns
- **fetch_multi_asset Tests** — 6 new tests covering reference columns, caret stripping, error warnings, empty data
- **Coverage Gap Tests** — 8 targeted tests for regime_definitions, risk_overlay, majority_vote, hyperparameter_tuner, normalizer, signal detector
- **Hypothesis Profiles** — `dev` (50 examples, fast) and `ci` (500 examples, thorough) registered in conftest

### Changed

- Test count: 240 → 275 across 24 test files, 98% coverage (up from 97%)
- CI uses `HYPOTHESIS_PROFILE=ci` for thorough property testing
- CI build step verifies `fdm --version` entry point
- Makefile: added `test-ci`, `test-quick -x`, `pre-commit install` in install target
- Added `hypothesis`, `mypy`, `types-PyYAML` to dev dependencies
- Updated CONTRIBUTING.md with pre-commit, mypy, Hypothesis documentation
- Synced all 5 multi-language READMEs (zh, ja, ko, es, pt) with v1.1.0 stats
- Applied consistent ruff formatting across all source and test files

### Fixed

- Example `streaming.py`: correct `StateReport` keys, `.confidence` property
- Example `forecasting.py`: correct `horizon_probabilities` field, `RegimeProbabilities` API
- Example `signals.py`: replaced nonexistent `detect_all()` with proper per-bar `check()` loop
- Pipeline `run()` properly types `row.to_dict()` keys and timestamp for mypy
- `FeatureEngine` batch normalization uses `np.asarray()` for type-safe array conversion
- Fixed `np.nan` returns for mypy strict compliance (`float("nan")` pattern)
- Fixed matplotlib `Figure | SubFigure` type narrowing in visualization modules

## [1.0.0] - 2025-05-18

### Added

- **Core Pipeline** — 5-phase Bayesian system-dynamics pipeline for market regime classification
  - Phase 0: Feature engineering (EWMA volatility, trend strength, drawdown pressure, correlation stress, shock intensity)
  - Phase 1: Softmax centroid-based regime classification
  - Phase 2: Dirichlet-Bayesian Markov transition learning
  - Phase 3: Temporal stabilization (hysteresis, persistence, majority vote)
  - Phase 4: Risk conditioning (Risk-Off confirmation, overextension suppression, chop-loop breaking)
- **4 Market Regimes** — Calm Trend, Volatile Trend, Chop, Risk-Off
- **Streaming + Batch** — `pipeline.run(df)` for batch, `pipeline.step(bar)` for streaming
- **Regime Forecasting** — k-step-ahead probabilities via transition matrix exponentiation
- **Signal Detection** — regime changes, Risk-Off warnings, confidence drops, stabilization events
- **Interactive Dashboard** — Streamlit app with live yfinance data, regime-colored price charts, probability areas, transition matrix heatmaps, feature time series
- **3D Phase-Space Attractor Field** — 12-layer interactive Plotly visualization with regime basins, Markov flow arrows, PCA loadings, velocity trajectory, covariance ellipsoids, stationary halos, vol isosurface
- **Backtesting** — rolling-window evaluation with accuracy, F1, confusion matrix metrics
- **Calibration** — centroid fitting, hyperparameter tuning, grid search
- **Benchmarks** — comparison against baseline classifiers
- **Multi-asset Support** — cross-asset correlation stress detection via yfinance
- **229 Unit Tests** — full coverage of core pipeline, stress tests, numerical stability
- **PyPI Package** — `pip install financial-dynamics` with optional extras `[data]`, `[dashboard]`, `[all]`
- **Docker Support** — Dockerfile with health checks
- **Multi-language Documentation** — English, Chinese, Japanese, Korean, Spanish, Portuguese
- **CI/CD** — GitHub Actions for testing (Python 3.10-3.13), linting, build verification, automated PyPI publishing

[2.0.0]: https://github.com/jmiaie/financial-dynamics-model/compare/v1.3.0...v2.0.0
[1.3.0]: https://github.com/jmiaie/financial-dynamics-model/compare/v1.2.1...v1.3.0
[1.2.1]: https://github.com/jmiaie/financial-dynamics-model/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/jmiaie/financial-dynamics-model/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/jmiaie/financial-dynamics-model/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/jmiaie/financial-dynamics-model/releases/tag/v1.0.0

[Unreleased]: https://github.com/jmiaie/financial-dynamics-model/compare/v1.1.0...HEAD
