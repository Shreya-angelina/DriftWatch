"""Column typing and role assignment for an uploaded dataset."""

import re
from typing import Any

import pandas as pd
from pandas.api import types as pdt

from app.models.enums import FeatureKind
from app.models.ml_model import MLModel

DRIFT_KINDS = {FeatureKind.NUMERIC, FeatureKind.CATEGORICAL, FeatureKind.BOOLEAN}
_ID_NAME = re.compile(r"(^|[_\s-])(id|uuid|guid)$", re.IGNORECASE)


def infer_kind(series: pd.Series) -> FeatureKind:
    if pdt.is_bool_dtype(series):
        return FeatureKind.BOOLEAN
    if pdt.is_datetime64_any_dtype(series):
        return FeatureKind.DATETIME
    if pdt.is_numeric_dtype(series):
        return FeatureKind.NUMERIC
    non_null = series.dropna()
    if non_null.empty:
        return FeatureKind.CATEGORICAL
    unique = non_null.nunique()
    if unique > 50 and unique / len(non_null) > 0.5:
        return FeatureKind.TEXT  # free text / identifiers: no meaningful distribution
    return FeatureKind.CATEGORICAL


def _is_identifier(name: str, series: pd.Series) -> bool:
    if _ID_NAME.search(name):
        return True
    non_null = series.dropna()
    integer_like = pdt.is_integer_dtype(series) or pdt.is_object_dtype(series)
    return integer_like and len(non_null) >= 50 and non_null.nunique() == len(non_null)


def contract_roles(model: MLModel) -> dict[str, str]:
    roles = {model.prediction_column: "prediction"}
    for column, role in (
        (model.probability_column, "probability"),
        (model.target_column, "target"),
        (model.timestamp_column, "timestamp"),
    ):
        if column:
            roles[column] = role
    return roles


def profile_columns(
    frame: pd.DataFrame, model: MLModel, ignore: set[str] | None = None
) -> list[dict[str, Any]]:
    """One entry per column: dtype, kind, role, null fraction, unique count."""
    roles = contract_roles(model)
    ignore = ignore or set()
    rows = len(frame)
    columns: list[dict[str, Any]] = []
    for name in frame.columns:
        series = frame[name]
        kind = infer_kind(series)
        note = None
        if name in roles:
            role = roles[name]
        elif name in ignore:
            role, note = "ignored", "excluded by request"
        elif kind not in DRIFT_KINDS:
            role, note = "ignored", f"{kind.value} columns are not drift-tested"
        elif _is_identifier(name, series):
            role, note = "ignored", "looks like an identifier"
        else:
            role = "feature"
        columns.append(
            {
                "name": name,
                "dtype": str(series.dtype),
                "kind": kind.value,
                "role": role,
                "null_fraction": round(float(series.isna().sum()) / rows, 6),
                "unique_count": int(series.nunique(dropna=True)),
                "note": note,
            }
        )
    return columns
