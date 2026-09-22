"""Measured classification calibration and fail-closed promotion gates."""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def calibration(y: Any, p: Any, bins: int = 10) -> tuple[pd.DataFrame, float]:
    frame = pd.DataFrame({"truth": y, "probability": p})
    frame["bin"] = np.minimum(bins - 1, (frame.probability * bins).astype(int))
    groups = (
        frame.groupby("bin")
        .agg(predicted=("probability", "mean"), observed=("truth", "mean"), count=("truth", "size"))
        .reset_index()
    )
    ece = float((abs(groups.predicted - groups.observed) * groups["count"]).sum() / len(frame))
    return groups, ece


def classification_metrics(y: Any, p: Any) -> dict[str, Any]:
    _, ece = calibration(y, p)
    return {
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None,
        "pr_auc": float(average_precision_score(y, p)) if np.sum(y) else None,
        "brier": float(brier_score_loss(y, p)),
        "ece": ece,
        "count": len(y),
        "base_rate": float(np.mean(y)),
    }


def promotion_gates(
    metrics: dict[str, Any],
    baseline: dict[str, Any],
    pit_valid: bool,
    minimum_rows: int = 100,
    ece_limit: float = 0.08,
) -> list[dict[str, Any]]:
    if not metrics or not baseline:
        raise ValueError("Promotion refuses missing measurements")
    return [
        {
            "name": "point_in_time",
            "passed": bool(pit_valid),
            "threshold": "Every historical outcome predates the purchase",
        },
        {
            "name": "holdout_size",
            "passed": metrics.get("count", 0) >= minimum_rows,
            "threshold": minimum_rows,
            "actual": metrics.get("count", 0),
        },
        {
            "name": "calibration",
            "passed": metrics.get("ece", 1) <= ece_limit,
            "threshold": ece_limit,
            "actual": metrics.get("ece"),
        },
        {
            "name": "brier_vs_base_rate",
            "passed": metrics.get("brier", 1) <= baseline.get("brier", 0),
            "threshold": baseline.get("brier"),
            "actual": metrics.get("brier"),
        },
        {
            "name": "pr_auc_vs_base_rate",
            "passed": metrics.get("pr_auc") is not None and metrics["pr_auc"] >= baseline.get("base_rate", 1),
            "threshold": baseline.get("base_rate"),
            "actual": metrics.get("pr_auc"),
        },
    ]
