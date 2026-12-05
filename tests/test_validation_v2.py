"""Tests for the 2.0 validation on unseen assets (research/validation_v2)."""

from __future__ import annotations

import json
import math
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "validation_v2"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "vol_benchmark"))

import run_validation_v2 as run
import validation_v2 as v2

from financial_dynamics import PipelineConfig

ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT_ASSETS = {"SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "GLD", "HYG", "BTC-USD"}


# --- the registered design -------------------------------------------------------------------


def test_universe_is_twenty_assets_disjoint_from_development() -> None:
    assets = run.universe(run.load_experiment())
    assert len(assets) == 20 and len(set(assets)) == 20
    assert not DEVELOPMENT_ASSETS & set(assets)


def test_window_starts_after_every_default_fitting_date() -> None:
    experiment = run.load_experiment()
    # The latest training window of the pooled default centroids ended before 2019-08-05
    # (docs/validation/v2_default_detail.csv: BTC-USD test_start).
    assert pd.Timestamp(experiment["window"]["confirmatory_start"]) > pd.Timestamp("2019-08-05")
    detail = pd.read_csv(ROOT / "docs/validation/v2_default_detail.csv")
    latest_test_start = pd.to_datetime(detail["test_start"]).max()
    assert pd.Timestamp(experiment["window"]["confirmatory_start"]) > latest_test_start


def test_registered_config_equals_the_2_0_defaults() -> None:
    """If the package defaults change on purpose, the registered YAML stays as frozen and this
    test must be updated to say so; the study never silently follows the defaults."""
    registered = run.config_from_snapshot(run.load_experiment())
    assert asdict(registered) == asdict(PipelineConfig())


def test_unknown_key_in_registered_config_is_rejected() -> None:
    experiment = run.load_experiment()
    experiment["model"]["pipeline_config"]["risk"]["not_a_setting"] = 1
    with pytest.raises(ValueError, match="unknown key"):
        run.config_from_snapshot(experiment)


# --- statistics ------------------------------------------------------------------------------


def test_forward_drawdown_matches_hand_computation() -> None:
    close = pd.Series([100.0, 95.0, 90.0, 99.0, 100.0])
    dd = v2.forward_drawdown(close, horizon=2)
    assert dd.iloc[0] == pytest.approx(0.10)  # min of next two closes (95, 90) is 90
    assert dd.iloc[1] == pytest.approx(1 - 90 / 95)
    assert dd.iloc[2] == pytest.approx(0.0)  # later closes only rise
    assert dd.iloc[3:].isna().all()


def test_drawdown_event_uses_strict_threshold_and_keeps_unknowns() -> None:
    close = pd.Series([100.0, 95.0, 100.0, 100.0, 100.0])
    event = v2.drawdown_event(close, horizon=1, threshold=0.05)
    assert event.iloc[0] == 0.0  # exactly 5% is not beyond the threshold
    assert event.iloc[1] == 0.0
    assert math.isnan(event.iloc[4])
    # Just beyond the threshold is an event; floating-point error must not decide the boundary.
    assert v2.drawdown_event(pd.Series([100.0, 94.99, 100.0]), 1, 0.05).iloc[0] == 1.0


def test_forward_drawdown_is_nan_when_a_later_close_is_missing() -> None:
    close = pd.Series([100.0, np.nan, 90.0, 80.0])
    dd = v2.forward_drawdown(close, horizon=2)
    assert math.isnan(dd.iloc[0])


def test_rate_difference_requires_minimum_days_in_each_group() -> None:
    flag = np.array([True] * 10 + [False] * 100)
    event = np.ones(110)
    assert math.isnan(v2.rate_difference(flag, event))
    flag = np.array([True] * 30 + [False] * 100)
    event = np.array([1.0] * 30 + [0.0] * 100)
    assert v2.rate_difference(flag, event) == pytest.approx(1.0)


def test_rate_difference_ignores_unknown_outcomes() -> None:
    flag = np.array([True] * 40 + [False] * 40)
    event = np.array([1.0] * 20 + [np.nan] * 20 + [0.0] * 40)
    assert v2.rate_difference(flag, event) == pytest.approx(1.0)


def test_block_rows_are_contiguous_blocks_inside_the_range() -> None:
    rows = v2.block_rows(200, 63, np.random.default_rng(0))
    assert len(rows) == 200 and rows.min() >= 0 and rows.max() < 200
    assert (np.diff(rows[:63]) == 1).all()


def test_bootstrap_is_reproducible_and_seed_dependent() -> None:
    values = np.random.default_rng(1).normal(size=300)

    def mean(rows: np.ndarray) -> float:
        return float(values[rows].mean())

    a = v2.block_bootstrap(mean, 300, n_boot=300, seed=0)
    b = v2.block_bootstrap(mean, 300, n_boot=300, seed=0)
    c = v2.block_bootstrap(mean, 300, n_boot=300, seed=1)
    assert a == b and a != c
    assert a.low < a.estimate < a.high


@pytest.mark.parametrize(
    ("low", "high", "estimate", "expected"),
    [
        (0.05, 0.15, 0.10, "confirmed"),
        (0.001, 0.04, 0.02, "confirmed_small"),
        (-0.02, 0.08, 0.03, "not_confirmed"),
        (-0.10, -0.02, -0.06, "contradicted"),
        (float("nan"), float("nan"), 0.0, "not_evaluable"),
    ],
)
def test_primary_decision_rule(low: float, high: float, estimate: float, expected: str) -> None:
    interval = v2.Interval(estimate, low, high, 0.02, 100)
    assert v2.primary_outcome(interval) == expected


def test_exact_sign_test() -> None:
    assert v2.exact_sign_test(10, 10) == pytest.approx(2 / 1024)
    assert v2.exact_sign_test(5, 10) == pytest.approx(1.0)
    assert v2.exact_sign_test(15, 20) == pytest.approx(0.0414, abs=1e-3)
    assert math.isnan(v2.exact_sign_test(0, 0))


def test_switches_per_year_counts_changes() -> None:
    state = pd.Series([False, False, True, True, False] + [False] * 247)
    assert v2.switches_per_year(state) == pytest.approx(2 / (len(state) / 252))


def _panel(effect: float, seed: int = 0, days: int = 700, assets: int = 6) -> v2.Panel:
    """Synthetic panel in which Risk-Off days are followed by drawdowns ``effect`` more often."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=days)
    names = [f"A{i}" for i in range(assets)]
    risk_off = rng.random((days, assets)) < 0.12
    q4 = rng.random((days, assets)) < 0.25
    p = 0.2 + effect * risk_off
    event = (rng.random((days, assets)) < p).astype(float)
    event[-21:] = np.nan
    labels = pd.DataFrame(np.where(risk_off, "RISK_OFF", "CALM_TREND"), index=dates, columns=names)
    vols = pd.DataFrame(np.where(q4, "VOL_Q4", "VOL_Q1"), index=dates, columns=names)
    noise = pd.DataFrame(rng.normal(size=(days, assets)), index=dates, columns=names)
    returns = pd.DataFrame(rng.normal(0.0004, 0.01, (days, assets)), index=dates, columns=names)
    return v2.Panel(dates, names, risk_off, q4, event, labels, vols, noise, returns)


def test_analyse_confirms_a_planted_effect_and_not_pure_noise() -> None:
    planted = v2.analyse(_panel(effect=0.2), n_boot=400)
    assert planted["primary"]["outcome"] in {"confirmed", "confirmed_small"}
    assert planted["primary"]["estimate"] == pytest.approx(0.2, abs=0.08)

    null = v2.analyse(_panel(effect=0.0, seed=3), n_boot=400)
    assert null["primary"]["outcome"] == "not_confirmed"
    assert null["primary"]["ci95_low"] < 0 < null["primary"]["ci95_high"]


def test_analyse_reports_every_registered_secondary_quantity() -> None:
    out = v2.analyse(_panel(effect=0.1), n_boot=200)
    assert set(out["secondary"]) >= {
        "volatility_rule_rate_difference",
        "fdm_minus_volatility_rule",
        "volatility_information",
        "label_stability",
        "overlay_versus_buy_and_hold",
        "assets_in_primary_mean",
        "assets_excluded_from_primary_mean",
    }
    assert set(out["per_asset"]) == {f"A{i}" for i in range(6)}
    assert out["primary"]["minimum_detectable_effect"] == pytest.approx(
        2.8 * out["primary"]["std_error"]
    )


def test_asset_with_too_few_risk_off_days_is_excluded_from_the_primary_mean() -> None:
    panel = _panel(effect=0.1)
    panel.risk_off[:, 0] = False
    out = v2.analyse(panel, n_boot=100)
    assert "A0" in out["secondary"]["assets_excluded_from_primary_mean"]
    assert "A0" not in out["secondary"]["assets_in_primary_mean"]


# --- end to end on synthetic price files -----------------------------------------------------


def _write_prices(raw: Path, symbols: list[str], bars: int = 1900) -> None:
    index = pd.bdate_range("2016-01-04", periods=bars)
    for number, symbol in enumerate(symbols):
        rng = np.random.default_rng(100 + number)
        sigma = np.where(np.arange(bars) % 400 < 80, 0.03, 0.008)
        close = 100 * np.exp(np.cumsum(rng.normal(0.0003, sigma)))
        frame = pd.DataFrame(
            {
                "Open": close,
                "High": close * 1.004,
                "Low": close * 0.996,
                "Close": close,
                "Volume": 1000.0,
                "Dividends": 0.0,
            },
            index=index,
        )
        frame.index.name = "Date"
        frame.to_csv(raw / f"{symbol}.csv")


def test_runner_end_to_end_on_synthetic_prices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    symbols = ["XLB", "XLE", "XLF"]
    _write_prices(raw, symbols)
    (raw / "XLK.csv").write_text("Date,Open\n2020-01-01,1\n")  # unusable file for a fourth asset
    monkeypatch.setattr(run, "universe", lambda experiment: symbols + ["XLK", "XLP"])

    out = tmp_path / "result.json"
    assert run.main(["--raw-dir", str(raw), "--out", str(out), "--n-boot", "100"]) == 0

    result = json.loads(out.read_text())
    assert result["experiment_id"] == "fdm_validation_v2"
    assert result["excluded_assets"]["XLP"] == "no price file"
    assert result["excluded_assets"]["XLK"].startswith("unusable price file")
    assert result["preconditions"]["P1_labels_causal"] == {s: True for s in symbols}
    assert set(result["input_sha256"]) >= {f"{s}.csv" for s in symbols}
    assert result["window"]["start"] >= "2019-08-06"
    assert result["window"]["assets"] == 3
    assert result["pipeline_config_effective"]["risk"]["label_mode"] == "held"
    assert result["confirmatory"]["primary"]["outcome"] in {
        "confirmed",
        "confirmed_small",
        "not_confirmed",
        "contradicted",
        "not_evaluable",
    }
    assert {"window_from_2022-01-01", "drawdown_threshold_0.03", "drawdown_threshold_0.08"} <= set(
        result["sensitivity"]
    )
