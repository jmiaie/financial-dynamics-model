"""Risk status: the part of the output that real-data validation supports.

On real markets only the Risk-Off label behaves as its name says and warns of
drawdowns about as well as a trailing-volatility rule (see docs/VALIDATION.md).
These helpers reduce the four-regime output to that two-state view.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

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
