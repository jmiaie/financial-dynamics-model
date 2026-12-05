"""Tests for the dashboard's chart builders (no Streamlit session needed)."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

import app


def _frame(labels: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    index = pd.date_range("2020-01-01", periods=len(labels), freq="D")
    close = pd.Series(100.0 + np.arange(len(labels)), index=index)
    df = pd.DataFrame({"close": close})
    results = pd.DataFrame({"risk_adjusted_regime": labels}, index=index)
    return df, results


def test_regime_chart_merges_consecutive_bars_into_spans():
    labels = ["CALM_TREND"] * 5 + ["RISK_OFF"] * 3 + ["CHOP"] * 2 + ["CALM_TREND"] * 4
    df, results = _frame(labels)

    fig = app.plot_price_with_regimes(df, results)

    assert len(fig.layout.shapes) == 4
    assert fig.layout.shapes[0].x0 == results.index[0]
    assert fig.layout.shapes[0].x1 == results.index[5]


def test_charts_stay_fast_on_long_histories():
    rng = np.random.default_rng(0)
    names = ["CALM_TREND", "VOLATILE_TREND", "CHOP", "RISK_OFF"]
    df, results = _frame(list(rng.choice(names, size=1500)))

    start = time.perf_counter()
    app.plot_price_with_regimes(df, results)
    app.plot_price_with_risk(df, results)

    # One shape per bar took roughly ten minutes at this size.
    assert time.perf_counter() - start < 10


def test_risk_chart_shades_only_risk_off_periods():
    labels = ["CALM_TREND"] * 4 + ["RISK_OFF"] * 3 + ["CHOP"] * 3 + ["RISK_OFF"] * 2
    df, results = _frame(labels)

    fig = app.plot_price_with_risk(df, results)

    assert len(fig.layout.shapes) == 2
    assert {trace.name for trace in fig.data} == {"Close Price", "Risk-Off"}


def test_unknown_regime_name_warns_instead_of_crashing():
    df, results = _frame(["CALM_TREND"] * 3 + ["MYSTERY"] * 2 + ["CHOP"] * 3)
    with pytest.warns(UserWarning, match="Unknown regime 'MYSTERY'"):
        fig = app.plot_price_with_regimes(df, results)
    assert len(fig.layout.shapes) == 2
