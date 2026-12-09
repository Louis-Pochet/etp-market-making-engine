"""Frozen paired-inference regression tests; full 1,000-path run is a CI research job."""
import numpy as np
import pytest

from src.Research.Final_Paired_Inference import infer, paired_sample


def test_paired_sample_uses_same_exogenous_flow_and_is_reproducible():
    a = paired_sample(n_paths=20, n_events=2)
    b = paired_sample(n_paths=20, n_events=2)
    for key in a:
        np.testing.assert_array_equal(a[key], b[key])


def test_paired_inference_is_reproducible_and_returns_finite_intervals():
    s = paired_sample(n_paths=20, n_events=2)
    a = infer(s, bootstrap_reps=100)
    b = infer(s, bootstrap_reps=100)
    assert a == b
    assert a["primary_ci95"][0] <= a["primary_ci95"][1]
    assert a["primary_conclusion"] in ("improvement", "deterioration", "inconclusive")


def test_identical_policies_have_exact_zero_difference():
    values = np.linspace(-20, 50, 40)
    drag = np.linspace(0, 3, 40)
    r = infer({"baseline": values, "delta5": values.copy(),
               "drag_baseline": drag, "drag_delta5": drag.copy()},
              bootstrap_reps=100)
    assert r["primary_es5_difference"] == 0
    assert r["primary_ci95"] == (0, 0)
    assert r["mean_difference"] == 0
    assert r["hedge_drag_difference"] == 0
    assert r["primary_conclusion"] == "inconclusive"


def test_constant_positive_tail_shift_detected():
    base = np.linspace(-100, 100, 100)
    selected = base + 10
    r = infer({"baseline": base, "delta5": selected,
               "drag_baseline": np.zeros(100), "drag_delta5": np.ones(100)},
              bootstrap_reps=200)
    assert r["primary_es5_difference"] == pytest.approx(10)
    assert r["primary_ci95"][0] == pytest.approx(10)
    assert r["primary_ci95"][1] == pytest.approx(10)
    assert r["primary_conclusion"] == "improvement"


@pytest.mark.parametrize("kwargs", [
    {"n_paths": 19}, {"n_paths": True}, {"n_events": 0},
    {"seed": 1000000}, {"seed": 252026},
])
def test_sample_rejects_bad_splits(kwargs):
    with pytest.raises(ValueError):
        paired_sample(**kwargs)


def test_inference_rejects_misaligned_pairs():
    with pytest.raises(ValueError):
        infer({"baseline": [1.]*20, "delta5": [1.]*21,
               "drag_baseline": [0.]*20, "drag_delta5": [0.]*20})
