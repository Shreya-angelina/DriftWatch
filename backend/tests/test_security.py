"""Security, authentication, authorization, encryption, audit, and privacy tests."""

import pytest

from app.core.config import Settings, settings
from app.core.security import auth_rate_limiter, is_encrypted_bytes
from app.models.enums import UserRole
from app.models.security import User
from app.services import storage
from scripts.demo_data import MODEL_CONTRACT
from tests.conftest import csv_file

API = "/api/v1"
STRONG_PW = "Str0ng!Pass#2026"


@pytest.fixture
def sec_client(client, monkeypatch):
    auth_rate_limiter.reset()
    monkeypatch.setattr(settings, "auth_required", True)
    monkeypatch.setattr(settings, "jwt_secret_key", "test-jwt-secret-key-at-least-32-chars!!")
    monkeypatch.setattr(settings, "data_encryption_key", "test-data-encryption-key-32-chars!!")
    monkeypatch.setattr(settings, "encrypt_stored_files", True)
    return client


def _csrf_headers(client):
    token = client.cookies.get("dw_csrf_token", "")
    return {"X-CSRF-Token": token} if token else {}


def _register(client, email: str, password: str = STRONG_PW, full_name: str = "Test User"):
    res = client.post(
        f"{API}/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "consent_given": True},
    )
    assert res.status_code == 201, res.text
    return res.json()


# ------------------------------------------------------------------ Auth & OWASP


def test_auth_required_blocks_unauthenticated_and_sets_security_headers(sec_client):
    live = sec_client.get(f"{API}/health/live")
    assert live.status_code == 200
    assert live.headers["X-Content-Type-Options"] == "nosniff"
    assert live.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in live.headers["Content-Security-Policy"]

    status_res = sec_client.get(f"{API}/auth/status")
    assert status_res.status_code == 200
    assert status_res.json()["auth_required"] is True
    assert status_res.json()["authenticated"] is False

    for path in ("/models", "/alerts", "/overview/summary", "/audit-logs", "/privacy/me/export"):
        assert sec_client.get(f"{API}{path}").status_code == 401


def test_weak_password_rejected_and_first_user_is_admin(sec_client):
    weak = sec_client.post(
        f"{API}/auth/register",
        json={"email": "admin@example.com", "password": "short"},
    )
    assert weak.status_code == 422

    admin = _register(sec_client, "admin@example.com")
    assert admin["role"] == "admin"

    # Clear cookies before registering second user
    sec_client.cookies.clear()
    editor = _register(sec_client, "editor@example.com")
    assert editor["role"] == "editor"


def test_csrf_required_on_cookie_mutations(sec_client):
    _register(sec_client, "csrf@example.com")

    # Missing X-CSRF-Token header -> 403
    denied = sec_client.post(f"{API}/models", json={"name": "m1", **MODEL_CONTRACT})
    assert denied.status_code == 403
    assert "CSRF" in denied.json()["error"]["message"]

    # With matching X-CSRF-Token -> 201
    allowed = sec_client.post(
        f"{API}/models",
        json={"name": "m1", **MODEL_CONTRACT},
        headers=_csrf_headers(sec_client),
    )
    assert allowed.status_code == 201


def test_account_lockout_and_rate_limiting(sec_client, monkeypatch):
    monkeypatch.setattr(settings, "max_failed_logins", 3)
    monkeypatch.setattr(settings, "rate_limit_auth_requests", 20)
    _register(sec_client, "lock@example.com")
    sec_client.cookies.clear()

    for _ in range(3):
        res = sec_client.post(
            f"{API}/auth/login", json={"email": "lock@example.com", "password": "Wrong!Password1"}
        )
        assert res.status_code == 401

    locked = sec_client.post(
        f"{API}/auth/login", json={"email": "lock@example.com", "password": STRONG_PW}
    )
    assert locked.status_code == 429

    # Rate limit check
    monkeypatch.setattr(settings, "rate_limit_auth_requests", 2)
    auth_rate_limiter.reset()
    sec_client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "x"})
    sec_client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "x"})
    limited = sec_client.post(
        f"{API}/auth/login", json={"email": "nobody@example.com", "password": "x"}
    )
    assert limited.status_code == 429


def test_refresh_token_rotation_and_reuse_detection(sec_client):
    _register(sec_client, "rot@example.com")
    old_refresh = sec_client.cookies.get("dw_refresh_token")
    assert old_refresh

    refreshed = sec_client.post(f"{API}/auth/refresh", headers=_csrf_headers(sec_client))
    assert refreshed.status_code == 200
    new_refresh = sec_client.cookies.get("dw_refresh_token")
    assert new_refresh and new_refresh != old_refresh

    # Reusing the old refresh token triggers theft detection and revokes all sessions
    sec_client.cookies.set("dw_refresh_token", old_refresh)
    reuse = sec_client.post(f"{API}/auth/refresh", headers=_csrf_headers(sec_client))
    assert reuse.status_code == 401

    sec_client.cookies.set("dw_refresh_token", new_refresh)
    after_revoke = sec_client.post(f"{API}/auth/refresh", headers=_csrf_headers(sec_client))
    assert after_revoke.status_code == 401


