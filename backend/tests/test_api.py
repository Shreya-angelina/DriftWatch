"""End-to-end API tests against real PostgreSQL (see conftest for TEST_DATABASE_URL)."""

import uuid

import pytest

from scripts.demo_data import MODEL_CONTRACT
from tests.conftest import csv_file

API = "/api/v1"


def register(client, name="churn", **overrides):
    res = client.post(f"{API}/models", json={"name": name, **MODEL_CONTRACT, **overrides})
    assert res.status_code == 201, res.text
    return res.json()


def onboard(client, frames, name="churn"):
    """Model + reference dataset + active baseline."""
    model = register(client, name)
    ds = client.post(f"{API}/models/{model['id']}/datasets", files=csv_file(frames["reference"]))
    assert ds.status_code == 201, ds.text
    bl = client.post(f"{API}/models/{model['id']}/baselines", json={"dataset_id": ds.json()["id"]})
    assert bl.status_code == 201, bl.text
    return model, ds.json(), bl.json()


def upload_batch(client, model_id, frame, name="b"):
    res = client.post(
        f"{API}/models/{model_id}/batches", files=csv_file(frame), data={"name": name}
    )
    assert res.status_code == 202, res.text
    return res.json()


# ------------------------------------------------------------------ models


def test_model_crud_and_defaults(client):
    model = register(client, tags=["b", "a", "a"])
    assert model["tags"] == ["a", "b"]

    rules = client.get(f"{API}/models/{model['id']}/alert-rules").json()
    assert {r["metric"] for r in rules} == {
        "max_feature_psi",
        "prediction_psi",
        "drifted_feature_ratio",
    }

    listing = client.get(f"{API}/models").json()
    assert listing[0]["batch_count"] == 0 and listing[0]["active_baseline"] is None

    patched = client.patch(
        f"{API}/models/{model['id']}", json={"description": "d", "is_active": False}
    )
    assert patched.json()["description"] == "d" and patched.json()["is_active"] is False

    assert client.delete(f"{API}/models/{model['id']}").status_code == 204
    assert client.get(f"{API}/models/{model['id']}").status_code == 404


def test_model_validation_and_conflicts(client):
    register(client, "Churn")
    dup = client.post(f"{API}/models", json={"name": "churn", **MODEL_CONTRACT})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "conflict"

    same_col = client.post(
        f"{API}/models",
        json={
            "name": "x",
            **{**MODEL_CONTRACT, "target_column": MODEL_CONTRACT["prediction_column"]},
        },
    )
    assert same_col.status_code == 422

    regression_proba = client.post(
        f"{API}/models", json={"name": "y", **{**MODEL_CONTRACT, "task_type": "regression"}}
    )
    assert regression_proba.status_code == 422

    assert client.get(f"{API}/models/{uuid.uuid4()}").status_code == 404
    assert client.get(f"{API}/models/not-a-uuid").status_code == 422


def test_model_can_skip_default_rules(client):
    model = register(client, create_default_alert_rules=False)
    assert client.get(f"{API}/models/{model['id']}/alert-rules").json() == []


# ---------------------------------------------------------------- datasets


def test_dataset_upload_profiles_columns(client, demo_frames):
    model = register(client)
    res = client.post(
        f"{API}/models/{model['id']}/datasets",
        files=csv_file(demo_frames["reference"]),
        data={"ignore_columns": "region"},
    )
    assert res.status_code == 201
    roles = {c["name"]: c["role"] for c in res.json()["columns"]}
    assert roles["predicted_churn"] == "prediction"
    assert roles["churn_probability"] == "probability"
    assert roles["churned"] == "target"
    assert roles["event_time"] == "timestamp"
    assert roles["customer_id"] == "ignored"  # identifier heuristic
    assert roles["region"] == "ignored"  # explicit
    assert roles["income"] == "feature" and roles["plan"] == "feature"
    assert res.json()["row_count"] == 800


@pytest.mark.parametrize(
    ("kwargs", "status", "fragment"),
    [
        ({"files": {"file": ("x.txt", b"a,b\n1,2", "text/plain")}}, 422, "Unsupported"),
        ({"files": {"file": ("x.csv", b"", "text/csv")}}, 422, "empty"),
        ({"files": {"file": ("x.csv", b"a,b\n1,2\n", "text/csv")}}, 422, "at least"),
    ],
)
def test_dataset_upload_rejections(client, kwargs, status, fragment):
    model = register(client)
    res = client.post(f"{API}/models/{model['id']}/datasets", **kwargs)
    assert res.status_code == status
    assert fragment in res.json()["error"]["message"]


