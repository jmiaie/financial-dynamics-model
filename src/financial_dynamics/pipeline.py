"""Top-level pipeline orchestrator composing all phase engines."""

from __future__ import annotations

import warnings
from typing import TypedDict

import numpy as np
import pandas as pd

from financial_dynamics.config import PipelineConfig
from financial_dynamics.forecasting import (
    RegimeForecast,
    forecast_regimes,
)
from financial_dynamics.phase0_features.feature_engine import FeatureEngine
from financial_dynamics.phase1_regimes.centroid_engine import CentroidEngine
from financial_dynamics.phase2_transitions.transition_engine import MarkovTransitionEngine
from financial_dynamics.phase3_stabilization.stabilizer import StabilizationEngine
from financial_dynamics.phase4_risk.risk_overlay import RiskConditioningEngine
from financial_dynamics.types import BarState, Regime, RegimeProbabilities

# Full-history normalization needs enough history to be stable. Measured on SPY:
# labels for the last year agree with 10-year-history labels 49% of the time when
# only one year is supplied, 96% from two years and 100% from five.
MIN_RELIABLE_BARS = 504


class StateReport(TypedDict):
    """System state summary returned by get_state_report()."""

    bar_count: int
    warmup_bars: int
    is_warmed_up: bool
    transition_matrix: np.ndarray


class BarRecord(TypedDict, total=False):
    """Flat record for DataFrame construction from BarState."""

    feat_volatility: float | None
    feat_trend: float | None
    feat_drawdown: float | None
    feat_corr_stress: float | None
    feat_shock: float | None
    raw_prob_CALM_TREND: float | None
    raw_prob_VOLATILE_TREND: float | None
    raw_prob_CHOP: float | None
    raw_prob_RISK_OFF: float | None
    post_prob_CALM_TREND: float | None
    post_prob_VOLATILE_TREND: float | None
    post_prob_CHOP: float | None
    post_prob_RISK_OFF: float | None
    stabilized_regime: str | None
    risk_adjusted_regime: str | None
    risk_state: str | None
    risk_overlays: dict[str, bool] | None


