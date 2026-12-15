"""The extra demo models must be internally consistent, or seeding would fail for new users."""

import numpy as np
import pytest

from app.services.drift.metrics import psi
from scripts.demo_suite import BATCH_NAMES, SPECS, generate


def _feature_psi(ref, cur, bins=10):
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)[1:-1]))
    r = np.bincount(np.searchsorted(edges, ref), minlength=len(edges) + 1) / len(ref)
    c = np.bincount(np.searchsorted(edges, cur), minlength=len(edges) + 1) / len(cur)
    return psi(r, c)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.key)
def test_spec_matches_its_contract(spec):
    frames = generate(spec, rows=1500)
    assert set(frames) == {"reference", *BATCH_NAMES}
    cols = set(frames["reference"].columns)
    for role in ("prediction_column", "target_column", "timestamp_column"):
        assert spec.contract[role] in cols
    if "probability_column" in spec.contract:
        assert spec.contract["probability_column"] in cols
    for frame in frames.values():
        assert list(frame.columns) == list(frames["reference"].columns)
        assert not frame.isna().any().any()
    assert set(spec.batches) <= set(BATCH_NAMES)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.key)
def test_drift_grows_across_batches(spec):
    """Worst numeric-feature PSI is calm for the stable batch and critical for the severe one."""
    frames = generate(spec, rows=3000)
    ref = frames["reference"]
    numeric = [
        c
        for c in ref.select_dtypes("number").columns
        if c not in spec.contract.values() and not c.endswith("_id") and ref[c].nunique() > 20
    ]
    stable = max(
        _feature_psi(ref[c].to_numpy(float), frames[BATCH_NAMES[0]][c].to_numpy(float))
        for c in numeric
    )
    severe = max(
        _feature_psi(ref[c].to_numpy(float), frames[BATCH_NAMES[2]][c].to_numpy(float))
        for c in numeric
    )
    assert stable < 0.1 < 0.25 < severe


def test_generation_is_deterministic():
    a = generate(SPECS[0], rows=800)["week2_mild_drift"]
    b = generate(SPECS[0], rows=800)["week2_mild_drift"]
    assert np.array_equal(a.to_numpy(), b.to_numpy())
