"""Regression checks for final economic audit."""
import pytest
from src.Research.Final_Economic_Audit import audit


@pytest.fixture(scope="module")
def result():
    return audit(n_scenarios=3,n_events=4,seed=3000)


def test_paired_path_count(result):
    assert result["scenarios"]==3
    assert all(len(s["runs"])==3 for s in result["summaries"].values())


def test_corrective_hedging_enabled(result):
    assert result["auto_rehedge"] is True


def test_positive_rate_bounds(result):
    assert all(0<=s["positive_rate"]<=1 for s in result["summaries"].values())


def test_paired_differences_reconcile(result):
    base=result["summaries"]["fixed"]["runs"]
    for policy in ("inventory","inventory_risk"):
        other=result["summaries"][policy]["runs"]
        expected=sum(a["pnl"]-b["pnl"] for a,b in zip(other,base))/len(base)
        assert result["paired_vs_fixed"][policy]["mean_difference"]==pytest.approx(expected)


def test_risk_breaches_visible(result):
    for summary in result["summaries"].values():
        assert summary["mean_end_risk_breaches"]>=0
        assert ("Unresolved" in summary["risk_warning"]) == (summary["mean_end_risk_breaches"]>0)


def test_invalid_auto_rehedge():
    from src.Research.Inventory_MonteCarlo import evaluate
    with pytest.raises(ValueError):
        evaluate(n_scenarios=2,n_events=1,auto_rehedge="yes")
