"""Inventory quoting and pre-trade acceptance regression tests."""
import pytest
from src.Desk.Risk_Gated_Session import client_quote,run_risk_gated_session
from src.Desk.Integrated_Session import Event
from src.Desk.Execution_Comparison import make_desk


def test_quote_initial():
    q=client_quote(make_desk())
    assert q["ask"]-q["bid"]==pytest.approx(.04)


def test_short_inventory_increases_quote():
    d=make_desk()
    original=client_quote(d)
    d.client_trade("BUY",1000,original["ask"])
    assert client_quote(d)["mid"]>original["mid"]


def test_long_inventory_decreases_quote():
    d=make_desk()
    original=client_quote(d)
    d.client_trade("SELL",1000,original["bid"])
    assert client_quote(d)["mid"]<original["mid"]


def test_zero_skew():
    d=make_desk()
    original=client_quote(d,inventory_skew=0)
    d.client_trade("BUY",1000,original["ask"])
    assert client_quote(d,inventory_skew=0)==original


def test_risk_gated_default_reconciles():
    r=run_risk_gated_session()
    assert len(r["rows"])==8
    assert r["final"]["pnl"]==pytest.approx(
        r["market_pnl"]+r["client_margin"]-r["hedge_cost"])
    assert r["final"]["pnl"]==pytest.approx(
        r["final"]["cash"]+r["final"]["mtm"])


def test_tight_limits_reject_without_booking():
    r=run_risk_gated_session((Event(100,"BUY",5000),),
                             limits=(.000001,.000001,.000001))
    assert r["rejected"]==1
    assert r["final"]["fills"]==0


def test_small_trade_accepted_without_hedge():
    r=run_risk_gated_session((Event(100,"BUY",10),))
    assert r["accepted"]==10
    assert r["rows"][0]["hedge_trades"]==0


def test_no_depth_can_accept_small_trade():
    r=run_risk_gated_session((Event(100,"BUY",10),),hedge_depth=0)
    assert r["accepted"]==10


def test_no_depth_rejects_large_trade():
    r=run_risk_gated_session((Event(100,"BUY",5000),),hedge_depth=0)
    assert r["accepted"]<5000


def test_deterministic():
    assert run_risk_gated_session()==run_risk_gated_session()


@pytest.mark.parametrize("events",[
    (), (Event(-1,"BUY",100),),(Event(100,"NO",100),),
    (Event(100,"BUY",0),)])
def test_bad_events(events):
    with pytest.raises(ValueError):
        run_risk_gated_session(events)


def test_bad_skew():
    with pytest.raises(ValueError):
        client_quote(make_desk(),inventory_skew=-1)
