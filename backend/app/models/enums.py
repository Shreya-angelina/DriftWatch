import enum

from sqlalchemy import Enum as SAEnum


def enum_type(enum_cls: type[enum.Enum]) -> SAEnum:
    """Store enums as plain VARCHAR (no native PG enum) so values can evolve without DDL pain."""
    return SAEnum(
        enum_cls,
        native_enum=False,
        length=32,
        validate_strings=True,
        values_callable=lambda e: [m.value for m in e],
    )


class TaskType(enum.StrEnum):
    CLASSIFICATION = "classification"
    REGRESSION = "regression"


class FeatureKind(enum.StrEnum):
    NUMERIC = "numeric"
    CATEGORICAL = "categorical"
    BOOLEAN = "boolean"
    DATETIME = "datetime"
    TEXT = "text"


class DriftScope(enum.StrEnum):
    FEATURE = "feature"
    PREDICTION = "prediction"


class BatchStatus(enum.StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class HealthState(enum.StrEnum):
    """Drift / reliability verdict for a feature or a whole batch."""

    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertSeverity(enum.StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertStatus(enum.StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class AlertMetric(enum.StrEnum):
    MAX_FEATURE_PSI = "max_feature_psi"
    MAX_FEATURE_KS = "max_feature_ks"
    PREDICTION_PSI = "prediction_psi"
    DRIFTED_FEATURE_RATIO = "drifted_feature_ratio"
    ACCURACY = "accuracy"
    F1 = "f1"
    ROC_AUC = "roc_auc"
    RMSE = "rmse"
    MAE = "mae"
    R2 = "r2"


class AlertOperator(enum.StrEnum):
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"


class UserRole(enum.StrEnum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class ModelVisibility(enum.StrEnum):
    PRIVATE = "private"
    TEAM = "team"
    PUBLIC = "public"


class ModelPermission(enum.StrEnum):
    VIEWER = "viewer"
    EDITOR = "editor"


class AuditStatus(enum.StrEnum):
    SUCCESS = "success"
    DENIED = "denied"
    FAILURE = "failure"
