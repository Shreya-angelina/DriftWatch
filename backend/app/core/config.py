from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_FALLBACK_SEED = "driftwatch-insecure-dev-only-key-do-not-use-in-production"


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
    db_ssl_mode: str | None = None  # e.g. "require", "verify-full"
    db_statement_timeout_ms: int = 30000

    # --- Security & Authentication ---
    # Secure-by-default: require authentication on all /api/v1 routes except /health* and /auth/*.
    auth_required: bool = True
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # Application-level encryption for PII and stored datasets/batches.
    data_encryption_key: str = ""
    encrypt_stored_files: bool = True

    # Cookie & transport security (automatically hardened when ENVIRONMENT=production).
    cookie_secure: bool | None = None
    cookie_samesite: str = "lax"
    hsts_enabled: bool | None = None
    docs_enabled: bool | None = None

    # Rate limiting & brute-force protection.
    rate_limit_auth_requests: int = 10
    rate_limit_window_seconds: int = 60
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    # Registration & optional initial admin bootstrap via environment variables.
    allow_self_registration: bool = True
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None

    # Optional legacy/automation shared secret. When set, X-API-Key is also accepted.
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

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def is_cookie_secure(self) -> bool:
        return self.cookie_secure if self.cookie_secure is not None else self.is_production

    @property
    def is_hsts_enabled(self) -> bool:
        return self.hsts_enabled if self.hsts_enabled is not None else self.is_production

    @property
    def is_docs_enabled(self) -> bool:
        return self.docs_enabled if self.docs_enabled is not None else not self.is_production

    @property
    def effective_jwt_secret(self) -> str:
        return self.jwt_secret_key or _DEV_FALLBACK_SEED

    @property
    def effective_encryption_secret(self) -> str:
        return self.data_encryption_key or self.jwt_secret_key or _DEV_FALLBACK_SEED

    def validate_security_settings(self) -> list[str]:
        """Validate security configuration; raise in production if unsafe, return warnings in dev."""
        warnings: list[str] = []
        if "*" in self.cors_origin_list:
            msg = "CORS_ORIGINS must not contain '*' when credentials are enabled."
            if self.is_production:
                raise RuntimeError(msg)
            warnings.append(msg)
        if not self.jwt_secret_key or len(self.jwt_secret_key) < 32:
            msg = "JWT_SECRET_KEY must be set to at least 32 characters."
            if self.is_production:
                raise RuntimeError(msg)
            warnings.append(f"{msg} Using insecure development fallback.")
        if not self.data_encryption_key or len(self.data_encryption_key) < 32:
            msg = "DATA_ENCRYPTION_KEY must be set to at least 32 characters."
            if self.is_production:
                raise RuntimeError(msg)
            warnings.append(f"{msg} Using development fallback.")
        if self.is_production and not self.auth_required:
            raise RuntimeError("AUTH_REQUIRED must be true in production.")
        return warnings


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
