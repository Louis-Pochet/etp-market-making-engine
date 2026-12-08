"""Regression tests for soft-Delta hedging comparison."""
import pytest
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Delta_Rehedge_Comparison import compare


def test_default_policy_unchanged_when_trigger_is_none():
    flow=requests(seed=6,n=4)
    options=dict(partial_fills=True,max_client_inventory=1000,
                 elapsed_years=1/252,auto_rehedge=True)
    assert simulate(flow,**options)==simulate(
        flow,rehedge_delta_trigger=None,**options)


def test_soft_trigger_reconciles_and_respects_end_of_event_limits():
    flow=requests(seed=7,n=8)
    result=simulate(flow,partial_fills=True,max_client_inventory=1000,
                    elapsed_years=1/252,auto_rehedge=True,
                    rehedge_delta_trigger=5.)
    assert result["pnl"]==pytest.approx(
        result["spot_pnl"]+result["theta_pnl"]+result["funding_pnl"]
        +result["client_edge"]-result["hedge_drag"])
    for row in result["rows"]:
        if not row["risk_off"]:
            assert all(abs(v)<=lim+1e-7 for v,lim in zip(row["risk"],(25,2,40)))


def test_paired_comparison_is_reproducible():
    a=compare(n_scenarios=2,n_events=3,seed=5)
    b=compare(n_scenarios=2,n_events=3,seed=5)
    assert a==b
    for name in ("soft_delta_15","soft_delta_5"):
        assert a["paired"][name]["ci95"][0]<=a["paired"][name]["mean_difference"]<=a["paired"][name]["ci95"][1]


def test_invalid_soft_trigger_is_rejected():
    with pytest.raises(ValueError,match="Delta trigger"):
        simulate(requests(n=1),rehedge_delta_trigger=-1)


def test_invalid_risk_weight_is_rejected():
    with pytest.raises(ValueError,match="risk weight"):
        simulate(requests(n=1),rehedge_risk_weight=-1)
