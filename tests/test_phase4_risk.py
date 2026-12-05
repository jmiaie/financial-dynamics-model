"""Tests for Phase 4: Risk Conditioning."""

import numpy as np
import pytest

from financial_dynamics.config import RiskConfig
from financial_dynamics.phase4_risk.chop_suppression import ChopDominanceSuppressor
from financial_dynamics.phase4_risk.overextension import OverextensionRebalancer
from financial_dynamics.phase4_risk.risk_overlay import RiskConditioningEngine
from financial_dynamics.types import BarState, FeatureVector, Regime, RegimeProbabilities


class TestOverextension:
    def test_no_suppression_short_history(self):
        rebal = OverextensionRebalancer(window=50, decay=0.02)
        probs = np.array([0.7, 0.1, 0.1, 0.1])
        result = rebal.compute_suppression(probs)
        np.testing.assert_array_equal(result, probs)

    def test_suppression_after_dominance(self):
        rebal = OverextensionRebalancer(window=50, decay=0.02)
        for _ in range(60):
            rebal.record(Regime.CALM_TREND)

        probs = np.array([0.7, 0.1, 0.1, 0.1])
        result = rebal.compute_suppression(probs)
        assert result.sum() == pytest.approx(1.0)
        # CALM_TREND probability should be reduced
        assert result[0] < probs[0]

    def test_output_sums_to_one(self):
        rebal = OverextensionRebalancer(window=20, decay=0.05)
        for _ in range(30):
            rebal.record(Regime.CHOP)
        probs = np.array([0.2, 0.2, 0.5, 0.1])
        result = rebal.compute_suppression(probs)
        assert result.sum() == pytest.approx(1.0)

    def test_reset(self):
        rebal = OverextensionRebalancer(window=20)
        for _ in range(25):
            rebal.record(Regime.CALM_TREND)
        rebal.reset()
        assert len(rebal._history) == 0


class TestChopSuppression:
    def test_no_penalty_short_history(self):
        cs = ChopDominanceSuppressor(window=30, penalty=0.1)
        probs = np.array([0.3, 0.1, 0.5, 0.1])
        result = cs.compute_penalty(probs)
        np.testing.assert_array_equal(result, probs)

    def test_penalty_on_calm_chop_loop(self):
        cs = ChopDominanceSuppressor(window=30, penalty=0.1)
        for i in range(35):
            cs.record(Regime.CALM_TREND if i % 2 == 0 else Regime.CHOP)

        probs = np.array([0.3, 0.1, 0.5, 0.1])
        result = cs.compute_penalty(probs)
        assert result.sum() == pytest.approx(1.0)
        # CHOP and CALM should be penalized
        assert result[int(Regime.CHOP)] < probs[int(Regime.CHOP)]

    def test_no_penalty_with_diverse_regimes(self):
        cs = ChopDominanceSuppressor(window=30, penalty=0.1)
        regimes = [Regime.CALM_TREND, Regime.VOLATILE_TREND, Regime.CHOP, Regime.RISK_OFF]
        for i in range(35):
            cs.record(regimes[i % 4])

        probs = np.array([0.25, 0.25, 0.25, 0.25])
        result = cs.compute_penalty(probs)
        np.testing.assert_array_almost_equal(result, probs)


