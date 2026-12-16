"""Stage 1 smoke tests. They need no running PostgreSQL."""

from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import OperationalError
from sqlalchemy.schema import CreateIndex, CreateTable

from app import models  # noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import app

EXPECTED_TABLES = {
    "ml_models",
    "reference_datasets",
    "baselines",
    "monitoring_batches",
    "drift_results",
    "performance_metrics",
    "alert_rules",
    "alerts",
    "users",
    "user_sessions",
    "audit_events",
    "retrain_jobs",
}


class BrokenSession:
    def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_schema_contains_every_table():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_ddl_compiles_for_postgresql():
    dialect = postgresql.dialect()
    for table in Base.metadata.sorted_tables:
        assert str(CreateTable(table).compile(dialect=dialect))
        for index in table.indexes:
            assert str(CreateIndex(index).compile(dialect=dialect))


def test_liveness_needs_no_database():
    client = TestClient(app)
    res = client.get("/api/v1/health/live")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_health_degrades_when_database_is_down():
    app.dependency_overrides[get_db] = lambda: BrokenSession()
    try:
        res = TestClient(app).get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()
    body = res.json()
    assert res.status_code == 200
    assert body["status"] == "degraded"
    assert body["database"]["status"] == "down"


def test_unknown_route_uses_error_envelope():
    res = TestClient(app).get("/api/v1/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "http_error"
