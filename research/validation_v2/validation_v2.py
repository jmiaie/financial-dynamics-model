"""Out-of-sample test of the 2.0 defaults on assets that played no part in choosing them.

Frozen design: research/validation_v2/PROTOCOL.md. This module holds the statistics;
run_validation_v2.py applies them to the frozen dataset.

Everything is causal: the label at day t uses only data up to the close of day t, and the
outcomes are measured on the sessions after t.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

HORIZON = 21  # sessions
DRAWDOWN = 0.05  # a fall of more than 5% below the close at t, at any close in the next HORIZON
MIN_DAYS = 20  # minimum days in each group for a rate to be reported
BLOCK = 63  # moving-block length for the date bootstrap, sessions
N_BOOT = 5000
SEED = 0
COST_PER_SWITCH = 0.0005
TRADING_DAYS = 252
SMALL_EFFECT = 0.03  # interpretation rule I2: below this a detectable effect is called small


def _later_minimum(close: pd.Series, horizon: int) -> np.ndarray:
    """Lowest of the next ``horizon`` closes; NaN where fewer exist or any is missing."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    out = np.full(n, np.nan)
    if n > horizon:
        out[: n - horizon] = np.lib.stride_tricks.sliding_window_view(c[1:], horizon).min(axis=1)
    return out


def forward_drawdown(close: pd.Series, horizon: int = HORIZON) -> pd.Series:
    """Largest fall, as a fraction of the close at t, among the next ``horizon`` closes."""
    c = close.to_numpy(dtype=float)
    return pd.Series(np.maximum(0.0, 1.0 - _later_minimum(close, horizon) / c), index=close.index)


def drawdown_event(
    close: pd.Series, horizon: int = HORIZON, threshold: float = DRAWDOWN
) -> pd.Series:
    """1.0 where a close below (1 - threshold) times today's close follows, else 0.0.

    The comparison is on prices and strict, so a fall of exactly ``threshold`` is not an event
    and floating-point error in 1 - later/now cannot flip it. NaN where the outcome is unknown.
    """
    c = close.to_numpy(dtype=float)
    low = _later_minimum(close, horizon)
    event = (low < (1.0 - threshold) * c).astype(float)
    event[np.isnan(low) | np.isnan(c)] = np.nan
    return pd.Series(event, index=close.index)


def forward_log_volatility(returns: pd.Series, horizon: int = HORIZON) -> pd.Series:
    """Log of the standard deviation of the next ``horizon`` returns (NaN where unknown)."""
    vol = returns.rolling(horizon).std().shift(-horizon)
    return np.log(vol.where(vol > 0))


def eta_squared(labels: pd.Series, target: pd.Series) -> float:
    """Share of the target's variance explained by the label (between-group / total)."""
    frame = pd.DataFrame({"label": labels, "y": target}).dropna()
    if frame["label"].nunique() < 2 or len(frame) < 50:
        return float("nan")
    grand = frame["y"].mean()
    groups = frame.groupby("label")["y"]
    between = float((groups.count() * (groups.mean() - grand) ** 2).sum())
    total = float(((frame["y"] - grand) ** 2).sum())
    return between / total if total > 0 else float("nan")


def switches_per_year(state: pd.Series) -> float:
    """Changes of a label per year of classified data."""
    s = state.dropna()
    if len(s) < 2:
        return float("nan")
    changes = int((s.to_numpy()[1:] != s.to_numpy()[:-1]).sum())
    return changes / (len(s) / TRADING_DAYS)


def overlay_stats(returns: pd.Series, in_market: pd.Series) -> dict[str, float]:
    """Long/flat overlay decided one bar earlier, net of a cost per switch."""
    position = in_market.astype(float).shift(1).fillna(1.0)
    switches = position.diff().abs().fillna(0.0)
    strat = position * returns.fillna(0.0) - switches * COST_PER_SWITCH
    equity = (1.0 + strat).cumprod()
    years = len(strat) / TRADING_DAYS
    vol = float(strat.std() * math.sqrt(TRADING_DAYS))
    return {
        "cagr": float(equity.iloc[-1] ** (1.0 / years) - 1.0),
        "sharpe": float(strat.mean() * TRADING_DAYS / vol) if vol > 0 else float("nan"),
        "max_drawdown": float((1.0 - equity / equity.cummax()).max()),
        "time_in_market": float(position.mean()),
    }


