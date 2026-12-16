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

    # ---- Security -------------------------------------------------------------------------
    # Users sign in with email + password and get an opaque, revocable session in an HttpOnly
    # cookie. AUTH_ENABLED=false (development only) leaves the API open, as in Stages 1-6.
    auth_enabled: bool = True
    # Signs short-lived download links. REQUIRED (32+ chars) in production; a random per-process
    # value is used in development, so links die on restart.
    secret_key: str = ""
    # Optional machine credential for scripts (X-API-Key header only; never a query string).
    # It grants the `editor` role, never `admin`.
    api_key: str | None = None
    # First admin, created at startup when no users exist. In development a missing password is
    # generated and printed once to the log; in production it must be provided.
    admin_email: str = "admin@driftwatch.local"
    admin_password: str | None = None
    session_ttl_hours: float = 12.0  # absolute lifetime
    session_idle_minutes: float = 120.0  # sign out after this much inactivity
    cookie_secure: bool = False  # must be true behind HTTPS (enforced in production)
    cookie_samesite: str = "lax"
    login_max_attempts: int = 5
    login_lockout_minutes: float = 15.0
    login_rate_per_minute: int = 10  # per client IP
    rate_limit_per_minute: int = 300  # per client IP, whole API
    upload_rate_per_minute: int = 30  # per client IP, file uploads
    trusted_proxy_count: int = 0  # hops of X-Forwarded-For to trust (0 = use the socket peer)
    allowed_hosts: str = "*"  # comma-separated Host header allow-list; set in production
    docs_enabled: bool = True  # Swagger/OpenAPI UI; disabled in production
    audit_retention_days: int = 180  # audit rows older than this are deleted daily

    # ---- Retrain trigger ------------------------------------------------------------------
    retrain_webhook_url: str | None = None
    retrain_webhook_secret: str | None = None  # HMAC key; receivers verify the signature
    retrain_webhook_timeout: float = 10.0
    retrain_auto: bool = False  # fire automatically when a batch reaches "Act now"
    retrain_cooldown_hours: float = 24.0
    retrain_link_ttl_minutes: float = 30.0  # lifetime of the single-use dataset link
    public_base_url: str = "http://localhost:8000"  # how the training job reaches this API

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
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "prod"}

    @property
    def allowed_host_list(self) -> list[str]:
        return [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]

    def production_problems(self) -> list[str]:
        """Settings that must never ship to production. Empty list = acceptable."""
        problems = []
        if not self.auth_enabled:
            problems.append("AUTH_ENABLED must be true")
        if len(self.secret_key) < 32:
            problems.append("SECRET_KEY must be set to a random value of at least 32 characters")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true (serve the app over HTTPS)")
        if self.allowed_host_list in ([], ["*"]):
            problems.append("ALLOWED_HOSTS must list your real hostname(s), not *")
        if any(o in {"*", "null"} or o.startswith("http://") for o in self.cors_origin_list):
            problems.append("CORS_ORIGINS must be explicit https:// origins")
        if self.admin_password is not None and len(self.admin_password) < 12:
            problems.append("ADMIN_PASSWORD must be at least 12 characters")
        if self.retrain_webhook_url and not self.retrain_webhook_url.startswith("https://"):
            problems.append("RETRAIN_WEBHOOK_URL must use https://")
        if self.retrain_webhook_url and not self.retrain_webhook_secret:
            problems.append("RETRAIN_WEBHOOK_SECRET is required when a retrain webhook is set")
        return problems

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
