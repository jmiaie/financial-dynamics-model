#!/usr/bin/env python3
"""Score the prospective risk ledger (research/forecast_ledger_v2/PROTOCOL.md, "Scoring").

Reads the entries and fresh prices, and writes one result file. The scoring date and the
statistic are fixed in the protocol; this script only computes them.

    python research/forecast_ledger_v2/score.py --raw-dir /path/to/fresh/raw --out result.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation_v2"))

import validation_v2 as v2

HERE = Path(__file__).resolve().parent
ENTRY_BLOCK = 8  # entries per bootstrap block (about two months of weekly entries)
MIN_RISK_OFF_ASSET_ENTRIES = 40
MIN_RISK_OFF_WEEKS = 5


def load_entries(entries: Path) -> list[dict[str, Any]]:
    loaded = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(entries.glob("*.json"))]
    return sorted(loaded, key=lambda e: e["as_of_date"])


def score(
    entries: list[dict[str, Any]], closes: dict[str, pd.Series], *, n_boot: int = v2.N_BOOT
) -> dict[str, Any]:
    """The pre-specified statistic on the entries whose 21-session outcome is complete."""
    assets = sorted(closes)
    events = {s: v2.drawdown_event(closes[s]) for s in assets}
    rows = []
    for entry in entries:
        date = pd.Timestamp(entry["as_of_date"])
        outcome = [events[s].get(date, np.nan) for s in assets]
        if all(np.isnan(outcome)):
            continue
        rows.append((entry, outcome))

    if not rows:
        return {
            "outcome": "insufficient_sample",
            "reason": "no entry has a complete outcome",
            "usable_entries": 0,
        }

    risk_off = np.array(
        [[e["assets"][s]["risk_state"] == "RISK_OFF" for s in assets] for e, _ in rows]
    )
    vol_q4 = np.array([[e["assets"][s]["vol_bucket"] == "VOL_Q4" for s in assets] for e, _ in rows])
    event = np.array([o for _, o in rows], dtype=float)
    weeks = int(risk_off.any(axis=1).sum())
    counts = {
        "usable_entries": len(rows),
        "risk_off_asset_entries": int(risk_off.sum()),
        "weeks_with_any_risk_off": weeks,
    }
    if counts["risk_off_asset_entries"] < MIN_RISK_OFF_ASSET_ENTRIES or weeks < MIN_RISK_OFF_WEEKS:
        return {"outcome": "insufficient_sample", **counts}

    def primary(rows_: np.ndarray) -> float:
        return v2.mean_ignoring_nan(v2.per_asset_rate_differences(risk_off, event, rows_))

    def volatility_rule(rows_: np.ndarray) -> float:
        return v2.mean_ignoring_nan(v2.per_asset_rate_differences(vol_q4, event, rows_))

    interval = v2.block_bootstrap(primary, len(rows), block=ENTRY_BLOCK, n_boot=n_boot)
    return {
        "outcome": v2.primary_outcome(interval),
        **counts,
        "primary": interval.as_dict(),
        "volatility_rule": v2.block_bootstrap(
            volatility_rule, len(rows), block=ENTRY_BLOCK, n_boot=n_boot
        ).as_dict(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--entries", type=Path, default=HERE / "entries")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    entries = load_entries(args.entries)
    symbols = sorted({s for e in entries for s in e["assets"]})
    closes = {}
    for symbol in symbols:
        frame = pd.read_csv(
            args.raw_dir / f"{symbol}.csv", index_col=0, parse_dates=True
        ).sort_index()
        frame.columns = [str(c).lower() for c in frame.columns]
        frame.index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
        closes[symbol] = frame["close"].astype(float).dropna()
    result = score(entries, closes)
    result["entries_scored"] = len(entries)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {result['outcome']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
