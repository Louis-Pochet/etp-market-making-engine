"""Smoke and consistency checks for predeclared economic sensitivity."""
import pytest
from src.Research.Economic_Sensitivity import CASES,sensitivity


@pytest.fixture(scope="module")
def result():
    return sensitivity(n_scenarios=2,n_events=3,seed=22026)


def test_five_predeclared_cases(result):
    assert set(result["cases"])=={case[0] for case in CASES}
    assert len(CASES)==5


def test_observation_count(result):
    assert all(len(x["observations"])==2 for x in result["cases"].values())


def test_rates_and_counters(result):
    for x in result["cases"].values():
        assert 0<=x["positive_rate"]<=1
        assert 0<=x["mean_fill_rate"]<=1
        assert x["blocked_hedges"]>=0
        assert x["end_risk_breaches"]>=0


def test_seed_block():
    with pytest.raises(ValueError):
        sensitivity(n_scenarios=2,n_events=2,seed=2026)


def test_invalid_scenario_count():
    with pytest.raises(ValueError):
        sensitivity(n_scenarios=1,n_events=2)


def test_reproducibility(result):
    again=sensitivity(n_scenarios=2,n_events=3,seed=22026)
    assert again==result
