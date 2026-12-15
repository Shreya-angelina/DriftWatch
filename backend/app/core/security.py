"""Cryptographic primitives, password hashing, JWT tokens, encryption, and rate limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import settings
from app.core.errors import AppError, Unauthorized, ValidationFailed

_ph = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
_FILE_MAGIC = b"DWENC1:"
_PASSWORD_RE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{12,128}$")


class TooManyRequests(AppError):
    status_code = 429
    code = "rate_limited"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


# ------------------------------------------------------------------ Passwords


def validate_password_strength(password: str) -> None:
    """Enforce OWASP password strength: >=12 chars with mixed classes, or >=16 char passphrase."""
    if len(password) < 12 or len(password) > 128:
        raise ValidationFailed("Password must be between 12 and 128 characters.")
    if len(password) < 16 and not _PASSWORD_RE.match(password):
        raise ValidationFailed(
            "Password must include uppercase, lowercase, a digit, and a symbol "
            "(or be a passphrase of at least 16 characters)."
        )


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _ph.check_needs_rehash(password_hash)


# ------------------------------------------------------------------ Symmetric Encryption & Blind Index


def _derive_key(secret: str, info: bytes) -> bytes:
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"driftwatch-key-derivation-v1",
        info=info,
    )
    return hkdf.derive(secret.encode("utf-8"))


def _fernet() -> Fernet:
    raw = settings.effective_encryption_secret
    # Allow passing a pre-formatted 32-byte urlsafe base64 Fernet key directly, or derive one.
    try:
        decoded = base64.urlsafe_b64decode(raw.encode("ascii"))
        if len(decoded) == 32:
            return Fernet(raw.encode("ascii"))
    except Exception:
        pass
    derived = _derive_key(raw, b"driftwatch-fernet-v1")
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_text(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_text(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise Unauthorized("Unable to decrypt protected data.") from exc


def encrypt_bytes(data: bytes) -> bytes:
    return _FILE_MAGIC + _fernet().encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    """Decrypt bytes prefixed with _FILE_MAGIC; pass through unencrypted legacy files."""
    if not data.startswith(_FILE_MAGIC):
        return data
    token = data[len(_FILE_MAGIC) :]
    try:
        return _fernet().decrypt(token)
    except InvalidToken as exc:
        raise ValueError("Encrypted file failed integrity verification.") from exc


def is_encrypted_bytes(data: bytes) -> bool:
    return data.startswith(_FILE_MAGIC)


def blind_index(value: str) -> str:
    """Deterministic HMAC-SHA256 index for encrypted PII fields (e.g. normalized email)."""
    key = _derive_key(settings.effective_encryption_secret, b"driftwatch-blind-index-v1")
    normalized = value.strip().lower().encode("utf-8")
    return hmac.new(key, normalized, hashlib.sha256).hexdigest()


# ------------------------------------------------------------------ Tokens & API Keys


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def generate_api_key() -> tuple[str, str, str]:
    """Return (raw_key, display_prefix, sha256_hash)."""
    raw = f"dw_live_{secrets.token_urlsafe(32)}"
    return raw, raw[:14], hash_token(raw)


def create_access_token(
    user_id: uuid.UUID, role: str, session_id: uuid.UUID | None = None
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    if session_id is not None:
        payload["sid"] = str(session_id)
    return jwt.encode(payload, settings.effective_jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": "refresh",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(days=settings.refresh_token_expire_days),
    }
    return jwt.encode(payload, settings.effective_jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str, *, expected_type: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.effective_jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid or expired authentication token.") from exc

    if payload.get("type") != expected_type:
        raise Unauthorized("Invalid token type.")
    return payload


# ------------------------------------------------------------------ Rate Limiting


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter for auth & sensitive routes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        if limit <= 0 or window_seconds <= 0:
            return
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise TooManyRequests(
                    f"Too many requests. Please wait {window_seconds} seconds and try again."
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


auth_rate_limiter = SlidingWindowRateLimiter()
