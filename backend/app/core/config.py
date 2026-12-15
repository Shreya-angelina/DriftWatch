from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables (and backend/.env locally)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DriftWatch"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://driftwatch:driftwatch@localhost:5432/driftwatch"
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_init_max_attempts: int = 8
    db_init_retry_seconds: float = 2.0

    # Optional shared secret. When set, every /api/v1 route except /health* requires an
    # `X-API-Key` header (or `?api_key=` for browser-opened links such as the Evidently report).
    api_key: str | None = None

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Run `alembic upgrade head` automatically on startup (stamps pre-Alembic Stage 1 databases).
    auto_migrate: bool = True

    storage_dir: Path = Path("./storage")
    max_upload_mb: int = 100

    # Drift engine defaults. Frozen into each baseline at creation time, so changing them later
    # never silently re-grades history.
    psi_bins: int = 10
    psi_warning: float = 0.1
    psi_critical: float = 0.25
    ks_alpha: float = 0.05
    ks_min_statistic: float = 0.1
    max_categories: int = 20
    ks_sample_size: int = 3000

    # Evidently HTML report per batch (best effort: a failure never fails the batch).
    evidently_reports: bool = True
    evidently_max_rows: int = 20000

    # Alert webhook (Slack-compatible JSON, `text` field included). Empty = disabled.
    alert_webhook_url: str | None = None
    alert_webhook_min_severity: str = "warning"  # info | warning | critical
    alert_webhook_timeout: float = 5.0

    # Inbox auto-ingest: drop CSV/Parquet files in <inbox>/<model name or id>/ and they are
    # analysed automatically, then moved to processed/ or failed/.
    inbox_enabled: bool = False
    inbox_dir: Path | None = None  # default: <storage_dir>/inbox
    inbox_poll_seconds: float = 15.0
    inbox_settle_seconds: float = 2.0  # ignore files modified more recently (still being copied)

    @property
    def inbox_path(self) -> Path:
        return self.inbox_dir or (self.storage_dir / "inbox")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
