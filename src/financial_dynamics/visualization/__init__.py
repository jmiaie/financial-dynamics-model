"""Visualization components for the Financial Dynamics Model.

Chart builders are imported on first access so that importing this package
(or ``financial_dynamics`` itself) does not pull in matplotlib or the optional
plotly dependency.
"""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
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

_LAZY: dict[str, str] = {
    "SystemDashboard": "dashboard",
    "build_phase_space_3d": "phase_space_3d",
    "build_regime_duration_chart": "regime_duration",
    "build_regime_duration_chart_plotly": "regime_duration",
    "build_regime_vol_map": "regime_vol_map",
    "build_regime_vol_map_plotly": "regime_vol_map",
    "build_signal_timeline": "signal_timeline",
    "build_signal_timeline_plotly": "signal_timeline",
}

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


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        module = import_module(f"{__name__}.{_LAZY[name]}")
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)
