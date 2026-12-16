"""Mitigation plan and drift-aware retraining set."""

import io

import pandas as pd

from tests.test_api import API, onboard, upload_batch


def test_plan_is_quiet_for_stable_and_urgent_for_severe(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    empty = client.get(f"{API}/models/{model['id']}/mitigation").json()
    assert empty["urgency"] == "none" and empty["batch_id"] is None

    upload_batch(client, model["id"], demo_frames["day1_stable"], "stable")
    calm = client.get(f"{API}/models/{model['id']}/mitigation").json()
    assert calm["urgency"] == "none" and not calm["retrain_recommended"]

    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")
    plan = client.get(f"{API}/models/{model['id']}/mitigation").json()
    assert plan["batch_name"] == "severe"
    assert plan["urgency"] in {"now", "schedule"}
    assert plan["retrain_recommended"] is True
    assert plan["actions"] and plan["actions"] == sorted(
        plan["actions"], key=lambda a: (a["priority"], a["id"])
    )
    retrain = [a for a in plan["actions"] if a["category"] == "retrain"]
    assert retrain and retrain[0]["title"].startswith("Retrain")


def test_retrain_set_blends_reference_and_recent_with_weights(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    upload_batch(client, model["id"], demo_frames["day3_severe_drift"], "severe")

    url = f"{API}/models/{model['id']}/retrain-preview"
    preview = client.get(url, params={"batches": 1, "recent_weight": 3}).json()
    assert preview["recent_rows"] > 0 and preview["reference_rows"] > 0
    assert preview["total_rows"] == preview["reference_rows"] + preview["recent_rows"]
    w = preview["weighting"]
    assert w["method"] == "importance"
    assert w["domain_auc"] > 0.6  # severe drift is easy to tell apart from reference
    assert 0 < w["effective_sample_size"] <= preview["reference_rows"]
    assert w["min_weight"] < 1 < w["max_weight"]

    flat = client.get(url, params={"batches": 1, "importance": "false"}).json()
    assert flat["weighting"]["method"] == "none"

    csv = client.get(
        f"{API}/models/{model['id']}/retrain-dataset", params={"batches": 1, "recent_weight": 3}
    )
    assert csv.status_code == 200 and "attachment" in csv.headers["content-disposition"]
    frame = pd.read_csv(io.StringIO(csv.text))
    assert {"sample_weight", "source"} <= set(frame.columns)
    assert len(frame) == preview["total_rows"]
    assert (frame.loc[frame["source"] == "severe", "sample_weight"] == 3).all()


def test_retrain_set_needs_batches(client, demo_frames):
    model, _, _ = onboard(client, demo_frames)
    res = client.get(f"{API}/models/{model['id']}/retrain-preview")
    assert res.status_code == 409


def test_attention_ranks_models_by_urgency(client, demo_frames):
    calm, _, _ = onboard(client, demo_frames, name="Calm")
    risky, _, _ = onboard(client, demo_frames, name="Risky")
    upload_batch(client, calm["id"], demo_frames["day1_stable"], "stable")
    upload_batch(client, risky["id"], demo_frames["day3_severe_drift"], "severe")
    items = client.get(f"{API}/overview/attention").json()
    assert [i["name"] for i in items] == ["Risky", "Calm"]
    assert items[0]["urgency"] in {"now", "schedule"} and items[0]["top_action"]
    assert items[1]["urgency"] == "none" and items[1]["top_action"] is None
