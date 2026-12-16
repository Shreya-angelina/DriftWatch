"""Turn drift evidence into concrete actions, and build a drift-aware retraining set.

Recommendations are rule based and fully explained: every action lists the numbers that
triggered it. The retraining set blends the reference data with recent production batches
and, optionally, re-weights the reference rows by how much they resemble production
(classifier-based importance weighting, the standard covariate-shift correction).
"""

import io
import threading
import uuid
from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, TooManyRequests, ValidationFailed
from app.models import DriftResult, MLModel, MonitoringBatch
from app.models.enums import BatchStatus, DriftScope, FeatureKind, HealthState, TaskType
from app.schemas.mitigation import (
    MitigationAction,
    MitigationPlan,
    RetrainPreview,
    SustainedColumn,
    WeightingInfo,
)
from app.services import baselines as baseline_service
from app.services import storage
from app.services.tables import read_table

MAX_DOMAIN_ROWS = 20_000
WEIGHT_CLIP = (0.1, 10.0)
LABEL_COVERAGE_FLOOR = 0.05
PRIMARY_METRIC = {TaskType.CLASSIFICATION: "f1", TaskType.REGRESSION: "r2"}
METRIC_DROP = 0.05  # absolute drop in the primary metric that counts as degradation


# ------------------------------------------------------------ recommendations


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _recent_completed(db: Session, model_id: uuid.UUID, limit: int) -> list[MonitoringBatch]:
    """Newest first."""
    return list(
        db.scalars(
            select(MonitoringBatch)
            .where(
                MonitoringBatch.model_id == model_id,
                MonitoringBatch.status == BatchStatus.COMPLETED,
            )
            .order_by(MonitoringBatch.created_at.desc())
            .limit(limit)
        )
    )


def _sustained(db: Session, batches: list[MonitoringBatch]) -> list[SustainedColumn]:
    """Columns drifting in each of the most recent batches, counted back from the newest."""
    streak: dict[str, int] = defaultdict(int)
    alive: set[str] | None = None
    for batch in batches:  # newest first
        drifted = {
            r.column_name
            for r in db.scalars(
                select(DriftResult).where(
                    DriftResult.batch_id == batch.id, DriftResult.drift_detected.is_(True)
                )
            )
        }
        alive = drifted if alive is None else alive & drifted
        if not alive:
            break
        for col in alive:
            streak[col] += 1
    return sorted(
        (SustainedColumn(column=c, consecutive_batches=n) for c, n in streak.items() if n >= 2),
        key=lambda s: (-s.consecutive_batches, s.column),
    )


