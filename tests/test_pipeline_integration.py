"""Integration tests for the full Financial Dynamics Pipeline."""

import numpy as np
import pandas as pd
import pytest

from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.types import Regime


class TestPipelineIntegration:
    def test_run_produces_dataframe(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        assert isinstance(results, pd.DataFrame)
        assert len(results) == len(df)

    def test_output_columns_present(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        assert "stabilized_regime" in results.columns
        assert "risk_adjusted_regime" in results.columns

    def test_warmup_produces_nones(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        warmup = pipeline.warmup_bars
        # First warmup-1 rows should have no regime (last warmup row may produce)
        assert results["risk_adjusted_regime"].iloc[: warmup - 1].isna().all()

    def test_post_warmup_has_regimes(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        valid = results.dropna(subset=["risk_adjusted_regime"])
        assert len(valid) > 0
        for regime_name in valid["risk_adjusted_regime"]:
            assert regime_name in [r.name for r in Regime]

    def test_probabilities_sum_to_one(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        prob_cols = [f"post_prob_{r.name}" for r in Regime]
        valid = results.dropna(subset=prob_cols)
        for _, row in valid.iterrows():
            total = sum(row[col] for col in prob_cols)
            assert total == pytest.approx(1.0, abs=1e-6)

    def test_transition_matrix_valid(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        pipeline.run(df)
        report = pipeline.get_state_report()
        tm = report["transition_matrix"]
        assert tm.shape == (4, 4)
        for row in tm:
            assert row.sum() == pytest.approx(1.0)
            assert (row >= 0).all()

    def test_streaming_matches_batch(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv

        # Batch mode
        pipeline_batch = FinancialDynamicsPipeline()
        results_batch = pipeline_batch.run(df)

        # Streaming mode
        pipeline_stream = FinancialDynamicsPipeline()
        stream_regimes = []
        for _, row in df.iterrows():
            state = pipeline_stream.step(row.to_dict())
            regime = state.risk_adjusted_regime
            stream_regimes.append(regime.name if regime is not None else None)

        batch_regimes = results_batch["risk_adjusted_regime"].tolist()
        # Compare: batch uses NaN for missing, streaming uses None
        for s, b in zip(stream_regimes, batch_regimes, strict=True):
            if s is None:
                assert b is None or (isinstance(b, float) and np.isnan(b))
            else:
                assert s == b

    def test_reset_allows_rerun(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results1 = pipeline.run(df)
        results2 = pipeline.run(df)
        # Results should be identical after reset
        valid1 = results1.dropna(subset=["risk_adjusted_regime"])
        valid2 = results2.dropna(subset=["risk_adjusted_regime"])
        assert list(valid1["risk_adjusted_regime"]) == list(valid2["risk_adjusted_regime"])

    def test_state_report(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        pipeline.run(df)
        report = pipeline.get_state_report()
        assert report["bar_count"] == len(df)
        assert report["is_warmed_up"] is True
        assert "transition_matrix" in report

    def test_single_nan_close_does_not_wipe_following_regimes(self):
        """One missing close must not clear the next trend-window of regimes."""
        rng = np.random.default_rng(0)
        n = 180
        price = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n)))
        df = pd.DataFrame(
            {
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": np.full(n, 1000.0),
                "ref_SPY_close": price * 1.02,
            }
        )
        bad = 100
        df.loc[bad, "close"] = np.nan

        pipeline = FinancialDynamicsPipeline()
        trend_window = pipeline.config.features.trend_window
        results = pipeline.run(df)
        regimes = results["risk_adjusted_regime"]
        warmup = pipeline.warmup_bars

        assert pd.isna(regimes.iloc[bad])
        following = regimes.iloc[bad + 1 : bad + 1 + trend_window]
        assert len(following) == trend_window
        assert following.notna().all()
        assert int(regimes.iloc[warmup:].isna().sum()) == 1

    def test_zero_close_does_not_wipe_following_regimes(self):
        """A zero close must not clear the next correlation window of regimes.

        Zero is finite, so the non-finite guard lets it into the lookback.
        The next pct_change divides by zero, rolling kurtosis becomes NaN,
        and risk_adjusted_regime used to go null for correlation_window bars
        while the zero print itself was labeled an extreme RISK_OFF.
        """
        rng = np.random.default_rng(0)
        n = 180
        price = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n)))
        df = pd.DataFrame(
            {
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": np.full(n, 1000.0),
                "ref_SPY_close": price * 1.02,
            }
        )
        bad = 100
        df.loc[bad, "close"] = 0.0

        pipeline = FinancialDynamicsPipeline()
        corr_window = pipeline.config.features.correlation_window
        results = pipeline.run(df)
        regimes = results["risk_adjusted_regime"]
        warmup = pipeline.warmup_bars

        assert pd.isna(regimes.iloc[bad])
        following = regimes.iloc[bad + 1 : bad + 1 + corr_window]
        assert len(following) == corr_window
        assert following.notna().all()
        assert int(regimes.iloc[warmup:].isna().sum()) == 1

    def test_zero_ref_close_does_not_wipe_regimes(self):
        """One zero reference print must not null the primary regime path."""
        rng = np.random.default_rng(1)
        n = 180
        price = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n)))
        ref = 50 * np.exp(np.cumsum(rng.normal(0.0002, 0.008, n)))
        df = pd.DataFrame(
            {
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": np.full(n, 1000.0),
                "ref_TLT_close": ref,
            }
        )
        bad = 90
        df.loc[bad, "ref_TLT_close"] = 0.0

        pipeline = FinancialDynamicsPipeline()
        corr_window = pipeline.config.features.correlation_window
        results = pipeline.run(df)
        regimes = results["risk_adjusted_regime"]
        warmup = pipeline.warmup_bars

        window = regimes.iloc[bad : bad + 1 + corr_window]
        assert window.notna().all()
        assert int(regimes.iloc[warmup:].isna().sum()) == 0

    def test_late_reference_does_not_hole_regimes(self):
        """A reference that starts after the primary must not blank later bars.

        Leading unusable refs are not stored, so the ref buffer is shorter
        than the close buffer. Pairing those histories on a fresh RangeIndex
        leaves the current bar without a reference return. Correlation stress
        is then NaN, and risk_adjusted_regime goes null until the lengths match
        (buffer capacity minus warmup, 9 bars with the default windows).
        """
        n = 200
        t = np.linspace(0.0, 8.0 * np.pi, n)
        price = 100.0 + np.linspace(0.0, 30.0, n) + 2.0 * np.sin(t)
        ref = 50.0 + np.linspace(0.0, 15.0, n) + 1.5 * np.cos(t * 0.7)
        ref[:40] = np.nan
        df = pd.DataFrame(
            {
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": np.full(n, 1000.0),
                "ref_TLT_close": ref,
            }
        )

        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        regimes = results["risk_adjusted_regime"]
        warmup = pipeline.warmup_bars

        assert int(regimes.iloc[warmup:].isna().sum()) == 0

    def test_all_nan_closes_leave_regimes_unclassified(self):
        n = 80
        df = pd.DataFrame(
            {
                "open": np.full(n, np.nan),
                "high": np.full(n, np.nan),
                "low": np.full(n, np.nan),
                "close": np.full(n, np.nan),
                "volume": np.full(n, 0.0),
            }
        )
        results = FinancialDynamicsPipeline().run(df)
        assert len(results) == n
        assert results["risk_adjusted_regime"].isna().all()

    def test_short_data_doesnt_crash(self):
        df = pd.DataFrame(
            {
                "open": [100, 101],
                "high": [102, 103],
                "low": [99, 100],
                "close": [101, 102],
                "volume": [1000, 1100],
            }
        )
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        assert len(results) == 2
        assert results["risk_adjusted_regime"].isna().all()

    def test_longer_lookback_after_init_still_classifies(self, synthetic_ohlcv):
        """Raising a window on a live pipeline must not freeze the price buffer.

        Default drawdown window is 60, so the incremental buffer starts at
        maxlen 70. A later drawdown_window of 90 needs 91 bars. If maxlen
        stays 70, warmup can never complete and every regime is null.
        """
        from financial_dynamics.config import PipelineConfig

        df, _ = synthetic_ohlcv
        cfg = PipelineConfig()
        cfg.features.drawdown_window = 90
        from_start = FinancialDynamicsPipeline(cfg)

        late = FinancialDynamicsPipeline()
        late.config.features.drawdown_window = 90

        expected = from_start.run(df)["risk_adjusted_regime"]
        actual = late.run(df)["risk_adjusted_regime"]

        assert int(expected.notna().sum()) > 0
        pd.testing.assert_series_equal(actual, expected)

    def test_warmup_only_emits_feature_and_prob_columns(self):
        """Warmup-only frames must still expose the dashboard column schema.

        Downstream viz used to KeyError when no bar cleared warmup and
        feat_*/post_prob_* keys were omitted from the records.
        """
        n = 30
        df = pd.DataFrame(
            {
                "open": np.linspace(100, 103, n),
                "high": np.linspace(101, 104, n),
                "low": np.linspace(99, 102, n),
                "close": np.linspace(100.5, 103.5, n),
                "volume": np.full(n, 1000),
            }
        )
        results = FinancialDynamicsPipeline().run(df)
        feat_cols = [
            "feat_volatility",
            "feat_trend",
            "feat_drawdown",
            "feat_corr_stress",
            "feat_shock",
        ]
        prob_cols = [f"post_prob_{r.name}" for r in Regime]
        for col in feat_cols + prob_cols:
            assert col in results.columns
        assert results[feat_cols].isna().all().all()
        assert results["risk_adjusted_regime"].isna().all()

    def test_trailing_nan_close_does_not_wipe_prior_regimes(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        df = df.copy()
        df.loc[df.index[-1], "close"] = np.nan
        results = FinancialDynamicsPipeline().run(df)
        assert results["risk_adjusted_regime"].notna().sum() > 0
        assert pd.isna(results["risk_adjusted_regime"].iloc[-1])

    def test_all_nan_closes_do_not_crash(self):
        n = 80
        df = pd.DataFrame(
            {
                "open": np.full(n, np.nan),
                "high": np.full(n, np.nan),
                "low": np.full(n, np.nan),
                "close": np.full(n, np.nan),
                "volume": np.full(n, 0.0),
            }
        )
        results = FinancialDynamicsPipeline().run(df)
        assert len(results) == n
        assert results["risk_adjusted_regime"].isna().all()

    def test_flat_reference_does_not_wipe_regimes(self):
        """A reference that goes flat must not null every later regime."""
        n = 200
        t = np.linspace(0.0, 8.0 * np.pi, n)
        price = 100.0 + np.linspace(0.0, 30.0, n) + 2.0 * np.sin(t)
        ref = 50.0 + np.linspace(0.0, 15.0, n) + 1.5 * np.cos(t * 0.7)
        ref[120:] = ref[119]
        df = pd.DataFrame(
            {
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": np.full(n, 1000.0),
                "ref_TLT_close": ref,
            }
        )
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)
        warmup = pipeline.warmup_bars
        assert int(results["risk_adjusted_regime"].iloc[warmup:].isna().sum()) == 0
