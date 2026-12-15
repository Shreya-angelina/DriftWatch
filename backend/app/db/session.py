from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def _connect_args() -> dict[str, Any]:
    args: dict[str, Any] = {}
    if settings.database_url.startswith("postgresql"):
        if settings.db_ssl_mode:
            args["sslmode"] = settings.db_ssl_mode
        if settings.db_statement_timeout_ms > 0:
            args["options"] = f"-c statement_timeout={settings.db_statement_timeout_ms}"
    return args


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    connect_args=_connect_args(),
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
