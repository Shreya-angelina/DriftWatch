"""users, sessions, audit events, retrain jobs

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_ID = lambda: sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False)  # noqa: E731
_TS = lambda n: sa.Column(  # noqa: E731
    n, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True)),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        _ID(),
        _TS("created_at"),
        _TS("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "user_sessions",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        _TS("created_at"),
        _TS("last_seen_at"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ip", sa.String(45)),
        sa.Column("user_agent", sa.String(200)),
        _ID(),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_sessions_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_sessions"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_token_hash", "user_sessions", ["token_hash"], unique=True)

    op.create_table(
        "audit_events",
        _TS("at"),
        sa.Column("user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("email", sa.String(254)),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource", sa.String(255)),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("ip", sa.String(45)),
        sa.Column(
            "detail",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        _ID(),
        sa.PrimaryKeyConstraint("id", name="pk_audit_events"),
    )
    op.create_index("ix_audit_events_at", "audit_events", ["at"])

    op.create_table(
        "retrain_jobs",
        sa.Column("model_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True)),
        sa.Column("trigger", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("http_status", sa.Integer()),
        sa.Column("error", sa.Text()),
        sa.Column("requested_by", sa.String(254)),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("downloaded_at", sa.DateTime(timezone=True)),
        _ID(),
        _TS("created_at"),
        _TS("updated_at"),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["ml_models.id"],
            name="fk_retrain_jobs_model_id_ml_models",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["monitoring_batches.id"],
            name="fk_retrain_jobs_batch_id_monitoring_batches",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_retrain_jobs"),
    )
    op.create_index("ix_retrain_jobs_model_id", "retrain_jobs", ["model_id"])


def downgrade() -> None:
    for table in ("retrain_jobs", "audit_events", "user_sessions", "users"):
        op.drop_table(table)
