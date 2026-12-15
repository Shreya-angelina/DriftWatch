"""Upload persistence under STORAGE_DIR. Paths in the database are always relative + POSIX."""

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import PayloadTooLarge, ValidationFailed
from app.core.security import decrypt_bytes, encrypt_bytes
from app.services.tables import ALLOWED_SUFFIXES

_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class StoredFile:
    relative_path: str
    absolute_path: Path
    filename: str
    size_bytes: int
    sha256: str


def resolve(relative_path: str) -> Path:
    """Map a stored relative path to disk, refusing anything that escapes STORAGE_DIR."""
    root = settings.storage_dir.resolve()
    path = (root / relative_path).resolve()
    if root not in path.parents:
        raise ValueError("Path escapes the storage directory")
    return path


def save_upload(upload: UploadFile, subdir: str) -> StoredFile:
    """Stream an upload to disk, enforcing the extension whitelist and MAX_UPLOAD_MB."""
    filename = Path(upload.filename or "upload").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValidationFailed(f"Unsupported file type '{suffix or 'none'}'. Use .csv or .parquet.")

    relative = f"{subdir}/{uuid.uuid4().hex}{suffix}"
    target = resolve(relative)
    target.parent.mkdir(parents=True, exist_ok=True)

    digest, size = hashlib.sha256(), 0
    chunks: list[bytes] = []
    try:
        while chunk := upload.file.read(_CHUNK):
            size += len(chunk)
            if size > settings.max_upload_bytes:
                raise PayloadTooLarge(f"File exceeds the {settings.max_upload_mb} MB limit.")
            digest.update(chunk)
            chunks.append(chunk)
        if size == 0:
            raise ValidationFailed("The uploaded file is empty.")
        raw = b"".join(chunks)
        payload = encrypt_bytes(raw) if settings.encrypt_stored_files else raw
        target.write_bytes(payload)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return StoredFile(relative, target, filename, size, digest.hexdigest())


def read_decrypted_bytes(path: Path) -> bytes:
    """Read a stored file and transparently decrypt it if encrypted."""
    return decrypt_bytes(path.read_bytes())


def delete_file(relative_path: str | None) -> None:
    if not relative_path:
        return
    try:
        resolve(relative_path).unlink(missing_ok=True)
    except (ValueError, OSError):
        pass  # a leftover file must never block a database delete
