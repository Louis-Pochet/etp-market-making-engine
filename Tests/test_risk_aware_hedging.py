"""Hard-limit and execution-cost policy regression tests."""
import pytest
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Risk_Aware_Hedging import assess


def desk_with_client():
    d=make_desk()
    d.client_trade("BUY",5000,theoretical_price(d.instruments[d.client])+0.02)
    return d


def test_loose_limits_choose_hold():
    d=desk_with_client()
    result=assess(d,limits=(1000,20,200))
    assert result["strategy"]=="hold"
    assert result["estimated_cost"]==0


def test_tighter_limits_select_feasible_candidate():
    d=desk_with_client()
    r=assess(d,limits=(25,2,40))
    assert r["status"]=="approved_candidate"
    assert all(abs(x)<=lim for x,lim in zip(r["after"],r["limits"]))


def test_infeasible_limits_block():
    d=desk_with_client()
    r=assess(d,limits=(0.00001,0.00001,0.00001))
    assert r["status"]=="blocked"
    assert r["proposal"] is None


def test_assess_does_not_mutate_desk():
    d=desk_with_client()
    before=d.snapshot()
    assess(d,limits=(25,2,40))
    assert d.snapshot()==before


def test_liquidity_block():
    d=desk_with_client()
    market=synthetic_market(d,depth=0)
    r=assess(d,limits=(25,2,40),market=market)
    assert r["status"]=="blocked"


def test_repeated_decisions_deterministic():
    d=desk_with_client()
    assert assess(d,limits=(25,2,40))==assess(d,limits=(25,2,40))


@pytest.mark.parametrize("limits",[(0,1,1),(1,-1,1),(1,1,float("nan"))])
def test_invalid_limits(limits):
    with pytest.raises(ValueError,match="limits"):
        assess(desk_with_client(),limits=limits)


def test_invalid_cost():
    with pytest.raises(ValueError,match="costs"):
        assess(desk_with_client(),risk_weight=-1)


def test_after_hedge_risk_matches_execution():
    d=desk_with_client()
    r=assess(d,limits=(25,2,40))
    d.approve_hedge_with_market(r["proposal"],synthetic_market(d))
    assert d.risk()==pytest.approx(r["after"])
