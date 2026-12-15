import secrets

from fastapi import Header, Query

from app.core.config import settings
from app.core.errors import Unauthorized


def require_api_key(
    x_api_key: str | None = Header(default=None),
    api_key: str | None = Query(default=None, include_in_schema=False),
) -> None:
    """No-op unless API_KEY is configured; then compares in constant time."""
    expected = settings.api_key
    if not expected:
        return
    supplied = x_api_key or api_key or ""
    if not secrets.compare_digest(supplied.encode(), expected.encode()):
        raise Unauthorized("Missing or invalid API key.")
