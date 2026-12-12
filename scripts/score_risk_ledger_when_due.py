#!/usr/bin/env python3
"""Run the scheduled steps of the prospective risk ledger, and only when they are due.

The dates and rules are fixed in research/forecast_ledger_v2/PROTOCOL.md. This wrapper adds
nothing to the method: it decides whether a step is due today and then calls the frozen scorer.

    python scripts/score_risk_ledger_when_due.py interim                      # 2027-06-30 counts
    python scripts/score_risk_ledger_when_due.py score --raw-dir /path/to/raw # 2027-12-31 test

A step that is not due, or has already been done, exits 0 without writing anything.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "forecast_ledger_v2"))

import score_ledger_v2 as scorer

ROOT = Path(__file__).resolve().parents[1]
ENTRIES = ROOT / "research" / "forecast_ledger_v2" / "entries"
RESULTS = ROOT / "results" / "forecast_ledger_v2"
INTERIM_DATE = date(2027, 6, 30)
PRIMARY_DATE = date(2027, 12, 31)
FALLBACK_DATE = date(2028, 12, 31)


def scoring_target(today: date, results: Path) -> tuple[Path | None, str]:
    """Which result file, if any, the scoring run should write today."""
    primary = results / f"score_{PRIMARY_DATE}.json"
    fallback = results / f"score_{FALLBACK_DATE}.json"
    if today < PRIMARY_DATE:
        return None, f"not due until {PRIMARY_DATE}"
    if not primary.exists():
        return primary, "primary scoring"
    outcome = json.loads(primary.read_text(encoding="utf-8")).get("outcome")
    if outcome != "insufficient_sample":
        return None, f"already scored on the primary date: {outcome}"
    if fallback.exists():
        return None, "the single fallback scoring has already been done"
    if today < FALLBACK_DATE:
        return None, f"primary sample was insufficient; the one fallback is due {FALLBACK_DATE}"
    return fallback, "fallback scoring"


def interim_counts(entries: Path) -> dict[str, Any]:
    """Entry counts only: no outcome, no estimate, no decision (protocol, 'Interim reports')."""
    loaded = scorer.load_entries(entries)
    risk_off = [
        sum(1 for record in entry["assets"].values() if record["risk_state"] == "RISK_OFF")
        for entry in loaded
    ]
    return {
        "report": "interim counts only; no estimate and no decision",
        "entries": len(loaded),
        "first_entry": loaded[0]["as_of_date"] if loaded else None,
        "last_entry": loaded[-1]["as_of_date"] if loaded else None,
        "risk_off_asset_entries": int(sum(risk_off)),
        "weeks_with_any_risk_off": int(sum(1 for n in risk_off if n)),
    }


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["interim", "score"])
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--entries", type=Path, default=ENTRIES)
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    today = today or date.today()

    if args.step == "interim":
        out = args.results / f"interim_{INTERIM_DATE}.json"
        if today < INTERIM_DATE or out.exists():
            print("interim report: not due or already written")
            return 0
        args.results.mkdir(parents=True, exist_ok=True)
        counts = {**interim_counts(args.entries), "written_on": str(today)}
        out.write_text(json.dumps(counts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {out}")
        return 0

    target, reason = scoring_target(today, args.results)
    print(f"scoring: {reason}")
    if target is None:
        return 0
    if args.raw_dir is None:
        parser.error("--raw-dir is required when scoring is due")
    args.results.mkdir(parents=True, exist_ok=True)
    return scorer.main(
        ["--raw-dir", str(args.raw_dir), "--entries", str(args.entries), "--out", str(target)]
    )


if __name__ == "__main__":
    raise SystemExit(main())
