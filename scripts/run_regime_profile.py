"""Describe what each regime looks like on real data, per asset.

For every asset, runs the pipeline with the default configuration and reports,
over the test window (last 60% of history), how often each regime is selected
and what the market did around it: trailing volatility and return, and the
volatility and drawdown frequency over the next 21 bars. If a regime's name
does not match its profile, that is visible here.

Usage:
    python scripts/run_regime_profile.py --out docs/validation
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from run_real_data_validation import (
    DEFAULT_SYMBOLS,
    DRAWDOWN_EVENT,
    HORIZON,
    TRAIN_FRACTION,
    forward_targets,
    load_history,
)

from financial_dynamics import FinancialDynamicsPipeline, PipelineConfig


def profile(symbol: str, df: pd.DataFrame, config: PipelineConfig) -> pd.DataFrame:
    close = df["close"]
    returns = close.pct_change()
    labels = FinancialDynamicsPipeline(config).run(df)["risk_adjusted_regime"]
    targets = forward_targets(close)

    frame = pd.DataFrame(
        {
            "regime": labels,
            "trailing_vol": returns.rolling(20).std() * np.sqrt(252),
            "trailing_ret_60": close / close.shift(60) - 1.0,
            "fwd_vol": targets["fwd_vol"] * np.sqrt(252),
            "dd_event": (targets["fwd_dd"] > DRAWDOWN_EVENT)
            .astype(float)
            .where(targets["fwd_dd"].notna()),
        }
    ).iloc[int(len(df) * TRAIN_FRACTION) :]
    frame = frame[frame["regime"].map(lambda v: isinstance(v, str))]

    grouped = frame.groupby("regime")
    out = grouped[["trailing_vol", "trailing_ret_60", "fwd_vol", "dd_event"]].mean()
    out.insert(0, "share", grouped.size() / len(frame))
    out = out.rename(columns={"dd_event": f"dd{int(DRAWDOWN_EVENT * 100)}_rate_next{HORIZON}"})
    out.insert(0, "symbol", symbol)
    return out.reset_index()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--symbols", nargs="+", default=DEFAULT_SYMBOLS)
    parser.add_argument("--start", default="2004-01-01")
    parser.add_argument("--end", default="2026-12-01")
    parser.add_argument("--cache-dir", default=None)
    parser.add_argument("--out", default="validation_results")
    args = parser.parse_args()

    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    config_path = Path(__file__).parent.parent / "config" / "default.yaml"
    tables = []
    for symbol in args.symbols:
        df = load_history(symbol, args.start, args.end, cache_dir)
        tables.append(profile(symbol, df, PipelineConfig.from_yaml(config_path)))
        print(f"{symbol} done", flush=True)

    detail = pd.concat(tables, ignore_index=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    detail.to_csv(out / "regime_profile.csv", index=False)

    pd.set_option("display.width", 220, "display.max_columns", 20)
    print(detail.round(3).to_string(index=False))
    print("\nMean across assets (regimes an asset never selected are skipped)")
    print(detail.groupby("regime").mean(numeric_only=True).round(3).to_string())


if __name__ == "__main__":
    main()
