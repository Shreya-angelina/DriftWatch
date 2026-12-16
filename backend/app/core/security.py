"""Password hashing, opaque tokens and signed links. No secrets are ever logged."""

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import settings
from app.core.errors import ValidationFailed

_hasher = PasswordHasher()  # argon2id, library defaults (OWASP-grade)
_dummy_hash: str | None = None

_COMMON = {
    "password", "password1", "password12", "password123", "passw0rd1234", "qwertyuiop12",
    "123456789012", "1234567890123", "letmein12345", "welcome12345", "admin1234567",
    "changeme1234", "iloveyou1234", "driftwatch123", "driftwatch1234",
}  # fmt: skip
_COMMON_STEMS = {
    "password", "passw0rd", "qwerty", "qwertyuiop", "letmein", "welcome", "admin", "administrator",
    "changeme", "iloveyou", "driftwatch", "abc", "monkey", "dragon",
}  # fmt: skip
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,189}\.[^@\s]{2,}$")

_secret: bytes | None = None


def signing_key() -> bytes:
    global _secret
    if _secret is None:
        _secret = (settings.secret_key or secrets.token_urlsafe(48)).encode()
    return _secret


def normalise_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not _EMAIL.match(email):
        raise ValidationFailed("Enter a valid email address.")
    return email


def check_password_policy(password: str, email: str | None = None) -> None:
    """Length over composition rules (NIST 800-63B): 12+ chars, not trivially guessable."""
    problems = []
    if len(password) < 12:
        problems.append("at least 12 characters")
    if len(password) > 128:
        problems.append("at most 128 characters")
    lowered = password.lower()
    stem = re.sub(r"[\d\W_]+$", "", lowered)
    if lowered in _COMMON or stem in _COMMON_STEMS or len(set(password)) < 5:
        problems.append("not a common or repetitive password")
    if email and email.split("@")[0] and email.split("@")[0].lower() in lowered:
        problems.append("not contain your email name")
    if problems:
        raise ValidationFailed("Password must be " + ", ".join(problems) + ".")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """Constant-ish time whether or not the account exists (verifies a dummy hash if not)."""
    global _dummy_hash
    if stored_hash is None:
        if _dummy_hash is None:
            _dummy_hash = _hasher.hash(secrets.token_urlsafe(16))
        try:
            _hasher.verify(_dummy_hash, password)
        except (VerificationError, InvalidHashError):
            pass
        return False
    try:
        return _hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    return _hasher.check_needs_rehash(stored_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def safe_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


# --- signed, expiring links (single-use enforcement lives in the database) ---------------------


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def sign(payload: dict[str, Any], ttl_seconds: float) -> str:
    body = _b64(json.dumps({**payload, "exp": int(time.time() + ttl_seconds)}).encode())
    sig = _b64(hmac.new(signing_key(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str) -> dict[str, Any] | None:
    try:
        body, sig = token.split(".", 1)
        expected = _b64(hmac.new(signing_key(), body.encode(), hashlib.sha256).digest())
        if not safe_equal(sig, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if not isinstance(payload, dict) or payload.get("exp", 0) < time.time():
            return None
        return payload
    except (ValueError, TypeError):
        return None
