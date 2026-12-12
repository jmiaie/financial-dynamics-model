#!/usr/bin/env python3
"""Run the 2.0 validation on unseen assets (research/validation_v2/PROTOCOL.md).

Reads the frozen raw-price directory (not in this repository) and writes
results/validation_v2/validation_v2.json. It changes no existing artifact.

    python scripts/acquire_yf_fd_etfs_daily.py --dataset-id yf_validation_v2_unseen_v1 \\
        --symbols <universe in configs/experiments/fdm_validation_v2.yaml> \\
        --start 2004-01-01 --end <tomorrow> --raw-dir /path/to/raw
    python research/validation_v2/run_validation_v2.py --raw-dir /path/to/raw
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vol_benchmark"))

import validation_v2 as v2
import vol_benchmark as vb

from financial_dynamics import FinancialDynamicsPipeline, PipelineConfig

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = ROOT / "configs/experiments/fdm_validation_v2.yaml"
OUT = ROOT / "results/validation_v2/validation_v2.json"
PREFIX_ROWS = 1500
OHLCV = ["open", "high", "low", "close", "volume"]


def load_experiment(path: Path = CONFIG) -> dict[str, Any]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Experiment config must be a mapping: {path}")
    return raw


def universe(experiment: dict[str, Any]) -> list[str]:
    groups = experiment["universe"]["assets"]
    return [symbol for group in groups.values() for symbol in group]


def config_from_snapshot(experiment: dict[str, Any]) -> PipelineConfig:
    """The registered pipeline configuration, independent of what the package defaults become."""
    config = PipelineConfig()
    for section, values in experiment["model"]["pipeline_config"].items():
        target = getattr(config, section)
        for key, value in values.items():
            if not hasattr(target, key):
                raise ValueError(f"Registered config has unknown key {section}.{key}")
            setattr(target, key, value)
    return config


def load_prices(raw_dir: Path, symbol: str) -> pd.DataFrame:
    """Daily OHLCV from the acquisition script's CSV, rows with any missing OHLCV dropped."""
    frame = pd.read_csv(raw_dir / f"{symbol}.csv", index_col=0, parse_dates=True).sort_index()
    frame.columns = [str(c).lower() for c in frame.columns]
    missing = [c for c in OHLCV if c not in frame.columns]
    if missing:
        raise ValueError(f"{symbol}.csv is missing columns {missing}")
    frame = frame[OHLCV].astype(float)
    frame.index = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
    return frame.dropna()


def regime_labels(prices: pd.DataFrame, config: PipelineConfig) -> pd.Series:
    results = FinancialDynamicsPipeline(deepcopy(config)).run(prices)
    labels = results["risk_adjusted_regime"].astype(object)
    return labels.where(labels.notna(), None)


def labels_are_causal(prices: pd.DataFrame, config: PipelineConfig, full: pd.Series) -> bool:
    """Precondition P1: labels from the first rows alone equal those rows of the full run."""
    rows = min(PREFIX_ROWS, len(prices) // 2)
    prefix = regime_labels(prices.iloc[:rows], config)
    return bool(
        (prefix.isna().to_numpy() == full.iloc[:rows].isna().to_numpy()).all()
        and (
            prefix.dropna().astype(str).to_numpy()
            == full.iloc[:rows].dropna().astype(str).to_numpy()
        ).all()
    )


def build_panel(
    frames: dict[str, dict[str, pd.Series]],
    start: str,
    threshold: float,
) -> v2.Panel:
    """Align every asset on the dates present for all of them from ``start`` on."""
    assets = sorted(frames)
    index = None
    for symbol in assets:
        valid = frames[symbol]["label"].dropna().index
        valid = valid[valid >= pd.Timestamp(start)]
        index = valid if index is None else index.intersection(valid)
    assert index is not None
    index = index.sort_values()

    def column(name: str, symbol: str) -> pd.Series:
        return frames[symbol][name].reindex(index)

    events = {
        s: v2.drawdown_event(frames[s]["close"], threshold=threshold).reindex(index) for s in assets
    }
    return v2.Panel(
        dates=index,
        assets=assets,
        risk_off=np.column_stack([(column("label", s) == "RISK_OFF").to_numpy() for s in assets]),
        vol_q4=np.column_stack([(column("vol_bucket", s) == "VOL_Q4").to_numpy() for s in assets]),
        event=np.column_stack([events[s].to_numpy(dtype=float) for s in assets]),
        fdm_label=pd.DataFrame({s: column("label", s) for s in assets}),
        vol_label=pd.DataFrame({s: column("vol_bucket", s) for s in assets}),
        forward_logvol=pd.DataFrame({s: column("fwd_logvol", s) for s in assets}),
        returns=pd.DataFrame({s: column("returns", s) for s in assets}),
    )


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        )
        return done.stdout.strip()
    except (subprocess.CalledProcessError, OSError):
        return "unknown"


def clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return None if not math.isfinite(float(value)) else float(f"{float(value):.10g}")
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--n-boot", type=int, default=v2.N_BOOT)
    args = parser.parse_args(argv)

    experiment = load_experiment()
    config = config_from_snapshot(experiment)
    start = experiment["window"]["confirmatory_start"]
    min_bars = int(experiment["window"]["minimum_bars_before_window"])
    threshold = float(experiment["outcome"]["drawdown_threshold"])

    frames: dict[str, dict[str, pd.Series]] = {}
    excluded: dict[str, str] = {}
    causal: dict[str, bool] = {}
    hashes: dict[str, str] = {}
    spans: dict[str, list[str]] = {}
    for symbol in universe(experiment):
        path = args.raw_dir / f"{symbol}.csv"
        if not path.exists():
            excluded[symbol] = "no price file"
            continue
        hashes[f"{symbol}.csv"] = sha256_file(path)
        try:
            prices = load_prices(args.raw_dir, symbol)
        except (ValueError, KeyError, pd.errors.ParserError) as exc:
            excluded[symbol] = f"unusable price file: {exc}"
            continue
        if prices.empty:
            excluded[symbol] = "no complete price rows"
            continue
        spans[symbol] = [str(prices.index[0].date()), str(prices.index[-1].date())]
        if int((prices.index < pd.Timestamp(start)).sum()) < min_bars:
            excluded[symbol] = f"fewer than {min_bars} bars before {start}"
            continue
        labels = regime_labels(prices, config)
        causal[symbol] = labels_are_causal(prices, config, labels)
        returns = prices["close"].pct_change()
        frames[symbol] = {
            "label": labels,
            "vol_bucket": vb.causal_volatility_bucket(returns),
            "close": prices["close"],
            "returns": returns,
            "fwd_logvol": v2.forward_log_volatility(returns),
        }
        print(f"{symbol}: {len(prices)} bars, causal={causal[symbol]}", flush=True)

    if not all(causal.values()):
        bad = sorted(s for s, ok in causal.items() if not ok)
        raise SystemExit(f"Precondition P1 failed: labels are not causal for {bad}; stopping.")

    panel = build_panel(frames, start, threshold)
    if not frames or len(panel.dates) < 2 * v2.BLOCK:
        raise SystemExit(
            f"Only {len(panel.dates)} common days from {start} across {len(frames)} assets; "
            "the confirmatory window is not evaluable."
        )
    result: dict[str, Any] = {
        "experiment_id": experiment["experiment_id"],
        "protocol": experiment["protocol"],
        "code_commit": code_commit(),
        "config_sha256": hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        "pipeline_config_effective": asdict(config),
        "input_sha256": hashes,
        "price_spans": spans,
        "excluded_assets": excluded,
        "preconditions": {"P1_labels_causal": causal},
        "window": {
            "start": str(panel.dates[0].date()),
            "end": str(panel.dates[-1].date()),
            "days": len(panel.dates),
            "assets": len(panel.assets),
        },
        "confirmatory": v2.analyse(panel, n_boot=args.n_boot),
    }

    def primary_of(window_start: str, drawdown_threshold: float) -> dict[str, Any]:
        window_panel = build_panel(frames, window_start, drawdown_threshold)
        if len(window_panel.dates) < 2 * v2.BLOCK:
            return {
                "outcome": "not_evaluable",
                "reason": f"only {len(window_panel.dates)} common days",
            }
        primary_only: dict[str, Any] = v2.analyse(window_panel, n_boot=args.n_boot)["primary"]
        return primary_only

    sensitivity: dict[str, Any] = {
        "window_from_" + experiment["window"]["sensitivity_start"]: primary_of(
            experiment["window"]["sensitivity_start"], threshold
        )
    }
    for other in experiment["outcome"]["sensitivity_thresholds"]:
        sensitivity[f"drawdown_threshold_{other}"] = primary_of(start, float(other))
    result["sensitivity"] = sensitivity

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(clean(result), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    primary = result["confirmatory"]["primary"]
    print(
        f"wrote {args.out}\nprimary: {primary['estimate']:.4f} "
        f"[{primary['ci95_low']:.4f}, {primary['ci95_high']:.4f}] -> {primary['outcome']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
