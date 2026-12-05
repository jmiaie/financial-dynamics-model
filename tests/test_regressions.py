"""Regression tests for defects found in the v1.2.1 audit."""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap

import numpy as np
import pandas as pd
import pytest

from financial_dynamics.data_loader import _align_reference
from financial_dynamics.persistence import load_state, save_state
from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.signals import SignalDetector, SignalType
from financial_dynamics.types import BarState, Regime, RegimeProbabilities


def _state(regime: Regime) -> BarState:
    probs = np.full(4, 0.1)
    probs[int(regime)] = 0.7
    state = BarState()
    state.risk_adjusted_regime = regime
    state.posterior_probabilities = RegimeProbabilities(probs=probs)
    return state


class TestImportWithoutOptionalDependencies:
    def test_package_import_does_not_load_plotting_libraries(self):
        """A base install has no plotly; importing the package must not need it."""
        code = textwrap.dedent(
            """
            import sys
            import financial_dynamics
            from financial_dynamics import FinancialDynamicsPipeline, PipelineConfig
            loaded = [m for m in ("plotly", "matplotlib", "streamlit") if m in sys.modules]
            assert not loaded, loaded
            """
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env={"PYTHONPATH": "src"},
        )
        assert result.returncode == 0, result.stderr

    def test_lazy_visualization_exports_resolve(self):
        import financial_dynamics

        assert callable(financial_dynamics.build_regime_vol_map)
        assert callable(financial_dynamics.SystemDashboard)
        with pytest.raises(AttributeError):
            _ = financial_dynamics.does_not_exist


