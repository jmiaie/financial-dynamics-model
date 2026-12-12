"""Tests for the prospective risk ledger (research/forecast_ledger_v2)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "forecast_ledger_v2"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research" / "forecast_ledger"))

import make_entry_v2 as me
import score_ledger_v2 as sc
import verify_ledger as vl

SYMBOLS = ["AAA", "BBB"]


def _write_prices(
    raw: Path, symbols: list[str], bars: int = 800, extra_rows: int = 0
) -> pd.DatetimeIndex:
    index = pd.bdate_range("2021-01-04", periods=bars + extra_rows)
    for number, symbol in enumerate(symbols):
        rng = np.random.default_rng(7 + number)
        sigma = np.where(np.arange(len(index)) % 250 < 40, 0.03, 0.008)
        close = 100 * np.exp(np.cumsum(rng.normal(0.0003, sigma)))
        frame = pd.DataFrame(
            {
                "Open": close,
                "High": close * 1.003,
                "Low": close * 0.997,
                "Close": close,
                "Volume": 1.0,
            },
            index=index,
        )
        if extra_rows:
            frame.iloc[bars:, :] = np.nan  # the newest bars arrive empty
        frame.index.name = "Date"
        frame.to_csv(raw / f"{symbol}.csv")
    return index


def test_entry_records_state_bucket_and_hashes(tmp_path: Path) -> None:
    index = _write_prices(tmp_path, SYMBOLS)
    entry = me.build_entry(tmp_path, SYMBOLS, "dry-run", "2026-12-05T00:00:00Z")

    assert entry["series_id"] == "fdm-risk-v2"
    assert entry["as_of_date"] == str(index[-1].date())
    assert set(entry["assets"]) == set(SYMBOLS)
    for record in entry["assets"].values():
        assert record["risk_state"] in {"RISK_OFF", "NOT_RISK_OFF"}
        assert (record["risk_state"] == "RISK_OFF") == (record["regime_label"] == "RISK_OFF")
        assert record["vol_bucket"].startswith("VOL_Q")
        assert record["close"] > 0
    assert set(entry["input_sha256"]) == {"AAA.csv", "BBB.csv"}
    assert len(entry["config_sha256"]) == 64


def test_empty_trailing_bars_are_dropped_and_counted(tmp_path: Path) -> None:
    index = _write_prices(tmp_path, SYMBOLS, bars=800, extra_rows=2)
    entry = me.build_entry(tmp_path, SYMBOLS, "dry-run", "2026-12-05T00:00:00Z")
    assert entry["as_of_date"] == str(index[799].date())
    assert entry["dropped_incomplete_trailing_rows"] == {"AAA": 2, "BBB": 2}


def test_incomplete_row_before_the_as_of_date_stops_the_run(tmp_path: Path) -> None:
    _write_prices(tmp_path, SYMBOLS)
    frame = pd.read_csv(tmp_path / "AAA.csv", index_col=0)
    frame.iloc[100, :] = np.nan
    frame.to_csv(tmp_path / "AAA.csv")
    with pytest.raises(ValueError, match="incomplete rows before the as-of date"):
        me.build_entry(tmp_path, SYMBOLS, "dry-run", "2026-12-05T00:00:00Z")


def test_too_little_history_is_an_error(tmp_path: Path) -> None:
    _write_prices(tmp_path, SYMBOLS, bars=300)
    with pytest.raises(ValueError, match="at least 504 are required"):
        me.build_entry(tmp_path, SYMBOLS, "dry-run", "2026-12-05T00:00:00Z")


def test_ledger_chain_never_overwrites_and_verifies(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    _write_prices(raw, SYMBOLS, bars=800)
    entries, ledger = tmp_path / "entries", tmp_path / "ledger.jsonl"

    first = me.build_entry(raw, SYMBOLS, "dry-run", "2026-12-05T00:00:00Z")
    me.write_entry(first, entries, ledger)
    with pytest.raises(FileExistsError):
        me.write_entry(first, entries, ledger)

    older = {**first, "as_of_date": "2000-01-03"}
    with pytest.raises(ValueError, match="not after the last entry"):
        me.write_entry(older, entries, ledger)

    second = {**first, "as_of_date": "2099-01-01"}
    me.write_entry(second, entries, ledger)
    stored = json.loads((entries / "2099-01-01.json").read_text())
    last_two = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert stored["previous_entry_sha256"] == last_two[0]["sha256"]
    assert vl.verify(entries, ledger) == []

    path = entries / "2099-01-01.json"
    tampered = json.loads(path.read_text())
    tampered["assets"]["AAA"]["close"] += 1.0
    path.write_text(json.dumps(tampered, indent=2, sort_keys=True) + "\n")
    assert vl.verify(entries, ledger) != []


def test_main_writes_an_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    _write_prices(raw, SYMBOLS)
    monkeypatch.setattr(me.rv, "universe", lambda experiment: SYMBOLS)
    code = me.main(
        [
            "--raw-dir", str(raw), "--trigger", "dry-run",
            "--entries", str(tmp_path / "e"), "--ledger", str(tmp_path / "l.jsonl"),
        ]
    )  # fmt: skip
    assert code == 0 and len(list((tmp_path / "e").glob("*.json"))) == 1


# --- scoring ---------------------------------------------------------------------------------


def _scoring_inputs(effect: float, weeks: int = 120, assets: int = 6, seed: int = 0):  # type: ignore[no-untyped-def]
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2024-01-01", periods=weeks * 5 + 60)
    names = [f"A{i}" for i in range(assets)]
    closes = {}
    state = rng.random((weeks, assets)) < 0.15
    entry_days = days[: weeks * 5 : 5]
    for a, name in enumerate(names):
        price = np.full(len(days), 100.0)
        for w, day in enumerate(entry_days):
            pos = days.get_loc(day)
            if rng.random() < 0.2 + effect * state[w, a]:
                price[pos + 3 :] = price[pos] * 0.9  # a 10% fall within the next 21 sessions
            else:
                price[pos + 3 :] = price[pos]
        closes[name] = pd.Series(price + rng.normal(0, 0.01, len(days)), index=days)
    entries = [
        {
            "as_of_date": str(day.date()),
            "assets": {
                name: {
                    "risk_state": "RISK_OFF" if state[w, a] else "NOT_RISK_OFF",
                    "vol_bucket": "VOL_Q4" if rng.random() < 0.25 else "VOL_Q1",
                }
                for a, name in enumerate(names)
            },
        }
        for w, day in enumerate(entry_days)
    ]
    return entries, closes


def test_scoring_reports_insufficient_sample_without_risk_off_episodes() -> None:
    entries, closes = _scoring_inputs(effect=0.0, weeks=20)
    for entry in entries:
        for record in entry["assets"].values():
            record["risk_state"] = "NOT_RISK_OFF"
    assert sc.score(entries, closes, n_boot=50)["outcome"] == "insufficient_sample"


def test_scoring_confirms_a_planted_effect() -> None:
    entries, closes = _scoring_inputs(effect=0.5)
    result = sc.score(entries, closes, n_boot=300)
    assert result["outcome"] in {"confirmed", "confirmed_small"}
    assert result["primary"]["estimate"] > 0.05
    assert result["risk_off_asset_entries"] >= sc.MIN_RISK_OFF_ASSET_ENTRIES


def test_scoring_ignores_entries_without_a_complete_outcome() -> None:
    entries, closes = _scoring_inputs(effect=0.5)
    late = {**entries[-1], "as_of_date": str((closes["A0"].index[-1]).date())}
    result = sc.score([*entries, late], closes, n_boot=50)
    assert result["usable_entries"] == len(entries)


def test_last_finished_session_respects_the_new_york_close() -> None:
    from datetime import date

    # Tuesday 2026-12-08 18:00 UTC is 13:00 in New York: the session is still open.
    assert me.last_finished_session("2026-12-08T18:00:00Z") == date(2026, 12, 7)
    # 21:45 UTC is 16:45 in New York: the session has finished.
    assert me.last_finished_session("2026-12-08T21:45:00Z") == date(2026, 12, 8)
    # Saturday morning UTC, the scheduled run: Friday's session has finished.
    assert me.last_finished_session("2026-12-12T07:47:00Z") == date(2026, 12, 11)
    # Summer time: 20:45 UTC is 16:45 in New York.
    assert me.last_finished_session("2026-07-07T20:45:00Z") == date(2026, 7, 7)


def test_bar_of_an_unfinished_session_is_not_recorded(tmp_path: Path) -> None:
    index = _write_prices(tmp_path, SYMBOLS)
    last = index[-1]
    during = f"{last.date()}T18:00:00Z"  # early afternoon in New York on the last bar's date
    entry = me.build_entry(tmp_path, SYMBOLS, "manual", during)
    assert entry["as_of_date"] == str(index[-2].date())
    assert entry["dropped_incomplete_trailing_rows"] == {"AAA": 1, "BBB": 1}
    assert entry["last_finished_session"] < str(last.date())

    after = f"{last.date()}T22:00:00Z"
    assert me.build_entry(tmp_path, SYMBOLS, "manual", after)["as_of_date"] == str(last.date())