def test_production_config_validation():
    bad = Settings(environment="production", jwt_secret_key="short", data_encryption_key="")
    with pytest.raises(RuntimeError):
        bad.validate_security_settings()

    wildcard = Settings(
        environment="production",
        jwt_secret_key="x" * 32,
        data_encryption_key="y" * 32,
        cors_origins="*",
    )
    with pytest.raises(RuntimeError):
        wildcard.validate_security_settings()

    good = Settings(
        environment="production",
        jwt_secret_key="x" * 32,
        data_encryption_key="y" * 32,
        cors_origins="https://driftwatch.example.com",
    )
    assert good.validate_security_settings() == []


# ------------------------------------------------------------------ RBAC & IDOR


def test_model_ownership_sharing_and_rbac(sec_client):
    _register(sec_client, "admin@example.com")
    sec_client.cookies.clear()
    _register(sec_client, "owner@example.com")
    model = sec_client.post(
        f"{API}/models",
        json={"name": "private-churn", **MODEL_CONTRACT, "visibility": "private"},
        headers=_csrf_headers(sec_client),
    ).json()

    # Other editor cannot see or modify owner's private model
    sec_client.cookies.clear()
    _register(sec_client, "other@example.com")
    assert sec_client.get(f"{API}/models").json() == []
    assert sec_client.get(f"{API}/models/{model['id']}").status_code == 403
    assert (
        sec_client.patch(
            f"{API}/models/{model['id']}",
            json={"description": "hacked"},
            headers=_csrf_headers(sec_client),
        ).status_code
        == 403
    )
    # Non-admin cannot access audit logs or inbox
    assert sec_client.get(f"{API}/audit-logs").status_code == 403
    assert sec_client.get(f"{API}/inbox").status_code == 403

    # Owner grants viewer access to other@example.com
    sec_client.post(
        f"{API}/auth/login", json={"email": "owner@example.com", "password": STRONG_PW}
    )
    grant = sec_client.post(
        f"{API}/models/{model['id']}/access",
        json={"email": "other@example.com", "permission": "viewer"},
        headers=_csrf_headers(sec_client),
    )
    assert grant.status_code == 201

    sec_client.post(
        f"{API}/auth/login", json={"email": "other@example.com", "password": STRONG_PW}
    )
    assert sec_client.get(f"{API}/models/{model['id']}").status_code == 200
    assert (
        sec_client.patch(
            f"{API}/models/{model['id']}",
            json={"description": "still-forbidden"},
            headers=_csrf_headers(sec_client),
        ).status_code
        == 403
    )


# ------------------------------------------------------------------ Encryption, Audit & Privacy


def test_file_encryption_pii_protection_audit_and_privacy(sec_client, demo_frames, pg_engine):
    admin = _register(sec_client, "privacy@example.com", full_name="Ada Lovelace")

    # Verify PII is encrypted in DB
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    with Session(pg_engine) as db:
        row = db.scalar(select(User).where(User.id == admin["id"]))
        assert row is not None
        assert "privacy@example.com" not in row.email_encrypted
        assert "Ada Lovelace" not in (row.full_name_encrypted or "")

    # Upload dataset -> verify encrypted on disk
    model = sec_client.post(
        f"{API}/models",
        json={"name": "enc-model", **MODEL_CONTRACT},
        headers=_csrf_headers(sec_client),
    ).json()
    ds = sec_client.post(
        f"{API}/models/{model['id']}/datasets",
        files=csv_file(demo_frames["reference"]),
        headers=_csrf_headers(sec_client),
    )
    assert ds.status_code == 201
    stored_path = storage.resolve(ds.json()["storage_path"])
    raw_disk = stored_path.read_bytes()
    assert is_encrypted_bytes(raw_disk)
    assert b"income" not in raw_disk  # plaintext column names not visible on disk

    # Audit logs recorded
    logs = sec_client.get(f"{API}/audit-logs").json()
    actions = {entry["action"] for entry in logs}
    assert {"auth.register", "model.create", "dataset.upload"} <= actions

    # Personal API key works for Bearer/X-API-Key automation
    key_res = sec_client.post(
        f"{API}/auth/api-keys",
        json={"name": "ci", "scopes": ["read"]},
        headers=_csrf_headers(sec_client),
    )
    assert key_res.status_code == 201
    raw_key = key_res.json()["secret_key"]

    # Privacy export & preferences
    export = sec_client.get(f"{API}/privacy/me/export").json()
    assert export["user"]["email"] == "privacy@example.com"
    assert len(export["owned_models"]) == 1

    prefs = sec_client.patch(
        f"{API}/privacy/me/preferences",
        json={"data_retention_days": 180},
        headers=_csrf_headers(sec_client),
    )
    assert prefs.status_code == 200 and prefs.json()["data_retention_days"] == 180

    # Erase account -> revokes sessions and API keys
    erased = sec_client.delete(f"{API}/privacy/me", headers=_csrf_headers(sec_client))
    assert erased.status_code == 204
    assert sec_client.get(f"{API}/models", headers={"X-API-Key": raw_key}).status_code == 401
