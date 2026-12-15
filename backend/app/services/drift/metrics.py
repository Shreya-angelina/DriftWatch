"""Drift statistics: PSI, two-sample Kolmogorov-Smirnov, chi-square, and the health verdict."""

from collections.abc import Sequence
from math import isfinite, sqrt

import numpy as np
from scipy import stats

from app.models.enums import HealthState
from app.services.drift.config import DriftConfig

MISSING = "__missing__"
OTHER = "__other__"

# Proportions are floored here so an empty bin cannot produce log(0) or a division by zero.
_PSI_FLOOR = 1e-4


def clean_float(value: float | None) -> float | None:
    """JSON-safe float: NaN / inf become None."""
    if value is None:
        return None
    value = float(value)
    return value if isfinite(value) else None


def psi(reference: Sequence[float], current: Sequence[float]) -> float:
    """Population Stability Index between two aligned proportion vectors.

    PSI = sum((cur - ref) * ln(cur / ref)). Rule of thumb: <0.1 stable, 0.1-0.25 moderate
    shift, >0.25 significant shift.
    """
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    if ref.shape != cur.shape:
        raise ValueError("PSI vectors must be aligned (same bins/categories)")
    if ref.size == 0 or ref.sum() <= 0 or cur.sum() <= 0:
        return 0.0
    ref = np.clip(ref / ref.sum(), _PSI_FLOOR, None)
    cur = np.clip(cur / cur.sum(), _PSI_FLOOR, None)
    ref, cur = ref / ref.sum(), cur / cur.sum()
    return float(np.sum((cur - ref) * np.log(cur / ref)))


def ks_test(
    reference_sample: Sequence[float], current: Sequence[float]
) -> tuple[float | None, float | None]:
    """Two-sample KS test. Returns (statistic, p_value) or (None, None) when undefined."""
    ref = np.asarray(reference_sample, dtype=float)
    cur = np.asarray(current, dtype=float)
    if ref.size < 2 or cur.size < 2:
        return None, None
    result = stats.ks_2samp(ref, cur)
    return clean_float(result.statistic), clean_float(result.pvalue)


def chi_square(
    reference_counts: Sequence[float], current_counts: Sequence[float]
) -> tuple[float | None, float | None]:
    """Chi-square test of homogeneity on a 2 x k table. Returns (p_value, cramers_v)."""
    table = np.array([reference_counts, current_counts], dtype=float)
    table = table[:, table.sum(axis=0) > 0]  # drop categories absent from both sides
    if table.shape[1] < 2 or table.sum(axis=1).min() <= 0:
        return None, None
    chi2, p_value, _, _ = stats.chi2_contingency(table, correction=False)
    cramers_v = sqrt(chi2 / table.sum())  # 2 rows -> min(r, c) - 1 == 1
    return clean_float(p_value), clean_float(cramers_v)


def classify(
    psi_value: float | None,
    effect_size: float | None,
    p_value: float | None,
    cfg: DriftConfig,
) -> HealthState:
    """Combine PSI with a significance + effect-size test into healthy / warning / critical."""
    if psi_value is not None:
        if psi_value >= cfg.psi_critical:
            return HealthState.CRITICAL
        if psi_value >= cfg.psi_warning:
            return HealthState.WARNING
    if (
        p_value is not None
        and effect_size is not None
        and p_value < cfg.ks_alpha
        and effect_size >= cfg.ks_min_statistic
    ):
        return HealthState.WARNING
    return HealthState.HEALTHY


def worst(states: Sequence[HealthState]) -> HealthState:
    order = {HealthState.HEALTHY: 0, HealthState.WARNING: 1, HealthState.CRITICAL: 2}
    return max(states, key=order.__getitem__, default=HealthState.HEALTHY)
