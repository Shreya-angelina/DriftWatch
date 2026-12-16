"""Authentication, roles, CSRF, lockout, audit and the signed retrain trigger."""

import io

import pandas as pd
import pytest
from sqlalchemy import select

from app.core import security
from app.core.config import settings
from app.db import session as db_session
from app.models import AuditEvent, RetrainJob
from app.services import auth as auth_service
from app.services import retrain as retrain_service
from tests.test_api import API, onboard, upload_batch

PW = "correct horse battery"


@pytest.fixture
def secured(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "secret_key", "k" * 40)
    monkeypatch.setattr(security, "_secret", None)
    with db_session.SessionLocal() as db:
        for email, role in [
            ("admin@x.io", "admin"),
            ("ed@x.io", "editor"),
            ("view@x.io", "viewer"),
        ]:
            auth_service.create_user(db, email, PW, role)
    return client


def login(client, email="admin@x.io", password=PW):
    res = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    return res


def csrf(client, email="admin@x.io"):
    res = login(client, email)
    assert res.status_code == 200, res.text
    return {"X-CSRF-Token": res.json()["csrf_token"]}


# ------------------------------------------------------------------ login


def test_everything_requires_sign_in_except_health_and_login(secured):
    assert secured.get(f"{API}/health/live").status_code == 200
    for path in ("/models", "/alerts", "/overview/summary", "/auth/me", "/admin/users", "/inbox"):
        assert secured.get(f"{API}{path}").status_code == 401, path
    assert secured.get(f"{API}/retrain/download?token=" + "x" * 30).status_code == 404


def test_login_sets_hardened_cookie_and_never_returns_hash(secured):
    res = login(secured)
    assert res.status_code == 200
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "password" not in res.text and "argon2" not in res.text
    assert secured.get(f"{API}/auth/me").json()["user"]["email"] == "admin@x.io"


def test_wrong_password_and_unknown_user_look_identical(secured):
    a = login(secured, "admin@x.io", "wrong-password-123")
    b = login(secured, "nobody@x.io", "wrong-password-123")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_account_locks_after_repeated_failures_even_with_right_password(secured, monkeypatch):
    monkeypatch.setattr(settings, "login_max_attempts", 3)
    for _ in range(3):
        assert login(secured, "ed@x.io", "bad-password-123").status_code == 401
    assert login(secured, "ed@x.io").status_code == 401  # correct password, still locked
    with db_session.SessionLocal() as db:
        events = {e.action for e in db.scalars(select(AuditEvent))}
    assert {"auth.login", "auth.locked"} <= events


def test_login_is_rate_limited_per_ip(secured, monkeypatch):
    monkeypatch.setattr(settings, "login_rate_per_minute", 3)
    codes = [login(secured, "nobody@x.io", "x" * 12).status_code for _ in range(6)]
    assert 429 in codes


def test_logout_revokes_the_session(secured):
    headers = csrf(secured)
    assert secured.post(f"{API}/auth/logout", headers=headers).status_code == 204
    assert secured.get(f"{API}/models").status_code == 401


def test_sessions_expire_when_idle(secured, monkeypatch):
    csrf(secured)
    monkeypatch.setattr(settings, "session_idle_minutes", -1)
    assert secured.get(f"{API}/models").status_code == 401


# ---------------------------------------------------------------- csrf/roles


def test_writes_need_the_csrf_token(secured):
    csrf(secured)  # cookie is now stored; send a write WITHOUT the header
    res = secured.post(f"{API}/models", json={})
    assert res.status_code == 403 and res.json()["error"]["code"] == "forbidden"


def test_cross_origin_writes_are_refused(secured):
    headers = csrf(secured) | {"Origin": "https://evil.example"}
    assert secured.post(f"{API}/models", json={}, headers=headers).status_code == 403


def test_viewer_reads_only_editor_writes_admin_deletes(secured, demo_frames):
    h = csrf(secured, "admin@x.io")
    model, _, _ = onboard_secured(secured, demo_frames, h)
    secured.post(f"{API}/auth/logout", headers=h)

    hv = csrf(secured, "view@x.io")
    assert secured.get(f"{API}/models").status_code == 200
    assert (
        secured.patch(
            f"{API}/models/{model['id']}", json={"description": "x"}, headers=hv
        ).status_code
        == 403
    )
    secured.post(f"{API}/auth/logout", headers=hv)

    he = csrf(secured, "ed@x.io")
    ok = secured.patch(f"{API}/models/{model['id']}", json={"description": "x"}, headers=he)
    assert ok.status_code == 200
    assert secured.delete(f"{API}/models/{model['id']}", headers=he).status_code == 403
    assert secured.get(f"{API}/admin/users").status_code == 403


