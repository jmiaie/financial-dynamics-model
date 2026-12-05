"""Signal timeline visualizations.

Provides two views of detected signals overlaid on pipeline results:

1. A matplotlib 2-panel figure (price/volatility + event scatter).
2. A Plotly interactive pair returned as a dict of figures.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from financial_dynamics.signals import Signal, SignalType
from financial_dynamics.types import Regime
from financial_dynamics.visualization.phase_space import REGIME_COLORS

if TYPE_CHECKING:
    import plotly.graph_objects as go

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SIGNAL_COLORS: dict[SignalType, str] = {
    SignalType.REGIME_CHANGE: "#3498db",
    SignalType.RISKOFF_WARNING: "#e74c3c",
    SignalType.CONFIDENCE_DROP: "#f39c12",
    SignalType.REGIME_STABILIZED: "#2ecc71",
}

SIGNAL_MARKERS: dict[SignalType, str] = {
    SignalType.REGIME_CHANGE: "D",
    SignalType.RISKOFF_WARNING: "v",
    SignalType.CONFIDENCE_DROP: "s",
    SignalType.REGIME_STABILIZED: "^",
}

_SIGNAL_TYPE_LABELS: dict[SignalType, str] = {
    SignalType.REGIME_CHANGE: "Regime Change",
    SignalType.RISKOFF_WARNING: "Risk-Off Warning",
    SignalType.CONFIDENCE_DROP: "Confidence Drop",
    SignalType.REGIME_STABILIZED: "Regime Stabilized",
}

# Categorical y-positions for the event scatter panel.
_SIGNAL_Y: dict[SignalType, int] = {
    SignalType.REGIME_CHANGE: 3,
    SignalType.RISKOFF_WARNING: 2,
    SignalType.CONFIDENCE_DROP: 1,
    SignalType.REGIME_STABILIZED: 0,
}


def _signal_row_position(signal: Signal, total_rows: int) -> int | None:
    """Convert detector bar indices to zero-based DataFrame row positions."""
    row_pos = signal.bar_index - 1
    if 0 <= row_pos < total_rows:
        return row_pos
    return None


# ---------------------------------------------------------------------------
# Matplotlib
# ---------------------------------------------------------------------------


def build_signal_timeline(
    results: pd.DataFrame,
    signals: list[Signal],
) -> Figure:
    """Build a 2-panel matplotlib figure.

    Panel 1 -- Price / volatility line with signal markers overlaid.
    Panel 2 -- Signal event scatter (x = time, y = signal type, colored and
               sized by severity).

    Args:
        results: Pipeline output DataFrame (index used as x-axis).
        signals: List of :class:`Signal` instances produced by the detector.

    Returns:
        A :class:`~matplotlib.figure.Figure`.
    """
    fig, (ax_price, ax_scatter) = plt.subplots(
        2,
        1,
        figsize=(14, 8),
        sharex=True,
        gridspec_kw={"height_ratios": [2, 1]},
    )

    # -- Panel 1: price / volatility ----------------------------------------
    has_vol = "feat_volatility" in results.columns
    if has_vol:
        ax_price.plot(
            results.index,
            results["feat_volatility"],
            color="steelblue",
            linewidth=0.8,
            alpha=0.8,
            label="Volatility",
        )
        ax_price.set_ylabel("Volatility")
    else:
        ax_price.set_ylabel("Value")

    # Regime-coloured background bands when regime data is available.
    if "risk_adjusted_regime" in results.columns:
        regime_col = results["risk_adjusted_regime"].dropna()
        for i in range(len(regime_col) - 1):
            try:
                regime = Regime[regime_col.iloc[i]]
            except (KeyError, ValueError):
                continue
            ax_price.axvspan(
                regime_col.index[i],
                regime_col.index[i + 1],
                alpha=0.10,
                color=REGIME_COLORS[regime],
            )

    # Overlay signal markers on panel 1.
    for sig in signals:
        row_pos = _signal_row_position(sig, len(results))
        if row_pos is not None:
            x = results.index[row_pos]
            if has_vol:
                y = float(results["feat_volatility"].iloc[row_pos])
            else:
                y = 0.0
            ax_price.scatter(
                x,
                y,
                marker=SIGNAL_MARKERS[sig.signal_type],
                color=SIGNAL_COLORS[sig.signal_type],
                s=80,
                edgecolors="black",
                linewidths=0.6,
                zorder=10,
            )

    # Legend for signal marker types.
    for stype in SignalType:
        ax_price.scatter(
            [],
            [],
            marker=SIGNAL_MARKERS[stype],
            color=SIGNAL_COLORS[stype],
            s=60,
            edgecolors="black",
            linewidths=0.6,
            label=_SIGNAL_TYPE_LABELS[stype],
        )
    ax_price.legend(loc="upper right", fontsize=7)
    ax_price.set_title("Price / Volatility with Signal Markers")
    ax_price.grid(True, alpha=0.3)

    # -- Panel 2: event scatter ---------------------------------------------
    if signals:
        xs = []
        ys = []
        colors = []
        sizes = []
        for sig in signals:
            row_pos = _signal_row_position(sig, len(results))
            if row_pos is not None:
                xs.append(results.index[row_pos])
                ys.append(_SIGNAL_Y[sig.signal_type])
                colors.append(SIGNAL_COLORS[sig.signal_type])
                # Size proportional to confidence (clamp to a visible range).
                sizes.append(40 + 160 * min(max(sig.confidence, 0.0), 1.0))

        if xs:
            ax_scatter.scatter(
                xs, ys, c=colors, s=sizes, alpha=0.8, edgecolors="black", linewidths=0.4
            )

    # Category labels on the y-axis.
    y_labels = [_SIGNAL_TYPE_LABELS[st] for st in sorted(_SIGNAL_Y, key=_SIGNAL_Y.get)]  # type: ignore[arg-type]
    ax_scatter.set_yticks(range(len(y_labels)))
    ax_scatter.set_yticklabels(y_labels, fontsize=8)
    ax_scatter.set_ylim(-0.5, len(y_labels) - 0.5)
    ax_scatter.set_title("Signal Event Scatter")
    ax_scatter.grid(True, alpha=0.3, axis="x")

    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# Plotly
# ---------------------------------------------------------------------------


def build_signal_timeline_plotly(
    results: pd.DataFrame,
    signals: list[Signal],
) -> dict[str, go.Figure]:
    """Build interactive Plotly figures for the signal timeline.

    Returns a dict with keys ``"price_signals"`` and ``"event_scatter"``.
    Returns an empty dict when *signals* is empty.
    """
    import plotly.graph_objects as go

    if not signals:
        return {}

    figures: dict[str, go.Figure] = {}

    # -- price_signals -------------------------------------------------------
    fig_price = go.Figure()

    has_vol = "feat_volatility" in results.columns
    if has_vol:
        fig_price.add_trace(
            go.Scatter(
                x=results.index,
                y=results["feat_volatility"],
                mode="lines",
                line={"color": "steelblue", "width": 1},
                name="Volatility",
                opacity=0.7,
            )
        )

    _plotly_marker_symbols: dict[SignalType, str] = {
        SignalType.REGIME_CHANGE: "diamond",
        SignalType.RISKOFF_WARNING: "triangle-down",
        SignalType.CONFIDENCE_DROP: "square",
        SignalType.REGIME_STABILIZED: "triangle-up",
    }

    for stype in SignalType:
        filtered = [
            s
            for s in signals
            if s.signal_type == stype and _signal_row_position(s, len(results)) is not None
        ]
        if not filtered:
            continue
        row_positions = [_signal_row_position(s, len(results)) for s in filtered]
        xs = [results.index[row_pos] for row_pos in row_positions if row_pos is not None]
        if has_vol:
            ys = [
                float(results["feat_volatility"].iloc[row_pos])
                for row_pos in row_positions
                if row_pos is not None
            ]
        else:
            ys = [0.0] * len(filtered)

        fig_price.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers",
                marker={
                    "symbol": _plotly_marker_symbols[stype],
                    "size": 10,
                    "color": SIGNAL_COLORS[stype],
                    "line": {"width": 1, "color": "black"},
                },
                name=_SIGNAL_TYPE_LABELS[stype],
                text=[s.message for s in filtered],
                hoverinfo="text+x+y",
            )
        )

    fig_price.update_layout(
        title="Price / Volatility with Signal Markers",
        yaxis_title="Volatility" if has_vol else "Value",
        template="plotly_dark",
        height=450,
    )
    figures["price_signals"] = fig_price

    # -- event_scatter -------------------------------------------------------
    fig_scatter = go.Figure()

    # Use numeric positions and map to labels via tickvals/ticktext.
    _y_labels_sorted = [
        _SIGNAL_TYPE_LABELS[st]
        for st in sorted(_SIGNAL_Y, key=_SIGNAL_Y.get)  # type: ignore[arg-type]
    ]

    for stype in SignalType:
        filtered = [
            s
            for s in signals
            if s.signal_type == stype and _signal_row_position(s, len(results)) is not None
        ]
        if not filtered:
            continue
        row_positions = [_signal_row_position(s, len(results)) for s in filtered]
        xs = [results.index[row_pos] for row_pos in row_positions if row_pos is not None]
        ys = [_SIGNAL_Y[stype]] * len(filtered)
        sizes = [8 + 16 * min(max(s.confidence, 0.0), 1.0) for s in filtered]

        fig_scatter.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers",
                marker={
                    "size": sizes,
                    "color": SIGNAL_COLORS[stype],
                    "line": {"width": 0.5, "color": "white"},
                },
                name=_SIGNAL_TYPE_LABELS[stype],
                text=[s.message for s in filtered],
                hoverinfo="text+x",
            )
        )

    fig_scatter.update_layout(
        title="Signal Event Scatter",
        yaxis_title="Signal Type",
        yaxis={
            "tickvals": list(range(len(_y_labels_sorted))),
            "ticktext": _y_labels_sorted,
        },
        template="plotly_dark",
        height=350,
    )
    figures["event_scatter"] = fig_scatter

    return figures
