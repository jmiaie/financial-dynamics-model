"""Financial Dynamics Model - System Dynamics applied to financial time series."""

__version__ = "2.0.0"

from typing import TYPE_CHECKING, Any

from financial_dynamics.backtesting import BacktestEvaluator
from financial_dynamics.calibration import Calibrator, HyperparameterTuner, calibrate_unsupervised
from financial_dynamics.config import PipelineConfig
from financial_dynamics.data_loader import fetch_multi_asset, fetch_ohlcv
from financial_dynamics.forecasting import RegimeForecast
from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.risk_status import (
    RiskStatus,
    describe_risk_signal,
    risk_off_spans,
    risk_signals,
    risk_status,
)
from financial_dynamics.signals import Signal, SignalDetector, SignalType
from financial_dynamics.types import (
    NUM_REGIMES,
    REGIME_NAMES,
    BarState,
    FeatureVector,
    Regime,
    RegimeProbabilities,
)

if TYPE_CHECKING:
    from financial_dynamics.visualization import (
        SystemDashboard,
        build_phase_space_3d,
        build_regime_vol_map,
    )

# Chart builders load on first access: matplotlib is heavy and plotly is an
# optional extra, so neither may be required just to import the package.
_LAZY_VISUALIZATION = frozenset({"SystemDashboard", "build_phase_space_3d", "build_regime_vol_map"})


def __getattr__(name: str) -> Any:
    if name in _LAZY_VISUALIZATION:
        from financial_dynamics import visualization

        return getattr(visualization, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "NUM_REGIMES",
    "REGIME_NAMES",
    "BacktestEvaluator",
    "BarState",
    "Calibrator",
    "FeatureVector",
    "FinancialDynamicsPipeline",
    "HyperparameterTuner",
    "PipelineConfig",
    "Regime",
    "RegimeForecast",
    "RegimeProbabilities",
    "RiskStatus",
    "Signal",
    "SignalDetector",
    "SignalType",
    "SystemDashboard",
    "build_phase_space_3d",
    "build_regime_vol_map",
    "calibrate_unsupervised",
    "describe_risk_signal",
    "fetch_multi_asset",
    "fetch_ohlcv",
    "risk_off_spans",
    "risk_signals",
    "risk_status",
]
