"""Regime duration analysis visualizations.

Provides charts that show how long the model stays in each regime,
the distribution of regime durations, and a timeline of consecutive
regime runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from financial_dynamics.types import REGIME_NAMES, Regime
from financial_dynamics.visualization.phase_space import REGIME_COLORS

if TYPE_CHECKING:
    pass


def _extract_regime_runs(results: pd.DataFrame) -> list[dict[str, Any]]:
    """Extract consecutive regime runs with start, end, duration, regime name.

    Each run is a dict with keys:
        - regime: str (e.g. "CALM_TREND")
        - start: int (index position of start)
        - end: int (index position of end, inclusive)
        - duration: int (number of bars in the run)
    """
    regime_col = results["risk_adjusted_regime"].dropna()
    if len(regime_col) == 0:
        return []

    runs: list[dict[str, Any]] = []
    values = regime_col.values
    positions = list(range(len(values)))

    current_regime = str(values[0])
    run_start = 0

    for i in range(1, len(values)):
        regime_str = str(values[i])
        if regime_str != current_regime:
            runs.append(
                {
                    "regime": current_regime,
                    "start": positions[run_start],
                    "end": positions[i - 1],
                    "duration": i - run_start,
                }
            )
            current_regime = regime_str
            run_start = i

    # Final run
    runs.append(
        {
            "regime": current_regime,
            "start": positions[run_start],
            "end": positions[len(values) - 1],
            "duration": len(values) - run_start,
        }
    )

    return runs


def build_regime_duration_chart(results: pd.DataFrame) -> Figure:
    """Build a 3-panel regime duration analysis figure.

    Panels:
        1. Horizontal bar chart of average duration (in bars) per regime.
        2. Box plot of duration distributions per regime.
        3. Stacked timeline of consecutive regime runs as colored segments.

    Args:
        results: Pipeline output DataFrame with ``risk_adjusted_regime`` column.

    Returns:
        Matplotlib Figure with all 3 panels.
    """
    fig, axes = plt.subplots(3, 1, figsize=(14, 12))
    fig.suptitle("Regime Duration Analysis", fontsize=16, y=0.98)

    valid = results.dropna(subset=["risk_adjusted_regime"])
    if len(valid) < 10:
        for ax in axes.flat:
            ax.text(
                0.5,
                0.5,
                "Insufficient data",
                ha="center",
                va="center",
                transform=ax.transAxes,
            )
        fig.tight_layout()
        return fig

    runs = _extract_regime_runs(valid.reset_index(drop=True))

    if len(runs) == 0:
        for ax in axes.flat:
            ax.text(
                0.5,
                0.5,
                "No regime runs found",
                ha="center",
                va="center",
                transform=ax.transAxes,
            )
        fig.tight_layout()
        return fig

    _plot_avg_duration_bars(runs, axes[0])
    _plot_duration_boxplot(runs, axes[1])
    _plot_regime_timeline(runs, len(valid), axes[2])

    fig.tight_layout(rect=(0, 0, 1, 0.95))
    return fig


def _plot_avg_duration_bars(
    runs: list[dict[str, Any]],
    ax: plt.Axes,  # type: ignore[name-defined]
) -> None:
    """Panel 1: Horizontal bar chart of average duration per regime."""
    durations_by_regime: dict[str, list[int]] = {}
    for run in runs:
        regime_name = run["regime"]
        durations_by_regime.setdefault(regime_name, []).append(run["duration"])

    regime_labels: list[str] = []
    avg_durations: list[float] = []
    bar_colors: list[str] = []

    for regime in Regime:
        if regime.name in durations_by_regime:
            durs = durations_by_regime[regime.name]
            regime_labels.append(REGIME_NAMES[regime])
            avg_durations.append(float(np.mean(durs)))
            bar_colors.append(REGIME_COLORS[regime])

    if not regime_labels:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        return

    y_pos = np.arange(len(regime_labels))
    ax.barh(y_pos, avg_durations, color=bar_colors, edgecolor="black", linewidth=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(regime_labels, fontsize=10)
    ax.set_xlabel("Average Duration (bars)")
    ax.set_title("Average Regime Duration")

    for i, val in enumerate(avg_durations):
        ax.text(val + 0.3, i, f"{val:.1f}", va="center", fontsize=9)

    ax.grid(True, alpha=0.3, axis="x")


def _plot_duration_boxplot(
    runs: list[dict[str, Any]],
    ax: plt.Axes,  # type: ignore[name-defined]
) -> None:
    """Panel 2: Box plot of duration distributions per regime."""
    durations_by_regime: dict[str, list[int]] = {}
    for run in runs:
        regime_name = run["regime"]
        durations_by_regime.setdefault(regime_name, []).append(run["duration"])

    data: list[list[int]] = []
    labels: list[str] = []
    colors: list[str] = []

    for regime in Regime:
        if regime.name in durations_by_regime:
            data.append(durations_by_regime[regime.name])
            labels.append(REGIME_NAMES[regime])
            colors.append(REGIME_COLORS[regime])

    if not data:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        return

    bp = ax.boxplot(
        data,
        patch_artist=True,
        widths=0.5,
    )
    ax.set_xticklabels(labels)

    for patch, color in zip(bp["boxes"], colors, strict=True):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    for element in ["whiskers", "caps", "medians"]:
        for line in bp[element]:
            line.set_color("black")
            line.set_linewidth(0.8)

    ax.set_ylabel("Duration (bars)")
    ax.set_title("Regime Duration Distribution")
    ax.grid(True, alpha=0.3, axis="y")


def _plot_regime_timeline(
    runs: list[dict[str, Any]],
    total_bars: int,
    ax: plt.Axes,  # type: ignore[name-defined]
) -> None:
    """Panel 3: Stacked timeline of consecutive regime runs."""
    for run in runs:
        try:
            regime = Regime[run["regime"]]
        except (KeyError, ValueError):
            continue
        ax.barh(
            0,
            run["duration"],
            left=run["start"],
            height=0.6,
            color=REGIME_COLORS[regime],
            edgecolor="none",
        )

    legend_patches = [Patch(facecolor=REGIME_COLORS[r], label=REGIME_NAMES[r]) for r in Regime]
    ax.legend(handles=legend_patches, loc="upper right", fontsize=8)
    ax.set_xlim(0, total_bars)
    ax.set_yticks([])
    ax.set_xlabel("Bar Index")
    ax.set_title("Regime Timeline")
    ax.grid(True, alpha=0.3, axis="x")


def build_regime_duration_chart_plotly(
    results: pd.DataFrame,
) -> dict[str, Any]:
    """Build interactive Plotly regime duration charts.

    Returns a dict of Plotly figures keyed by:
        - ``"avg_duration"``: horizontal bar chart of average duration
        - ``"duration_dist"``: box plot of duration distributions
        - ``"timeline"``: stacked timeline of regime runs

    Args:
        results: Pipeline output DataFrame with ``risk_adjusted_regime`` column.

    Returns:
        Dict mapping panel names to Plotly Figure objects.
        Empty dict if insufficient data.
    """
    import plotly.graph_objects as go

    valid = results.dropna(subset=["risk_adjusted_regime"])
    figures: dict[str, go.Figure] = {}

    if len(valid) < 10:
        return figures

    runs = _extract_regime_runs(valid.reset_index(drop=True))

    if len(runs) == 0:
        return figures

    figures["avg_duration"] = _plotly_avg_duration(runs)
    figures["duration_dist"] = _plotly_duration_dist(runs)
    figures["timeline"] = _plotly_timeline(runs, len(valid))

    return figures


def _plotly_avg_duration(runs: list[dict[str, Any]]) -> Any:
    """Interactive horizontal bar chart of average regime duration."""
    import plotly.graph_objects as go

    durations_by_regime: dict[str, list[int]] = {}
    for run in runs:
        durations_by_regime.setdefault(run["regime"], []).append(run["duration"])

    regime_labels: list[str] = []
    avg_durations: list[float] = []
    bar_colors: list[str] = []

    for regime in Regime:
        if regime.name in durations_by_regime:
            durs = durations_by_regime[regime.name]
            regime_labels.append(REGIME_NAMES[regime])
            avg_durations.append(float(np.mean(durs)))
            bar_colors.append(REGIME_COLORS[regime])

    fig = go.Figure(
        go.Bar(
            y=regime_labels,
            x=avg_durations,
            orientation="h",
            marker_color=bar_colors,
            text=[f"{d:.1f}" for d in avg_durations],
            textposition="outside",
        )
    )

    fig.update_layout(
        title="Average Regime Duration (bars)",
        xaxis_title="Average Duration (bars)",
        template="plotly_dark",
        height=400,
    )
    return fig


def _plotly_duration_dist(runs: list[dict[str, Any]]) -> Any:
    """Interactive box plot of duration distributions per regime."""
    import plotly.graph_objects as go

    fig = go.Figure()

    durations_by_regime: dict[str, list[int]] = {}
    for run in runs:
        durations_by_regime.setdefault(run["regime"], []).append(run["duration"])

    for regime in Regime:
        if regime.name not in durations_by_regime:
            continue
        durs = durations_by_regime[regime.name]
        fig.add_trace(
            go.Box(
                y=durs,
                name=REGIME_NAMES[regime],
                marker_color=REGIME_COLORS[regime],
                boxmean=True,
            )
        )

    fig.update_layout(
        title="Regime Duration Distribution",
        yaxis_title="Duration (bars)",
        template="plotly_dark",
        height=450,
    )
    return fig


def _plotly_timeline(runs: list[dict[str, Any]], total_bars: int) -> Any:
    """Interactive timeline of consecutive regime runs."""
    import plotly.graph_objects as go

    fig = go.Figure()

    for regime in Regime:
        regime_runs = [r for r in runs if r["regime"] == regime.name]
        if not regime_runs:
            continue

        for run in regime_runs:
            fig.add_trace(
                go.Bar(
                    x=[run["duration"]],
                    y=["Regime"],
                    orientation="h",
                    base=run["start"],
                    marker_color=REGIME_COLORS[regime],
                    name=REGIME_NAMES[regime],
                    showlegend=False,
                    hovertemplate=(
                        f"{REGIME_NAMES[regime]}<br>"
                        f"Start: {run['start']}<br>"
                        f"Duration: {run['duration']} bars<br>"
                        "<extra></extra>"
                    ),
                )
            )

        # Add a dummy invisible trace for the legend entry
        fig.add_trace(
            go.Bar(
                x=[0],
                y=["Regime"],
                orientation="h",
                marker_color=REGIME_COLORS[regime],
                name=REGIME_NAMES[regime],
                showlegend=True,
                visible="legendonly" if not regime_runs else True,
                hoverinfo="skip",
            )
        )

    fig.update_layout(
        title="Regime Timeline",
        xaxis_title="Bar Index",
        xaxis=dict(range=[0, total_bars]),
        barmode="overlay",
        template="plotly_dark",
        height=300,
        showlegend=True,
    )
    return fig
