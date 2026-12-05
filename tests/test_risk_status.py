"""Tests for the two-state risk view."""

from __future__ import annotations

import pandas as pd

from financial_dynamics import FinancialDynamicsPipeline, risk_off_spans, risk_status
from financial_dynamics.risk_status import risk_state_series


def _frame(labels: list[str | None]) -> pd.DataFrame:
    index = pd.date_range("2024-01-01", periods=len(labels), freq="D")
    return pd.DataFrame({"risk_adjusted_regime": labels}, index=index)


class TestRiskStatus:
    def test_empty_and_warmup_only_frames(self):
        assert risk_status(_frame([])).is_risk_off is None
        status = risk_status(_frame([None, None, None]))
        assert status.is_risk_off is None
        assert status.classified_bars == 0
        assert risk_status(pd.DataFrame({"x": [1]})).is_risk_off is None

    def test_current_state_and_duration(self):
        frame = _frame([None, "CALM_TREND", "RISK_OFF", "RISK_OFF", "RISK_OFF"])
        status = risk_status(frame)
        assert status.is_risk_off is True
        assert status.bars_in_state == 3
        assert status.since == frame.index[2]
        assert status.classified_bars == 4
        assert status.risk_off_share == 0.75

    def test_not_risk_off_duration_counts_from_last_change(self):
        status = risk_status(_frame(["RISK_OFF", "CHOP", "CALM_TREND", "VOLATILE_TREND"]))
        assert status.is_risk_off is False
        assert status.bars_in_state == 3

    def test_single_state_runs_from_the_start(self):
        status = risk_status(_frame(["CALM_TREND"] * 5))
        assert status.bars_in_state == 5
        assert status.risk_off_share == 0.0

    def test_non_string_labels_are_ignored(self):
        frame = _frame(["CALM_TREND", float("nan"), "RISK_OFF"])
        assert list(risk_state_series(frame)) == [False, True]


class TestRiskOffSpans:
    def test_spans_cover_each_period(self):
        frame = _frame(["CHOP", "RISK_OFF", "RISK_OFF", "CHOP", "RISK_OFF"])
        idx = frame.index
        assert risk_off_spans(frame) == [(idx[1], idx[3]), (idx[4], idx[4])]

    def test_no_risk_off_gives_no_spans(self):
        assert risk_off_spans(_frame(["CALM_TREND"] * 4)) == []
        assert risk_off_spans(_frame([])) == []


def test_matches_pipeline_output(synthetic_ohlcv):
    df, _ = synthetic_ohlcv
    results = FinancialDynamicsPipeline().run(df)
    status = risk_status(results)
    labels = results["risk_adjusted_regime"].dropna()

    assert status.classified_bars == len(labels)
    assert status.is_risk_off == (labels.iloc[-1] == "RISK_OFF")
    assert abs(status.risk_off_share - (labels == "RISK_OFF").mean()) < 1e-12
    covered = sum(
        int(((results.index >= a) & (results.index < b)).sum()) for a, b in risk_off_spans(results)
    )
    assert covered >= int((labels == "RISK_OFF").sum()) - len(risk_off_spans(results))


class TestRiskSignals:
    @staticmethod
    def _signal(kind, regime, previous=None, confidence=0.5):
        from financial_dynamics.signals import Signal

        return Signal(
            signal_type=kind,
            regime=regime,
            previous_regime=previous,
            confidence=confidence,
            message="",
            bar_index=0,
        )

    def test_keeps_only_risk_off_entries_exits_and_warnings(self):
        from financial_dynamics import describe_risk_signal, risk_signals
        from financial_dynamics.signals import SignalType
        from financial_dynamics.types import Regime

        entry = self._signal(SignalType.REGIME_CHANGE, Regime.RISK_OFF, Regime.CHOP)
        exit_ = self._signal(SignalType.REGIME_CHANGE, Regime.CALM_TREND, Regime.RISK_OFF)
        warning = self._signal(SignalType.RISKOFF_WARNING, Regime.CHOP, confidence=0.35)
        other_change = self._signal(SignalType.REGIME_CHANGE, Regime.CHOP, Regime.CALM_TREND)
        drop = self._signal(SignalType.CONFIDENCE_DROP, Regime.CHOP)
        stabilized = self._signal(SignalType.REGIME_STABILIZED, Regime.RISK_OFF)

        kept = risk_signals([entry, exit_, warning, other_change, drop, stabilized])

        assert kept == [entry, exit_, warning]
        assert describe_risk_signal(entry) == "Entered Risk-Off"
        assert describe_risk_signal(exit_) == "Left Risk-Off"
        assert describe_risk_signal(warning) == "Risk-Off warning: model probability 35%"


def test_run_output_has_two_state_column(synthetic_ohlcv):
    df, _ = synthetic_ohlcv
    results = FinancialDynamicsPipeline().run(df)

    assert "risk_state" in results.columns
    classified = results["risk_adjusted_regime"].notna()
    assert results.loc[~classified, "risk_state"].isna().all()
    expected = results.loc[classified, "risk_adjusted_regime"].eq("RISK_OFF")
    actual = results.loc[classified, "risk_state"].eq("RISK_OFF")
    assert (expected == actual).all()
    assert set(results["risk_state"].dropna()) <= {"RISK_OFF", "NOT_RISK_OFF"}