def build_plan(db: Session, model: MLModel, batch_id: uuid.UUID | None = None) -> MitigationPlan:
    recent = _recent_completed(db, model.id, 6)
    batch = next((b for b in recent if b.id == batch_id), None) if batch_id else None
    if batch is None and recent:
        batch = recent[0]
    if batch is None:
        return MitigationPlan(
            model_id=model.id,
            batch_id=None,
            batch_name=None,
            health=None,
            urgency="none",
            headline="No analysed batches yet. Upload production data to get recommendations.",
            retrain_recommended=False,
            actions=[],
            sustained=[],
        )

    idx = next(i for i, b in enumerate(recent) if b.id == batch.id)
    sustained = _sustained(db, recent[idx:])
    results = {(r.scope, r.column_name): r for r in batch.drift_results}
    actions: list[MitigationAction] = []

    def add(priority, category, title, detail, columns=(), evidence=()):
        actions.append(
            MitigationAction(
                id=f"{category}-{len(actions) + 1}",
                priority=priority,
                category=category,
                title=title,
                detail=detail,
                columns=list(columns),
                evidence=list(evidence),
            )
        )

    # --- data quality: a pipeline fault looks like drift but retraining does not fix it
    null_up = []
    for (scope, name), r in results.items():
        if scope != DriftScope.FEATURE:
            continue
        ref, cur = r.reference_summary.get("null_fraction"), r.current_summary.get("null_fraction")
        if ref is not None and cur is not None and cur - ref > 0.05:
            null_up.append((name, ref, cur))
    if null_up:
        add(
            1,
            "data_quality",
            "Fix missing values upstream before retraining",
            "These features arrive with far more blanks than in the reference data. That is "
            "usually a broken join, schema change or sensor outage; retraining on it would "
            "teach the model the fault.",
            [n for n, *_ in null_up],
            [f"{n}: {_pct(a)} → {_pct(b)} missing" for n, a, b in null_up],
        )

    # --- unseen categories
    unseen = []
    for (scope, name), r in results.items():
        if scope == DriftScope.FEATURE and r.kind == FeatureKind.CATEGORICAL:
            ref, cur = (
                r.reference_summary.get("other_fraction"),
                r.current_summary.get("other_fraction"),
            )
            if ref is not None and cur is not None and cur - ref > 0.03:
                unseen.append((name, ref, cur))
    if unseen:
        add(
            2,
            "encoder",
            "Handle new category values",
            "Production contains values the reference data rarely or never saw. Add them to the "
            "encoder vocabulary (or map them to an explicit 'other'), then retrain so the "
            "model can learn what they mean.",
            [n for n, *_ in unseen],
            [f"{n}: unseen/rare share {_pct(a)} → {_pct(b)}" for n, a, b in unseen],
        )

    # --- numeric range shift: the model is extrapolating
    extrapolating = []
    for (scope, name), r in results.items():
        if scope != DriftScope.FEATURE or r.kind != FeatureKind.NUMERIC or not r.drift_detected:
            continue
        ref, cur = r.reference_summary, r.current_summary
        std = ref.get("std") or 0
        if std and cur.get("median") is not None and ref.get("p95") is not None:
            if cur["median"] > ref["p95"] or cur["median"] < ref["p05"]:
                shift = (cur["median"] - ref["median"]) / std
                extrapolating.append((name, shift))
    if extrapolating:
        add(
            1,
            "investigate",
            "Check for a unit, scale or range change",
            "The typical production value now sits outside the range the model was trained on, "
            "so predictions there are extrapolation. Confirm the feature is not mis-scaled "
            "(units, currency, encoding); if the change is real, include recent data in training.",
            [n for n, _ in extrapolating],
            [f"{n}: median moved {s:+.1f} standard deviations" for n, s in extrapolating],
        )

    # --- prediction drift
    pred = [r for (scope, _), r in results.items() if scope == DriftScope.PREDICTION]
    pred_bad = [r for r in pred if r.health != HealthState.HEALTHY]
    if pred_bad:
        add(
            2,
            "recalibrate",
            "Re-calibrate outputs or review the decision threshold",
            "The distribution of predictions has moved. If labels still look fine, a "
            "calibration step (Platt/isotonic for classifiers, bias offset for regressors) or "
            "a new threshold is the cheapest fix and needs no full retrain.",
            [r.column_name for r in pred_bad],
            [
                f"{r.column_name}: PSI {r.psi:.3f}" if r.psi is not None else r.column_name
                for r in pred_bad
            ],
        )

    # --- performance
    perf = batch.performance
    degraded = False
    metric = PRIMARY_METRIC[model.task_type]
    if perf is not None:
        delta = (perf.details or {}).get("delta", {})
        d = delta.get(metric)
        if d is not None and d < -METRIC_DROP:
            degraded = True
            add(
                1,
                "retrain",
                "Retrain: measured quality has dropped",
                f"{metric.upper()} fell against the baseline on labelled production rows. This is "
                "measured damage, not just a distribution change.",
                evidence=[f"{metric}: {d:+.3f} vs baseline ({perf.labeled_rows} labelled rows)"],
            )
        if model.task_type == TaskType.REGRESSION:
            rm = (perf.details or {}).get("residual_mean")
            rs = (perf.details or {}).get("residual_std")
            if rm is not None and rs and abs(rm) > 0.5 * rs:
                add(
                    2,
                    "recalibrate",
                    "Correct systematic bias",
                    "Predictions are consistently too "
                    + ("high" if rm > 0 else "low")
                    + ". A bias correction on recent labelled data is quick and often enough "
                    "until the next full retrain.",
                    evidence=[f"mean residual {rm:+.3g} (std {rs:.3g})"],
                )

    feature_drift = [
        r for (s, _), r in results.items() if s == DriftScope.FEATURE and r.drift_detected
    ]
    if degraded and not feature_drift:
        add(
            2,
            "investigate",
            "Likely concept drift",
            "Inputs look unchanged but quality dropped, so the relationship between inputs and "
            "outcome has changed. Collect fresh labels and retrain; re-weighting inputs will "
            "not help here.",
        )

    # --- label coverage
    coverage = batch.labeled_row_count / batch.row_count if batch.row_count else 0
    if model.target_column and coverage < LABEL_COVERAGE_FLOOR:
        add(
            2,
            "labels",
            "Get ground-truth labels for production rows",
            "Without labels the platform can see inputs change but cannot tell whether the "
            "model got worse. Even a few hundred labelled rows per batch makes decisions safe.",
            evidence=[f"{_pct(coverage)} of rows labelled"],
        )
    elif not model.target_column:
        add(
            3,
            "labels",
            "Set a target column to track real accuracy",
            "Edit the model and set its ground-truth column so performance is measured, not "
            "inferred from drift alone.",
        )

    # --- retrain decision
    bad = batch.health in {HealthState.WARNING, HealthState.CRITICAL}
    critical = batch.health == HealthState.CRITICAL
    quality_only = bool(null_up) and not degraded and len(feature_drift) <= len(null_up)
    retrain = (degraded or (bad and (sustained or critical))) and not quality_only
    if retrain:
        add(
            1 if critical or degraded else 2,
            "retrain",
            "Retrain on recent data",
            "Drift is "
            + ("sustained across batches" if sustained else "severe")
            + ". Build a retraining set below: it blends the reference data with recent batches "
            "and down-weights reference rows that no longer look like production.",
            [s.column for s in sustained][:6],
            [
                f"{s.column}: drifting {s.consecutive_batches} batches in a row"
                for s in sustained[:6]
            ],
        )

    if degraded or (critical and not quality_only):
        urgency = "now"
    elif retrain or bad:
        urgency = "schedule"
    elif feature_drift:
        urgency = "monitor"
    else:
        urgency = "none"
    headline = {
        "now": "Act now: retrain or roll back; the model is measurably or severely off.",
        "schedule": "Plan a retrain: drift is persistent enough to matter.",
        "monitor": "Keep watching: some drift, no sign of damage yet.",
        "none": "No action needed: the model looks stable.",
    }[urgency]
    if quality_only and urgency != "none":
        headline = (
            "Fix the data pipeline first; the drift looks like a data fault, not a world change."
        )

    actions.sort(key=lambda a: (a.priority, a.id))
    return MitigationPlan(
        model_id=model.id,
        batch_id=batch.id,
        batch_name=batch.name,
        health=batch.health,
        urgency=urgency,
        headline=headline,
        retrain_recommended=retrain,
        actions=actions,
        sustained=sustained,
    )


