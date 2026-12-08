"""Constrained optimizer: hard limits, liquidity and executable fills."""
import pytest
from src.Desk.Constrained_Hedge_Optimizer import optimize
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price


def desk():
    d=make_desk()
    d.client_trade("BUY",5000,theoretical_price(d.instruments[d.client])+0.02)
    return d


def test_loose_limits_allow_no_trade():
    d=desk()
    r=optimize(d,limits=(1000,20,200))
    assert r["status"]=="approved_candidate"
    assert all(q==0 for _,q in r["proposal"]["trades"])


def test_tight_limits_feasible():
    r=optimize(desk(),limits=(25,2,40))
    assert r["status"]=="approved_candidate"
    assert all(abs(x)<=lim for x,lim in zip(r["after"],r["limits"]))


def test_infeasible_blocks():
    r=optimize(desk(),limits=(0.00001,0.00001,0.00001))
    assert r["status"]=="blocked"


def test_no_mutation_before_approval():
    d=desk()
    before=d.snapshot()
    optimize(d,limits=(25,2,40))
    assert d.snapshot()==before


def test_no_depth_blocks():
    d=desk()
    r=optimize(d,limits=(25,2,40),market=synthetic_market(d,depth=0))
    assert r["status"]=="blocked"


def test_filled_risk_matches_proposal():
    d=desk()
    r=optimize(d,limits=(25,2,40))
    d.approve_hedge_with_market(r["proposal"],synthetic_market(d))
    assert d.risk()==pytest.approx(r["after"])


def test_deterministic():
    d=desk()
    assert optimize(d,limits=(25,2,40))==optimize(d,limits=(25,2,40))


def test_zero_search_bounds_block_when_risk_tight():
    assert optimize(desk(),limits=(25,2,40),
                    max_option_lots=0,max_stock_shares=0)["status"]=="blocked"


@pytest.mark.parametrize("kwargs",[
    {"limits":(0,2,3)},{"max_option_lots":-1},
    {"max_stock_shares":-1},{"risk_weight":-1},
    {"option_fee":-1},{"stock_fee_per_share":-1}])
def test_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        optimize(desk(),**kwargs)
