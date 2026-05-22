"""Financial Dynamics Model - System Dynamics applied to financial time series."""

__version__ = "1.2.0"

from financial_dynamics.backtesting import BacktestEvaluator
from financial_dynamics.calibration import Calibrator, HyperparameterTuner
from financial_dynamics.config import PipelineConfig
from financial_dynamics.data_loader import fetch_multi_asset, fetch_ohlcv
from financial_dynamics.forecasting import RegimeForecast
from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.signals import Signal, SignalDetector, SignalType
from financial_dynamics.types import (
    NUM_REGIMES,
    REGIME_NAMES,
    BarState,
    FeatureVector,
    Regime,
    RegimeProbabilities,
)
from financial_dynamics.visualization import (
    SystemDashboard,
    build_phase_space_3d,
    build_regime_vol_map,
)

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
    "Signal",
    "SignalDetector",
    "SignalType",
    "SystemDashboard",
    "build_phase_space_3d",
    "build_regime_vol_map",
    "fetch_multi_asset",
    "fetch_ohlcv",
]
