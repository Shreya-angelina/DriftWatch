import uuid
from typing import Any

import pandas as pd
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Baseline, MLModel, MonitoringBatch
from app.models.enums import FeatureKind, TaskType
from app.schemas.baselines import BaselineCreate, BaselineFeature, BaselineRead
from app.services import storage
from app.services.datasets import get_dataset
from app.services.drift.config import DriftConfig
from app.services.drift.profiles import build_profile
from app.services.performance import compute_performance, metric_values
from app.services.tables import read_table


def get_baseline(db: Session, baseline_id: uuid.UUID) -> Baseline:
    baseline = db.get(Baseline, baseline_id)
    if baseline is None:
        raise NotFoundError(f"Baseline {baseline_id} not found.")
    return baseline


def list_baselines(db: Session, model_id: uuid.UUID) -> list[Baseline]:
    return list(
        db.scalars(
            select(Baseline).where(Baseline.model_id == model_id).order_by(Baseline.version.desc())
        )
    )


def get_active_baseline(db: Session, model_id: uuid.UUID) -> Baseline | None:
    return db.scalar(
        select(Baseline).where(Baseline.model_id == model_id, Baseline.is_active.is_(True))
    )


def _prediction_profile(frame: pd.DataFrame, model: MLModel, cfg: DriftConfig) -> dict[str, Any]:
    """Profiles for the prediction column (and probability column) when the reference has them."""
    columns: dict[str, Any] = {}
    if model.prediction_column in frame:
        kind = (
            FeatureKind.NUMERIC
            if model.task_type == TaskType.REGRESSION
            else FeatureKind.CATEGORICAL
        )
        columns[model.prediction_column] = {
            "role": "prediction",
            "profile": build_profile(frame[model.prediction_column], kind, cfg),
        }
    if model.probability_column and model.probability_column in frame:
        columns[model.probability_column] = {
            "role": "probability",
            "profile": build_profile(frame[model.probability_column], FeatureKind.NUMERIC, cfg),
        }
    return {"columns": columns} if columns else {}


def _performance_profile(frame: pd.DataFrame, model: MLModel) -> dict[str, Any] | None:
    if not (
        model.target_column and model.target_column in frame and model.prediction_column in frame
    ):
        return None
    proba = frame[model.probability_column] if model.probability_column in frame else None
    result = compute_performance(
        model.task_type, frame[model.target_column], frame[model.prediction_column], proba
    )
    if result is None:
        return None
    return {"rows": result["labeled_rows"], "metrics": metric_values(result, model.task_type)}


def create_baseline(db: Session, model: MLModel, payload: BaselineCreate) -> Baseline:
    dataset = get_dataset(db, payload.dataset_id)
    if dataset.model_id != model.id:
        raise NotFoundError(f"Dataset {payload.dataset_id} does not belong to this model.")
    cfg = payload.config or DriftConfig()

    try:
        frame = read_table(storage.resolve(dataset.storage_path))
    except FileNotFoundError as exc:
        raise AppError("The dataset file is missing from storage.", code="file_missing") from exc

    feature_profiles = {
        col["name"]: build_profile(frame[col["name"]], FeatureKind(col["kind"]), cfg)
        for col in dataset.columns
        if col["role"] == "feature"
    }
    next_version = (
        db.scalar(select(func.max(Baseline.version)).where(Baseline.model_id == model.id)) or 0
    ) + 1

    if payload.activate:  # the partial unique index allows one active baseline per model
        db.execute(
            update(Baseline)
            .where(Baseline.model_id == model.id, Baseline.is_active.is_(True))
            .values(is_active=False)
        )
    baseline = Baseline(
        model_id=model.id,
        dataset_id=dataset.id,
        name=(payload.name or f"Baseline v{next_version}").strip(),
        version=next_version,
        is_active=payload.activate,
        row_count=len(frame),
        feature_profiles=feature_profiles,
        prediction_profile=_prediction_profile(frame, model, cfg),
        performance_profile=_performance_profile(frame, model),
        config=cfg.model_dump(),
    )
    db.add(baseline)
    db.commit()
    return baseline


def activate_baseline(db: Session, baseline: Baseline) -> Baseline:
    db.execute(
        update(Baseline)
        .where(Baseline.model_id == baseline.model_id, Baseline.id != baseline.id)
        .values(is_active=False)
    )
    baseline.is_active = True
    db.commit()
    return baseline


def delete_baseline(db: Session, baseline: Baseline) -> None:
    used = db.scalar(
        select(func.count())
        .select_from(MonitoringBatch)
        .where(MonitoringBatch.baseline_id == baseline.id)
    )
    if used:
        raise ConflictError(f"Baseline is referenced by {used} batch(es) and cannot be deleted.")
    db.delete(baseline)
    db.commit()


def to_read(baseline: Baseline) -> BaselineRead:
    features = [
        BaselineFeature(
            name=name,
            kind=FeatureKind(profile["kind"]),
            null_fraction=profile.get("null_fraction"),
            summary=profile.get("summary") or {"categories": profile.get("categories", [])[:5]},
        )
        for name, profile in baseline.feature_profiles.items()
    ]
    return BaselineRead(
        id=baseline.id,
        model_id=baseline.model_id,
        dataset_id=baseline.dataset_id,
        name=baseline.name,
        version=baseline.version,
        is_active=baseline.is_active,
        row_count=baseline.row_count,
        config=DriftConfig(**baseline.config),
        feature_count=len(features),
        prediction_columns=list((baseline.prediction_profile or {}).get("columns", {})),
        performance_profile=baseline.performance_profile,
        features=features,
        created_at=baseline.created_at,
    )
