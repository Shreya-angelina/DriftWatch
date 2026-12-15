"""Drift engine tests: pure statistics, no database."""

import numpy as np
import pandas as pd
import pytest

from app.models.enums import FeatureKind, HealthState
from app.services.drift.config import DriftConfig
from app.services.drift.metrics import chi_square, classify, ks_test, psi
from app.services.drift.profiles import build_profile, compare_profile

CFG = DriftConfig()
RNG = np.random.default_rng(7)


def test_psi_identical_is_zero():
    assert psi([0.2, 0.3, 0.5], [0.2, 0.3, 0.5]) == pytest.approx(0.0, abs=1e-12)


def test_psi_matches_hand_calculation():
    ref, cur = [0.5, 0.5], [0.8, 0.2]
    expected = (0.8 - 0.5) * np.log(0.8 / 0.5) + (0.2 - 0.5) * np.log(0.2 / 0.5)
    assert psi(ref, cur) == pytest.approx(expected)


def test_psi_survives_empty_bins():
    value = psi([0.5, 0.5, 0.0], [0.0, 0.5, 0.5])
    assert np.isfinite(value) and value > 0.25


def test_psi_rejects_misaligned_vectors():
    with pytest.raises(ValueError):
        psi([0.5, 0.5], [1.0])


def test_ks_detects_shift_and_ignores_same_distribution():
    ref = RNG.normal(0, 1, 3000)
    same_stat, same_p = ks_test(ref, RNG.normal(0, 1, 3000))
    shift_stat, shift_p = ks_test(ref, RNG.normal(1, 1, 3000))
    assert same_p > 0.01 and same_stat < 0.1
    assert shift_p < 1e-10 and shift_stat > 0.3


def test_ks_undefined_for_tiny_samples():
    assert ks_test([1.0], [1.0, 2.0]) == (None, None)


def test_chi_square_flags_changed_mix():
    p, v = chi_square([800, 200], [500, 500])
    assert p < 1e-10 and v > 0.2
    p_same, v_same = chi_square([800, 200], [820, 180])
    assert p_same > 0.05 and v_same < 0.05


def test_classify_thresholds():
    assert classify(0.05, None, None, CFG) == HealthState.HEALTHY
    assert classify(0.15, None, None, CFG) == HealthState.WARNING
    assert classify(0.30, None, None, CFG) == HealthState.CRITICAL
    # significant but tiny effect is NOT drift; significant and sizeable effect is a warning
    assert classify(0.01, 0.02, 1e-9, CFG) == HealthState.HEALTHY
    assert classify(0.01, 0.15, 1e-9, CFG) == HealthState.WARNING


def test_config_requires_ordered_thresholds():
    with pytest.raises(ValueError):
        DriftConfig(psi_warning=0.3, psi_critical=0.2)


@pytest.mark.parametrize(
    ("shift", "expected"),
    [(0.0, HealthState.HEALTHY), (0.4, HealthState.WARNING), (1.5, HealthState.CRITICAL)],
)
def test_numeric_drift_grades_with_shift(shift, expected):
    ref = pd.Series(RNG.normal(0, 1, 5000))
    cur = pd.Series(RNG.normal(shift, 1, 5000))
    profile = build_profile(ref, FeatureKind.NUMERIC, CFG)
    result = compare_profile(profile, cur, CFG)
    assert result.health == expected
    assert result.ks_statistic is not None and result.ks_p_value is not None
    assert result.chi2_p_value is None
    assert sum(b["reference"] for b in result.distribution) == pytest.approx(1.0)
    assert sum(b["current"] for b in result.distribution) == pytest.approx(1.0)


def test_numeric_missing_values_are_tracked_as_their_own_bin():
    ref = pd.Series(RNG.normal(0, 1, 4000))
    cur = pd.Series(RNG.normal(0, 1, 4000))
    cur.iloc[:1500] = np.nan  # 37% of values vanish
    result = compare_profile(build_profile(ref, FeatureKind.NUMERIC, CFG), cur, CFG)
    assert result.health == HealthState.CRITICAL
    assert any(b["label"] == "missing" and b["current"] > 0.3 for b in result.distribution)
    assert result.current_summary["null_fraction"] == pytest.approx(0.375)


def test_numeric_constant_and_binary_columns_do_not_crash():
    for ref in (pd.Series([3.0] * 500), pd.Series(RNG.integers(0, 2, 500))):
        profile = build_profile(ref, FeatureKind.NUMERIC, CFG)
        result = compare_profile(profile, ref.copy(), CFG)
        assert result.health == HealthState.HEALTHY


def test_numeric_sample_is_capped_and_deterministic():
    ref = pd.Series(RNG.normal(0, 1, 20000))
    a = build_profile(ref, FeatureKind.NUMERIC, CFG)
    b = build_profile(ref, FeatureKind.NUMERIC, CFG)
    assert len(a["sample"]) == CFG.ks_sample_size
    assert a["sample"] == b["sample"]


def test_categorical_drift_and_unseen_category():
    ref = pd.Series(["basic"] * 600 + ["pro"] * 300 + ["team"] * 100)
    same = pd.Series(["basic"] * 590 + ["pro"] * 310 + ["team"] * 100)
    shifted = pd.Series(["basic"] * 200 + ["pro"] * 300 + ["team"] * 100 + ["new_tier"] * 400)
    profile = build_profile(ref, FeatureKind.CATEGORICAL, CFG)

    ok = compare_profile(profile, same, CFG)
    assert ok.health == HealthState.HEALTHY

    bad = compare_profile(profile, shifted, CFG)
    assert bad.health == HealthState.CRITICAL
    assert bad.chi2_p_value is not None and bad.ks_statistic is None
    assert any(
        b["label"] == "other" and b["current"] == pytest.approx(0.4) for b in bad.distribution
    )


def test_categorical_handles_missing_and_bools():
    ref = pd.Series([True] * 700 + [False] * 300)
    cur = pd.Series([True] * 300 + [False] * 300 + [None] * 400, dtype=object)
    profile = build_profile(ref, FeatureKind.BOOLEAN, CFG)
    result = compare_profile(profile, cur, CFG)
    assert result.health == HealthState.CRITICAL
    assert any(b["label"] == "missing" for b in result.distribution)


def test_profiles_are_json_serialisable():
    import json

    df = pd.DataFrame({"x": RNG.normal(size=300), "c": RNG.choice(["a", "b", None], 300)})
    for col, kind in (("x", FeatureKind.NUMERIC), ("c", FeatureKind.CATEGORICAL)):
        profile = build_profile(df[col], kind, CFG)
        json.dumps(profile, allow_nan=False)
        json.dumps(compare_profile(profile, df[col], CFG).distribution, allow_nan=False)