class TestForecastHorizon:
    def test_first_step_is_one_transition_ahead(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        results = pipeline.run(df)

        forecast = pipeline.forecast(horizon=3)
        assert forecast is not None

        last = results.dropna(subset=["risk_adjusted_regime"]).iloc[-1]
        posterior = last[[f"post_prob_{r.name}" for r in Regime]].to_numpy(dtype=float)
        tm = pipeline.get_state_report()["transition_matrix"]

        np.testing.assert_allclose(forecast.current_probabilities.probs, posterior)
        np.testing.assert_allclose(forecast.horizon_probabilities[0].probs, posterior @ tm)
        np.testing.assert_allclose(
            forecast.horizon_probabilities[2].probs, posterior @ tm @ tm @ tm
        )

    def test_reset_clears_forecast_state(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        pipeline.run(df)
        pipeline.reset()
        assert pipeline.forecast() is None


class TestSignalIndexing:
    def test_bar_index_is_zero_based_position(self):
        detector = SignalDetector()
        detector.check(BarState())  # warmup bar, no regime yet
        detector.check(_state(Regime.CALM_TREND))
        signals = detector.check(_state(Regime.CHOP))

        changes = [s for s in signals if s.signal_type == SignalType.REGIME_CHANGE]
        assert [s.bar_index for s in changes] == [2]

    def test_bar_index_matches_results_row(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        pipeline = FinancialDynamicsPipeline()
        detector = SignalDetector()
        regimes: list[Regime | None] = []
        changes = []
        for _, row in df.iterrows():
            state = pipeline.step(row.to_dict())
            regimes.append(state.risk_adjusted_regime)
            changes.extend(
                s for s in detector.check(state) if s.signal_type == SignalType.REGIME_CHANGE
            )

        assert changes
        for signal in changes:
            assert regimes[signal.bar_index] == signal.regime
            assert regimes[signal.bar_index - 1] == signal.previous_regime

    def test_stabilized_signal_reports_previous_regime(self):
        detector = SignalDetector()
        stabilized = []
        for regime in [Regime.CALM_TREND] * 3 + [Regime.CHOP] * 3:
            stabilized.extend(
                s
                for s in detector.check(_state(regime))
                if s.signal_type == SignalType.REGIME_STABILIZED
            )

        assert [s.regime for s in stabilized] == [Regime.CALM_TREND, Regime.CHOP]
        assert [s.previous_regime for s in stabilized] == [None, Regime.CALM_TREND]


class TestRunIgnoresUnrelatedColumns:
    def test_non_numeric_columns_do_not_crash(self, synthetic_ohlcv):
        df, _ = synthetic_ohlcv
        plain = FinancialDynamicsPipeline().run(df)

        extra = df.copy()
        extra["symbol"] = "SPY"
        extra["dividends"] = 0.0
        with_extra = FinancialDynamicsPipeline().run(extra)

        pd.testing.assert_series_equal(
            plain["risk_adjusted_regime"], with_extra["risk_adjusted_regime"]
        )


class TestMultiAssetPersistence:
    @staticmethod
    def _frame(n: int = 200) -> pd.DataFrame:
        rng = np.random.default_rng(7)
        close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        ref = 20 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
        return pd.DataFrame(
            {
                "open": close,
                "high": close * 1.002,
                "low": close * 0.998,
                "close": close,
                "volume": 1000.0,
                "ref_VIX_close": ref,
            }
        )

    def test_resume_with_reference_assets_matches_uninterrupted_run(self, tmp_path):
        df = self._frame()
        split = 150

        uninterrupted = FinancialDynamicsPipeline()
        expected = [uninterrupted.step(row.to_dict()) for _, row in df.iterrows()][split:]

        first = FinancialDynamicsPipeline()
        for _, row in df.iloc[:split].iterrows():
            first.step(row.to_dict())
        path = tmp_path / "state.json"
        save_state(first, path)

        resumed = load_state(path)
        actual = [resumed.step(row.to_dict()) for _, row in df.iloc[split:].iterrows()]

        for want, got in zip(expected, actual, strict=True):
            assert got.risk_adjusted_regime == want.risk_adjusted_regime
            assert got.features is not None and want.features is not None
            np.testing.assert_allclose(got.features.to_array(), want.features.to_array())

    def test_rejects_unknown_state_version(self, tmp_path):
        path = tmp_path / "state.json"
        save_state(FinancialDynamicsPipeline(), path)
        data = json.loads(path.read_text())
        data["version"] = 99
        path.write_text(json.dumps(data))

        with pytest.raises(ValueError, match="Unsupported pipeline state version"):
            load_state(path)

    def test_reads_version_one_files(self, tmp_path):
        path = tmp_path / "state.json"
        save_state(FinancialDynamicsPipeline(), path)
        data = json.loads(path.read_text())
        data["version"] = 1
        del data["feature_engine"]["ref_buffers"]
        path.write_text(json.dumps(data))

        assert isinstance(load_state(path), FinancialDynamicsPipeline)


class TestReferenceAlignment:
    def test_daily_bars_from_different_exchange_time_zones_align(self):
        primary = pd.date_range("2024-01-02", periods=5, freq="B", tz="America/New_York")
        reference = pd.Series(
            [10.0, 11.0, 12.0, 13.0, 14.0],
            index=pd.date_range("2024-01-02", periods=5, freq="B", tz="America/Chicago"),
        )

        # Exact-timestamp matching finds nothing: midnight differs by an hour.
        assert reference.reindex(primary).isna().all()

        aligned = _align_reference(reference, primary, "1d")
        assert aligned.tolist() == [10.0, 11.0, 12.0, 13.0, 14.0]
        assert aligned.index.equals(primary)

    def test_missing_reference_session_is_carried_forward(self):
        primary = pd.date_range("2024-01-02", periods=4, freq="B", tz="America/New_York")
        reference = pd.Series(
            [10.0, 11.0, 13.0],
            index=pd.DatetimeIndex(
                ["2024-01-02", "2024-01-03", "2024-01-05"], tz="America/Chicago"
            ),
        )
        aligned = _align_reference(reference, primary, "1d")
        assert aligned.tolist() == [10.0, 11.0, 11.0, 13.0]

    def test_intraday_bars_align_on_instant(self):
        primary = pd.date_range("2024-01-02 09:30", periods=3, freq="h", tz="America/New_York")
        reference = pd.Series([1.0, 2.0, 3.0], index=primary.tz_convert("America/Chicago"))
        aligned = _align_reference(reference, primary, "1h")
        assert aligned.tolist() == [1.0, 2.0, 3.0]


class TestShortHistoryWarning:
    @staticmethod
    def _frame(n: int) -> pd.DataFrame:
        rng = np.random.default_rng(3)
        close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        return pd.DataFrame(
            {"open": close, "high": close, "low": close, "close": close, "volume": 1.0}
        )

    def test_warns_below_the_reliable_minimum(self):
        with pytest.warns(UserWarning, match="Only 300 bars supplied"):
            FinancialDynamicsPipeline().run(self._frame(300))

    def test_silent_with_enough_history(self, recwarn):
        from financial_dynamics.pipeline import MIN_RELIABLE_BARS

        FinancialDynamicsPipeline().run(self._frame(MIN_RELIABLE_BARS))
        assert not [w for w in recwarn if "bars supplied" in str(w.message)]

    def test_silent_with_a_trailing_window(self, recwarn):
        from financial_dynamics import PipelineConfig

        config = PipelineConfig()
        config.features.normalization_window = 252
        FinancialDynamicsPipeline(config).run(self._frame(300))
        assert not [w for w in recwarn if "bars supplied" in str(w.message)]
