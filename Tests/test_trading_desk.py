"""End-to-end tests for simulated desk trade, hedge approval and P&L."""
import pytest
from src.Desk.Trading_Desk import TradingDesk, theoretical_price
from src.Risk.Desk_Hedge_Monitor import Instrument


def desk():
    s=100
    client=Instrument("W","call",s,105,0.5,0.32,multiplier=0.1)
    a=Instrument("A","call",s,100,0.5,0.32,multiplier=100)
    b=Instrument("B","call",s,110,0.25,0.32,multiplier=100)
    stock=Instrument("S","stock",s)
    return TradingDesk(client,(a,b),stock)


def test_empty_desk_zero_pnl():
    d=desk()
    s=d.snapshot()
    assert s["pnl"]==0 and s["risk"]==(0,0,0)


def test_client_buy_receives_ask_and_books_short():
    d=desk()
    fair=theoretical_price(d.instruments["W"])
    s=d.client_trade("BUY",5000,fair+0.02)
    assert s["positions"]["W"]==-5000
    assert s["cash"]==pytest.approx(5000*(fair+0.02))
    assert s["pnl"]==pytest.approx(100)


def test_client_sell_books_long():
    d=desk()
    fair=theoretical_price(d.instruments["W"])
    s=d.client_trade("SELL",100,fair-0.01)
    assert s["positions"]["W"]==100
    assert s["pnl"]==pytest.approx(1)


def test_proposal_and_rejection_are_non_mutating():
    d=desk()
    d.client_trade("BUY",5000,2)
    original=d.snapshot()
    p=d.propose()
    assert d.snapshot()==original
    assert d.reject_hedge(p)==original


def test_approval_reconciles_cash_mtm_fees_and_risk():
    d=desk()
    fair=theoretical_price(d.instruments["W"])
    d.client_trade("BUY",5000,fair+0.02)
    p=d.propose()
    s=d.approve_hedge(p)
    assert s["pnl"]==pytest.approx(s["cash"]+s["mtm"])
    assert s["pnl"]==pytest.approx(100-s["fees"])
    assert s["risk"]==pytest.approx(p["after"])
    assert s["fills"]==1+sum(q!=0 for _,q in p["trades"])


def test_stale_proposal_rejected_without_fills():
    d=desk()
    d.client_trade("BUY",100,2)
    p=d.propose()
    d.client_trade("SELL",1,2)
    before=d.snapshot()
    with pytest.raises(ValueError,match="Stale"):
        d.approve_hedge(p)
    assert d.snapshot()==before


def test_tampered_proposal_rejected_without_fills():
    d=desk()
    d.client_trade("BUY",5000,2)
    p=d.propose()
    p["trades"]=(("A",0),("B",0),("S",0))
    before=d.snapshot()
    with pytest.raises(ValueError,match="residual mismatch"):
        d.approve_hedge(p)
    assert d.snapshot()==before


def test_inventory_limit_rejection_is_atomic():
    d=desk()
    d.max_client_inventory=100
    with pytest.raises(ValueError,match="limit"):
        d.client_trade("BUY",101,2)
    assert d.snapshot()["fills"]==0


def test_bad_order_is_atomic():
    d=desk()
    with pytest.raises(ValueError):
        d.client_trade("BUY",10,float("nan"))
    assert d.snapshot()["fills"]==0


def test_duplicate_symbols_rejected():
    x=Instrument("X","stock",100)
    with pytest.raises(ValueError,match="unique"):
        TradingDesk(x,(x,x),x)
