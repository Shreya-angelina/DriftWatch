"""Integration fixtures. They need a PostgreSQL database in TEST_DATABASE_URL and skip otherwise.

    TEST_DATABASE_URL=postgresql+psycopg://driftwatch:driftwatch@localhost:5432/driftwatch_test

The database is wiped between tests, so NEVER point this at data you care about.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.core.config import settings
from app.core.middleware import reset_rate_limits
from app.db import session as db_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from scripts.demo_data import generate


@pytest.fixture(scope="session")
def pg_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect():
            pass
    except OperationalError:
        pytest.skip("TEST_DATABASE_URL is set but the database is unreachable")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(pg_engine, tmp_path, monkeypatch):
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with pg_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    reset_rate_limits()
    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(db_session, "SessionLocal", factory)  # used by background processing
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    monkeypatch.setattr(settings, "auth_enabled", False)  # auth has its own test module
    monkeypatch.setattr(settings, "evidently_reports", False)  # covered by one dedicated test
    # No `with`: lifespan (and its real-database init) must not run in tests.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def demo_frames():
    return generate(rows=800, seed=5)


def csv_file(frame, name="data.csv"):
    return {"file": (name, frame.to_csv(index=False), "text/csv")}
