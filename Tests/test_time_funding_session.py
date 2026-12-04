from math import exp
import pytest
from src.Desk.Time_Funding_Session import advance
from src.Desk.Execution_Comparison import make_desk
from src.Desk.Trading_Desk import theoretical_price


def test_empty_desk_no_pnl():
    d=make_desk()
    r=advance(d,100,1/252)
    assert r["interest"]==0 and r["pnl_change"]==0


def test_positive_cash_lending():
    d=make_desk()
    d.client_trade("BUY",100,theoretical_price(d.instruments[d.client]))
    initial=d.cash
    r=advance(d,100,1/252)
    assert r["interest"]==pytest.approx(initial*(exp(.02/252)-1))


def test_negative_cash_borrowing():
    d=make_desk()
    d.client_trade("SELL",100,theoretical_price(d.instruments[d.client]))
    initial=d.cash
    r=advance(d,100,1/252)
    assert r["interest"]==pytest.approx(initial*(exp(.06/252)-1))


def test_zero_time_no_change():
    d=make_desk()
    d.client_trade("BUY",100,theoretical_price(d.instruments[d.client]))
    r=advance(d,100,0)
    assert r["pnl_change"]==pytest.approx(0)


def test_theta_changes_mark_with_time():
    d=make_desk()
    d.client_trade("BUY",100,theoretical_price(d.instruments[d.client]))
    r=advance(d,100,1/252)
    assert r["mark_pnl"]!=0


def test_reconciliation():
    d=make_desk()
    d.client_trade("BUY",100,theoretical_price(d.instruments[d.client]))
    r=advance(d,101,1/252)
    assert r["pnl_change"]==pytest.approx(r["interest"]+r["mark_pnl"])
    assert r["after"]["pnl"]==pytest.approx(
        r["after"]["cash"]+r["after"]["mtm"])


def test_funding_does_not_add_fill():
    d=make_desk()
    before=d.snapshot()["fills"]
    advance(d,100,1/252)
    assert d.snapshot()["fills"]==before


def test_stale_hedge_after_funding():
    d=make_desk()
    p=d.propose()
    advance(d,100,1/252)
    with pytest.raises(ValueError,match="Stale"):
        d.approve_hedge(p)


@pytest.mark.parametrize("kwargs",[
    {"spot":0,"elapsed_years":.01},
    {"spot":100,"elapsed_years":-1},
    {"spot":100,"elapsed_years":.01,"borrow_rate":.01,"lend_rate":.02},
    {"spot":100,"elapsed_years":.01,"lend_rate":-1},
    {"spot":100,"elapsed_years":.26},
])
def test_invalid_inputs_atomic(kwargs):
    d=make_desk()
    before=d.snapshot()
    with pytest.raises(ValueError):
        advance(d,**kwargs)
    assert d.snapshot()==before