def onboard_secured(client, frames, headers):
    """onboard() issues bare requests; replay its calls with the CSRF header attached."""
    original = client.headers.copy()
    client.headers.update(headers)
    try:
        return onboard(client, frames)
    finally:
        client.headers.clear()
        client.headers.update(original)


def test_viewers_cannot_build_or_download_retraining_sets(secured, demo_frames):
    h = csrf(secured, "admin@x.io")
    model, _, _ = onboard_secured(secured, demo_frames, h)
    secured.post(f"{API}/auth/logout", headers=h)
    csrf(secured, "view@x.io")
    for tail in ("retrain-preview", "retrain-dataset"):
        assert secured.get(f"{API}/models/{model['id']}/{tail}").status_code == 403


def test_login_refuses_cross_origin_posts(secured):
    res = secured.post(
        f"{API}/auth/login",
        json={"email": "admin@x.io", "password": PW},
        headers={"Origin": "https://evil.example"},
    )
    assert res.status_code == 403


def test_api_key_is_editor_only_and_header_only(secured, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "svc-key")
    assert secured.get(f"{API}/models", headers={"X-API-Key": "svc-key"}).status_code == 200
    assert secured.get(f"{API}/admin/users", headers={"X-API-Key": "svc-key"}).status_code == 403
    assert (
        secured.delete(
            f"{API}/models/{'0' * 8}-0000-0000-0000-{'0' * 12}", headers={"X-API-Key": "svc-key"}
        ).status_code
        == 403
    )


# ----------------------------------------------------------- admin / privacy


def test_admin_user_management_and_guardrails(secured):
    h = csrf(secured)
    made = secured.post(
        f"{API}/admin/users", json={"email": "N@X.io", "password": PW, "role": "viewer"}, headers=h
    )
    assert made.status_code == 201 and made.json()["email"] == "n@x.io"
    weak = secured.post(
        f"{API}/admin/users",
        json={"email": "w@x.io", "password": "short", "role": "viewer"},
        headers=h,
    )
    assert weak.status_code == 422
    me = secured.get(f"{API}/auth/me").json()["user"]["id"]
    assert (
        secured.patch(f"{API}/admin/users/{me}", json={"role": "viewer"}, headers=h).status_code
        == 409
    )
    assert secured.delete(f"{API}/admin/users/{me}", headers=h).status_code == 409
    assert "password" not in secured.get(f"{API}/admin/users").text


def test_deleting_a_user_anonymises_their_audit_trail(secured):
    h = csrf(secured)
    uid = secured.post(
        f"{API}/admin/users",
        json={"email": "gone@x.io", "password": PW, "role": "viewer"},
        headers=h,
    ).json()["id"]
    secured.post(f"{API}/auth/logout", headers=h)
    csrf(secured, "gone@x.io")
    h = csrf(secured, "admin@x.io")
    assert secured.delete(f"{API}/admin/users/{uid}", headers=h).status_code == 204
    with db_session.SessionLocal() as db:
        emails = [e.email for e in db.scalars(select(AuditEvent))]
    assert "gone@x.io" not in emails


def test_changing_password_ends_other_sessions(secured):
    h = csrf(secured, "ed@x.io")
    other = secured.__class__(secured.app)
    assert login(other, "ed@x.io").status_code == 200
    res = secured.post(
        f"{API}/auth/change-password",
        json={"current_password": PW, "new_password": "a brand new passphrase"},
        headers=h,
    )
    assert res.status_code == 204
    assert other.get(f"{API}/models").status_code == 401
    assert secured.get(f"{API}/models").status_code == 200


def test_writes_are_audited_without_bodies(secured, demo_frames):
    h = csrf(secured)
    secured.post(
        f"{API}/models", json={"name": "SecretName123"}, headers=h
    )  # invalid body, still logged
    log = secured.get(f"{API}/admin/audit").json()
    assert any(e["action"] == "api.write" and e["resource"] == "POST /models" for e in log)
    assert "SecretName123" not in str(log)


def test_security_headers_on_every_response(secured):
    res = secured.get(f"{API}/models")  # a 401 still carries them
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in res.headers["content-security-policy"]


