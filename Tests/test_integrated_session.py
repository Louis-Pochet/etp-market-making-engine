"""Integrated session: risk, event flow, cash/MTM and P&L reconciliation."""
import pytest
from src.Desk.Integrated_Session import Event,run_session


def test_default_session_reconciles():
    r=run_session()
    assert len(r["rows"])==8
    assert r["final"]["pnl"]==pytest.approx(
        r["market_pnl"]+r["client_margin"]-r["hedge_cost"])
    assert r["final"]["pnl"]==pytest.approx(
        r["final"]["cash"]+r["final"]["mtm"])


def test_one_buy_client_margin():
    r=run_session((Event(100,"BUY",100),),limits=(1000,20,200))
    assert r["client_margin"]==pytest.approx(2)
    assert r["market_pnl"]==pytest.approx(0)
    assert r["hedge_events"]==0


def test_sell_client_margin():
    r=run_session((Event(100,"SELL",100),),limits=(1000,20,200))
    assert r["client_margin"]==pytest.approx(2)


def test_opposing_flow_nets_inventory():
    r=run_session((Event(100,"BUY",100),Event(100,"SELL",100)),
                  limits=(1000,20,200))
    assert r["final"]["positions"]["CLIENT_CALL_105"]==0
    assert r["final"]["pnl"]==pytest.approx(4)


def test_blocked_hedge_retains_client_trade_and_alerts():
    r=run_session((Event(100,"BUY",5000),),
                  limits=(0.00001,0.00001,0.00001))
    assert r["rows"][0]["decision"]=="blocked"
    assert r["risk_alerts"]==1
    assert r["final"]["positions"]["CLIENT_CALL_105"]==-5000
    assert r["hedge_events"]==0


def test_hedge_fill_reconciles():
    r=run_session((Event(100,"BUY",5000),),limits=(25,2,40))
    assert r["hedge_events"]==1
    assert r["risk_alerts"]==0
    assert r["hedge_cost"]>0
    assert len(r["blotter"])>1


def test_deterministic_replay():
    assert run_session()==run_session()


@pytest.mark.parametrize("events",[
    (), (Event(-1,"BUY",10),),(Event(100,"BUY",0),),
    (Event(100,"UNKNOWN",1),),(Event(100,"BUY",True),)])
def test_bad_events(events):
    with pytest.raises(ValueError):
        run_session(events)


def test_bad_spread():
    with pytest.raises(ValueError):
        run_session(client_half_spread=-1)