def rate_difference(flag: np.ndarray, event: np.ndarray, rows: np.ndarray | None = None) -> float:
    """P(event | flag) - P(event | not flag), or NaN if either group has < MIN_DAYS valid days."""
    if rows is not None:
        flag, event = flag[rows], event[rows]
    valid = ~np.isnan(event)
    on, off = flag & valid, ~flag & valid
    if on.sum() < MIN_DAYS or off.sum() < MIN_DAYS:
        return float("nan")
    return float(event[on].mean() - event[off].mean())


def per_asset_rate_differences(
    flags: np.ndarray, events: np.ndarray, rows: np.ndarray | None = None
) -> np.ndarray:
    """``rate_difference`` for each column (asset) of a (days x assets) pair of matrices."""
    return np.array(
        [rate_difference(flags[:, a], events[:, a], rows) for a in range(flags.shape[1])]
    )


def mean_ignoring_nan(values: np.ndarray) -> float:
    finite = values[~np.isnan(values)]
    return float(finite.mean()) if len(finite) else float("nan")


def block_rows(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """Row positions of one moving-block resample of ``n`` consecutive days."""
    block = min(block, n)
    n_blocks = math.ceil(n / block)
    starts = rng.integers(0, n - block + 1, size=n_blocks)
    return (starts[:, None] + np.arange(block)[None, :]).ravel()[:n]


@dataclass(frozen=True)
class Interval:
    estimate: float
    low: float
    high: float
    std_error: float
    n_boot: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "estimate": self.estimate,
            "ci95_low": self.low,
            "ci95_high": self.high,
            "std_error": self.std_error,
            "minimum_detectable_effect": 2.8 * self.std_error,
            "n_boot": self.n_boot,
        }


def block_bootstrap(
    statistic: Any, n_days: int, *, block: int = BLOCK, n_boot: int = N_BOOT, seed: int = SEED
) -> Interval:
    """Percentile interval of ``statistic(rows)`` over date-block resamples.

    Days are resampled together across assets, so cross-asset dependence is preserved.
    """
    estimate = float(statistic(np.arange(n_days)))
    rng = np.random.default_rng(seed)
    draws = np.array([statistic(block_rows(n_days, block, rng)) for _ in range(n_boot)])
    draws = draws[~np.isnan(draws)]
    if len(draws) < n_boot // 2:
        return Interval(estimate, float("nan"), float("nan"), float("nan"), len(draws))
    low, high = np.percentile(draws, [2.5, 97.5])
    return Interval(estimate, float(low), float(high), float(draws.std(ddof=1)), len(draws))


def primary_outcome(interval: Interval) -> str:
    """Decision rule for the single primary test (PROTOCOL section 7)."""
    if math.isnan(interval.low):
        return "not_evaluable"
    if interval.low > 0:
        return "confirmed_small" if interval.estimate < SMALL_EFFECT else "confirmed"
    if interval.high < 0:
        return "contradicted"
    return "not_confirmed"


def exact_sign_test(wins: int, n: int) -> float:
    """Two-sided exact binomial p-value for ``wins`` successes out of ``n`` at p = 0.5."""
    if n == 0:
        return float("nan")
    k = max(wins, n - wins)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / 2**n
    return float(min(1.0, 2 * tail))


@dataclass
class Panel:
    """Aligned (days x assets) matrices on the common confirmatory window."""

    dates: pd.DatetimeIndex
    assets: list[str]
    risk_off: np.ndarray  # bool: final label is RISK_OFF
    vol_q4: np.ndarray  # bool: trailing-volatility bucket is the top quartile
    event: np.ndarray  # float: 1/0 drawdown event, NaN where unknown
    fdm_label: pd.DataFrame  # four-way final label
    vol_label: pd.DataFrame  # four-way volatility bucket
    forward_logvol: pd.DataFrame
    returns: pd.DataFrame


