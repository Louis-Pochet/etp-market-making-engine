"""Regression tests for hedge-style and threshold comparison."""
import pytest
from src.Desk.Hedge_Policy_Comparison import (
    run_policy,compare,stock_only_proposal)
from src.Desk.Execution_Comparison import make_desk


def test_delta_only_keeps_option_hedges_flat():
    r=run_policy((100,104,97,106,94,108,100),"delta_only",1)
    assert r["final"]["positions"]["HEDGE_CALL_100_6M"]==0
    assert r["final"]["positions"]["HEDGE_CALL_110_3M"]==0


def test_multi_greek_initial_hedge_reduces_gamma():
    d=run_policy((100,104),"delta_only",1e6)
    m=run_policy((100,104),"multi_greek",1e6)
    assert abs(m["initial"]["risk"][1])<abs(d["initial"]["risk"][1])


def test_higher_threshold_does_not_increase_delta_only_rehedges():
    spots=(100,104,97,106,94,108,100)
    low=run_policy(spots,"delta_only",1)
    high=run_policy(spots,"delta_only",1e6)
    assert low["rehedges"]>=high["rehedges"]
    assert high["rehedges"]==0


def test_policy_cash_mtm_and_pnl_attribution_reconcile():
    for run in compare().values():
        rows=run["rows"]
        assert all(r["pnl"]==pytest.approx(r["cash"]+r["mtm"]) for r in rows)
        changes=sum(r["market_pnl"]+r["execution_pnl"] for r in rows[1:])
        assert run["final"]["pnl"]-run["initial"]["pnl"]==pytest.approx(changes)


def test_stock_only_proposal_is_delta_neutral_within_half_share():
    d=make_desk()
    d.client_trade("BUY",5000,1)
    p=stock_only_proposal(d)
    assert abs(p["after"][0])<=0.5
    assert p["after"][1:]==p["before"][1:]


def test_zero_move_no_unnecessary_delta_only_rehedge():
    r=run_policy((100,100,100),"delta_only",1)
    assert r["rehedges"]==0


@pytest.mark.parametrize("style",["none","vega_only"])
def test_bad_style(style):
    with pytest.raises(ValueError,match="style"):
        run_policy((100,101),style)


@pytest.mark.parametrize("threshold",[-1,float("nan")])
def test_bad_threshold(threshold):
    with pytest.raises(ValueError,match="threshold"):
        run_policy((100,101),threshold=threshold)


def test_bad_spot():
    with pytest.raises(ValueError,match="spot"):
        run_policy((100,-1))


def test_depth_failure_is_not_partially_booked():
    with pytest.raises(ValueError,match="Insufficient liquidity"):
        run_policy((100,104),"multi_greek",1,depth=1)
