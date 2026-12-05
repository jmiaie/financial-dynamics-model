"""Configuration dataclasses for all pipeline phases."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class FeatureConfig:
    volatility_span: int = 20
    trend_window: int = 14
    drawdown_window: int = 60
    correlation_window: int = 20
    shock_threshold: float = 2.0
    normalization_method: str = "zscore"  # "zscore" or "minmax"
    # Bars of history each feature is normalized against; None uses all history seen so far.
    normalization_window: int | None = None
    feature_weights: list[float] = field(default_factory=lambda: [1.0, 1.0, 1.0, 1.0, 1.0])
    reference_symbols: list[str] = field(default_factory=list)


@dataclass
class RegimeConfig:
    temperature: float = 1.0
    # Fitted without labels on the pooled 2004-2013 training windows of nine
    # liquid assets, using full-history normalization (see docs/VALIDATION.md).
    # Order: volatility, trend, drawdown, correlation stress, shock.
    centroids: dict[str, list[float]] = field(
        default_factory=lambda: {
            "CALM_TREND": [0.41, 0.44, 0.41, 0.41, 0.36],
            "VOLATILE_TREND": [0.41, 0.44, 0.38, 0.80, 0.39],
            "CHOP": [0.46, 0.43, 0.42, 0.44, 0.74],
            "RISK_OFF": [0.81, 0.66, 0.76, 0.47, 0.50],
        }
    )


@dataclass
class TransitionConfig:
    prior_strength: float = 10.0
    learning_rate: float = 0.05


@dataclass
class StabilizationConfig:
    hysteresis_threshold: float = 0.15
    min_persistence_bars: int = 5
    majority_vote_window: int = 10


@dataclass
class RiskConfig:
    drawdown_threshold: float = 0.5
    correlation_stress_threshold: float = 0.6
    shock_threshold: float = 0.7
    riskoff_confirmation_count: int = 3
    overextension_window: int = 50
    overextension_decay: float = 0.02
    chop_penalty_window: int = 30
    chop_penalty_factor: float = 0.1
    # How the final label is derived from the stabilized regime:
    #   "held"    - the stabilized regime, with Risk-Off entered as soon as the
    #               stressors confirm it and held until they have been quiet
    #   "overlay" - the pre-2.0 behaviour: re-derived each bar from the
    #               posterior after overextension and chop penalties
    label_mode: str = "held"
    riskoff_entry_probability: float = 0.2
    riskoff_release_bars: int = 5


@dataclass
class PipelineConfig:
    features: FeatureConfig = field(default_factory=FeatureConfig)
    regimes: RegimeConfig = field(default_factory=RegimeConfig)
    transitions: TransitionConfig = field(default_factory=TransitionConfig)
    stabilization: StabilizationConfig = field(default_factory=StabilizationConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)

    @classmethod
    def from_yaml(cls, path: str | Path) -> PipelineConfig:
        """Load configuration from YAML, merging with defaults."""
        path = Path(path)
        try:
            with open(path) as f:
                raw = yaml.safe_load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Pipeline config not found: {path.resolve()}") from None
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML in {path.resolve()}: {exc}") from exc

        if raw is not None and not isinstance(raw, dict):
            raise ValueError(
                f"Expected YAML mapping at top level of {path.resolve()}, got {type(raw).__name__}"
            )
        data = raw or {}

        config = cls()
        section_map = {
            "features": (config.features, FeatureConfig),
            "regimes": (config.regimes, RegimeConfig),
            "transitions": (config.transitions, TransitionConfig),
            "stabilization": (config.stabilization, StabilizationConfig),
            "risk": (config.risk, RiskConfig),
        }
        for section_name, (section_obj, _) in section_map.items():
            if section_name in data:
                for key, value in data[section_name].items():
                    if hasattr(section_obj, key):
                        setattr(section_obj, key, value)
                    else:
                        warnings.warn(
                            f"Unknown config key '{key}' in section '{section_name}'; ignoring.",
                            stacklevel=2,
                        )
        return config
