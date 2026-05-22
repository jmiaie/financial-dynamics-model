"""Visualization components for the Financial Dynamics Model."""

from financial_dynamics.visualization.dashboard import SystemDashboard
from financial_dynamics.visualization.phase_space_3d import build_phase_space_3d
from financial_dynamics.visualization.regime_duration import (
    build_regime_duration_chart,
    build_regime_duration_chart_plotly,
)
from financial_dynamics.visualization.regime_vol_map import (
    build_regime_vol_map,
    build_regime_vol_map_plotly,
)
from financial_dynamics.visualization.signal_timeline import (
    build_signal_timeline,
    build_signal_timeline_plotly,
)

__all__ = [
    "SystemDashboard",
    "build_phase_space_3d",
    "build_regime_duration_chart",
    "build_regime_duration_chart_plotly",
    "build_regime_vol_map",
    "build_regime_vol_map_plotly",
    "build_signal_timeline",
    "build_signal_timeline_plotly",
]
