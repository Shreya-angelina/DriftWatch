"""Stage 6: API-key auth, alert webhooks and inbox auto-ingest."""

import os
import time

import pytest

from app.core.config import settings
from app.models.enums import AlertMetric, AlertSeverity
from app.services import notifications
from tests.conftest import csv_file
from tests.test_api import API, onboard, register, upload_batch

# ------------------------------------------------------------------ auth


def test_api_key_protects_everything_but_health(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")

    assert client.get(f"{API}/health/live").status_code == 200
    denied = client.get(f"{API}/models")
    assert denied.status_code == 401 and denied.json()["error"]["code"] == "unauthorized"
    assert client.get(f"{API}/models", headers={"X-API-Key": "nope"}).status_code == 401
    assert client.get(f"{API}/models", headers={"X-API-Key": "s3cret"}).status_code == 200
    # A key in the URL would leak into logs and history, so it is never accepted.
    assert client.get(f"{API}/models?api_key=s3cret").status_code == 401
    assert client.get(f"{API}/alerts").status_code == 401


def test_api_key_disabled_by_default(client):
    assert settings.api_key is None
    assert client.get(f"{API}/models").status_code == 200


# -------------------------------------------------------------- webhooks


@pytest.fixture
def webhook(monkeypatch):
    calls = []

    class Resp:
        def raise_for_status(self):
            pass

    def fake_post(url, json, timeout):
        calls.append((url, json))
        return Resp()

    monkeypatch.setattr(settings, "alert_webhook_url", "http://hooks.test/x")
    monkeypatch.setattr(notifications.httpx, "post", fake_post)
    return calls


def test_webhook_fires_for_drifting_batch_only(client, demo_frames, webhook):
    model, _, _ = onboard(client, demo_frames)
    upload_batch(client, model["id"], demo_frames["day1_stable"], "stable")
    assert webhook == []

    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")
    assert len(webhook) == 1
    url, body = webhook[0]
    assert url == "http://hooks.test/x"
    assert body["event"] == "alerts.fired"
    assert body["model"]["name"] == "churn" and body["batch"]["name"] == "severe"
    assert body["batch"]["health"] == "critical"
    assert "CRITICAL" in body["text"]
    assert {a["metric"] for a in body["alerts"]} >= {"max_feature_psi"}


def test_webhook_min_severity_and_failures_are_contained(client, demo_frames, webhook, monkeypatch):
    model, _, _ = onboard(client, demo_frames)
    monkeypatch.setattr(settings, "alert_webhook_min_severity", "critical")
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")
    severities = {a["severity"] for a in webhook[0][1]["alerts"]}
    assert severities == {"critical"}

    def boom(url, json, timeout):
        raise ConnectionError("hook down")

    monkeypatch.setattr(notifications.httpx, "post", boom)
    batch = upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "again")
    detail = client.get(f"{API}/batches/{batch['id']}").json()
    assert detail["status"] == "completed"  # webhook failure never fails the batch


def test_webhook_disabled_without_url(monkeypatch):
    monkeypatch.setattr(settings, "alert_webhook_url", None)
    assert notifications.notify_alerts(None, [object()]) is False  # type: ignore[arg-type]


def test_alert_severity_ranking_covers_enum():
    assert {s.value for s in AlertSeverity} <= set(notifications._RANK)
    assert AlertMetric.MAX_FEATURE_PSI


# ----------------------------------------------------------------- inbox


def _drop(root, folder, frame, name="drop.csv", age=10):
    target = root / folder
    target.mkdir(parents=True, exist_ok=True)
    path = target / name
    path.write_text(frame.to_csv(index=False))
    old = time.time() - age
    os.utime(path, (old, old))
    return path


def test_inbox_ingests_by_model_name_and_archives(client, demo_frames, tmp_path):
    model, _, _ = onboard(client, demo_frames, "Churn Model")
    inbox = settings.inbox_path
    path = _drop(inbox, "churn model", demo_frames["day3_severe_drift"], "monday.csv")

    results = client.post(f"{API}/inbox/scan").json()
    assert [(r["file"], r["status"]) for r in results] == [("monday.csv", "ingested")]
    assert not path.exists()
    assert list((inbox / "churn model" / "processed").glob("*monday.csv"))

    batches = client.get(f"{API}/models/{model['id']}/batches").json()
    assert len(batches) == 1 and batches[0]["name"] == "monday"
    assert batches[0]["status"] == "completed" and batches[0]["health"] == "critical"
    assert client.get(f"{API}/alerts").json()  # the normal alert pipeline ran


def test_inbox_accepts_model_id_folder(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    _drop(settings.inbox_path, model["id"], demo_frames["day1_stable"])
    assert client.post(f"{API}/inbox/scan").json()[0]["status"] == "ingested"


def test_inbox_rejects_bad_files_without_stopping(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    root = settings.inbox_path
    bad = _drop(root, "churn", demo_frames["day1_stable"].drop(columns=["income"]), "a_bad.csv")
    _drop(root, "churn", demo_frames["day1_stable"], "b_good.csv")

    results = {r["file"]: r for r in client.post(f"{API}/inbox/scan").json()}
    assert results["a_bad.csv"]["status"] == "failed" and "missing" in results["a_bad.csv"]["error"]
    assert results["b_good.csv"]["status"] == "ingested"
    assert not bad.exists()
    failed = list((root / "churn" / "failed").glob("*a_bad.csv.error.txt"))
    assert failed and "income" in failed[0].read_text()


def test_inbox_skips_fresh_files_unknown_folders_and_other_types(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    root = settings.inbox_path
    fresh = _drop(root, "churn", demo_frames["day1_stable"], "fresh.csv", age=0)
    other = _drop(root, "nobody", demo_frames["day1_stable"], "orphan.csv")
    (root / "churn" / "notes.txt").write_text("hi")

    assert client.post(f"{API}/inbox/scan").json() == []
    assert fresh.exists() and other.exists()  # untouched, retried on a later pass


def test_inbox_status_endpoint_and_auth(client, monkeypatch):
    assert client.get(f"{API}/inbox").json()["path"].endswith("inbox")
    monkeypatch.setattr(settings, "api_key", "k")
    assert client.post(f"{API}/inbox/scan").status_code == 401


def test_register_helper_still_importable(client):
    assert register(client)["name"] == "churn"
    assert csv_file
