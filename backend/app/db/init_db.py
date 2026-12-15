import logging
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app import models  # noqa: F401  (import registers every table on Base.metadata)
from app.core.config import settings
from app.db.base import Base
from app.db.migrate import run_migrations
from app.db.session import engine

logger = logging.getLogger(__name__)


def init_db(max_attempts: int, retry_seconds: float) -> bool:
    """Wait for PostgreSQL, then create any missing tables.

    Returns True when the schema is ready. Never raises on connection problems so the API can
    still start and report the failure through /health.

    The schema is managed by Alembic (migrations/). With AUTO_MIGRATE=false it falls back to
    create_all, which only creates missing tables and never alters existing ones.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.begin() as conn:
                conn.execute(text("SELECT 1"))
            if settings.auto_migrate:
                run_migrations()
            else:
                Base.metadata.create_all(bind=engine)
            logger.info("Database ready (%d tables)", len(Base.metadata.tables))
            return True
        except OperationalError as exc:
            logger.warning(
                "Database not reachable (attempt %d/%d): %s",
                attempt,
                max_attempts,
                exc.orig.__class__.__name__ if exc.orig else "OperationalError",
            )
            time.sleep(retry_seconds)
    logger.error(
        "Database still unreachable after %d attempts; starting in degraded mode", max_attempts
    )
    return False
