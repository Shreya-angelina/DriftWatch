"""Model performance from ground-truth labels (classification and regression)."""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from app.models.enums import TaskType
from app.services.drift.metrics import clean_float

MAX_CONFUSION_CLASSES = 20
METRICS = {
    TaskType.CLASSIFICATION: ("accuracy", "precision", "recall", "f1", "roc_auc"),
    TaskType.REGRESSION: ("rmse", "mae", "r2"),
}
# Direction in which a metric is "better", used to describe deltas against the baseline.
HIGHER_IS_BETTER = {"accuracy", "precision", "recall", "f1", "roc_auc", "r2"}


def _normalise_labels(series: pd.Series) -> pd.Series:
    """Make 1, 1.0 and "1" compare equal."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().all():
        if (numeric % 1 == 0).all():
            return numeric.astype("int64").astype(str)
        return numeric.astype(str)
    return series.astype(str).str.strip()


def compute_performance(
    task: TaskType,
    y_true: pd.Series,
    y_pred: pd.Series,
    y_proba: pd.Series | None = None,
) -> dict[str, Any] | None:
    """Returns {"labeled_rows", <metric>: float|None, "details": {...}} or None if no labels."""
    frame = pd.DataFrame({"t": y_true, "p": y_pred})
    if y_proba is not None:
        frame["s"] = pd.to_numeric(y_proba, errors="coerce")
    frame = frame.dropna(subset=["t", "p"])
    if frame.empty:
        return None
    if task == TaskType.CLASSIFICATION:
        return _classification(frame)
    return _regression(frame)


def _classification(frame: pd.DataFrame) -> dict[str, Any]:
    truth = _normalise_labels(frame["t"])
    pred = _normalise_labels(frame["p"])
    classes = sorted(set(truth) | set(pred))

    result: dict[str, Any] = {
        "labeled_rows": int(len(frame)),
        "accuracy": clean_float(accuracy_score(truth, pred)),
        "precision": clean_float(precision_score(truth, pred, average="weighted", zero_division=0)),
        "recall": clean_float(recall_score(truth, pred, average="weighted", zero_division=0)),
        "f1": clean_float(f1_score(truth, pred, average="weighted", zero_division=0)),
        "roc_auc": None,
    }

    details: dict[str, Any] = {"averaging": "weighted", "classes": classes[:MAX_CONFUSION_CLASSES]}
    if len(classes) <= MAX_CONFUSION_CLASSES:
        p, r, f, support = precision_recall_fscore_support(
            truth, pred, labels=classes, zero_division=0
        )
        details["confusion_matrix"] = confusion_matrix(truth, pred, labels=classes).tolist()
        details["per_class"] = {
            c: {
                "precision": clean_float(p[i]),
                "recall": clean_float(r[i]),
                "f1": clean_float(f[i]),
                "support": int(support[i]),
            }
            for i, c in enumerate(classes)
        }

    # ROC-AUC needs a score for the positive class; defined here for binary problems only.
    if "s" in frame and len(set(truth)) == 2 and frame["s"].notna().all():
        positive = sorted(set(truth))[-1]
        try:
            result["roc_auc"] = clean_float(roc_auc_score(truth == positive, frame["s"]))
            details["positive_class"] = positive
        except ValueError:
            pass
    result["details"] = details
    return result


def _regression(frame: pd.DataFrame) -> dict[str, Any]:
    truth = pd.to_numeric(frame["t"], errors="coerce")
    pred = pd.to_numeric(frame["p"], errors="coerce")
    valid = truth.notna() & pred.notna()
    truth, pred = truth[valid], pred[valid]
    if truth.empty:
        return {"labeled_rows": 0, "details": {}}
    residual = pred - truth
    return {
        "labeled_rows": int(len(truth)),
        "rmse": clean_float(np.sqrt(mean_squared_error(truth, pred))),
        "mae": clean_float(mean_absolute_error(truth, pred)),
        "r2": clean_float(r2_score(truth, pred)) if len(truth) > 1 else None,
        "details": {
            "residual_mean": clean_float(residual.mean()),
            "residual_std": clean_float(residual.std(ddof=1)) if len(truth) > 1 else None,
            "target_mean": clean_float(truth.mean()),
        },
    }


def metric_values(result: dict[str, Any], task: TaskType) -> dict[str, float | None]:
    return {name: result.get(name) for name in METRICS[task]}


def delta_against_baseline(
    current: dict[str, float | None], baseline: dict[str, float | None] | None
) -> dict[str, float]:
    """current - baseline for every metric both sides have."""
    if not baseline:
        return {}
    return {
        name: round(value - baseline[name], 6)
        for name, value in current.items()
        if value is not None and baseline.get(name) is not None
    }