def test_dataset_upload_unknown_ignore_and_no_features(client, demo_frames):
    model = register(client)
    url = f"{API}/models/{model['id']}/datasets"
    bad = client.post(
        url, files=csv_file(demo_frames["reference"]), data={"ignore_columns": "nope"}
    )
    assert bad.status_code == 422 and bad.json()["error"]["details"]["unknown"] == ["nope"]

    only_contract = demo_frames["reference"][list(MODEL_CONTRACT.values())[1:]]
    none = client.post(url, files=csv_file(only_contract))
    assert none.status_code == 422 and "No usable feature" in none.json()["error"]["message"]


def test_dataset_size_limit(client, demo_frames, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "max_upload_mb", 0)
    model = register(client)
    res = client.post(
        f"{API}/models/{model['id']}/datasets", files=csv_file(demo_frames["reference"])
    )
    assert res.status_code == 413
    leftovers = [p for p in settings.storage_dir.rglob("*") if p.is_file()]
    assert leftovers == []  # rejected uploads leave nothing behind


# --------------------------------------------------------------- baselines


def test_baseline_versioning_and_single_active(client, demo_frames):
    model, ds, first = onboard(client, demo_frames)
    assert first["version"] == 1 and first["is_active"] and first["feature_count"] == 7
    assert first["prediction_columns"] == ["predicted_churn", "churn_probability"]
    assert first["performance_profile"]["metrics"]["accuracy"] > 0.7

    second = client.post(
        f"{API}/models/{model['id']}/baselines",
        json={
            "dataset_id": ds["id"],
            "name": "tighter",
            "config": {"psi_warning": 0.05, "n_bins": 5},
        },
    ).json()
    assert second["version"] == 2 and second["config"]["n_bins"] == 5

    listing = client.get(f"{API}/models/{model['id']}/baselines").json()
    assert [b["is_active"] for b in listing] == [True, False]  # newest first, only one active

    client.post(f"{API}/baselines/{first['id']}/activate")
    listing = client.get(f"{API}/models/{model['id']}/baselines").json()
    assert [b["is_active"] for b in listing] == [False, True]


def test_baseline_config_validation_and_ownership(client, demo_frames):
    model, ds, _ = onboard(client, demo_frames)
    bad = client.post(
        f"{API}/models/{model['id']}/baselines",
        json={"dataset_id": ds["id"], "config": {"psi_warning": 0.4, "psi_critical": 0.2}},
    )
    assert bad.status_code == 422

    other = register(client, "other")
    foreign = client.post(f"{API}/models/{other['id']}/baselines", json={"dataset_id": ds["id"]})
    assert foreign.status_code == 404


def test_dataset_and_baseline_deletion_guards(client, demo_frames):
    model, ds, baseline = onboard(client, demo_frames)
    blocked = client.delete(f"{API}/datasets/{ds['id']}")
    assert blocked.status_code == 409

    upload_batch(client, model["id"], demo_frames["day1_stable"])
    assert client.delete(f"{API}/baselines/{baseline['id']}").status_code == 409


# ----------------------------------------------------------------- batches


def test_batch_requires_active_baseline_and_columns(client, demo_frames):
    model = register(client)
    none = client.post(
        f"{API}/models/{model['id']}/batches", files=csv_file(demo_frames["day1_stable"])
    )
    assert none.status_code == 409 and "no active baseline" in none.json()["error"]["message"]

    model2, _, _ = onboard(client, demo_frames, "ready")
    trimmed = demo_frames["day1_stable"].drop(columns=["income", "churn_probability"])
    bad = client.post(f"{API}/models/{model2['id']}/batches", files=csv_file(trimmed))
    assert bad.status_code == 422
    assert set(bad.json()["error"]["details"]["missing_columns"]) == {"income", "churn_probability"}


