"""Authentication, session rotation, API keys, and privacy controls."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, Unauthorized, ValidationFailed
from app.core.security import (
    ForbiddenError,
    TooManyRequests,
    blind_index,
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_text,
    encrypt_text,
    generate_api_key,
    generate_csrf_token,
    hash_password,
    hash_token,
    needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.models.enums import AuditStatus, UserRole
from app.models.ml_model import MLModel
from app.models.security import APIKey, AuditLog, User, UserSession
from app.schemas.security import (
    APIKeyCreate,
    APIKeyRead,
    AuditLogRead,
    LoginRequest,
    PasswordChangeRequest,
    PrivacyExportResponse,
    PrivacyPreferencesUpdate,
    RegisterRequest,
    UserRead,
)
from app.services import audit as audit_service

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=2$AAAAAAAAAAAAAAAAAAAAAA$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


def user_to_read(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        email=decrypt_text(user.email_encrypted),
        full_name=decrypt_text(user.full_name_encrypted) if user.full_name_encrypted else None,
        role=user.role,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        consent_given_at=user.consent_given_at,
        data_retention_days=user.data_retention_days,
        created_at=user.created_at,
    )


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email_hash == blind_index(email)))


def _issue_session_tokens(
    db: Session, user: User, request: Request | None = None
) -> tuple[str, str, str]:
    now = datetime.now(UTC)
    session_id = uuid.uuid4()
    refresh_token = create_refresh_token(user.id, session_id)
    session = UserSession(
        id=session_id,
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        ip_address=audit_service._client_ip(request),
        user_agent=request.headers.get("user-agent", "")[:256] if request else None,
    )
    db.add(session)
    db.flush()
    access_token = create_access_token(user.id, user.role.value, session_id)
    csrf_token = generate_csrf_token()
    return access_token, refresh_token, csrf_token


def register_user(
    db: Session, payload: RegisterRequest, request: Request | None = None
) -> tuple[User, str, str, str]:
    email = payload.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise ValidationFailed("Please provide a valid email address.")
    validate_password_strength(payload.password)

    existing_count = db.scalar(select(func.count()).select_from(User)) or 0
    if existing_count > 0 and not settings.allow_self_registration:
        raise ForbiddenError("Self-registration is disabled. Contact an administrator.")

    if find_user_by_email(db, email) is not None:
        raise ConflictError("An account with this email already exists.")

    role = UserRole.ADMIN if existing_count == 0 else UserRole.EDITOR
    now = datetime.now(UTC)
    user = User(
        email_hash=blind_index(email),
        email_encrypted=encrypt_text(email),
        full_name_encrypted=encrypt_text(payload.full_name.strip())
        if payload.full_name and payload.full_name.strip()
        else None,
        password_hash=hash_password(payload.password),
        role=role,
        is_active=True,
        last_login_at=now,
        consent_given_at=now if payload.consent_given else None,
    )
    db.add(user)
    db.flush()

    access_token, refresh_token, csrf_token = _issue_session_tokens(db, user, request)
    audit_service.log_event(
        db,
        action="auth.register",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
        details={"role": role.value},
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user, access_token, refresh_token, csrf_token


def authenticate_user(
    db: Session, payload: LoginRequest, request: Request | None = None
) -> tuple[User, str, str, str]:
    email = payload.email.strip().lower()
    user = find_user_by_email(db, email)
    now = datetime.now(UTC)

    if user is None:
        # Constant-time mitigation against email enumeration.
        verify_password(payload.password, _DUMMY_HASH)
        audit_service.log_event(
            db,
            action="auth.login.failed",
            actor_label="anonymous",
            status=AuditStatus.FAILURE,
            request=request,
            details={"reason": "unknown_account"},
        )
        raise Unauthorized("Invalid email or password.")

    if not user.is_active or user.anonymized_at is not None:
        audit_service.log_event(
            db,
            action="auth.login.failed",
            user=user,
            status=AuditStatus.DENIED,
            request=request,
            details={"reason": "inactive_account"},
        )
        raise Unauthorized("This account is disabled.")

    if user.locked_until and user.locked_until > now:
        audit_service.log_event(
            db,
            action="auth.login.locked",
            user=user,
            status=AuditStatus.DENIED,
            request=request,
        )
        raise TooManyRequests("Account temporarily locked due to repeated failed login attempts.")

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
        audit_service.log_event(
            db,
            action="auth.login.failed",
            user=user,
            status=AuditStatus.FAILURE,
            request=request,
            details={"attempts": user.failed_login_attempts},
            commit=False,
        )
        db.commit()
        raise Unauthorized("Invalid email or password.")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    access_token, refresh_token, csrf_token = _issue_session_tokens(db, user, request)
    audit_service.log_event(
        db,
        action="auth.login.success",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
        commit=False,
    )
    db.commit()
    return user, access_token, refresh_token, csrf_token


def refresh_session(
    db: Session, refresh_token: str, request: Request | None = None
) -> tuple[User, str, str, str]:
    payload = decode_token(refresh_token, expected_type="refresh")
    user_id = uuid.UUID(payload["sub"])
    token_hash = hash_token(refresh_token)
    now = datetime.now(UTC)

    session = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_hash))
    if session is None:
        raise Unauthorized("Session not found.")

    if session.revoked_at is not None:
        # Refresh token reuse detected -> revoke all active sessions for this user.
        db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        audit_service.log_event(
            db,
            action="auth.refresh.reuse_detected",
            actor_label=f"user:{user_id}",
            status=AuditStatus.DENIED,
            request=request,
            commit=False,
        )
        db.commit()
        raise Unauthorized("Refresh token reuse detected. All sessions revoked.")

    if session.expires_at <= now:
        raise Unauthorized("Session expired. Please sign in again.")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Account is inactive.")

    session.revoked_at = now
    access_token, new_refresh_token, csrf_token = _issue_session_tokens(db, user, request)
    db.commit()
    return user, access_token, new_refresh_token, csrf_token


def logout_session(
    db: Session,
    refresh_token: str | None,
    user: User | None = None,
    request: Request | None = None,
) -> None:
    if refresh_token:
        session = db.scalar(
            select(UserSession).where(UserSession.refresh_token_hash == hash_token(refresh_token))
        )
        if session and session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
    if user:
        audit_service.log_event(
            db,
            action="auth.logout",
            user=user,
            resource_type="user",
            resource_id=user.id,
            request=request,
            commit=False,
        )
    db.commit()


def revoke_all_sessions(db: Session, user: User, request: Request | None = None) -> None:
    now = datetime.now(UTC)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit_service.log_event(
        db,
        action="auth.logout_all",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
        commit=False,
    )
    db.commit()


def change_password(
    db: Session, user: User, payload: PasswordChangeRequest, request: Request | None = None
) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        audit_service.log_event(
            db,
            action="auth.password_change",
            user=user,
            status=AuditStatus.FAILURE,
            request=request,
            commit=False,
        )
        db.commit()
        raise Unauthorized("Current password is incorrect.")
    validate_password_strength(payload.new_password)
    user.password_hash = hash_password(payload.new_password)
    now = datetime.now(UTC)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit_service.log_event(
        db,
        action="auth.password_change",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
        commit=False,
    )
    db.commit()


def create_user_api_key(
    db: Session, user: User, payload: APIKeyCreate, request: Request | None = None
) -> tuple[APIKey, str]:
    allowed_scopes = {"read", "write", "admin"}
    scopes = [s for s in payload.scopes if s in allowed_scopes]
    if "admin" in scopes and user.role != UserRole.ADMIN:
        raise ForbiddenError("Only administrators can create admin-scoped API keys.")
    if user.role == UserRole.VIEWER and "write" in scopes:
        raise ForbiddenError("Viewers cannot create write-scoped API keys.")
    if not scopes:
        scopes = ["read"]

    raw_key, prefix, key_hash = generate_api_key()
    expires_at = (
        datetime.now(UTC) + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days
        else None
    )
    record = APIKey(
        user_id=user.id,
        name=payload.name.strip(),
        key_prefix=prefix,
        key_hash=key_hash,
        scopes=scopes,
        expires_at=expires_at,
    )
    db.add(record)
    db.flush()
    audit_service.log_event(
        db,
        action="api_key.create",
        user=user,
        resource_type="api_key",
        resource_id=record.id,
        request=request,
        details={"name": record.name, "scopes": scopes},
        commit=False,
    )
    db.commit()
    db.refresh(record)
    return record, raw_key


def revoke_user_api_key(
    db: Session, user: User, key_id: uuid.UUID, request: Request | None = None
) -> None:
    record = db.get(APIKey, key_id)
    if record is None or (record.user_id != user.id and user.role != UserRole.ADMIN):
        raise NotFoundError(f"API key {key_id} not found.")
    record.revoked_at = datetime.now(UTC)
    audit_service.log_event(
        db,
        action="api_key.revoke",
        user=user,
        resource_type="api_key",
        resource_id=record.id,
        request=request,
        commit=False,
    )
    db.commit()


def export_user_data(
    db: Session, user: User, request: Request | None = None
) -> PrivacyExportResponse:
    models = list(
        db.scalars(select(MLModel).where(MLModel.owner_id == user.id).order_by(MLModel.created_at))
    )
    keys = list(db.scalars(select(APIKey).where(APIKey.user_id == user.id)))
    logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.user_id == user.id)
            .order_by(AuditLog.created_at.desc())
            .limit(100)
        )
    )
    audit_service.log_event(
        db,
        action="privacy.export",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
    )
    return PrivacyExportResponse(
        exported_at=datetime.now(UTC),
        user=user_to_read(user),
        owned_models=[
            {
                "id": str(m.id),
                "name": m.name,
                "task_type": m.task_type.value,
                "visibility": m.visibility.value,
                "created_at": m.created_at.isoformat(),
            }
            for m in models
        ],
        api_keys=[
            APIKeyRead(
                id=k.id,
                name=k.name,
                key_prefix=k.key_prefix,
                scopes=k.scopes,
                expires_at=k.expires_at,
                last_used_at=k.last_used_at,
                revoked_at=k.revoked_at,
                created_at=k.created_at,
            )
            for k in keys
        ],
        recent_audit_logs=[
            AuditLogRead(
                id=entry.id,
                user_id=entry.user_id,
                actor_label=entry.actor_label,
                action=entry.action,
                resource_type=entry.resource_type,
                resource_id=entry.resource_id,
                status=entry.status,
                ip_address=entry.ip_address,
                details=entry.details,
                created_at=entry.created_at,
            )
            for entry in logs
        ],
    )


def update_privacy_preferences(
    db: Session, user: User, payload: PrivacyPreferencesUpdate, request: Request | None = None
) -> User:
    if payload.consent_given is not None:
        user.consent_given_at = datetime.now(UTC) if payload.consent_given else None
    if payload.data_retention_days is not None:
        user.data_retention_days = payload.data_retention_days
    audit_service.log_event(
        db,
        action="privacy.preferences_update",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
        details=payload.model_dump(exclude_none=True),
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return user


def erase_user_account(db: Session, user: User, request: Request | None = None) -> None:
    now = datetime.now(UTC)
    anon_email = f"deleted-{user.id}@anonymized.local"
    user.email_hash = blind_index(anon_email)
    user.email_encrypted = encrypt_text(anon_email)
    user.full_name_encrypted = None
    user.password_hash = hash_password(uuid.uuid4().hex + uuid.uuid4().hex)
    user.is_active = False
    user.anonymized_at = now
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.execute(
        update(APIKey)
        .where(APIKey.user_id == user.id, APIKey.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit_service.log_event(
        db,
        action="privacy.account_erased",
        user=user,
        resource_type="user",
        resource_id=user.id,
        request=request,
        commit=False,
    )
    db.commit()


def bootstrap_admin_if_configured(db: Session) -> None:
    if not settings.bootstrap_admin_email or not settings.bootstrap_admin_password:
        return
    email = settings.bootstrap_admin_email.strip().lower()
    if find_user_by_email(db, email) is not None:
        return
    validate_password_strength(settings.bootstrap_admin_password)
    now = datetime.now(UTC)
    admin = User(
        email_hash=blind_index(email),
        email_encrypted=encrypt_text(email),
        full_name_encrypted=encrypt_text("Administrator"),
        password_hash=hash_password(settings.bootstrap_admin_password),
        role=UserRole.ADMIN,
        is_active=True,
        consent_given_at=now,
    )
    db.add(admin)
    db.commit()
