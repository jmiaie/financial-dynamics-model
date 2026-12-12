"""Label-free calibration for real market data.

Real markets have no ground-truth regime labels, so centroids cannot be fitted
the supervised way. This module clusters the pipeline's own feature vectors and
assigns each cluster to a regime by its stress and trend profile.
"""

from __future__ import annotations

from copy import deepcopy

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from financial_dynamics.calibration.centroid_fitter import FEATURE_COLUMNS
from financial_dynamics.config import PipelineConfig
from financial_dynamics.pipeline import FinancialDynamicsPipeline
from financial_dynamics.types import NUM_REGIMES, Regime

_TREND = FEATURE_COLUMNS.index("feat_trend")
_STRESS = [i for i in range(len(FEATURE_COLUMNS)) if i != _TREND]


def fit_centroids_unsupervised(
    features: pd.DataFrame,
    random_state: int = 0,
) -> dict[str, list[float]]:
    """Fit regime centroids by clustering feature vectors, without labels.

    The four k-means clusters are mapped to regimes by profile: the cluster
    with the highest combined volatility, drawdown, correlation stress and
    shock becomes Risk-Off and the lowest becomes Calm Trend; of the two in
    between, the one with the stronger trend becomes Volatile Trend and the
    other Chop.

    Args:
        features: Pipeline output containing the five ``feat_*`` columns.
        random_state: Seed for k-means, so the fit is reproducible.

    Returns:
        Dict mapping regime name to centroid, for ``RegimeConfig.centroids``.
    """
    missing = set(FEATURE_COLUMNS) - set(features.columns)
    if missing:
        raise ValueError(f"features DataFrame missing required columns: {sorted(missing)}")

    x = features[FEATURE_COLUMNS].dropna().to_numpy(dtype=float)
    if len(x) < NUM_REGIMES * 10:
        raise ValueError(
            f"Need at least {NUM_REGIMES * 10} classified bars to fit centroids, got {len(x)}"
        )

    centers = (
        KMeans(n_clusters=NUM_REGIMES, n_init=10, random_state=random_state).fit(x).cluster_centers_
    )
    by_stress = [int(i) for i in np.argsort(centers[:, _STRESS].sum(axis=1))]
    calm, risk_off = by_stress[0], by_stress[-1]
    chop, volatile = sorted(by_stress[1:-1], key=lambda i: centers[i, _TREND])

    assignment = {
        Regime.CALM_TREND: calm,
        Regime.VOLATILE_TREND: volatile,
        Regime.CHOP: chop,
        Regime.RISK_OFF: risk_off,
    }
    return {regime.name: centers[idx].tolist() for regime, idx in assignment.items()}


def calibrate_unsupervised(
    df: pd.DataFrame,
    base_config: PipelineConfig | None = None,
    expanding_normalization: bool = True,
    random_state: int = 0,
) -> PipelineConfig:
    """Return a config calibrated to an asset's own history, without labels.

    Runs the pipeline over ``df`` to extract features, then fits centroids to
    them. Pass only the history you are willing to treat as training data:
    anything in ``df`` informs the centroids.

    Args:
        df: OHLCV training history.
        base_config: Starting configuration (default: package defaults).
        expanding_normalization: Normalize features against all history seen
            so far instead of a trailing window. This keeps the *level* of
            volatility in the features; in out-of-sample tests on real data it
            was the single largest improvement.
        random_state: Seed for the clustering.
    """
    config = deepcopy(base_config) if base_config is not None else PipelineConfig()
    if expanding_normalization:
        config.features.normalization_window = None

    features = FinancialDynamicsPipeline(config).run(df)
    config.regimes.centroids = fit_centroids_unsupervised(features, random_state=random_state)
    return config