# ------------------------------------------------------------ retraining set


def _domain_weights(
    ref: pd.DataFrame, cur: pd.DataFrame, numeric: list[str], categorical: list[str]
) -> tuple[np.ndarray, WeightingInfo]:
    """Importance weights for ``ref`` rows: p(production | x) / p(reference | x)."""
    features = [*numeric, *categorical]
    n = min(len(ref), len(cur), MAX_DOMAIN_ROWS)
    if not features or n < 50:
        return np.ones(len(ref)), WeightingInfo(
            method="none",
            domain_auc=None,
            effective_sample_size=float(len(ref)),
            min_weight=1.0,
            max_weight=1.0,
            note="Too little data to estimate weights; reference rows keep weight 1.",
        )
    ref_s = ref.sample(n=min(len(ref), MAX_DOMAIN_ROWS), random_state=0)
    cur_s = cur.sample(n=n, random_state=0)
    x = pd.concat([ref_s[features], cur_s[features]], ignore_index=True)
    y = np.r_[np.zeros(len(ref_s)), np.ones(len(cur_s))]
    for col in categorical:
        x[col] = x[col].astype("string").fillna("__missing__").astype(object)
    for col in numeric:
        x[col] = pd.to_numeric(x[col], errors="coerce")

    def pipeline() -> Pipeline:
        pre = ColumnTransformer(
            [
                (
                    "num",
                    Pipeline([("i", SimpleImputer(strategy="median")), ("s", StandardScaler())]),
                    numeric,
                ),
                (
                    "cat",
                    OneHotEncoder(handle_unknown="ignore", min_frequency=0.01),
                    categorical,
                ),
            ]
        )
        return Pipeline([("pre", pre), ("clf", LogisticRegression(max_iter=300))])

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=0)
    oof = cross_val_predict(pipeline(), x, y, cv=cv, method="predict_proba")[:, 1]
    auc = float(roc_auc_score(y, oof))

    # Score every reference row with a model that has seen all the sampled data.
    final = pipeline().fit(x, y)
    full = ref[features].copy()
    for col in categorical:
        full[col] = full[col].astype("string").fillna("__missing__").astype(object)
    for col in numeric:
        full[col] = pd.to_numeric(full[col], errors="coerce")
    p = np.clip(final.predict_proba(full)[:, 1], 1e-3, 1 - 1e-3)
    w = np.clip(p / (1 - p), *WEIGHT_CLIP)
    w = w / w.mean()
    ess = float(w.sum() ** 2 / (w**2).sum())
    note = None
    if auc < 0.55:
        note = "Reference and production are barely distinguishable; weights stay close to 1."
    return w, WeightingInfo(
        method="importance",
        domain_auc=round(auc, 4),
        effective_sample_size=round(ess, 1),
        min_weight=round(float(w.min()), 4),
        max_weight=round(float(w.max()), 4),
        note=note,
    )


