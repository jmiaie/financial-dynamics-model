"""Out-of-sample validation of the regime pipeline on real market history.

Real markets have no ground-truth regime labels, so this script tests whether
the labels carry economic information instead. Every classifier sees only data
up to bar t and is scored on what happens after t:

  * forward-volatility information: share of the variance of the next month's
    log realized volatility explained by the label (eta squared);
  * risk-state usefulness: how much more often a 5% drawdown follows a
    "risk" label than it does on an average day (lift);
  * a long/flat overlay that leaves the market in the risk state, net of costs;
  * label stability: switches per year and median run length.

The pipeline is compared with two baselines given the same information:
trailing-volatility quartiles and a Gaussian hidden Markov model fitted on the
training window and forward-filtered afterwards.

Usage:
    python scripts/run_real_data_validation.py --out validation_results
    python scripts/run_real_data_validation.py --calibrate --out validation_results_calibrated
"""

from __future__ import annotations

import argparse
import sys
import warnings
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from financial_dynamics.calibration import calibrate_unsupervised
from financial_dynamics.config import PipelineConfig
from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.types import Regime

DEFAULT_SYMBOLS = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "GLD", "HYG", "BTC-USD"]
HORIZON = 21  # bars; one trading month
DRAWDOWN_EVENT = 0.05
COST_PER_SWITCH = 0.0005  # 5 bps each time the overlay enters or leaves the market
TRAIN_FRACTION = 0.4
RISK = "RISK"


# --------------------------------------------------------------------------- data


def load_history(symbol: str, start: str, end: str, cache_dir: Path | None) -> pd.DataFrame:
    """Daily adjusted OHLCV for one symbol, cached on disk when a cache dir is given."""
    cache = cache_dir / f"{symbol.replace('^', '')}.pkl" if cache_dir else None
    if cache is not None and cache.exists():
        raw = pd.read_pickle(cache)
    else:
        import yfinance as yf

        raw = yf.Ticker(symbol).history(start=start, end=end, interval="1d", auto_adjust=True)
        if cache is not None:
            cache.parent.mkdir(parents=True, exist_ok=True)
            raw.to_pickle(cache)

    if raw.empty:
        raise ValueError(f"No data for {symbol}")
    df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
    df = df[(df["close"] > 0) & df["close"].notna()]
    df.index = df.index.tz_localize(None).normalize()
    return df


# -------------------------------------------------------------------- classifiers


def pipeline_labels(df: pd.DataFrame, config: PipelineConfig) -> pd.DataFrame:
    """Run the pipeline once and derive the three label series under test.

    final      risk_adjusted_regime, the pipeline's published output
    stabilized stabilized_regime, the output of the smoothing phase
    latched    stabilized_regime with a held Risk-Off state: entered when the
               stressor confirmation fires, left after five quiet bars
    """
    results = FinancialDynamicsPipeline(config).run(df)
    out = pd.DataFrame(index=df.index)
    out["final"] = results["risk_adjusted_regime"]
    out["stabilized"] = results["stabilized_regime"]

    confirmed = results["risk_overlays"].map(
        lambda o: bool(o.get("riskoff_confirmed")) if isinstance(o, dict) else False
    )
    p_riskoff = results[f"post_prob_{Regime.RISK_OFF.name}"]
    non_riskoff = [f"post_prob_{r.name}" for r in Regime if r is not Regime.RISK_OFF]
    classified = results[non_riskoff].dropna()
    fallback = (
        classified.idxmax(axis=1).str.replace("post_prob_", "", regex=False).reindex(results.index)
    )

    latched: list[str | None] = []
    held, quiet = False, 0
    for stab, conf, p_ro, alt in zip(
        results["stabilized_regime"], confirmed, p_riskoff, fallback, strict=True
    ):
        if not isinstance(stab, str):
            latched.append(None)
            continue
        if conf and p_ro > 0.2:
            held, quiet = True, 0
        elif held:
            quiet += 1
            if quiet >= 5 and stab != Regime.RISK_OFF.name:
                held = False
        if held:
            latched.append(Regime.RISK_OFF.name)
        elif stab == Regime.RISK_OFF.name:
            latched.append(alt)
        else:
            latched.append(stab)
    out["latched"] = latched
    return out


def vol_quartile_labels(returns: pd.Series, window: int = 20, min_history: int = 252) -> pd.Series:
    """Trailing-volatility quartile, ranked against the asset's own past only."""
    vol = returns.rolling(window).std()
    rank = vol.expanding(min_periods=min_history).rank(pct=True)
    labels = pd.Series(index=returns.index, dtype=object)
    labels[rank <= 0.25] = "Q1"
    labels[(rank > 0.25) & (rank <= 0.5)] = "Q2"
    labels[(rank > 0.5) & (rank <= 0.75)] = "Q3"
    labels[rank > 0.75] = "Q4"
    return labels


