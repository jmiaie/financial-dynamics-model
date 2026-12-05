"""Phase 0: Feature Engine -- composes indicators and normalizer."""

from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd

from financial_dynamics.config import FeatureConfig
from financial_dynamics.phase0_features.indicators import (
    compute_correlation_stress,
    compute_cross_asset_stress,
    compute_drawdown_pressure,
    compute_ewma_volatility,
    compute_shock_intensity,
    compute_trend_strength,
)
from financial_dynamics.phase0_features.normalizer import FeatureNormalizer
from financial_dynamics.types import BarState, FeatureVector


def _align_price_history(values: list[float], length: int) -> pd.Series:
    """Right-align a price buffer onto ``length`` bars.

    A reference that starts late is shorter than the close buffer. Both are
    then wrapped in a Series with a fresh RangeIndex, which pairs the oldest
    reference prices with the oldest closes and leaves the current bar without
    a reference return. Correlation stress at that bar is NaN, so the engine
    drops every bar until the shorter buffer catches up.
    """
    if len(values) < length:
        values = [float("nan")] * (length - len(values)) + values
    elif len(values) > length:
        values = values[-length:]
    return pd.Series(values, dtype=float)


def _usable_price(value: object) -> float | None:
    """Return a non-zero finite price, or None when the print is unusable.

    Non-finite closes are rejected so they cannot sit in a trend window. A zero
    close is finite, but the next ``pct_change`` divides by it and yields ±Inf.
    Rolling kurtosis of that Inf is NaN, and the engine then drops every bar
    whose correlation window still contains the bad return.
    """
    try:
        price = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not np.isfinite(price) or price == 0.0:
        return None
    return price


