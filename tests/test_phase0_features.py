"""Tests for Phase 0: Feature Engineering."""

import numpy as np
import pandas as pd
import pytest

from financial_dynamics.config import FeatureConfig
from financial_dynamics.phase0_features.feature_engine import (
    FeatureEngine,
    _align_price_history,
)
from financial_dynamics.phase0_features.indicators import (
    compute_correlation_stress,
    compute_cross_asset_stress,
    compute_drawdown_pressure,
    compute_ewma_volatility,
    compute_shock_intensity,
    compute_trend_strength,
)
from financial_dynamics.phase0_features.normalizer import FeatureNormalizer
from financial_dynamics.types import BarState


class TestIndicators:
    def test_ewma_volatility_shape(self, calm_trend_data):
        returns = calm_trend_data["close"].pct_change()
        vol = compute_ewma_volatility(returns, span=20)
        assert len(vol) == len(returns)
        assert vol.iloc[25:].notna().all()

    def test_ewma_volatility_positive(self, calm_trend_data):
        returns = calm_trend_data["close"].pct_change()
        vol = compute_ewma_volatility(returns, span=20).dropna()
        assert (vol >= 0).all()

    def test_calm_volatility_lower_than_volatile(self, calm_trend_data, volatile_trend_data):
        calm_ret = calm_trend_data["close"].pct_change()
        vol_ret = volatile_trend_data["close"].pct_change()
        calm_vol = compute_ewma_volatility(calm_ret, 20).dropna().mean()
        vol_vol = compute_ewma_volatility(vol_ret, 20).dropna().mean()
        assert calm_vol < vol_vol

    def test_trend_strength_shape(self, calm_trend_data):
        ts = compute_trend_strength(calm_trend_data["close"], window=14)
        assert len(ts) == len(calm_trend_data)

    def test_trend_strength_nonnegative(self, calm_trend_data):
        ts = compute_trend_strength(calm_trend_data["close"], window=14).dropna()
        assert (ts >= 0).all()

    def test_chop_has_low_trend(self, chop_data, volatile_trend_data):
        chop_trend = compute_trend_strength(chop_data["close"], 14).dropna().mean()
        vol_trend = compute_trend_strength(volatile_trend_data["close"], 14).dropna().mean()
        assert chop_trend < vol_trend

    def test_drawdown_pressure_range(self, calm_trend_data):
        dd = compute_drawdown_pressure(calm_trend_data["close"], window=60)
        valid = dd.dropna()
        assert (valid >= 0).all()
        assert (valid <= 1).all()

    def test_drawdown_zero_at_peak(self):
        prices = pd.Series([100, 101, 102, 103, 104])
        dd = compute_drawdown_pressure(prices, window=5)
        assert dd.iloc[-1] == pytest.approx(0.0)

    def test_correlation_stress_nonneg(self, volatile_trend_data):
        returns = volatile_trend_data["close"].pct_change()
        cs = compute_correlation_stress(returns, window=20).dropna()
        assert (cs >= 0).all()

    def test_shock_intensity_shape(self, calm_trend_data):
        returns = calm_trend_data["close"].pct_change()
        shock = compute_shock_intensity(returns, window=20)
        assert len(shock) == len(returns)

    def test_shock_intensity_nonneg(self, calm_trend_data):
        returns = calm_trend_data["close"].pct_change()
        shock = compute_shock_intensity(returns, window=20).dropna()
        assert (shock >= 0).all()


class TestNormalizer:
    def test_output_shape(self):
        config = FeatureConfig()
        norm = FeatureNormalizer(config)
        for _ in range(30):
            result = norm.update(np.random.rand(5))
        assert result.shape == (5,)

    def test_zscore_output_bounded(self):
        config = FeatureConfig(normalization_method="zscore")
        norm = FeatureNormalizer(config)
        for _ in range(50):
            result = norm.update(np.random.rand(5))
        # Sigmoid-squashed output should be in [0, 1] * weights
        assert (result >= 0).all()
        assert (result <= 1.0 * max(config.feature_weights) + 0.01).all()

    def test_minmax_output_bounded(self):
        config = FeatureConfig(normalization_method="minmax")
        norm = FeatureNormalizer(config)
        for _ in range(50):
            result = norm.update(np.random.rand(5))
        assert (result >= 0).all()
        assert (result <= 1.01).all()

    def test_invalid_method_raises_value_error(self):
        """Cover normalizer.py line 24: invalid normalization_method."""
        config = FeatureConfig(normalization_method="invalid_method")
        with pytest.raises(ValueError, match="Unsupported normalization_method"):
            FeatureNormalizer(config)

    def test_reset_clears_state(self):
        config = FeatureConfig()
        norm = FeatureNormalizer(config)
        for _ in range(10):
            norm.update(np.random.rand(5))
        norm.reset()
        assert len(norm._history) == 0


