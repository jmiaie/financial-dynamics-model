"""Tests for the scheduling wrapper of the prospective risk ledger."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import score_risk_ledger_when_due as due


def _write(path: Path, outcome: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"outcome": outcome}))


def test_dates_match_the_protocol() -> None:
    protocol = (due.ROOT / "research/forecast_ledger_v2/PROTOCOL.md").read_text()
    for day in (due.INTERIM_DATE, due.PRIMARY_DATE, due.FALLBACK_DATE):
        assert str(day) in protocol


def test_nothing_is_scored_before_the_primary_date(tmp_path: Path) -> None:
    target, _ = due.scoring_target(date(2027, 12, 30), tmp_path)
    assert target is None


def test_primary_scoring_happens_once(tmp_path: Path) -> None:
    target, _ = due.scoring_target(date(2027, 12, 31), tmp_path)
    assert target == tmp_path / "score_2027-12-31.json"
    _write(target, "not_confirmed")
    assert due.scoring_target(date(2028, 1, 5), tmp_path)[0] is None
    assert due.scoring_target(date(2029, 12, 31), tmp_path)[0] is None


def test_fallback_only_after_an_insufficient_sample_and_only_once(tmp_path: Path) -> None:
    _write(tmp_path / "score_2027-12-31.json", "insufficient_sample")
    assert due.scoring_target(date(2028, 6, 1), tmp_path)[0] is None
    target, _ = due.scoring_target(date(2028, 12, 31), tmp_path)
    assert target == tmp_path / "score_2028-12-31.json"
    _write(target, "insufficient_sample")
    assert due.scoring_target(date(2029, 12, 31), tmp_path)[0] is None


def _entries(folder: Path) -> None:
    folder.mkdir()
    for day, states in (
        ("2027-01-08", ["RISK_OFF", "NOT_RISK_OFF"]),
        ("2027-01-15", ["NOT_RISK_OFF"] * 2),
    ):
        assets = {f"A{i}": {"risk_state": s, "vol_bucket": "VOL_Q1"} for i, s in enumerate(states)}
        (folder / f"{day}.json").write_text(json.dumps({"as_of_date": day, "assets": assets}))


def test_interim_report_has_counts_and_no_estimate(tmp_path: Path) -> None:
    _entries(tmp_path / "entries")
    args = ["interim", "--entries", str(tmp_path / "entries"), "--results", str(tmp_path / "r")]
    assert due.main(args, today=date(2027, 6, 29)) == 0
    assert not (tmp_path / "r").exists()

    assert due.main(args, today=date(2027, 6, 30)) == 0
    report = json.loads((tmp_path / "r" / "interim_2027-06-30.json").read_text())
    assert report["entries"] == 2
    assert report["risk_off_asset_entries"] == 1 and report["weeks_with_any_risk_off"] == 1
    assert "estimate" not in report and "outcome" not in report

    before = (tmp_path / "r" / "interim_2027-06-30.json").read_text()
    assert due.main(args, today=date(2027, 7, 30)) == 0
    assert (tmp_path / "r" / "interim_2027-06-30.json").read_text() == before


def test_score_step_is_a_no_op_before_the_date(tmp_path: Path) -> None:
    assert due.main(["score", "--results", str(tmp_path)], today=date(2027, 1, 1)) == 0
    assert list(tmp_path.iterdir()) == []
