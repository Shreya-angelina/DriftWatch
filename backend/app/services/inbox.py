"""Inbox auto-ingest: files dropped in <inbox>/<model name or id>/ become monitoring batches."""

import logging
import shutil
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import MLModel
from app.services import batches as batch_service
from app.services.tables import ALLOWED_SUFFIXES

logger = logging.getLogger(__name__)


@dataclass
class IngestResult:
    file: str
    model: str
    status: str  # ingested | failed
    batch_id: str | None = None
    error: str | None = None


def _find_model(db: Session, folder: str) -> MLModel | None:
    try:
        model = db.get(MLModel, uuid.UUID(folder))
        if model is not None:
            return model
    except ValueError:
        pass
    models = db.scalars(select(MLModel)).all()
    return next((m for m in models if m.name.lower() == folder.lower()), None)


def _archive(path: Path, bucket: str, note: str | None = None) -> None:
    target_dir = path.parent / bucket
    target_dir.mkdir(exist_ok=True)
    target = target_dir / f"{int(time.time())}_{path.name}"
    shutil.move(str(path), target)
    if note:
        target.with_name(target.name + ".error.txt").write_text(note, encoding="utf-8")


def scan_inbox(db: Session, *, analyse: bool = True) -> list[IngestResult]:
    """One pass over the inbox. `analyse=False` leaves batches pending (tests, API handoff)."""
    root = settings.inbox_path
    results: list[IngestResult] = []
    if not root.is_dir():
        return results

    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        model = _find_model(db, folder.name)
        files = sorted(
            f
            for f in folder.iterdir()
            if f.is_file()
            and not f.is_symlink()
            and f.suffix.lower() in ALLOWED_SUFFIXES
            and time.time() - f.stat().st_mtime >= settings.inbox_settle_seconds
        )
        for path in files:
            if model is None:
                # Unknown folder: leave the files alone so the operator can fix the name.
                continue
            try:
                with path.open("rb") as handle:
                    upload = UploadFile(file=handle, filename=path.name)
                    batch = batch_service.create_batch(db, model, upload, path.stem, None)
            except Exception as exc:  # noqa: BLE001 - one bad file must not stop the scan
                db.rollback()
                message = getattr(exc, "message", None) or str(exc)
                details = getattr(exc, "details", None)
                if details:
                    message = f"{message} {details}"
                logger.warning("Inbox file %s rejected: %s", path, message)
                _archive(path, "failed", message)
                results.append(IngestResult(path.name, model.name, "failed", error=message))
                continue
            _archive(path, "processed")
            results.append(IngestResult(path.name, model.name, "ingested", str(batch.id)))
            if analyse:
                batch_service.process_batch(batch.id)
    return results