def hmm_labels(returns: pd.Series, train_end: int, n_states: int = 4) -> tuple[pd.Series, str]:
    """Gaussian HMM on daily returns: fitted on the training window only, then
    forward-filtered so the label at t uses no data after t.

    Returns the labels and the name of the highest-variance state.
    """
    from hmmlearn.hmm import GaussianHMM

    x = (returns.fillna(0.0).to_numpy() * 100.0).reshape(-1, 1)
    model = GaussianHMM(n_components=n_states, covariance_type="diag", n_iter=200, random_state=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(x[:train_end])

    means = model.means_.ravel()
    variances = np.asarray(model.covars_).reshape(n_states, -1)[:, 0]
    log_b = -0.5 * (np.log(2 * np.pi * variances) + (x - means) ** 2 / variances)

    alpha = model.startprob_ * np.exp(log_b[0] - log_b[0].max())
    alpha /= alpha.sum()
    states = np.empty(len(x), dtype=int)
    states[0] = int(alpha.argmax())
    for t in range(1, len(x)):
        alpha = (alpha @ model.transmat_) * np.exp(log_b[t] - log_b[t].max())
        alpha /= alpha.sum()
        states[t] = int(alpha.argmax())

    labels = pd.Series([f"S{s}" for s in states], index=returns.index, dtype=object)
    return labels, f"S{int(variances.argmax())}"


# ------------------------------------------------------------------------ metrics


def forward_targets(close: pd.Series) -> pd.DataFrame:
    """What happens over the HORIZON bars after each bar (excluding the bar itself)."""
    returns = close.pct_change()
    fwd_vol = returns.rolling(HORIZON).std().shift(-HORIZON)
    fwd_ret = close.shift(-HORIZON) / close - 1.0
    fwd_min = close[::-1].rolling(HORIZON).min()[::-1].shift(-1)
    fwd_dd = (1.0 - fwd_min / close).clip(lower=0.0)
    return pd.DataFrame({"fwd_vol": fwd_vol, "fwd_ret": fwd_ret, "fwd_dd": fwd_dd})


def eta_squared(labels: pd.Series, target: pd.Series) -> float:
    """Share of the target's variance explained by the label (between-group / total)."""
    frame = pd.DataFrame({"label": labels, "y": target}).dropna()
    if frame["label"].nunique() < 2 or len(frame) < 50:
        return float("nan")
    grand = frame["y"].mean()
    groups = frame.groupby("label")["y"]
    between = (groups.count() * (groups.mean() - grand) ** 2).sum()
    total = ((frame["y"] - grand) ** 2).sum()
    return float(between / total) if total > 0 else float("nan")


def run_lengths(labels: pd.Series) -> np.ndarray:
    values = labels.dropna().to_numpy()
    if len(values) == 0:
        return np.array([])
    change = np.flatnonzero(values[1:] != values[:-1]) + 1
    edges = np.concatenate([[0], change, [len(values)]])
    return np.diff(edges)


def overlay_stats(returns: pd.Series, in_market: pd.Series) -> dict[str, float]:
    """Performance of holding the asset only while `in_market`, decided one bar earlier."""
    position = in_market.shift(1).fillna(True).astype(float)
    switches = position.diff().abs().fillna(0.0)
    strat = position * returns.fillna(0.0) - switches * COST_PER_SWITCH
    equity = (1.0 + strat).cumprod()
    years = len(strat) / 252.0
    vol = strat.std() * np.sqrt(252)
    return {
        "cagr": float(equity.iloc[-1] ** (1.0 / years) - 1.0),
        "sharpe": float(strat.mean() * 252 / vol) if vol > 0 else float("nan"),
        "max_dd": float((1.0 - equity / equity.cummax()).max()),
        "time_in_market": float(position.mean()),
    }


def score(
    name: str,
    labels: pd.Series,
    risk_label: str,
    close: pd.Series,
    targets: pd.DataFrame,
) -> dict[str, float | str]:
    returns = close.pct_change()
    valid = labels.notna()
    is_risk = (labels == risk_label) & valid
    event = targets["fwd_dd"] > DRAWDOWN_EVENT
    scored = valid & targets["fwd_dd"].notna()
    base_rate = float(event[scored].mean())
    flagged = scored & is_risk
    hit_rate = float(event[flagged].mean()) if flagged.any() else float("nan")
    lengths = run_lengths(labels)
    years = valid.sum() / 252.0

    row: dict[str, float | str] = {
        "model": name,
        "fwd_vol_eta2": eta_squared(
            labels, np.log(targets["fwd_vol"].where(targets["fwd_vol"] > 0))
        ),
        "risk_share": float(is_risk[valid].mean()),
        "dd_base_rate": base_rate,
        "dd_hit_rate": hit_rate,
        "dd_lift": hit_rate / base_rate if base_rate > 0 else float("nan"),
        "fwd_ret_risk": float(targets["fwd_ret"][flagged].mean())
        if flagged.any()
        else float("nan"),
        "fwd_ret_other": float(targets["fwd_ret"][scored & ~is_risk].mean()),
        "switches_per_year": float((len(lengths) - 1) / years) if years > 0 else float("nan"),
        "median_run_bars": float(np.median(lengths)) if len(lengths) else float("nan"),
    }
    row.update(
        {f"overlay_{k}": v for k, v in overlay_stats(returns[valid], ~is_risk[valid]).items()}
    )
    return row


# --------------------------------------------------------------------------- main


def validate_symbol(
    symbol: str, df: pd.DataFrame, config: PipelineConfig, calibrate: bool = False
) -> pd.DataFrame:
    close = df["close"]
    returns = close.pct_change()
    train_end = int(len(df) * TRAIN_FRACTION)
    if calibrate:
        # Centroids are fitted on the training window only; the test window stays unseen.
        config = calibrate_unsupervised(df.iloc[:train_end], config)
    test = df.index[train_end:]

    pipe = pipeline_labels(df, config)
    hmm, hmm_risk = hmm_labels(returns, train_end)
    candidates: list[tuple[str, pd.Series, str]] = [
        ("pipeline_final", pipe["final"], Regime.RISK_OFF.name),
        ("pipeline_stabilized", pipe["stabilized"], Regime.RISK_OFF.name),
        ("pipeline_latched", pipe["latched"], Regime.RISK_OFF.name),
        ("vol_quartile", vol_quartile_labels(returns), "Q4"),
        ("hmm_4state", hmm, hmm_risk),
    ]

    targets = forward_targets(close).loc[test]
    rows = [
        score(name, labels.loc[test], risk, close.loc[test], targets)
        for name, labels, risk in candidates
    ]

    always_in = pd.Series(True, index=test)
    hold = overlay_stats(returns.loc[test], always_in)
    rows.append({"model": "buy_and_hold", **{f"overlay_{k}": v for k, v in hold.items()}})

    table = pd.DataFrame(rows)
    table.insert(0, "symbol", symbol)
    table.insert(1, "test_start", str(test[0].date()))
    table.insert(2, "test_bars", len(test))
    return table


def summarize(detail: pd.DataFrame) -> pd.DataFrame:
    metrics = [c for c in detail.columns if c not in ("symbol", "model", "test_start", "test_bars")]
    summary = detail.groupby("model", sort=False)[metrics].mean()

    def wins(
        metric: str, better: Callable[[pd.Series, pd.Series], pd.Series], rival: str
    ) -> pd.Series:
        wide = detail.pivot(index="symbol", columns="model", values=metric)
        return pd.Series(
            {m: int(better(wide[m], wide[rival]).sum()) for m in wide.columns if m != rival}
        )

    summary["vol_eta2_wins_vs_volq"] = wins("fwd_vol_eta2", lambda a, b: a > b, "vol_quartile")
    summary["sharpe_wins_vs_hold"] = wins("overlay_sharpe", lambda a, b: a > b, "buy_and_hold")
    summary["maxdd_wins_vs_hold"] = wins("overlay_max_dd", lambda a, b: a < b, "buy_and_hold")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--symbols", nargs="+", default=DEFAULT_SYMBOLS)
    parser.add_argument("--start", default="2004-01-01")
    parser.add_argument("--end", default="2026-12-01")
    parser.add_argument("--config", default=None, help="YAML config (default: config/default.yaml)")
    parser.add_argument(
        "--calibrate",
        action="store_true",
        help="Fit centroids to each asset's training window (no labels) before scoring",
    )
    parser.add_argument("--cache-dir", default=None, help="Directory for cached price history")
    parser.add_argument("--out", default="validation_results", help="Directory for CSV output")
    args = parser.parse_args()

    config_path = args.config or str(Path(__file__).parent.parent / "config" / "default.yaml")
    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    tables = []
    for symbol in args.symbols:
        df = load_history(symbol, args.start, args.end, cache_dir)
        print(f"{symbol}: {len(df)} bars {df.index[0].date()} to {df.index[-1].date()}", flush=True)
        tables.append(
            validate_symbol(symbol, df, PipelineConfig.from_yaml(config_path), args.calibrate)
        )

    detail = pd.concat(tables, ignore_index=True)
    summary = summarize(detail)
    detail.to_csv(out / "validation_detail.csv", index=False)
    summary.to_csv(out / "validation_summary.csv")

    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(
        f"\nMean across {len(args.symbols)} assets (test window = last {1 - TRAIN_FRACTION:.0%} of each history)"
    )
    print(summary.round(3).to_string())
    print(f"\nWrote {out / 'validation_detail.csv'} and {out / 'validation_summary.csv'}")


if __name__ == "__main__":
    main()
