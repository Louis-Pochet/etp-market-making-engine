"""Smoke and inference checks for the final inventory-skew experiment."""
import pytest
from src.Research.Inventory_Skew_Study import bootstrap_difference, study

def test_paired_bootstrap_zero_for_identical_sessions():
    assert bootstrap_difference([1., 2., 3.], [1., 2., 3.], 100) == (0., 0.)

def test_paired_bootstrap_detects_constant_improvement():
    lo, hi = bootstrap_difference([3., 4., 5.], [1., 2., 3.], 100)
    assert lo == pytest.approx(2.)
    assert hi == pytest.approx(2.)

def test_small_end_to_end_study():
    result = study(train_n=2, test_n=2, events=2, bootstrap=100)
    assert all(v["selected"] in (0., .0000005, .000001, .000002, .000004)
               for v in result["scenarios"].values())
    assert result["test_n"] == 2
    assert all(v["baseline"]["fill_rate"] >= 0
               for v in result["scenarios"].values())
    assert all("ci95" in v["paired"]["pnl"]
               for v in result["scenarios"].values())