def test_full_monitoring_flow_grades_drift_and_fires_alerts(client, demo_frames):
    model, _, baseline = onboard(client, demo_frames)
    stable = upload_batch(client, model["id"], demo_frames["day1_stable"], "stable")
    severe = upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")

    s = client.get(f"{API}/batches/{stable['id']}").json()
    d = client.get(f"{API}/batches/{severe['id']}").json()
    assert s["status"] == d["status"] == "completed"
    assert s["baseline_id"] == baseline["id"]
    assert s["health"] == "healthy" and s["drifted_feature_count"] == 0
    assert d["health"] == "critical" and d["drifted_feature_count"] >= 5
    assert d["max_psi"] > 0.25 and d["prediction_psi"] > 0.1

    by_col = {r["column_name"]: r for r in d["drift_results"]}
    assert by_col["income"]["health"] == "critical" and by_col["income"]["ks_statistic"] > 0.3
    assert by_col["plan"]["chi2_p_value"] is not None and by_col["plan"]["ks_statistic"] is None
    assert by_col["tenure_months"]["health"] == "healthy"  # the untouched control column
    assert {r["scope"] for r in d["drift_results"]} == {"feature", "prediction"}

    # ground-truth performance and its change against the baseline
    perf = d["performance"]
    assert perf["labeled_rows"] == d["row_count"]
    assert perf["details"]["delta"]["accuracy"] < -0.1
    assert s["performance"]["accuracy"] > d["performance"]["accuracy"]

    # alerts: none for the stable batch, rule-driven for the severe one
    alerts = client.get(f"{API}/alerts", params={"model_id": model["id"]}).json()
    assert {a["batch_id"] for a in alerts} == {severe["id"]}
    assert {a["severity"] for a in alerts} == {"critical", "warning"}
    summary = client.get(f"{API}/models/{model['id']}").json()
    assert summary["open_alerts"] == len(alerts) and summary["latest_batch"]["health"] == "critical"


def test_performance_alert_rule_and_alert_lifecycle(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    rule = client.post(
        f"{API}/models/{model['id']}/alert-rules",
        json={
            "name": "Accuracy floor",
            "metric": "accuracy",
            "operator": "lt",
            "threshold": 0.7,
            "severity": "critical",
        },
    ).json()
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"])

    alerts = client.get(f"{API}/alerts", params={"status": "open", "severity": "critical"}).json()
    acc = next(a for a in alerts if a["rule_id"] == rule["id"])
    assert acc["observed_value"] < 0.7 and acc["metric"] == "accuracy"

    ack = client.patch(f"{API}/alerts/{acc['id']}", json={"status": "acknowledged"}).json()
    assert ack["acknowledged_at"] and ack["resolved_at"] is None
    done = client.patch(f"{API}/alerts/{acc['id']}", json={"status": "resolved"}).json()
    assert done["resolved_at"]
    reopened = client.patch(f"{API}/alerts/{acc['id']}", json={"status": "open"}).json()
    assert reopened["acknowledged_at"] is None and reopened["resolved_at"] is None

    client.patch(f"{API}/alert-rules/{rule['id']}", json={"enabled": False})
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "again")
    after = client.get(f"{API}/alerts", params={"model_id": model["id"]}).json()
    assert sum(1 for a in after if a["rule_id"] == rule["id"]) == 1  # disabled rule did not fire

    assert client.delete(f"{API}/alert-rules/{rule['id']}").status_code == 204
    still = client.get(f"{API}/alerts", params={"model_id": model["id"]}).json()
    # alerts survive their rule, detached from it
    assert any(a["id"] == acc["id"] and a["rule_id"] is None for a in still)


def test_failed_batch_is_recorded_and_can_be_reprocessed(client, demo_frames):
    from app.core.config import settings

    model, _, _ = onboard(client, demo_frames)
    batch = upload_batch(client, model["id"], demo_frames["day1_stable"])
    stored = next((settings.storage_dir / "batches").rglob("*.csv"))
    original = stored.read_bytes()
    stored.unlink()

    failed = client.post(f"{API}/batches/{batch['id']}/reprocess")
    assert failed.status_code == 202
    detail = client.get(f"{API}/batches/{batch['id']}").json()
    assert detail["status"] == "failed" and detail["error_message"]

    stored.write_bytes(original)
    client.post(f"{API}/batches/{batch['id']}/reprocess")
    detail = client.get(f"{API}/batches/{batch['id']}").json()
    assert detail["status"] == "completed" and detail["error_message"] is None
    assert len(detail["drift_results"]) == 9  # no duplicates after reprocessing


