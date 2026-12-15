import uuid

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.models import Baseline, MLModel, ReferenceDataset
from app.services import storage
from app.services.profiling import profile_columns
from app.services.tables import read_table

MIN_REFERENCE_ROWS = 30


def get_dataset(db: Session, dataset_id: uuid.UUID) -> ReferenceDataset:
    dataset = db.get(ReferenceDataset, dataset_id)
    if dataset is None:
        raise NotFoundError(f"Dataset {dataset_id} not found.")
    return dataset


def list_datasets(db: Session, model_id: uuid.UUID) -> list[ReferenceDataset]:
    return list(
        db.scalars(
            select(ReferenceDataset)
            .where(ReferenceDataset.model_id == model_id)
            .order_by(ReferenceDataset.created_at.desc())
        )
    )


def create_dataset(
    db: Session, model: MLModel, upload: UploadFile, ignore_columns: set[str]
) -> ReferenceDataset:
    stored = storage.save_upload(upload, f"datasets/{model.id}")
    try:
        frame = read_table(stored.absolute_path)
        if len(frame) < MIN_REFERENCE_ROWS:
            raise ValidationFailed(
                f"A reference dataset needs at least {MIN_REFERENCE_ROWS} rows (got {len(frame)})."
            )
        unknown = sorted(ignore_columns - set(frame.columns))
        if unknown:
            raise ValidationFailed(
                "ignore_columns names columns not in the file.", details={"unknown": unknown}
            )

        columns = profile_columns(frame, model, ignore_columns)
        if not any(c["role"] == "feature" for c in columns):
            raise ValidationFailed(
                "No usable feature columns found. Every column is either part of the model's "
                "column contract, ignored, or not drift-testable.",
                details={
                    "columns": [
                        {"name": c["name"], "role": c["role"], "note": c["note"]} for c in columns
                    ]
                },
            )
        dataset = ReferenceDataset(
            model_id=model.id,
            filename=stored.filename,
            storage_path=stored.relative_path,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            row_count=len(frame),
            column_count=len(frame.columns),
            columns=columns,
        )
        db.add(dataset)
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_file(stored.relative_path)
        raise
    return dataset


def delete_dataset(db: Session, dataset: ReferenceDataset) -> None:
    in_use = db.scalar(
        select(func.count()).select_from(Baseline).where(Baseline.dataset_id == dataset.id)
    )
    if in_use:
        raise ConflictError(
            f"Dataset is used by {in_use} baseline(s). Delete those baselines first.",
        )
    path = dataset.storage_path
    db.delete(dataset)
    db.commit()
    storage.delete_file(path)
