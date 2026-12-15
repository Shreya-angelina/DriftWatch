"""Reference profiles and current-vs-reference comparison for one column.

A profile is a JSON-serialisable dict frozen into the baseline:

numeric      {"kind": "numeric", "count", "null_fraction", "edges": [interior bin edges],
              "proportions": [one per bin + trailing "missing" share],
              "summary": {...}, "sample": [<= ks_sample_size reference values]}
categorical  {"kind": "categorical", "count", "null_fraction", "categories": [top-K],
              "counts": [per category, then "other", then "missing"],
              "proportions": [same layout]}
"""

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.models.enums import FeatureKind, HealthState
from app.services.drift.config import DriftConfig
from app.services.drift.metrics import (
    MISSING,
    OTHER,
    chi_square,
    classify,
    clean_float,
    ks_test,
    psi,
)

SAMPLE_SEED = 42


@dataclass
class ColumnDrift:
    kind: FeatureKind
    psi: float | None
    health: HealthState
    drift_detected: bool
    ks_statistic: float | None = None
    ks_p_value: float | None = None
    chi2_p_value: float | None = None
    reference_summary: dict[str, Any] = field(default_factory=dict)
    current_summary: dict[str, Any] = field(default_factory=dict)
    distribution: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------- numeric


def _to_numeric(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce").astype("float64")
    return values.replace([np.inf, -np.inf], np.nan)


def _bin_counts(clean: np.ndarray, edges: list[float], n_missing: int) -> np.ndarray:
    """Counts per bin (len(edges) + 1) plus a trailing missing bucket."""
    idx = np.digitize(clean, edges) if edges else np.zeros(clean.size, dtype=int)
    counts = np.bincount(idx, minlength=len(edges) + 1).astype(float)
    return np.append(counts, float(n_missing))


def _numeric_summary(clean: np.ndarray, n_total: int) -> dict[str, Any]:
    if clean.size == 0:
        return {"count": n_total, "null_fraction": 1.0 if n_total else 0.0}
    q = np.quantile(clean, [0.05, 0.25, 0.5, 0.75, 0.95])
    return {
        "count": n_total,
        "null_fraction": clean_float((n_total - clean.size) / n_total) if n_total else 0.0,
        "mean": clean_float(clean.mean()),
        "std": clean_float(clean.std(ddof=1)) if clean.size > 1 else 0.0,
        "min": clean_float(clean.min()),
        "p05": clean_float(q[0]),
        "p25": clean_float(q[1]),
        "median": clean_float(q[2]),
        "p75": clean_float(q[3]),
        "p95": clean_float(q[4]),
        "max": clean_float(clean.max()),
    }


def _fmt(value: float) -> str:
    return f"{value:.3g}"


def _numeric_labels(edges: list[float]) -> list[str]:
    if not edges:
        return ["all values"]
    labels = [f"< {_fmt(edges[0])}"]
    labels += [f"{_fmt(a)} to {_fmt(b)}" for a, b in zip(edges[:-1], edges[1:], strict=True)]
    labels.append(f">= {_fmt(edges[-1])}")
    return labels


def build_numeric_profile(series: pd.Series, cfg: DriftConfig) -> dict[str, Any]:
    values = _to_numeric(series)
    n_total = len(values)
    clean = values.dropna().to_numpy()
    n_missing = n_total - clean.size

    edges: list[float] = []
    if clean.size:
        interior = np.linspace(0, 1, cfg.n_bins + 1)[1:-1]
        edges = np.unique(np.quantile(clean, interior)).tolist()

    counts = _bin_counts(clean, edges, n_missing)
    proportions = (counts / n_total).tolist() if n_total else counts.tolist()

    if clean.size > cfg.ks_sample_size:
        rng = np.random.default_rng(SAMPLE_SEED)
        sample = rng.choice(clean, cfg.ks_sample_size, replace=False)
    else:
        sample = clean
    return {
        "kind": FeatureKind.NUMERIC.value,
        "count": n_total,
        "null_fraction": clean_float(n_missing / n_total) if n_total else 0.0,
        "edges": [float(e) for e in edges],
        "proportions": proportions,
        "summary": _numeric_summary(clean, n_total),
        "sample": [float(f"{v:.8g}") for v in sample],
    }


def compare_numeric(profile: dict[str, Any], series: pd.Series, cfg: DriftConfig) -> ColumnDrift:
    values = _to_numeric(series)
    n_total = len(values)
    clean = values.dropna().to_numpy()
    edges: list[float] = profile["edges"]

    counts = _bin_counts(clean, edges, n_total - clean.size)
    current_props = (counts / n_total).tolist() if n_total else counts.tolist()
    psi_value = psi(profile["proportions"], current_props)
    ks_stat, ks_p = ks_test(profile["sample"], clean)
    health = classify(psi_value, ks_stat, ks_p, cfg)

    labels = _numeric_labels(edges) + ["missing"]
    distribution = [
        {"label": label, "reference": clean_float(ref), "current": clean_float(cur)}
        for label, ref, cur in zip(labels, profile["proportions"], current_props, strict=True)
        if label != "missing" or ref > 0 or cur > 0
    ]
    return ColumnDrift(
        kind=FeatureKind.NUMERIC,
        psi=clean_float(psi_value),
        ks_statistic=ks_stat,
        ks_p_value=ks_p,
        health=health,
        drift_detected=health != HealthState.HEALTHY,
        reference_summary=profile["summary"],
        current_summary=_numeric_summary(clean, n_total),
        distribution=distribution,
    )


# ------------------------------------------------------------ categorical


def _labels(series: pd.Series) -> pd.Series:
    return series.astype(object).where(series.notna(), MISSING).map(str)


def _category_counts(labels: pd.Series, categories: list[str]) -> np.ndarray:
    """Counts laid out as [*categories, other, missing]."""
    counts = labels.value_counts()
    per_category = [float(counts.get(c, 0)) for c in categories]
    missing = float(counts.get(MISSING, 0))
    other = float(len(labels)) - sum(per_category) - missing
    return np.array([*per_category, other, missing])


def build_categorical_profile(series: pd.Series, cfg: DriftConfig) -> dict[str, Any]:
    labels = _labels(series)
    n_total = len(labels)
    ranked = [c for c in labels.value_counts().index if c != MISSING]
    categories = ranked[: cfg.max_categories]
    counts = _category_counts(labels, categories)
    return {
        "kind": FeatureKind.CATEGORICAL.value,
        "count": n_total,
        "null_fraction": clean_float(counts[-1] / n_total) if n_total else 0.0,
        "categories": categories,
        "counts": counts.tolist(),
        "proportions": (counts / n_total).tolist() if n_total else counts.tolist(),
    }


def _categorical_summary(categories: list[str], counts: np.ndarray, n_total: int) -> dict[str, Any]:
    top = sorted(zip(categories, counts[:-2], strict=True), key=lambda kv: -kv[1])[:5]
    return {
        "count": n_total,
        "null_fraction": clean_float(counts[-1] / n_total) if n_total else 0.0,
        "other_fraction": clean_float(counts[-2] / n_total) if n_total else 0.0,
        "top": [
            {"value": v, "fraction": clean_float(c / n_total) if n_total else 0.0} for v, c in top
        ],
    }


def compare_categorical(
    profile: dict[str, Any], series: pd.Series, cfg: DriftConfig
) -> ColumnDrift:
    categories: list[str] = profile["categories"]
    labels = _labels(series)
    n_total = len(labels)
    counts = _category_counts(labels, categories)
    current_props = (counts / n_total).tolist() if n_total else counts.tolist()

    psi_value = psi(profile["proportions"], current_props)
    chi2_p, cramers_v = chi_square(profile["counts"], counts.tolist())
    health = classify(psi_value, cramers_v, chi2_p, cfg)

    names = [*categories, "other", "missing"]
    distribution = [
        {"label": name, "reference": clean_float(ref), "current": clean_float(cur)}
        for name, ref, cur in zip(names, profile["proportions"], current_props, strict=True)
        if name not in {"other", "missing"} or ref > 0 or cur > 0
    ]
    ref_counts = np.array(profile["counts"], dtype=float)
    return ColumnDrift(
        kind=FeatureKind(profile["kind"]),
        psi=clean_float(psi_value),
        chi2_p_value=chi2_p,
        health=health,
        drift_detected=health != HealthState.HEALTHY,
        reference_summary=_categorical_summary(categories, ref_counts, profile["count"]),
        current_summary=_categorical_summary(categories, counts, n_total),
        distribution=distribution,
    )


# --------------------------------------------------------------- dispatch


def build_profile(series: pd.Series, kind: FeatureKind, cfg: DriftConfig) -> dict[str, Any]:
    if kind == FeatureKind.NUMERIC:
        return build_numeric_profile(series, cfg)
    return build_categorical_profile(series, cfg)


def compare_profile(profile: dict[str, Any], series: pd.Series, cfg: DriftConfig) -> ColumnDrift:
    if profile["kind"] == FeatureKind.NUMERIC.value:
        return compare_numeric(profile, series, cfg)
    return compare_categorical(profile, series, cfg)


__all__ = [
    "MISSING",
    "OTHER",
    "ColumnDrift",
    "build_profile",
    "compare_profile",
]
