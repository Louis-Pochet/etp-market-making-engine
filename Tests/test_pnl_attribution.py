"""Regression tests for exact spot-first mark-to-market P&L attribution."""
import pytest
from src.Desk.Execution_Comparison import make_desk
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Time_Funding_Session import advance
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Funded_Client_Flow import compare


def test_spot_theta_reconcile():
    d=make_desk()
    d.client_trade("BUY",200,theoretical_price(d.instruments[d.client]))
    x=advance(d,103,1/252)
    assert x["spot_pnl"]+x["theta_pnl"]==pytest.approx(x["mark_pnl"])
    assert x["pnl_change"]==pytest.approx(
        x["spot_pnl"]+x["theta_pnl"]+x["interest"])


def test_pure_theta_at_constant_spot():
    d=make_desk()
    d.client_trade("BUY",200,theoretical_price(d.instruments[d.client]))
    x=advance(d,100,1/252)
    assert x["spot_pnl"]==pytest.approx(0,abs=1e-10)
    assert x["theta_pnl"]!=0


def test_pure_spot_without_time():
    d=make_desk()
    d.client_trade("BUY",200,theoretical_price(d.instruments[d.client]))
    x=advance(d,102,0)
    assert x["theta_pnl"]==pytest.approx(0,abs=1e-10)
    assert x["spot_pnl"]!=0


def test_no_positions_no_attribution():
    x=advance(make_desk(),101,1/252)
    assert x["spot_pnl"]==0 and x["theta_pnl"]==0


def test_client_flow_exact_attribution():
    r=simulate(requests(seed=2026,n=12),elapsed_years=1/252)
    assert r["market_pnl"]==pytest.approx(r["spot_pnl"]+r["theta_pnl"])
    assert r["pnl"]==pytest.approx(
        r["spot_pnl"]+r["theta_pnl"]+r["funding_pnl"]+
        r["client_edge"]-r["hedge_drag"])


def test_no_time_has_no_theta():
    r=simulate(requests(seed=2026,n=6))
    assert r["theta_pnl"]==0
    assert r["spot_pnl"]==pytest.approx(r["market_pnl"])


def test_policy_attribution_reconciles():
    r=compare(n_scenarios=2,n_events=4)
    for policy,a in r["attribution"].items():
        total=(a["spot_pnl"]+a["theta_pnl"]+a["funding_pnl"]+
               a["client_edge"]-a["hedge_drag"])
        assert total==pytest.approx(r["summary"][policy]["mean_pnl"])


def test_attribution_deterministic():
    a=compare(n_scenarios=2,n_events=4)
    b=compare(n_scenarios=2,n_events=4)
    assert a["attribution"]==b["attribution"]
