"""Import every model so Base.metadata knows about all tables."""

from app.models.alert import Alert, AlertRule
from app.models.auth import AuditEvent, RetrainJob, User, UserSession
from app.models.baseline import Baseline
from app.models.batch import DriftResult, MonitoringBatch, PerformanceMetric
from app.models.dataset import ReferenceDataset
from app.models.ml_model import MLModel

__all__ = [
    "Alert",
    "AuditEvent",
    "RetrainJob",
    "User",
    "UserSession",
    "AlertRule",
    "Baseline",
    "DriftResult",
    "MLModel",
    "MonitoringBatch",
    "PerformanceMetric",
    "ReferenceDataset",
]
