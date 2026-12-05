"""The labeled-CSV path of scripts/run_backtest.py must run on pandas 2+."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def test_labeled_csv_backtest_runs(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    price = 100.0
    rows: list[list[float]] = []
    labels: list[str] = []
    for i in range(90):
        ret = 0.001 + float(rng.normal(0, 0.01))
        close = price * (1 + ret)
        rows.append([price, max(price, close), min(price, close), close, 1000.0])
        labels.append("CALM_TREND" if i < 45 else "CHOP")
        price = close

    index = pd.date_range("2024-01-01", periods=90, freq="B")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=index)
    df.index.name = "timestamp"
    data_path = tmp_path / "historical.csv"
    labels_path = tmp_path / "regimes.csv"
    df.to_csv(data_path)
    pd.Series(labels, index=index, name="regime").to_csv(labels_path)

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "run_backtest.py"),
            "--data",
            str(data_path),
            "--labels",
            str(labels_path),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Overall accuracy" in result.stdout
    assert "squeeze" not in result.stderr
