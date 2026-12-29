"""
ml/evaluation.py
----------------
Shared evaluation metrics for clustering and time-series forecasting.
"""

from __future__ import annotations

from typing import Dict, Optional
import numpy as np
from sklearn.metrics import davies_bouldin_score, silhouette_score


def compute_clustering_metrics(
    X: np.ndarray,
    labels: np.ndarray,
    sample_size: Optional[int] = 15000,
    random_state: int = 42,
) -> Dict[str, float]:
    """Compute Silhouette Score (with deterministic subsampling on large N) and Davies-Bouldin Index."""
    n = len(X)
    if sample_size is not None and n > sample_size:
        sil = float(silhouette_score(X, labels, sample_size=sample_size, random_state=random_state))
    else:
        sil = float(silhouette_score(X, labels))
    dbi = float(davies_bouldin_score(X, labels))
    return {"silhouette_score": round(sil, 4), "davies_bouldin_index": round(dbi, 4)}


def compute_forecast_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Optional[float]]:
    """Compute MAE, RMSE, MAPE (when all y_true > 0), WAPE, and sMAPE."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    err = yt - yp

    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))

    total_actual = float(np.sum(np.abs(yt)))
    wape = float(np.sum(np.abs(err)) / total_actual * 100.0) if total_actual > 0 else 0.0

    denom_smape = np.abs(yt) + np.abs(yp)
    mask_smape = denom_smape > 0
    smape = float(np.mean(2.0 * np.abs(err[mask_smape]) / denom_smape[mask_smape]) * 100.0) if mask_smape.any() else 0.0

    if np.all(yt > 0):
        mape: Optional[float] = round(float(np.mean(np.abs(err / yt)) * 100.0), 4)
    else:
        mape = None

    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape": mape,
        "wape": round(wape, 4),
        "smape": round(smape, 4),
    }