def test_history_column_trend_and_comparison(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    ids = {
        k: upload_batch(client, model["id"], demo_frames[k], k)["id"]
        for k in ("day1_stable", "day2_mild_drift", "day3_severe_drift")
    }
    history = client.get(f"{API}/models/{model['id']}/history").json()
    assert [h["name"] for h in history] == ["day1_stable", "day2_mild_drift", "day3_severe_drift"]
    assert [h["health"] for h in history] == ["healthy", "warning", "critical"]
    scores = [h["drift_score"] for h in history]
    assert scores == sorted(scores)
    assert history[0]["metrics"]["accuracy"] > history[-1]["metrics"]["accuracy"]

    trend = client.get(f"{API}/models/{model['id']}/columns/income/history").json()
    assert [t["psi"] for t in trend] == sorted(t["psi"] for t in trend)
    assert client.get(f"{API}/models/{model['id']}/columns/nope/history").json() == []

    cmp = client.get(
        f"{API}/models/{model['id']}/compare",
        params={"batch_a": ids["day1_stable"], "batch_b": ids["day3_severe_drift"]},
    ).json()
    assert cmp["columns"][0]["delta"] > 0.5 and cmp["metric_deltas"]["accuracy"] < -0.1

    other = register(client, "other")
    foreign = client.get(
        f"{API}/models/{other['id']}/compare",
        params={"batch_a": ids["day1_stable"], "batch_b": ids["day2_mild_drift"]},
    )
    assert foreign.status_code == 404


def test_regression_model_end_to_end(client):
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(3)

    def frame(n, shift=0.0, noise=1.0):
        x = rng.normal(shift, 1, n)
        y = 3 * x + rng.normal(0, 1, n)
        return pd.DataFrame(
            {
                "x": x,
                "grp": rng.choice(["a", "b"], n),
                "y": y,
                "yhat": 3 * (x - shift) + rng.normal(0, noise, n),
            }
        )

    model = client.post(
        f"{API}/models",
        json={
            "name": "price",
            "task_type": "regression",
            "prediction_column": "yhat",
            "target_column": "y",
        },
    ).json()
    ds = client.post(f"{API}/models/{model['id']}/datasets", files=csv_file(frame(500))).json()
    client.post(f"{API}/models/{model['id']}/baselines", json={"dataset_id": ds["id"]})
    batch = upload_batch(client, model["id"], frame(400, shift=1.5, noise=2.0))
    detail = client.get(f"{API}/batches/{batch['id']}").json()
    assert detail["status"] == "completed"
    perf = detail["performance"]
    assert perf["rmse"] > perf["details"]["baseline"]["rmse"] and perf["accuracy"] is None
    assert any(
        r["scope"] == "prediction" and r["column_name"] == "yhat" for r in detail["drift_results"]
    )


def test_parquet_upload(client, demo_frames, tmp_path):
    model = register(client)
    path = tmp_path / "ref.parquet"
    demo_frames["reference"].to_parquet(path)
    with path.open("rb") as fh:
        res = client.post(
            f"{API}/models/{model['id']}/datasets",
            files={"file": ("ref.parquet", fh, "application/octet-stream")},
        )
    assert res.status_code == 201 and res.json()["row_count"] == 800


def test_evidently_report_endpoint(client, demo_frames, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "evidently_reports", True)
    model, _, _ = onboard(client, demo_frames)
    batch = upload_batch(client, model["id"], demo_frames["day3_severe_drift"])
    assert client.get(f"{API}/batches/{batch['id']}").json()["has_report"] is True
    report = client.get(f"{API}/batches/{batch['id']}/report")
    assert report.status_code == 200 and "text/html" in report.headers["content-type"]
    assert client.get(f"{API}/batches/{uuid.uuid4()}/report").status_code == 404


def test_deleting_model_cascades_and_removes_files(client, demo_frames):
    from app.core.config import settings

    model, _, _ = onboard(client, demo_frames)
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"])
    assert any(p.is_file() for p in settings.storage_dir.rglob("*"))

    assert client.delete(f"{API}/models/{model['id']}").status_code == 204
    assert [p for p in settings.storage_dir.rglob("*") if p.is_file()] == []
    assert client.get(f"{API}/alerts").json() == []
    overview = client.get(f"{API}/overview/summary").json()
    assert overview["models"] == overview["batches"] == overview["baselines"] == 0