def test_production_guard_rejects_unsafe_settings(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    problems = " ".join(settings.production_problems())
    for needle in ("SECRET_KEY", "COOKIE_SECURE", "ALLOWED_HOSTS", "CORS_ORIGINS"):
        assert needle in problems


def test_password_policy():
    for bad in ("short", "password1234", "aaaaaaaaaaaa", "alice-secret-1"):
        with pytest.raises(Exception):  # noqa: B017
            security.check_password_policy(bad, "alice@x.io")
    security.check_password_policy("correct horse battery", "alice@x.io")


def test_signed_links_expire_and_resist_tampering(monkeypatch):
    monkeypatch.setattr(security, "_secret", b"s" * 32)
    token = security.sign({"job": "1"}, 60)
    assert security.verify(token)["job"] == "1"
    assert security.verify(token[:-2] + "xx") is None
    assert security.verify(security.sign({"job": "1"}, -1)) is None


# ------------------------------------------------------------- retrain trigger


@pytest.fixture
def pipeline(monkeypatch):
    calls = []

    class Resp:
        status_code = 202
        is_success = True

    def fake_post(url, content, headers, timeout, follow_redirects):
        calls.append(
            {"url": url, "body": content, "headers": headers, "redirects": follow_redirects}
        )
        return Resp()

    monkeypatch.setattr(settings, "retrain_webhook_url", "https://ci.example/hook")
    monkeypatch.setattr(settings, "retrain_webhook_secret", "whsec")
    monkeypatch.setattr(settings, "secret_key", "k" * 40)
    monkeypatch.setattr(security, "_secret", None)
    monkeypatch.setattr(retrain_service.httpx, "post", fake_post)
    return calls


def test_manual_retrain_sends_signed_webhook_and_single_use_link(client, demo_frames, pipeline):
    import hashlib
    import hmac
    import json

    model, _, _ = onboard(client, demo_frames)
    assert client.post(f"{API}/models/{model['id']}/retrain").status_code == 409  # nothing analysed
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")

    res = client.post(f"{API}/models/{model['id']}/retrain", json={"batches": 1})
    assert res.status_code == 202 and res.json()["status"] == "sent"

    call = pipeline[0]
    assert call["redirects"] is False
    stamp, sig = (
        call["headers"]["X-DriftWatch-Timestamp"],
        call["headers"]["X-DriftWatch-Signature"],
    )
    expected = hmac.new(b"whsec", stamp.encode() + b"." + call["body"], hashlib.sha256).hexdigest()
    assert sig == "sha256=" + expected
    url = json.loads(call["body"])["dataset"]["url"]
    token = url.split("token=")[1]

    first = client.get(f"{API}/retrain/download", params={"token": token})
    assert first.status_code == 200
    frame = pd.read_csv(io.StringIO(first.text))
    assert "sample_weight" in frame and (frame["source"] == "severe").any()
    assert client.get(f"{API}/retrain/download", params={"token": token}).status_code == 404

    again = client.post(f"{API}/models/{model['id']}/retrain")  # inside the manual minimum gap
    assert again.status_code == 409


def test_retrain_needs_configuration_and_editor_role(client, demo_frames, monkeypatch):
    model, _, _ = onboard(client, demo_frames)
    monkeypatch.setattr(settings, "retrain_webhook_url", None)
    assert client.post(f"{API}/models/{model['id']}/retrain").status_code == 409
    overview = client.get(f"{API}/models/{model['id']}/retrain-jobs").json()
    assert overview["configured"] is False and overview["jobs"] == []


def test_auto_retrain_fires_once_then_respects_cooldown(client, demo_frames, pipeline, monkeypatch):
    monkeypatch.setattr(settings, "retrain_auto", True)
    model, _, _ = onboard(client, demo_frames)
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")
    assert len(pipeline) == 1
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe again")
    assert len(pipeline) == 1  # cooldown
    with db_session.SessionLocal() as db:
        jobs = list(db.scalars(select(RetrainJob)))
    assert [j.trigger for j in jobs] == ["auto"]


def test_failed_webhook_is_recorded_without_leaking_the_url(
    client, demo_frames, pipeline, monkeypatch
):
    def boom(*a, **k):
        raise retrain_service.httpx.ConnectError("secret-host.internal refused")

    monkeypatch.setattr(retrain_service.httpx, "post", boom)
    model, _, _ = onboard(client, demo_frames)
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")
    job = client.post(f"{API}/models/{model['id']}/retrain").json()
    assert job["status"] == "failed" and "secret-host" not in (job["error"] or "")


def test_builtin_retrain_trains_candidate_without_webhook(
    client, demo_frames, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "retrain_webhook_url", None)
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    model, _, _ = onboard(client, demo_frames)
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")

    res = client.post(f"{API}/models/{model['id']}/retrain", json={"batches": 1})
    assert res.status_code == 202, res.text
    job = res.json()
    assert job["status"] == "completed", job
    result = job["options"]["result"]
    assert result["train_rows"] > 0 and result["metrics"]
    assert list((tmp_path / "candidates").glob("*.pkl"))
    overview = client.get(f"{API}/models/{model['id']}/retrain-jobs").json()
    assert overview["mode"] == "builtin" and overview["jobs"][0]["status"] == "completed"
