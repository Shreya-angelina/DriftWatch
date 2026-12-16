"""repair auth tables created by an older or different schema

Some databases already have a revision "0002" recorded, or a pre-existing ``users`` table, that
does not match this project's auth tables (``column users.email does not exist``). Alembic then
thinks nothing is left to do. This revision compares the four auth tables with the models and,
where one is wrong, drops it (CASCADE) and recreates it. Correct tables are left untouched.

Only sign-in data is affected: users, sessions, audit events and retrain job history.
"""

import logging

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

log = logging.getLogger("alembic.runtime.migration")
_TABLES = ("retrain_jobs", "audit_events", "user_sessions", "users")  # children first


def upgrade() -> None:
    from app import models  # noqa: F401
    from app.db.base import Base

    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())
    for name in _TABLES:
        if name not in existing:
            continue
        have = {c["name"] for c in insp.get_columns(name)}
        want = {c.name for c in Base.metadata.tables[name].columns}
        if have != want:
            log.warning("Repairing table %s (columns differed: %s)", name, sorted(have ^ want))
            op.execute(sa.text(f'DROP TABLE "{name}" CASCADE'))
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[n] for n in reversed(_TABLES)])


def downgrade() -> None:
    pass
