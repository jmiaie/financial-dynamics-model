"""Risk status: the two-state (Risk-Off or not) view of the output.

On real markets only the Risk-Off label behaves as its name says. Its drawdown
warning held on the development assets and was not confirmed on unseen ones (see
docs/VALIDATION.md).
These helpers reduce the four-regime output to that two-state view.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from financial_dynamics.signals import Signal, SignalType
from financial_dynamics.types import Regime

RISK_OFF_NAME = Regime.RISK_OFF.name


@dataclass(frozen=True)
class RiskStatus:
    """Current risk state and how long it has lasted.

    ``is_risk_off`` is None when no bar has been classified yet.
    """

    is_risk_off: bool | None
    bars_in_state: int
    since: Any
    risk_off_share: float
    classified_bars: int


def risk_state_series(results: pd.DataFrame) -> pd.Series:
    """Boolean Series, True where the final label is Risk-Off.

    Only classified bars are included; warmup and unclassified rows are dropped.
    """
    if "risk_adjusted_regime" not in results.columns:
        return pd.Series(dtype=bool)
    labels = results["risk_adjusted_regime"].dropna()
    labels = labels[labels.map(lambda v: isinstance(v, str))]
    return labels == RISK_OFF_NAME


def risk_status(results: pd.DataFrame) -> RiskStatus:
    """Summarize the latest risk state of a pipeline output frame."""
    state = risk_state_series(results)
    if len(state) == 0:
        return RiskStatus(None, 0, None, 0.0, 0)

    current = bool(state.iloc[-1])
    changed = state.ne(state.shift())
    last_change = int(changed.to_numpy().nonzero()[0][-1])
    return RiskStatus(
        is_risk_off=current,
        bars_in_state=len(state) - last_change,
        since=state.index[last_change],
        risk_off_share=float(state.mean()),
        classified_bars=len(state),
    )


def risk_off_spans(results: pd.DataFrame) -> list[tuple[Any, Any]]:
    """Contiguous Risk-Off periods as (start, end) index labels.

    ``end`` is the label of the first bar after the period, or the last bar if
    the period runs to the end, so spans can be shaded without gaps.
    """
    state = risk_state_series(results)
    if len(state) == 0:
        return []

    spans: list[tuple[Any, Any]] = []
    start: int | None = None
    values = state.to_numpy()
    for i, flag in enumerate(values):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            spans.append((state.index[start], state.index[i]))
            start = None
    if start is not None:
        spans.append((state.index[start], state.index[-1]))
    return spans


def risk_signals(signals: list[Signal]) -> list[Signal]:
    """Keep the signals that concern Risk-Off: entries, exits and early warnings.

    Regime changes between the other three regimes are dropped, since those
    labels are not validated on real data.
    """
    kept: list[Signal] = []
    for signal in signals:
        is_warning = signal.signal_type == SignalType.RISKOFF_WARNING
        is_riskoff_change = signal.signal_type == SignalType.REGIME_CHANGE and Regime.RISK_OFF in (
            signal.regime,
            signal.previous_regime,
        )
        if is_warning or is_riskoff_change:
            kept.append(signal)
    return kept


def describe_risk_signal(signal: Signal) -> str:
    """One-line plain-language description of a signal from :func:`risk_signals`."""
    if signal.signal_type == SignalType.RISKOFF_WARNING:
        return f"Risk-Off warning: model probability {signal.confidence:.0%}"
    if signal.regime == Regime.RISK_OFF:
        return "Entered Risk-Off"
    return "Left Risk-Off"
