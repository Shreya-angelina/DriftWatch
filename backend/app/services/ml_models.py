import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Alert, AlertRule, Baseline, MLModel, MonitoringBatch, ReferenceDataset
from app.models.enums import AlertMetric, AlertOperator, AlertSeverity, AlertStatus
from app.schemas.ml_models import (
    BaselineRef,
    LatestBatchRef,
    ModelCreate,
    ModelSummary,
    ModelUpdate,
)
from app.services import storage

# Sensible starting rules. Performance rules are left to the user because "good accuracy"
# is model-specific.
DEFAULT_RULES = (
    (
        "Critical feature drift",
        AlertMetric.MAX_FEATURE_PSI,
        AlertOperator.GT,
        0.25,
        AlertSeverity.CRITICAL,
    ),
    ("Prediction drift", AlertMetric.PREDICTION_PSI, AlertOperator.GT, 0.10, AlertSeverity.WARNING),
    (
        "Many features drifting",
        AlertMetric.DRIFTED_FEATURE_RATIO,
        AlertOperator.GT,
        0.30,
        AlertSeverity.WARNING,
    ),
)


def get_model(db: Session, model_id: uuid.UUID) -> MLModel:
    model = db.get(MLModel, model_id)
    if model is None:
        raise NotFoundError(f"Model {model_id} not found.")
    return model


def _name_taken(db: Session, name: str, exclude: uuid.UUID | None = None) -> bool:
    query = select(MLModel.id).where(func.lower(MLModel.name) == name.lower())
    if exclude:
        query = query.where(MLModel.id != exclude)
    return db.scalar(query) is not None


def create_model(
    db: Session, payload: ModelCreate, *, owner_id: uuid.UUID | None = None
) -> MLModel:
    if _name_taken(db, payload.name):
        raise ConflictError(f"A model named '{payload.name}' already exists.")
    model = MLModel(
        **payload.model_dump(exclude={"create_default_alert_rules"}),
        owner_id=owner_id,
    )
    db.add(model)
    try:
        db.flush()
        if payload.create_default_alert_rules:
            db.add_all(
                AlertRule(
                    model_id=model.id,
                    name=name,
                    metric=metric,
                    operator=operator,
                    threshold=threshold,
                    severity=severity,
                )
                for name, metric, operator, threshold, severity in DEFAULT_RULES
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"A model named '{payload.name}' already exists.") from exc
    return model


def update_model(db: Session, model: MLModel, payload: ModelUpdate) -> MLModel:
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is not None:
        changes["name"] = changes["name"].strip()
        if _name_taken(db, changes["name"], exclude=model.id):
            raise ConflictError(f"A model named '{changes['name']}' already exists.")
    if changes.get("tags") is not None:
        changes["tags"] = sorted({t.strip() for t in changes["tags"] if t.strip()})
    for key, value in changes.items():
        if value is None and key in {"name", "is_active", "tags"}:
            continue
        setattr(model, key, value)
    db.commit()
    return model


def delete_model(db: Session, model: MLModel) -> None:
    paths = [
        *db.scalars(
            select(ReferenceDataset.storage_path).where(ReferenceDataset.model_id == model.id)
        ),
        *db.scalars(
            select(MonitoringBatch.storage_path).where(MonitoringBatch.model_id == model.id)
        ),
        *db.scalars(
            select(MonitoringBatch.evidently_report_path).where(
                MonitoringBatch.model_id == model.id,
                MonitoringBatch.evidently_report_path.is_not(None),
            )
        ),
    ]
    db.delete(model)  # PostgreSQL cascades to datasets, baselines, batches, rules and alerts
    db.commit()
    for path in paths:
        storage.delete_file(path)


def _grouped_counts(db: Session, column, ids: list[uuid.UUID], *where) -> dict[uuid.UUID, int]:
    rows = db.execute(
        select(column, func.count()).where(column.in_(ids), *where).group_by(column)
    ).all()
    return {model_id: count for model_id, count in rows}


def summarise(db: Session, models: list[MLModel]) -> list[ModelSummary]:
    """Attach counts, the active baseline and the latest batch to each model (few queries total)."""
    if not models:
        return []
    ids = [m.id for m in models]
    datasets = _grouped_counts(db, ReferenceDataset.model_id, ids)
    baselines = _grouped_counts(db, Baseline.model_id, ids)
    batches = _grouped_counts(db, MonitoringBatch.model_id, ids)
    open_alerts = _grouped_counts(db, Alert.model_id, ids, Alert.status == AlertStatus.OPEN)

    active = {
        b.model_id: b
        for b in db.scalars(
            select(Baseline).where(Baseline.model_id.in_(ids), Baseline.is_active.is_(True))
        )
    }
    latest = {
        b.model_id: b
        for b in db.scalars(
            select(MonitoringBatch)
            .where(MonitoringBatch.model_id.in_(ids))
            .distinct(MonitoringBatch.model_id)
            .order_by(MonitoringBatch.model_id, MonitoringBatch.created_at.desc())
        )
    }

    summaries = []
    for model in models:
        base, last = active.get(model.id), latest.get(model.id)
        summaries.append(
            ModelSummary.model_validate(
                {
                    **{
                        k: getattr(model, k) for k in ModelSummary.model_fields if hasattr(model, k)
                    },
                    "dataset_count": datasets.get(model.id, 0),
                    "baseline_count": baselines.get(model.id, 0),
                    "batch_count": batches.get(model.id, 0),
                    "open_alerts": open_alerts.get(model.id, 0),
                    "active_baseline": BaselineRef(id=base.id, name=base.name, version=base.version)
                    if base
                    else None,
                    "latest_batch": LatestBatchRef(
                        id=last.id,
                        name=last.name,
                        status=last.status,
                        health=last.health,
                        drift_score=last.drift_score,
                        max_psi=last.max_psi,
                        created_at=last.created_at,
                    )
                    if last
                    else None,
                }
            )
        )
    return summaries


def list_summaries(db: Session, where_clause=None) -> list[ModelSummary]:
    stmt = select(MLModel).order_by(MLModel.created_at.desc())
    if where_clause is not None:
        stmt = stmt.where(where_clause)
    models = list(db.scalars(stmt))
    return summarise(db, models)