class FeatureEngine:
    """Phase 0: Transforms raw OHLCV bars into normalized 5D feature vectors.

    Supports both batch and incremental (streaming) operation.
    When reference asset data is available (columns named ref_*_close),
    uses cross-asset correlation stress instead of single-asset kurtosis.
    """

    def __init__(self, config: FeatureConfig | None = None):
        self.config = config or FeatureConfig()
        self.normalizer = FeatureNormalizer(self.config)
        self._close_buffer: deque[float] = deque(maxlen=self._buffer_capacity())
        self._ref_buffers: dict[str, deque[float]] = {}

    @property
    def _max_window(self) -> int:
        return max(
            self.config.volatility_span,
            self.config.trend_window,
            self.config.drawdown_window,
            self.config.correlation_window,
        )

    @property
    def warmup_bars(self) -> int:
        return self._max_window + 1

    def _buffer_capacity(self) -> int:
        """Bars retained for incremental indicators.

        Kept above the longest lookback so a later config change can still
        fill ``warmup_bars`` instead of stalling forever at the old maxlen.
        """
        return self._max_window + 10

    def _resize_buffer(self, buf: deque[float]) -> deque[float]:
        required = self._buffer_capacity()
        if buf.maxlen == required:
            return buf
        return deque(buf, maxlen=required)

    def _ensure_buffer_capacity(self) -> None:
        """Grow or shrink price buffers to match the current feature windows."""
        self._close_buffer = self._resize_buffer(self._close_buffer)
        for key in list(self._ref_buffers):
            self._ref_buffers[key] = self._resize_buffer(self._ref_buffers[key])

    def _compute_corr_stress(
        self,
        returns: pd.Series,
        ref_returns: dict[str, pd.Series] | None = None,
    ) -> pd.Series:
        """Compute correlation stress using cross-asset or single-asset method.

        Args:
            returns: Primary asset returns.
            ref_returns: Optional dict of reference asset returns.

        Returns:
            Correlation stress Series (same length as returns).
        """
        if ref_returns:
            return compute_cross_asset_stress(returns, ref_returns, self.config.correlation_window)
        return compute_correlation_stress(returns, self.config.correlation_window)

    def compute_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute all features for a historical DataFrame.

        Args:
            df: Must contain columns ['open', 'high', 'low', 'close', 'volume'].

        Returns:
            DataFrame with columns for each raw and normalized feature.
        """
        close = df["close"]
        returns = close.pct_change()

        ref_cols = [c for c in df.columns if c.startswith("ref_") and c.endswith("_close")]
        ref_returns = {col: df[col].pct_change() for col in ref_cols} if ref_cols else None
        corr_stress = self._compute_corr_stress(returns, ref_returns)

        raw = pd.DataFrame(
            {
                "volatility": compute_ewma_volatility(returns, self.config.volatility_span),
                "trend_strength": compute_trend_strength(close, self.config.trend_window),
                "drawdown_pressure": compute_drawdown_pressure(close, self.config.drawdown_window),
                "correlation_stress": corr_stress,
                "shock_intensity": compute_shock_intensity(returns, self.config.correlation_window),
            },
            index=df.index,
        )

        normalized_rows: list[np.ndarray] = []
        self.normalizer.reset()
        for _, row in raw.iterrows():
            vals = np.asarray(row.values)
            if np.isnan(vals).any():
                normalized_rows.append(np.full(5, np.nan))
            else:
                normalized_rows.append(self.normalizer.update(vals))

        normalized = pd.DataFrame(
            normalized_rows,
            index=df.index,
            columns=[f"norm_{c}" for c in raw.columns],
        )

        return pd.concat([raw, normalized], axis=1)

    def update(self, bar_state: BarState) -> BarState:
        """Incremental update for a single bar.

        Reads bar_state.ohlcv, computes features, writes bar_state.features.
        Returns None for features if not enough warmup data.
        """
        if "close" not in bar_state.ohlcv:
            raise KeyError(
                f"Bar is missing required key 'close'. Got keys: {sorted(bar_state.ohlcv.keys())}"
            )
        self._ensure_buffer_capacity()
        close_value = _usable_price(bar_state.ohlcv["close"])
        # Leave the lookback unchanged when this print cannot be used. Trend
        # regression rejects any window that contains a NaN, and a zero close
        # makes the following return Inf, which clears regimes for the whole
        # correlation window. Returning before the ref update keeps those
        # buffers aligned with the closes that were actually kept.
        if close_value is None:
            bar_state.features = None
            return bar_state
        self._close_buffer.append(close_value)

        for key, value in bar_state.ohlcv.items():
            if key.startswith("ref_") and key.endswith("_close"):
                ref_price = _usable_price(value)
                buf = self._ref_buffers.get(key)
                if ref_price is None:
                    # Carry the last good reference forward so this bar still
                    # has one sample. Skipping the append would shift every
                    # later cross-asset correlation by one bar; appending the
                    # zero or NaN would wipe the next correlation window.
                    if buf is None or len(buf) == 0:
                        continue
                    ref_price = buf[-1]
                elif buf is None:
                    buf = deque(maxlen=self._buffer_capacity())
                    self._ref_buffers[key] = buf
                buf.append(ref_price)

        # A reference seen on earlier bars but absent from this one still needs
        # a sample for this bar. Without it the buffer falls one bar behind the
        # closes, and right-aligning it pairs every older reference price with
        # the wrong close for as long as both buffers stay full.
        for key, buf in self._ref_buffers.items():
            if key not in bar_state.ohlcv and len(buf) > 0:
                buf.append(buf[-1])

        if len(self._close_buffer) < self.warmup_bars:
            bar_state.features = None
            return bar_state

        close_values = list(self._close_buffer)
        close_series = _align_price_history(close_values, len(close_values))
        returns = close_series.pct_change().dropna()
        if returns.empty:
            # All-NaN / non-finite closes leave no usable returns; iloc[-1]
            # on empty indicator series would raise IndexError.
            bar_state.features = None
            return bar_state

        ref_returns: dict[str, pd.Series] | None = None
        if self._ref_buffers:
            ref_returns = {}
            for ref_key, buf in self._ref_buffers.items():
                if len(buf) >= self.warmup_bars:
                    # Pad to the close buffer so index i is the same bar.
                    ref_series = _align_price_history(list(buf), len(close_values))
                    ref_returns[ref_key] = ref_series.pct_change().dropna()
            if not ref_returns:
                ref_returns = None

        corr_stress_val = float(self._compute_corr_stress(returns, ref_returns).iloc[-1])

        raw = np.array(
            [
                float(compute_ewma_volatility(returns, self.config.volatility_span).iloc[-1]),
                float(compute_trend_strength(close_series, self.config.trend_window).iloc[-1]),
                float(
                    compute_drawdown_pressure(close_series, self.config.drawdown_window).iloc[-1]
                ),
                corr_stress_val,
                float(compute_shock_intensity(returns, self.config.correlation_window).iloc[-1]),
            ]
        )

        if not np.isfinite(raw).all():
            bar_state.features = None
            return bar_state

        normalized = self.normalizer.update(raw)
        bar_state.features = FeatureVector.from_array(normalized)
        return bar_state

    def reset(self) -> None:
        self._close_buffer.clear()
        self._ref_buffers.clear()
        self.normalizer.reset()