class FinancialDynamicsPipeline:
    """Orchestrates the full 5-phase Financial Dynamics Model.

    Processes OHLCV data through feature engineering, centroid-based regime
    classification, Markov transition learning, temporal stabilization,
    and risk conditioning.
    """

    def __init__(self, config: PipelineConfig | None = None):
        self.config = config or PipelineConfig()
        self._feature_engine = FeatureEngine(self.config.features)
        self._centroid_engine = CentroidEngine(self.config.regimes)
        self._transition_engine = MarkovTransitionEngine(self.config.transitions)
        self._stabilization_engine = StabilizationEngine(self.config.stabilization)
        self._risk_engine = RiskConditioningEngine(self.config.risk)
        self._bar_count = 0
        self._current_probabilities: RegimeProbabilities | None = None

    @property
    def warmup_bars(self) -> int:
        return self._feature_engine.warmup_bars

    def step(self, bar: dict[str, float], timestamp: int | float | str | None = None) -> BarState:
        """Process a single OHLCV bar through the full pipeline.

        Args:
            bar: dict with keys 'open', 'high', 'low', 'close', 'volume'.
            timestamp: Optional timestamp for the bar.

        Returns:
            Fully populated BarState.
        """
        state = BarState(timestamp=timestamp, ohlcv=bar)

        self._feature_engine.update(state)
        if state.features is None:
            self._bar_count += 1
            return state

        self._centroid_engine.update(state)
        self._transition_engine.update(state)
        if state.posterior_probabilities is not None:
            self._current_probabilities = RegimeProbabilities(
                probs=state.posterior_probabilities.probs.copy()
            )
        self._stabilization_engine.update(state)
        self._risk_engine.update(state)

        self._bar_count += 1
        return state

    def run(self, df: pd.DataFrame) -> pd.DataFrame:
        """Batch mode: process an entire DataFrame.

        Args:
            df: DataFrame with columns ['open', 'high', 'low', 'close', 'volume'].

        Returns:
            DataFrame with all intermediate and final results.
        """
        required = {"open", "high", "low", "close", "volume"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"DataFrame missing required OHLCV columns: {sorted(missing)}")

        if self.config.features.normalization_window is None and len(df) < MIN_RELIABLE_BARS:
            warnings.warn(
                f"Only {len(df)} bars supplied. With full-history normalization (the default) "
                f"labels are unstable below about {MIN_RELIABLE_BARS} bars (two years of daily "
                "data); use more history or set features.normalization_window.",
                UserWarning,
                stacklevel=2,
            )

        self.reset()

        results: list[BarRecord] = []
        # Only OHLCV and reference-asset closes are consumed; anything else in
        # the frame (dividends, symbols, timestamps) is ignored rather than
        # coerced to float.
        bar_columns = [
            c
            for c in df.columns
            if c in required or (str(c).startswith("ref_") and str(c).endswith("_close"))
        ]
        for idx, row in df[bar_columns].iterrows():
            bar: dict[str, float] = {str(k): float(v) for k, v in row.items()}
            state = self.step(bar, timestamp=str(idx))
            results.append(self._state_to_record(state))

        return pd.DataFrame(results, index=df.index)

    def get_state_report(self) -> StateReport:
        """Return current system state summary."""
        return {
            "bar_count": self._bar_count,
            "warmup_bars": self.warmup_bars,
            "is_warmed_up": self._bar_count >= self.warmup_bars,
            "transition_matrix": self._transition_engine.get_transition_matrix(),
        }

    def forecast(self, horizon: int = 10) -> RegimeForecast | None:
        """Forecast regime probabilities k steps ahead from current state.

        Step k of the forecast is the current posterior propagated k bars
        through the learned transition matrix. Returns None if the pipeline
        hasn't classified a bar yet.
        """
        prev = self._transition_engine._prev_regime
        if prev is None or self._current_probabilities is None:
            return None

        tm = self._transition_engine.get_transition_matrix()
        return forecast_regimes(tm, prev, self._current_probabilities, horizon=horizon)

    def reset(self) -> None:
        self._feature_engine.reset()
        self._transition_engine.reset()
        self._stabilization_engine.reset()
        self._risk_engine.reset()
        self._bar_count = 0
        self._current_probabilities = None

    @staticmethod
    def _state_to_record(state: BarState) -> BarRecord:
        """Convert a BarState to a flat dict for DataFrame construction.

        Always emits the full column schema so warmup-only runs still produce
        feature/probability columns (filled with None) rather than a sparse
        frame that crashes downstream dashboards.
        """
        record: BarRecord = {
            "feat_volatility": None,
            "feat_trend": None,
            "feat_drawdown": None,
            "feat_corr_stress": None,
            "feat_shock": None,
            "raw_prob_CALM_TREND": None,
            "raw_prob_VOLATILE_TREND": None,
            "raw_prob_CHOP": None,
            "raw_prob_RISK_OFF": None,
            "post_prob_CALM_TREND": None,
            "post_prob_VOLATILE_TREND": None,
            "post_prob_CHOP": None,
            "post_prob_RISK_OFF": None,
            "stabilized_regime": (
                state.stabilized_regime.name if state.stabilized_regime is not None else None
            ),
            "risk_adjusted_regime": (
                state.risk_adjusted_regime.name if state.risk_adjusted_regime is not None else None
            ),
            # The two-state view that real-data validation supports; the four-way
            # regime columns are experimental (docs/VALIDATION.md).
            "risk_state": (
                None
                if state.risk_adjusted_regime is None
                else "RISK_OFF"
                if state.risk_adjusted_regime == Regime.RISK_OFF
                else "NOT_RISK_OFF"
            ),
            "risk_overlays": state.risk_overlays if state.risk_overlays else None,
        }

        if state.features is not None:
            f = state.features
            record["feat_volatility"] = f.volatility
            record["feat_trend"] = f.trend_strength
            record["feat_drawdown"] = f.drawdown_pressure
            record["feat_corr_stress"] = f.correlation_stress
            record["feat_shock"] = f.shock_intensity

        if state.raw_probabilities is not None:
            for regime in Regime:
                record[f"raw_prob_{regime.name}"] = state.raw_probabilities[regime]  # type: ignore[literal-required]

        if state.posterior_probabilities is not None:
            for regime in Regime:
                record[f"post_prob_{regime.name}"] = state.posterior_probabilities[regime]  # type: ignore[literal-required]

        return record