def analyse(panel: Panel, *, n_boot: int = N_BOOT) -> dict[str, Any]:
    """Every number in the report (PROTOCOL sections 5 and 7)."""
    n_days = len(panel.dates)
    ro, q4, ev = panel.risk_off, panel.vol_q4, panel.event

    def primary(rows: np.ndarray) -> float:
        return mean_ignoring_nan(per_asset_rate_differences(ro, ev, rows))

    def vol_rule(rows: np.ndarray) -> float:
        return mean_ignoring_nan(per_asset_rate_differences(q4, ev, rows))

    def gap(rows: np.ndarray) -> float:
        a = per_asset_rate_differences(ro, ev, rows)
        b = per_asset_rate_differences(q4, ev, rows)
        keep = ~np.isnan(a) & ~np.isnan(b)
        return float((a[keep] - b[keep]).mean()) if keep.any() else float("nan")

    primary_ci = block_bootstrap(primary, n_days, n_boot=n_boot)
    result: dict[str, Any] = {
        "primary": {
            "statistic": "mean over assets of P(drawdown | Risk-Off) - P(drawdown | not Risk-Off)",
            **primary_ci.as_dict(),
            "outcome": primary_outcome(primary_ci),
        },
        "secondary": {
            "volatility_rule_rate_difference": block_bootstrap(
                vol_rule, n_days, n_boot=n_boot
            ).as_dict(),
            "fdm_minus_volatility_rule": block_bootstrap(gap, n_days, n_boot=n_boot).as_dict(),
        },
    }

    per_asset: dict[str, Any] = {}
    fdm_d = per_asset_rate_differences(ro, ev)
    vol_d = per_asset_rate_differences(q4, ev)
    wins_eta = wins_switch = wins_sharpe = n_eta = n_switch = n_sharpe = 0
    switch_fdm: list[float] = []
    switch_vol: list[float] = []
    for a, asset in enumerate(panel.assets):
        returns = panel.returns[asset]
        target = panel.forward_logvol[asset]
        eta_fdm = eta_squared(panel.fdm_label[asset], target)
        eta_vol = eta_squared(panel.vol_label[asset], target)
        s_fdm = switches_per_year(pd.Series(ro[:, a], index=panel.dates))
        s_vol = switches_per_year(pd.Series(q4[:, a], index=panel.dates))
        hold = overlay_stats(returns, pd.Series(True, index=panel.dates))
        over = overlay_stats(returns, pd.Series(~ro[:, a], index=panel.dates))
        per_asset[asset] = {
            "risk_off_share": float(ro[:, a].mean()),
            "rate_difference_fdm": float(fdm_d[a]),
            "rate_difference_volatility_rule": float(vol_d[a]),
            "eta_squared_fdm": eta_fdm,
            "eta_squared_volatility_rule": eta_vol,
            "switches_per_year_fdm": s_fdm,
            "switches_per_year_volatility_rule": s_vol,
            "overlay": over,
            "buy_and_hold": hold,
        }
        if not (math.isnan(eta_fdm) or math.isnan(eta_vol)):
            n_eta += 1
            wins_eta += int(eta_vol > eta_fdm)
        if not (math.isnan(s_fdm) or math.isnan(s_vol)):
            n_switch += 1
            wins_switch += int(s_fdm < s_vol)
            switch_fdm.append(s_fdm)
            switch_vol.append(s_vol)
        if not (math.isnan(over["sharpe"]) or math.isnan(hold["sharpe"])):
            n_sharpe += 1
            wins_sharpe += int(over["sharpe"] > hold["sharpe"])

    secondary = result["secondary"]
    secondary["volatility_information"] = {
        "assets_where_volatility_rule_higher": wins_eta,
        "assets": n_eta,
        "sign_test_p": exact_sign_test(wins_eta, n_eta),
        "mean_eta_squared_fdm": mean_ignoring_nan(
            np.array([v["eta_squared_fdm"] for v in per_asset.values()])
        ),
        "mean_eta_squared_volatility_rule": mean_ignoring_nan(
            np.array([v["eta_squared_volatility_rule"] for v in per_asset.values()])
        ),
    }
    secondary["label_stability"] = {
        "assets_where_fdm_changes_less_often": wins_switch,
        "assets": n_switch,
        "sign_test_p": exact_sign_test(wins_switch, n_switch),
        "median_switches_per_year_fdm": float(np.median(switch_fdm))
        if switch_fdm
        else float("nan"),
        "median_switches_per_year_volatility_rule": float(np.median(switch_vol))
        if switch_vol
        else float("nan"),
    }
    secondary["overlay_versus_buy_and_hold"] = {
        "assets_with_higher_sharpe": wins_sharpe,
        "assets": n_sharpe,
        "claim_threshold": math.ceil(0.75 * n_sharpe) if n_sharpe else None,
        "edge_claimed": bool(n_sharpe and wins_sharpe >= math.ceil(0.75 * n_sharpe)),
    }
    secondary["assets_in_primary_mean"] = [
        asset for asset, d in zip(panel.assets, fdm_d, strict=True) if not np.isnan(d)
    ]
    secondary["assets_excluded_from_primary_mean"] = [
        asset for asset, d in zip(panel.assets, fdm_d, strict=True) if np.isnan(d)
    ]
    result["per_asset"] = per_asset
    return result
