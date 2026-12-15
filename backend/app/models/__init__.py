"""Import every model so Base.metadata knows about all tables."""

from app.models.alert import Alert, AlertRule
from app.models.baseline import Baseline
from app.models.batch import DriftResult, MonitoringBatch, PerformanceMetric
from app.models.dataset import ReferenceDataset
from app.models.ml_model import MLModel

__all__ = [
    "Alert",
    "AlertRule",
    "Baseline",
    "DriftResult",
    "MLModel",
    "MonitoringBatch",
    "PerformanceMetric",
    "ReferenceDataset",
]
