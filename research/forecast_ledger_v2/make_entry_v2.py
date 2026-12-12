#!/usr/bin/env python3
"""Write one entry of the prospective risk ledger (research/forecast_ledger_v2/PROTOCOL.md).

Reads a raw-data directory of daily prices (not in this repository), computes the 2.0 risk
state and the trailing-volatility bucket on the latest close for each registered asset, and
writes entries/<as_of_date>.json plus one line in ledger.jsonl. It never overwrites an entry.

    python research/forecast_ledger_v2/make_entry_v2.py --raw-dir /path/to/raw --trigger schedule
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation_v2"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vol_benchmark"))

import run_validation_v2 as rv
import vol_benchmark as vb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERIES_ID = "fdm-risk-v2"
ENTRIES = HERE / "entries"
LEDGER = HERE / "ledger.jsonl"
MIN_BARS = 504
OHLCV = ["open", "high", "low", "close", "volume"]
NEW_YORK = ZoneInfo("America/New_York")
SESSION_FINAL = time(16, 30)  # New York; half an hour after the regular close


def last_finished_session(created_utc: str) -> date:
    """The latest calendar date whose US session had certainly closed at ``created_utc``.

    A bar dated later than this is still trading, so its "close" is an intraday price and must
    not be recorded as a close (PROTOCOL.md, amendment of 2026-12-12).
    """
    created = datetime.strptime(created_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    local = created.astimezone(NEW_YORK)
    return local.date() if local.time() >= SESSION_FINAL else local.date() - timedelta(days=1)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean(value: Any) -> Any:
    """JSON-safe values; a non-finite number is an error, never a silent null."""
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, (float, np.floating)):
        if not math.isfinite(float(value)):
            raise ValueError("non-finite value in ledger entry")
        return float(f"{float(value):.10g}")
    if isinstance(value, np.integer):
        return int(value)
    return value


def code_commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        )
        return done.stdout.strip()
    except (subprocess.CalledProcessError, OSError):
        return "unknown"


def previous_entry(ledger: Path) -> dict[str, str] | None:
    if not ledger.exists():
        return None
    lines = [ln for ln in ledger.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    last: dict[str, str] = json.loads(lines[-1])
    return last


def read_complete_rows(raw_dir: Path, symbol: str) -> pd.DataFrame:
    """The price file with every row, complete or not, indexed by date."""
    frame = pd.read_csv(raw_dir / f"{symbol}.csv", index_col=0, parse_dates=True).sort_index()
    frame.columns = [str(c).lower() for c in frame.columns]
    missing = [c for c in OHLCV if c not in frame.columns]
    if missing:
        raise ValueError(f"{symbol}.csv is missing columns {missing}")
    frame = frame[OHLCV].astype(float)
    frame.index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
    return frame


def common_prices(
    raw_dir: Path, symbols: list[str], not_after: date | None = None
) -> tuple[dict[str, pd.DataFrame], dict[str, int]]:
    """Prices up to the latest date on which every asset has a complete row.

    Yahoo can return the newest bar with empty prices. Later rows are dropped and counted. An
    incomplete row on or before the as-of date is an error: nothing is filled in.
    """
    frames = {s: read_complete_rows(raw_dir, s) for s in symbols}
    if not_after is not None:
        # Rows of a session that has not finished are treated like empty trailing rows.
        cutoff = pd.Timestamp(not_after)
        frames = {
            s: f.where(pd.Series(f.index <= cutoff, index=f.index), axis=0)
            for s, f in frames.items()
        }
    last_complete = []
    for symbol, frame in frames.items():
        ok = frame.notna().all(axis=1)
        if not ok.any():
            raise ValueError(f"{symbol}.csv has no complete row")
        last_complete.append(ok.index[ok][-1])
    as_of = min(last_complete)
    kept: dict[str, pd.DataFrame] = {}
    dropped: dict[str, int] = {}
    for symbol, frame in frames.items():
        trimmed = frame.loc[frame.index <= as_of]
        bad = trimmed.index[trimmed.isna().any(axis=1)]
        if len(bad):
            dates = ", ".join(str(d.date()) for d in bad[:5])
            raise ValueError(f"{symbol} has incomplete rows before the as-of date: {dates}")
        kept[symbol] = trimmed
        dropped[symbol] = int(len(frame) - len(trimmed))
    return kept, dropped


def asset_record(prices: pd.DataFrame, config: Any) -> dict[str, Any]:
    if len(prices) < MIN_BARS:
        raise ValueError(f"only {len(prices)} bars; at least {MIN_BARS} are required")
    labels = rv.regime_labels(prices, config)
    label = labels.iloc[-1]
    bucket = vb.causal_volatility_bucket(prices["close"].pct_change()).iloc[-1]
    if label is None or isinstance(bucket, float):
        raise ValueError("missing label or volatility bucket on the as-of date")
    return {
        "risk_state": "RISK_OFF" if label == "RISK_OFF" else "NOT_RISK_OFF",
        "regime_label": str(label),
        "vol_bucket": str(bucket),
        "close": float(prices["close"].iloc[-1]),
    }


def build_entry(
    raw_dir: Path, symbols: list[str], trigger: str, created_utc: str
) -> dict[str, Any]:
    experiment = rv.load_experiment()
    config = rv.config_from_snapshot(experiment)
    finished = last_finished_session(created_utc)
    prices, dropped = common_prices(raw_dir, symbols, not_after=finished)
    as_of = {str(frame.index[-1].date()) for frame in prices.values()}
    if len(as_of) != 1:
        raise ValueError(f"assets disagree on the latest close: {sorted(as_of)}")
    return {
        "schema": 1,
        "series_id": SERIES_ID,
        "protocol": "research/forecast_ledger_v2/PROTOCOL.md",
        "as_of_date": as_of.pop(),
        "created_utc": created_utc,
        "trigger": trigger,
        "code_commit": code_commit(),
        "config_sha256": sha256_bytes(rv.CONFIG.read_bytes()),
        "input_sha256": {
            f"{s}.csv": sha256_bytes((raw_dir / f"{s}.csv").read_bytes()) for s in symbols
        },
        "dropped_incomplete_trailing_rows": dropped,
        "last_finished_session": str(finished),
        "assets": {symbol: asset_record(prices[symbol], config) for symbol in symbols},
    }


def write_entry(entry: dict[str, Any], entries: Path, ledger: Path) -> Path:
    """Write the entry and append the ledger line. Refuses to overwrite or go back in time."""
    path = entries / f"{entry['as_of_date']}.json"
    if path.exists():
        raise FileExistsError(f"entry {path.name} already exists; entries are never overwritten")
    prev = previous_entry(ledger)
    if prev is not None and entry["as_of_date"] <= prev["as_of_date"]:
        raise ValueError(
            f"as_of_date {entry['as_of_date']} is not after the last entry {prev['as_of_date']}"
        )
    entry = {**entry, "previous_entry_sha256": prev["sha256"] if prev else None}
    body = (json.dumps(clean(entry), indent=2, sort_keys=True) + "\n").encode("utf-8")
    entries.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    line = {"as_of_date": entry["as_of_date"], "file": path.name, "sha256": sha256_bytes(body)}
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, sort_keys=True) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--trigger", choices=["schedule", "manual", "dry-run"], required=True)
    parser.add_argument("--entries", type=Path, default=ENTRIES)
    parser.add_argument("--ledger", type=Path, default=LEDGER)
    args = parser.parse_args(argv)

    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    symbols = rv.universe(rv.load_experiment())
    entry = build_entry(args.raw_dir, symbols, args.trigger, created)
    path = write_entry(entry, args.entries, args.ledger)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
