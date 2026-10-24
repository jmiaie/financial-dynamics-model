"""Shared visualization utilities to reduce duplication."""

from __future__ import annotations

import numpy as np

# Same missing pandas stub as the rest of the package. Ignore it here so
# this new import does not add an error on top of main.
import pandas as pd  # type: ignore[import-untyped]
from sklearn.decomposition import PCA


def fit_pca_projection(
    feature_history: np.ndarray,
    centroids: np.ndarray,
    n_components: int = 2,
) -> tuple[np.ndarray, np.ndarray, PCA]:
    """Fit PCA on combined features+centroids and return projections.

    Args:
        feature_history: shape (N, 5) feature vectors.
        centroids: shape (4, 5) centroid matrix.
        n_components: number of PCA components (2 or 3).

    Returns:
        Tuple of (projected_features, projected_centroids, fitted_pca).
    """
    combined = np.vstack([feature_history, centroids])
    pca = PCA(n_components=n_components)
    pca.fit(combined)
    return pca.transform(feature_history), pca.transform(centroids), pca


def dropna_required(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Drop rows with NA in ``columns``, or return empty if a column is missing.

    Pipeline warmup-only output used to omit feature/probability keys entirely.
    Visualization callers must not KeyError in that case.
    """
    if any(column not in df.columns for column in columns):
        return df.iloc[0:0]
    return df.dropna(subset=columns)
