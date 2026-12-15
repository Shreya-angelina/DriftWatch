"""Programmatic Alembic runner used at API startup.

Databases created by Stage 1 (via create_all) have the full schema but no alembic_version table.
They are stamped at the initial revision instead of re-created, then upgraded normally.
"""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.db.session import engine

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
INITIAL_REVISION = "0001"


def _config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return cfg


def run_migrations() -> None:
    cfg = _config()
    tables = set(inspect(engine).get_table_names())
    if "ml_models" in tables and "alembic_version" not in tables:
        logger.info("Pre-Alembic schema detected; stamping revision %s", INITIAL_REVISION)
        command.stamp(cfg, INITIAL_REVISION)
    command.upgrade(cfg, "head")
