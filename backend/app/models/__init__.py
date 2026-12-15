"""Import every model so Base.metadata knows about all tables."""

from app.models.alert import Alert, AlertRule
from app.models.baseline import Baseline
from app.models.batch import DriftResult, MonitoringBatch, PerformanceMetric
from app.models.dataset import ReferenceDataset
from app.models.ml_model import MLModel
from app.models.security import APIKey, AuditLog, ModelAccess, User, UserSession

__all__ = [
    "APIKey",
    "Alert",
    "AlertRule",
    "AuditLog",
    "Baseline",
    "DriftResult",
    "MLModel",
    "ModelAccess",
    "MonitoringBatch",
    "PerformanceMetric",
    "ReferenceDataset",
    "User",
    "UserSession",
]
