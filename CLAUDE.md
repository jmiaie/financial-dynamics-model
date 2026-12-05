# Financial Dynamics Model

Bayesian system-dynamics pipeline for market regime classification. Classifies market data into 4 regimes (Calm Trend, Volatile Trend, Chop, Risk-Off) through a 5-phase pipeline.

## Quick Reference

```bash
pip install -e ".[all]"          # Install with all extras
make test                        # Run tests (368+, pytest)
make lint                        # Ruff lint
make typecheck                   # mypy (zero errors required)
make format                      # Auto-format with ruff
make test-ci                     # Full CI suite (Hypothesis ci profile)
```

## Architecture

```
src/financial_dynamics/
├── phase0_features/    # Feature engineering (volatility, trend, drawdown, correlation, shock)
├── phase1_regimes/     # Softmax centroid-based regime classification
├── phase2_transitions/ # Dirichlet-Bayesian Markov transition learning
├── phase3_stabilization/ # Hysteresis, persistence, majority vote
├── phase4_risk/        # Risk-Off confirmation, overextension, chop suppression
├── forecasting/        # K-step ahead regime probabilities
├── signals/            # Event detection (regime changes, warnings)
├── calibration/        # Centroid fitting, hyperparameter tuning
├── backtesting/        # Accuracy, confusion matrix, rolling evaluation
├── benchmarks/         # Baseline classifier comparisons
├── visualization/      # Matplotlib + Plotly dashboards
├── persistence/        # Pipeline state save/load (JSON)
├── pipeline.py         # Main FinancialDynamicsPipeline class
├── config.py           # PipelineConfig (YAML-backed)
├── data_loader.py      # yfinance OHLCV fetcher
└── types.py            # Regime enum, BarState, FeatureVector, RegimeProbabilities
```

## Code Standards

- **Python**: 3.10+ (uses `X | Y` union syntax, match statements OK)
- **Type checking**: mypy with `disallow_untyped_defs`, zero errors required
- **Linting**: ruff (format + check), pre-commit hooks enforced
- **Testing**: pytest + Hypothesis property tests. Coverage ≥90% required in CI
- **Imports**: Use public API from `financial_dynamics` when possible; internal modules use relative imports within their package

## Key Patterns

- `pipeline.run(df)` for batch, `pipeline.step(bar)` for streaming
- All probability arrays must sum to 1.0 and be non-negative
- Transition matrices are row-stochastic (rows sum to 1)
- Config loaded from `config/default.yaml` via `PipelineConfig.from_yaml()`
- Visualization has dual implementations: matplotlib (static/export) and Plotly (interactive/Streamlit)
- The Streamlit app is `app.py` at repo root, uses `plotly_dark` template throughout

## Testing

- Tests in `tests/`, one file per module (test_pipeline_integration.py, test_phase0_features.py, etc.)
- `conftest.py` has shared fixtures: `synthetic_ohlcv`, `calm_trend_data`, `volatile_trend_data`, `chop_data`
- Hypothesis profiles: `dev` (50 examples), `ci` (500 examples)
- Run single test: `pytest tests/test_visualization.py::TestRegimeVolMap -v`

## Branches

- `main` — stable. Does **not** mirror to public repo `jmiaie/financial-dynamics-model` (mirror workflow and the local force-push helper script removed; never force-push to public)
- `claude/financial-dynamics-model-fnA1n` — active development branch
