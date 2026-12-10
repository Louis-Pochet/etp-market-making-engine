"""Regression tests for final quoting optimization."""
import pytest
from src.Research.Optimal_Quoting_Study import (
    BASELINE, SPREADS, SKEWS, objective, paired_ci, study,
)

def test_objective_penalizes_variance():
    assert objective([10., 10.], .01) == pytest.approx(10.)
    assert objective([0., 20.], .01) < 10.

def test_paired_bootstrap_preserves_common_shocks():
    assert paired_ci([3., 4., 5.], [1., 2., 3.], 100) == pytest.approx((2., 2.))

def test_end_to_end_optimization_on_untouched_holdout():
    r = study(n_train=2, n_test=2, events=2, bootstrap=100)
    assert r["selected"][0] in SPREADS
    assert r["selected"][1] in SKEWS
    assert r["baseline_params"] == BASELINE
    assert len(r["grid"]) == len(SPREADS)*len(SKEWS)
    assert r["n_test"] == 2
    assert len(r["mean_pnl_ci95"]) == 2
