"""Best-effort alert webhooks. A failing webhook is logged and never affects the batch."""

import logging
from typing import Any

import httpx

from app.core.config import settings
from app.models import Alert, MonitoringBatch

logger = logging.getLogger(__name__)

_RANK = {"info": 0, "warning": 1, "critical": 2}


def build_payload(batch: MonitoringBatch, alerts: list[Alert]) -> dict[str, Any]:
    worst = max(alerts, key=lambda a: _RANK.get(a.severity.value, 0))
    lines = [f"[{a.severity.value.upper()}] {a.title}: {a.message}" for a in alerts]
    return {
        "event": "alerts.fired",
        # Slack / Mattermost / Teams-compatible summary.
        "text": f"DriftWatch: {len(alerts)} alert(s) for {batch.model.name} "
        f"(worst: {worst.severity.value})\n" + "\n".join(lines),
        "model": {"id": str(batch.model_id), "name": batch.model.name},
        "batch": {
            "id": str(batch.id),
            "name": batch.name,
            "health": batch.health.value if batch.health else None,
            "drift_score": batch.drift_score,
            "max_psi": batch.max_psi,
        },
        "alerts": [
            {
                "id": str(a.id),
                "severity": a.severity.value,
                "title": a.title,
                "message": a.message,
                "metric": a.metric.value,
                "observed_value": a.observed_value,
                "threshold": a.threshold,
            }
            for a in alerts
        ],
    }


def notify_alerts(batch: MonitoringBatch, alerts: list[Alert]) -> bool:
    """POST the alerts at or above ALERT_WEBHOOK_MIN_SEVERITY. Returns True when delivered."""
    url = settings.alert_webhook_url
    if not url or not alerts:
        return False
    floor = _RANK.get(settings.alert_webhook_min_severity.lower(), 1)
    selected = [a for a in alerts if _RANK.get(a.severity.value, 0) >= floor]
    if not selected:
        return False
    try:
        response = httpx.post(
            url, json=build_payload(batch, selected), timeout=settings.alert_webhook_timeout
        )
        response.raise_for_status()
    except Exception as exc:  # noqa: BLE001 - never let notification failures escape
        logger.warning("Alert webhook failed: %s", exc)
        return False
    return True
