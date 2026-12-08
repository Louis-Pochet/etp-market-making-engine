import pytest
from src.Research.Desk_Stress_Test import (
    SCENARIOS,POLICIES,stress_flow,run_stress,compare)


def test_one_sided_flow():
    f=stress_flow("one_sided_buy",4)
    assert len(f)==4
    assert all(r.side=="BUY" for r in f)


def test_gap_occurs_midway():
    f=stress_flow("down_gap",6)
    assert f[2].spot==100
    assert f[3].spot==88


def test_thin_liquidity_oscillates():
    f=stress_flow("thin_liquidity",4)
    assert f[0].spot!=f[1].spot


def test_stress_reproducible():
    assert run_stress("one_sided_buy","fixed",n=3)==run_stress(
        "one_sided_buy","fixed",n=3)


def test_compare_nine_results():
    r=compare(n=2)
    assert len(r)==len(SCENARIOS)*len(POLICIES)


def test_stress_reconciles():
    r=run_stress("down_gap","inventory",n=4)
    a=r["attribution"]
    assert r["pnl"]==pytest.approx(
        a["spot_pnl"]+a["theta_pnl"]+a["funding_pnl"]+
        a["client_edge"]-a["hedge_drag"])


def test_counts_sum_to_events():
    r=run_stress("thin_liquidity","fixed",n=4)
    assert r["accepted"]+r["risk_declines"]+r["price_declines"]==4


def test_nonnegative_drawdown():
    r=run_stress("one_sided_buy","fixed",n=4)
    assert r["max_drawdown"]>=0


def test_breach_count_range():
    r=run_stress("down_gap","fixed",n=4)
    assert 0<=r["end_event_breaches"]<=4


def test_bad_scenario():
    with pytest.raises(ValueError):
        stress_flow("unknown")


def test_bad_policy():
    with pytest.raises(ValueError):
        run_stress("down_gap","unknown")


def test_bad_n():
    with pytest.raises(ValueError):
        stress_flow("down_gap",0)


def test_bad_depth():
    with pytest.raises(ValueError):
        run_stress("thin_liquidity","fixed",hedge_depth=-1)


def test_bad_limits():
    with pytest.raises(ValueError):
        run_stress("thin_liquidity","fixed",limits=(0,2,40))