class TestFeatureEngine:
    def test_batch_output_columns(self, calm_trend_data):
        engine = FeatureEngine()
        result = engine.compute_batch(calm_trend_data)
        expected_cols = [
            "volatility",
            "trend_strength",
            "drawdown_pressure",
            "correlation_stress",
            "shock_intensity",
            "norm_volatility",
            "norm_trend_strength",
            "norm_drawdown_pressure",
            "norm_correlation_stress",
            "norm_shock_intensity",
        ]
        for col in expected_cols:
            assert col in result.columns

    def test_batch_output_length(self, calm_trend_data):
        engine = FeatureEngine()
        result = engine.compute_batch(calm_trend_data)
        assert len(result) == len(calm_trend_data)

    def test_streaming_warmup(self):
        engine = FeatureEngine()
        state = BarState(ohlcv={"close": 100.0})
        engine.update(state)
        assert state.features is None

    def test_streaming_produces_features(self, calm_trend_data):
        engine = FeatureEngine()
        last_state = None
        for _, row in calm_trend_data.iterrows():
            state = BarState(ohlcv=row.to_dict())
            engine.update(state)
            last_state = state
        assert last_state.features is not None
        arr = last_state.features.to_array()
        assert arr.shape == (5,)
        assert not np.isnan(arr).any()

    def test_warmup_bars_property(self):
        config = FeatureConfig(
            volatility_span=20, trend_window=14, drawdown_window=60, correlation_window=20
        )
        engine = FeatureEngine(config)
        assert engine.warmup_bars == 61

    def test_buffer_grows_when_lookback_increases(self):
        """A full buffer must expand after the lookback grows, then classify."""
        rng = np.random.default_rng(7)
        prices = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, 120)))
        engine = FeatureEngine()
        assert engine._close_buffer.maxlen == 70

        for price in prices[:80]:
            engine.update(
                BarState(
                    ohlcv={
                        "open": price,
                        "high": price,
                        "low": price,
                        "close": price,
                        "volume": 1,
                    }
                )
            )
        assert len(engine._close_buffer) == 70

        engine.config.drawdown_window = 90
        assert engine.warmup_bars == 91
        last = None
        for price in prices[80:]:
            last = BarState(
                ohlcv={
                    "open": price,
                    "high": price,
                    "low": price,
                    "close": price,
                    "volume": 1,
                }
            )
            engine.update(last)

        assert engine._close_buffer.maxlen == 100
        assert len(engine._close_buffer) == 100
        assert last is not None
        assert last.features is not None

    def test_zero_close_is_left_out_of_the_lookback(self):
        """Zero must not be stored; the following bar still produces features."""
        engine = FeatureEngine()
        n = engine.warmup_bars + 5
        prices = np.linspace(100.0, 120.0, n)
        bad = engine.warmup_bars
        last = None
        for i, price in enumerate(prices):
            close = 0.0 if i == bad else float(price)
            state = BarState(
                ohlcv={
                    "close": close,
                    "ref_SPY_close": float(price) * 0.5,
                }
            )
            engine.update(state)
            last = state
            if i == bad:
                assert state.features is None
        assert last is not None
        assert last.features is not None
        assert np.isfinite(last.features.to_array()).all()
        assert 0.0 not in engine._close_buffer
        assert len(engine._ref_buffers["ref_SPY_close"]) == len(engine._close_buffer)

    def test_zero_ref_is_carried_forward(self):
        """A zero reference is replaced with the previous price, not appended."""
        engine = FeatureEngine()
        n = engine.warmup_bars + 5
        prices = np.linspace(100.0, 120.0, n)
        bad = engine.warmup_bars
        last = None
        for i, price in enumerate(prices):
            ref = 0.0 if i == bad else float(price) * 0.5
            state = BarState(ohlcv={"close": float(price), "ref_SPY_close": ref})
            engine.update(state)
            last = state
        assert last is not None
        assert last.features is not None
        ref_buf = list(engine._ref_buffers["ref_SPY_close"])
        assert 0.0 not in ref_buf
        assert len(ref_buf) == len(engine._close_buffer)
        assert ref_buf[bad] == pytest.approx(float(prices[bad - 1]) * 0.5)

    def test_late_reference_is_right_aligned(self):
        """A shorter ref buffer must still score the current bar.

        Left-aligning on a fresh RangeIndex makes the latest primary return
        miss its reference, so correlation stress is NaN and the bar is dropped.
        """
        engine = FeatureEngine()
        n = engine._buffer_capacity() + 20
        lead = 25
        t = np.linspace(0.0, 6.0 * np.pi, n)
        prices = 100.0 + np.linspace(0.0, 20.0, n) + np.sin(t)
        caught_gap = False
        for i, price in enumerate(prices):
            ref: float | None = None if i < lead else float(prices[i]) * 0.5
            state = BarState(
                ohlcv={
                    "close": float(price),
                    "ref_TLT_close": np.nan if ref is None else ref,
                }
            )
            engine.update(state)
            buf = engine._ref_buffers.get("ref_TLT_close")
            if buf is None:
                continue
            if not (len(buf) >= engine.warmup_bars and len(buf) < len(engine._close_buffer)):
                continue
            caught_gap = True
            close_values = list(engine._close_buffer)
            ref_values = list(buf)
            window = engine.config.correlation_window
            unaligned = compute_cross_asset_stress(
                pd.Series(close_values).pct_change().dropna(),
                {"ref": pd.Series(ref_values).pct_change().dropna()},
                window,
            ).iloc[-1]
            aligned = compute_cross_asset_stress(
                pd.Series(close_values).pct_change().dropna(),
                {"ref": _align_price_history(ref_values, len(close_values)).pct_change().dropna()},
                window,
            ).iloc[-1]
            assert not np.isfinite(unaligned)
            assert np.isfinite(aligned)
            assert state.features is not None
            assert np.isfinite(state.features.to_array()).all()
        assert caught_gap

    def test_all_nan_closes_do_not_indexerror(self):
        """NaN prices after warmup used to hit iloc[-1] on an empty returns series."""
        engine = FeatureEngine()
        last_state = None
        for _ in range(engine.warmup_bars + 5):
            state = BarState(ohlcv={"close": float("nan")})
            engine.update(state)
            last_state = state
        assert last_state is not None
        assert last_state.features is None

    def test_flat_reference_does_not_blank_features(self):
        """A reference that stops moving has an undefined correlation.

        A halted or forward-filled reference has zero variance, so the rolling
        correlation is NaN. Each bar was then dropped for as long as the
        reference stayed flat, which is forever for a delisted reference.
        """
        engine = FeatureEngine()
        n = engine.warmup_bars + 60
        t = np.linspace(0.0, 6.0 * np.pi, n)
        prices = 100.0 + np.linspace(0.0, 20.0, n) + np.sin(t)
        stop = engine.warmup_bars + 10
        blanks = 0
        for i, price in enumerate(prices):
            ref = float(prices[i]) * 0.5 if i < stop else np.nan
            state = BarState(ohlcv={"close": float(price), "ref_TLT_close": ref})
            engine.update(state)
            if i >= engine.warmup_bars and state.features is None:
                blanks += 1
        assert blanks == 0
        assert state.features is not None
        assert np.isfinite(state.features.to_array()).all()

    def test_absent_reference_key_keeps_buffers_aligned(self):
        """A bar without the ref key must carry the reference forward.

        Appending nothing leaves the ref buffer one bar behind the closes.
        Right-aligning it then pairs every older reference price with the
        wrong close until the buffer is cleared.
        """
        n = FeatureEngine()._buffer_capacity() + 40
        t = np.linspace(0.0, 6.0 * np.pi, n)
        prices = 100.0 + np.linspace(0.0, 20.0, n) + np.sin(t)
        refs = 50.0 + np.cos(t * 0.7) * 3.0
        gap = n // 2

        def run(missing: str) -> list[float | None]:
            engine = FeatureEngine()
            out: list[float | None] = []
            for i, price in enumerate(prices):
                bar: dict[str, float] = {"close": float(price), "ref_TLT_close": float(refs[i])}
                if i == gap:
                    if missing == "absent":
                        del bar["ref_TLT_close"]
                    else:
                        bar["ref_TLT_close"] = float("nan")
                state = BarState(ohlcv=bar)
                engine.update(state)
                out.append(None if state.features is None else state.features.correlation_stress)
                assert len(engine._ref_buffers["ref_TLT_close"]) == len(engine._close_buffer)
            return out

        assert run("absent") == run("nan")