_BUILD_SLOTS = threading.BoundedSemaphore(2)  # each build loads whole files into memory


def build_retrain_frame(
    db: Session, model: MLModel, batch_count: int, recent_weight: float, importance: bool
) -> tuple[pd.DataFrame, RetrainPreview]:
    if not _BUILD_SLOTS.acquire(blocking=False):
        raise TooManyRequests("Other retraining sets are being built. Try again shortly.")
    try:
        return _build_retrain_frame(db, model, batch_count, recent_weight, importance)
    finally:
        _BUILD_SLOTS.release()


def _build_retrain_frame(
    db: Session,
    model: MLModel,
    batch_count: int,
    recent_weight: float,
    importance: bool,
) -> tuple[pd.DataFrame, RetrainPreview]:
    baseline = baseline_service.get_active_baseline(db, model.id)
    if baseline is None:
        raise ConflictError("Create and activate a baseline before building a retraining set.")
    recent = list(reversed(_recent_completed(db, model.id, batch_count)))
    if not recent:
        raise ConflictError("No completed batches to build a retraining set from.")

    columns = baseline.dataset.columns
    feats = [c for c in columns if c["role"] == "feature"]
    numeric = [c["name"] for c in feats if c["kind"] == FeatureKind.NUMERIC.value]
    categorical = [c["name"] for c in feats if c["kind"] != FeatureKind.NUMERIC.value]
    names = [c["name"] for c in feats]
    target = model.target_column

    keep = [*names, *([target] if target else [])]
    ref = read_table(storage.resolve(baseline.dataset.storage_path))
    if any(c not in ref for c in keep):
        raise ValidationFailed("The reference dataset no longer matches the model's columns.")
    ref = ref[keep].copy()
    if target:
        ref = ref[ref[target].notna()]

    parts, dropped = [], 0
    for b in recent:
        frame = read_table(storage.resolve(b.storage_path))
        if any(c not in frame for c in keep):
            continue
        frame = frame[keep].copy()
        if target:
            before = len(frame)
            frame = frame[frame[target].notna()]
            dropped += before - len(frame)
        frame["source"] = b.name
        parts.append(frame)
    if not parts:
        raise ValidationFailed("The recent batches do not contain the training columns.")
    cur = pd.concat(parts, ignore_index=True)
    if cur.empty:
        raise ValidationFailed(
            "The recent batches have no labelled rows, so they cannot be used for retraining."
        )

    if importance:
        w_ref, info = _domain_weights(ref, cur, numeric, categorical)
    else:
        w_ref = np.ones(len(ref))
        info = WeightingInfo(
            method="none",
            domain_auc=None,
            effective_sample_size=float(len(ref)),
            min_weight=1.0,
            max_weight=1.0,
        )

    ref = ref.assign(source="reference", sample_weight=w_ref)
    cur = cur.assign(sample_weight=float(recent_weight))
    out = pd.concat([ref, cur], ignore_index=True)
    out["sample_weight"] = out["sample_weight"].round(5)
    preview = RetrainPreview(
        model_id=model.id,
        reference_rows=len(ref),
        recent_rows=len(cur),
        recent_unlabeled_dropped=dropped,
        total_rows=len(out),
        batches=[b.name for b in recent],
        feature_columns=names,
        target_column=target,
        weighting=info,
    )
    return out, preview


def _defuse(value: object) -> object:
    """Stop a hostile batch name from running as a formula when the CSV opens in Excel."""
    if isinstance(value, str) and value[:1] in {"=", "+", "-", "@", "\t", "\r"}:
        return "'" + value
    return value


def to_csv(frame: pd.DataFrame) -> bytes:
    frame = frame.assign(source=frame["source"].map(_defuse))
    buffer = io.StringIO()
    frame.to_csv(buffer, index=False)
    return buffer.getvalue().encode()
