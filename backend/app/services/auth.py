import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, Unauthorized, ValidationFailed
from app.models import User, UserSession
from app.models.auth import ROLES
from app.services import audit

logger = logging.getLogger(__name__)
GENERIC_LOGIN_ERROR = "Invalid email or password."


def _now() -> datetime:
    return datetime.now(UTC)


# ------------------------------------------------------------------ users


def get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    return user


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at)))


def _check_role(role: str) -> str:
    if role not in ROLES:
        raise ValidationFailed(f"Role must be one of: {', '.join(ROLES)}.")
    return role


def create_user(db: Session, email: str, password: str, role: str = "viewer") -> User:
    email = security.normalise_email(email)
    _check_role(role)
    security.check_password_policy(password, email)
    if db.scalar(select(User.id).where(User.email == email)):
        raise ConflictError("A user with that email already exists.")
    user = User(email=email, password_hash=security.hash_password(password), role=role)
    db.add(user)
    db.commit()
    return user


def _active_admins(db: Session) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "admin", User.is_active.is_(True))
        )
        or 0
    )


def update_user(
    db: Session,
    user: User,
    *,
    acting: User | None,
    role: str | None = None,
    is_active: bool | None = None,
    password: str | None = None,
) -> User:
    losing_admin = (role is not None and role != "admin" and user.role == "admin") or (
        is_active is False and user.role == "admin" and user.is_active
    )
    if acting is not None and acting.id == user.id and (is_active is False or losing_admin):
        raise ConflictError("You cannot demote or deactivate your own account.")
    if losing_admin and _active_admins(db) <= 1:
        raise ConflictError("At least one active admin must remain.")
    if role is not None:
        user.role = _check_role(role)
    if is_active is not None:
        user.is_active = is_active
        if not is_active:
            revoke_all(db, user.id)
    if password is not None:
        security.check_password_policy(password, user.email)
        user.password_hash = security.hash_password(password)
        user.failed_attempts, user.locked_until = 0, None
        revoke_all(db, user.id)
    db.commit()
    return user


def delete_user(db: Session, user: User, *, acting: User | None) -> None:
    if acting is not None and acting.id == user.id:
        raise ConflictError("You cannot delete your own account.")
    if user.role == "admin" and user.is_active and _active_admins(db) <= 1:
        raise ConflictError("At least one active admin must remain.")
    audit.anonymise_user(db, user.id)
    db.delete(user)
    db.commit()


def bootstrap_admin(db: Session) -> None:
    """Create the first admin if the table is empty."""
    if not settings.auth_enabled or db.scalar(select(func.count()).select_from(User)):
        return
    password = settings.admin_password
    generated = False
    if not password:
        if settings.is_production:
            logger.error(
                "No users exist and ADMIN_PASSWORD is not set. Create one with "
                "`python -m scripts.create_user`."
            )
            return
        password, generated = secrets.token_urlsafe(18), True
    try:
        create_user(db, settings.admin_email, password, "admin")
    except ValidationFailed as exc:
        logger.error("Could not create the admin user: %s", exc.message)
        return
    if generated:
        # Development convenience only; production requires an explicit password.
        logger.warning(
            "Created admin %s with generated password: %s (shown once; set ADMIN_PASSWORD)",
            settings.admin_email,
            password,
        )
    else:
        logger.info("Created admin user %s", settings.admin_email)


# --------------------------------------------------------------- login/session


def authenticate(db: Session, email: str, password: str, ip: str | None) -> User:
    """Verify credentials with lockout. Every failure raises the same generic error."""
    try:
        email = security.normalise_email(email)
    except ValidationFailed:
        security.verify_password(None, password)
        raise Unauthorized(GENERIC_LOGIN_ERROR) from None
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    locked = bool(user and user.locked_until and user.locked_until > _now())
    ok = security.verify_password(user.password_hash if user and not locked else None, password)
    if not ok or user is None or not user.is_active:
        if user is not None and not locked:
            user.failed_attempts += 1
            if user.failed_attempts >= settings.login_max_attempts:
                user.locked_until = _now() + timedelta(minutes=settings.login_lockout_minutes)
                user.failed_attempts = 0
                audit.record(db, "auth.locked", user_id=user.id, email=email, ip=ip, outcome="deny")
            db.commit()
        audit.record(db, "auth.login", email=email, ip=ip, outcome="fail")
        raise Unauthorized(GENERIC_LOGIN_ERROR)
    user.failed_attempts, user.locked_until, user.last_login_at = 0, None, _now()
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)
    db.commit()
    return user


def create_session(
    db: Session, user: User, ip: str | None, user_agent: str | None
) -> tuple[str, UserSession]:
    """Returns the raw cookie token (never stored) and the session row."""
    token = security.new_token()
    session = UserSession(
        user_id=user.id,
        token_hash=security.hash_token(token),
        csrf_token=security.new_token(),
        expires_at=_now() + timedelta(hours=settings.session_ttl_hours),
        ip=ip,
        user_agent=(user_agent or "")[:200] or None,
    )
    db.add(session)
    db.commit()
    return token, session


def resolve_session(db: Session, token: str) -> tuple[User, UserSession] | None:
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == security.hash_token(token))
    )
    if session is None:
        return None
    now = _now()
    idle = timedelta(minutes=settings.session_idle_minutes)
    if session.expires_at <= now or now - session.last_seen_at > idle:
        db.delete(session)
        db.commit()
        return None
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None
    if now - session.last_seen_at > timedelta(minutes=1):  # avoid a write per request
        session.last_seen_at = now
        db.commit()
    return user, session


def revoke_session(db: Session, session: UserSession) -> None:
    db.delete(session)
    db.commit()


def revoke_all(db: Session, user_id: uuid.UUID, *, keep: uuid.UUID | None = None) -> None:
    stmt = delete(UserSession).where(UserSession.user_id == user_id)
    if keep:
        stmt = stmt.where(UserSession.id != keep)
    db.execute(stmt)


def purge_expired_sessions(db: Session) -> None:
    db.execute(delete(UserSession).where(UserSession.expires_at < _now()))
    db.commit()