class TestRiskConditioningEngine:
    def test_produces_final_regime(self):
        engine = RiskConditioningEngine()
        state = BarState()
        state.features = FeatureVector(0.1, 0.8, 0.05, 0.1, 0.1)
        state.stabilized_regime = Regime.CALM_TREND
        state.posterior_probabilities = RegimeProbabilities(probs=np.array([0.7, 0.1, 0.1, 0.1]))
        engine.update(state)
        assert state.risk_adjusted_regime is not None
        assert isinstance(state.risk_adjusted_regime, Regime)

    def test_skips_if_not_stabilized(self):
        engine = RiskConditioningEngine()
        state = BarState()
        engine.update(state)
        assert state.risk_adjusted_regime is None

    def test_no_probs_assigns_stabilized_directly(self):
        """Cover lines 46-47: when probs is None, risk_adjusted_regime = stabilized_regime."""
        engine = RiskConditioningEngine()
        state = BarState()
        state.stabilized_regime = Regime.VOLATILE_TREND
        # No posterior_probabilities or raw_probabilities set
        engine.update(state)
        assert state.risk_adjusted_regime == Regime.VOLATILE_TREND

    def test_riskoff_confirmation_returns_false_when_features_none(self):
        """Cover line 85: _check_riskoff_confirmation returns False when features is None."""
        engine = RiskConditioningEngine()
        state = BarState()
        state.stabilized_regime = Regime.RISK_OFF
        state.posterior_probabilities = RegimeProbabilities(probs=np.array([0.1, 0.1, 0.1, 0.7]))
        # features is None
        engine.update(state)
        assert state.risk_overlays.get("riskoff_confirmed") is False

    def test_riskoff_not_confirmed_without_stressors(self):
        engine = RiskConditioningEngine()
        state = BarState()
        state.features = FeatureVector(0.1, 0.2, 0.1, 0.1, 0.1)  # Low stress
        state.stabilized_regime = Regime.RISK_OFF
        state.posterior_probabilities = RegimeProbabilities(probs=np.array([0.1, 0.1, 0.1, 0.7]))
        engine.update(state)
        assert state.risk_overlays.get("riskoff_confirmed") is False

    def test_riskoff_confirmed_with_stressors(self):
        config = RiskConfig(riskoff_confirmation_count=3)
        engine = RiskConditioningEngine(config)
        state = BarState()
        state.features = FeatureVector(0.9, 0.1, 0.8, 0.9, 0.9)  # High stress everywhere
        state.stabilized_regime = Regime.RISK_OFF
        state.posterior_probabilities = RegimeProbabilities(
            probs=np.array([0.05, 0.05, 0.05, 0.85])
        )
        engine.update(state)
        assert state.risk_overlays.get("riskoff_confirmed") is True
        assert state.risk_adjusted_regime == Regime.RISK_OFF

    def test_reset(self):
        engine = RiskConditioningEngine()
        state = BarState()
        state.features = FeatureVector(0.5, 0.5, 0.5, 0.5, 0.5)
        state.stabilized_regime = Regime.CALM_TREND
        state.posterior_probabilities = RegimeProbabilities(probs=np.array([0.7, 0.1, 0.1, 0.1]))
        engine.update(state)
        engine.reset()
        assert len(engine._overextension._history) == 0
        assert len(engine._chop_suppressor._history) == 0


class TestHeldLabelMode:
    @staticmethod
    def _state(stabilized: Regime, probs: list[float], stressed: bool) -> BarState:
        level = 0.95 if stressed else 0.1
        state = BarState()
        state.features = FeatureVector(level, 0.5, level, level, level)
        state.posterior_probabilities = RegimeProbabilities(probs=np.array(probs))
        state.stabilized_regime = stabilized
        return state

    def test_follows_stabilized_regime_when_calm(self):
        engine = RiskConditioningEngine(RiskConfig())
        # The per-bar posterior favours CHOP, but the stabilized regime wins.
        state = engine.update(self._state(Regime.CALM_TREND, [0.3, 0.1, 0.5, 0.1], False))
        assert state.risk_adjusted_regime == Regime.CALM_TREND

    def test_confirmed_riskoff_is_entered_immediately_and_held(self):
        engine = RiskConditioningEngine(RiskConfig(riskoff_release_bars=3))
        entered = engine.update(self._state(Regime.CALM_TREND, [0.4, 0.1, 0.1, 0.4], True))
        assert entered.risk_adjusted_regime == Regime.RISK_OFF
        assert entered.risk_overlays["forced_riskoff"]

        labels = [
            engine.update(
                self._state(Regime.CALM_TREND, [0.7, 0.1, 0.1, 0.1], False)
            ).risk_adjusted_regime
            for _ in range(4)
        ]
        assert labels == [Regime.RISK_OFF, Regime.RISK_OFF, Regime.CALM_TREND, Regime.CALM_TREND]

    def test_unconfirmed_riskoff_is_demoted(self):
        engine = RiskConditioningEngine(RiskConfig())
        state = engine.update(self._state(Regime.RISK_OFF, [0.1, 0.3, 0.2, 0.4], False))
        assert state.risk_adjusted_regime == Regime.VOLATILE_TREND
        assert state.risk_overlays["riskoff_demoted"]

    def test_reset_releases_hold(self):
        engine = RiskConditioningEngine(RiskConfig())
        engine.update(self._state(Regime.CALM_TREND, [0.4, 0.1, 0.1, 0.4], True))
        engine.reset()
        state = engine.update(self._state(Regime.CALM_TREND, [0.7, 0.1, 0.1, 0.1], False))
        assert state.risk_adjusted_regime == Regime.CALM_TREND

    def test_invalid_mode_rejected(self):
        with pytest.raises(ValueError, match="label_mode"):
            RiskConditioningEngine(RiskConfig(label_mode="nope"))

    def test_final_label_is_much_steadier_than_overlay_mode(self, synthetic_ohlcv):
        from financial_dynamics.config import PipelineConfig
        from financial_dynamics.pipeline import FinancialDynamicsPipeline

        df, _ = synthetic_ohlcv

        def switches(mode: str) -> int:
            config = PipelineConfig()
            config.risk.label_mode = mode
            labels = FinancialDynamicsPipeline(config).run(df)["risk_adjusted_regime"].dropna()
            return int((labels != labels.shift()).sum() - 1)

        assert switches("held") < switches("overlay") / 2
