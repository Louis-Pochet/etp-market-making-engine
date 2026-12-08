"""Holdout validation and protection against accidentally reusing exploratory seeds."""
import pytest
from src.Research.Independent_Holdout import holdout


@pytest.fixture(scope="module")
def result():
    return holdout(n_scenarios=3,n_events=4,seed=12026)


def test_disjoint_seed_required():
    with pytest.raises(ValueError):
        holdout(n_scenarios=2,n_events=2,seed=2026)


def test_seed_boolean_rejected():
    with pytest.raises(ValueError):
        holdout(n_scenarios=2,n_events=2,seed=True)


def test_holdout_has_three_policies(result):
    assert set(result["stats"])=={"fixed","inventory","inventory_risk"}


def test_mean_inside_ci(result):
    for x in result["stats"].values():
        lo,hi=x["mean_ci95"]
        assert lo<=x["mean_pnl"]<=hi


def test_risk_counters_nonnegative(result):
    for x in result["stats"].values():
        assert x["total_end_risk_breaches"]>=0
        assert x["total_blocked_rehedges"]>=0


def test_holdout_reproducible(result):
    again=holdout(n_scenarios=3,n_events=4,seed=12026)
    assert again["stats"]==result["stats"]
