import operator as op
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Alert, AlertRule, DriftResult, MLModel, MonitoringBatch, PerformanceMetric
from app.models.enums import (
    AlertMetric,
    AlertOperator,
    AlertSeverity,
    AlertStatus,
    DriftScope,
)
from app.schemas.alerts import AlertRuleCreate, AlertRuleUpdate

_COMPARE = {
    AlertOperator.GT: (op.gt, ">"),
    AlertOperator.GTE: (op.ge, ">="),
    AlertOperator.LT: (op.lt, "<"),
    AlertOperator.LTE: (op.le, "<="),
}
_PERFORMANCE_METRICS = {
    AlertMetric.ACCURACY: "accuracy",
    AlertMetric.F1: "f1",
    AlertMetric.ROC_AUC: "roc_auc",
    AlertMetric.RMSE: "rmse",
    AlertMetric.MAE: "mae",
    AlertMetric.R2: "r2",
}


# ------------------------------------------------------------------ rules


def get_rule(db: Session, rule_id: uuid.UUID) -> AlertRule:
    rule = db.get(AlertRule, rule_id)
    if rule is None:
        raise NotFoundError(f"Alert rule {rule_id} not found.")
    return rule


def list_rules(db: Session, model_id: uuid.UUID) -> list[AlertRule]:
    return list(
        db.scalars(
            select(AlertRule).where(AlertRule.model_id == model_id).order_by(AlertRule.created_at)
        )
    )


def create_rule(db: Session, model_id: uuid.UUID, payload: AlertRuleCreate) -> AlertRule:
    rule = AlertRule(model_id=model_id, **payload.model_dump())
    db.add(rule)
    db.commit()
    return rule


def update_rule(db: Session, rule: AlertRule, payload: AlertRuleUpdate) -> AlertRule:
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(rule, key, value)
    db.commit()
    return rule


def delete_rule(db: Session, rule: AlertRule) -> None:
    db.delete(rule)
    db.commit()


# ------------------------------------------------------------- evaluation


def batch_metrics(
    batch: MonitoringBatch,
    drift_rows: list[DriftResult],
    performance: PerformanceMetric | None,
) -> dict[AlertMetric, float]:
    """Every metric an alert rule can reference, for one batch. Missing metrics are omitted."""
    features = [r for r in drift_rows if r.scope == DriftScope.FEATURE]
    values: dict[AlertMetric, float | None] = {
        AlertMetric.MAX_FEATURE_PSI: max(
            (r.psi for r in features if r.psi is not None), default=None
        ),
        AlertMetric.MAX_FEATURE_KS: max(
            (r.ks_statistic for r in features if r.ks_statistic is not None), default=None
        ),
        AlertMetric.PREDICTION_PSI: batch.prediction_psi,
        AlertMetric.DRIFTED_FEATURE_RATIO: (
            sum(r.drift_detected for r in features) / len(features) if features else None
        ),
    }
    if performance is not None:
        for metric, attribute in _PERFORMANCE_METRICS.items():
            values[metric] = getattr(performance, attribute)
    return {metric: float(v) for metric, v in values.items() if v is not None}


def evaluate_batch(
    db: Session,
    batch: MonitoringBatch,
    drift_rows: list[DriftResult],
    performance: PerformanceMetric | None,
) -> list[Alert]:
    """Fire one alert per enabled rule that the batch violates. Caller owns the commit."""
    metrics = batch_metrics(batch, drift_rows, performance)
    top = sorted(
        (r for r in drift_rows if r.scope == DriftScope.FEATURE and r.psi is not None),
        key=lambda r: r.psi,
        reverse=True,
    )[:5]
    top_features = [{"column": r.column_name, "psi": round(r.psi, 4)} for r in top]

    fired: list[Alert] = []
    for rule in list_rules(db, batch.model_id):
        observed = metrics.get(rule.metric)
        if not rule.enabled or observed is None:
            continue
        compare, symbol = _COMPARE[rule.operator]
        if not compare(observed, rule.threshold):
            continue
        context: dict[str, Any] = {"batch_name": batch.name, "rule_name": rule.name}
        if rule.metric in {
            AlertMetric.MAX_FEATURE_PSI,
            AlertMetric.MAX_FEATURE_KS,
            AlertMetric.DRIFTED_FEATURE_RATIO,
        }:
            context["top_features"] = top_features
        alert = Alert(
            model_id=batch.model_id,
            batch_id=batch.id,
            rule_id=rule.id,
            severity=rule.severity,
            title=rule.name,
            message=(
                f"{rule.metric.value} = {observed:.4f} ({symbol} {rule.threshold:g}) "
                f"in batch '{batch.name}'."
            ),
            metric=rule.metric,
            observed_value=observed,
            threshold=rule.threshold,
            context=context,
        )
        db.add(alert)
        fired.append(alert)
    return fired


# ------------------------------------------------------------------ alerts


def list_alerts(
    db: Session,
    *,
    model_id: uuid.UUID | None = None,
    status: AlertStatus | None = None,
    severity: AlertSeverity | None = None,
    limit: int = 50,
    offset: int = 0,
    visibility_clause: Any = None,
) -> list[Alert]:
    query = select(Alert).order_by(Alert.created_at.desc()).limit(limit).offset(offset)
    if visibility_clause is not None:
        visible_ids = select(MLModel.id).where(visibility_clause)
        query = query.where(Alert.model_id.in_(visible_ids))
    if model_id:
        query = query.where(Alert.model_id == model_id)
    if status:
        query = query.where(Alert.status == status)
    if severity:
        query = query.where(Alert.severity == severity)
    return list(db.scalars(query))


def get_alert(db: Session, alert_id: uuid.UUID) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found.")
    return alert


def set_alert_status(db: Session, alert: Alert, status: AlertStatus) -> Alert:
    now = datetime.now(UTC)
    alert.status = status
    if status == AlertStatus.OPEN:
        alert.acknowledged_at = alert.resolved_at = None
    elif status == AlertStatus.ACKNOWLEDGED:
        alert.acknowledged_at, alert.resolved_at = now, None
    else:
        alert.acknowledged_at = alert.acknowledged_at or now
        alert.resolved_at = now
    db.commit()
    return alert
