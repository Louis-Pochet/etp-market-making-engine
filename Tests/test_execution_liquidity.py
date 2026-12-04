"""Execution liquidity tests: bid/ask, impact, atomic rejects, P&L."""
import pytest
from src.Desk.Execution_Liquidity import Liquidity,preflight
from src.Desk.Trading_Desk import TradingDesk,theoretical_price
from src.Risk.Desk_Hedge_Monitor import Instrument


def desk():
    s=100
    return TradingDesk(
        Instrument("W","call",s,105,0.5,0.32,multiplier=0.1),
        (Instrument("A","call",s,100,0.5,0.32,multiplier=100),
         Instrument("B","call",s,110,0.25,0.32,multiplier=100)),
        Instrument("S","stock",s))


def market(d,half_spread=0.02,depth=5000,impact=0):
    return {sym:Liquidity(max(0,theoretical_price(inst)-half_spread),
                          theoretical_price(inst)+half_spread,depth,depth,impact)
            for sym,inst in d.instruments.items() if sym!="W"}


def test_buy_ask_sell_bid():
    m={"A":Liquidity(9,11,10,10)}
    assert preflight((("A",2),),m)[0][2]==11
    assert preflight((("A",-2),),m)[0][2]==9


def test_impact_adverse_both_sides():
    m={"A":Liquidity(99,101,10,10,10)}
    buy=preflight((("A",3),),m)[0][2]
    sell=preflight((("A",-3),),m)[0][2]
    assert buy>101 and sell<99


def test_insufficient_depth_rejects_all_without_book_changes():
    d=desk()
    d.client_trade("BUY",5000,theoretical_price(d.instruments["W"])+0.02)
    p=d.propose()
    m=market(d,depth=1)
    original=d.snapshot()
    with pytest.raises(ValueError,match="Insufficient liquidity"):
        d.approve_hedge_with_market(p,m)
    assert d.snapshot()==original


def test_market_hedge_pnl_is_spread_plus_fees():
    d=desk()
    fair=theoretical_price(d.instruments["W"])
    d.client_trade("BUY",5000,fair+0.02)
    p=d.propose()
    m=market(d)
    s=d.approve_hedge_with_market(p,m,option_fee=1,stock_fee_per_share=0.02)
    expected_cost=sum(abs(q)*0.02 for _,q in p["trades"] if q)
    assert s["pnl"]==pytest.approx(100-s["fees"]-expected_cost)
    assert s["pnl"]==pytest.approx(s["cash"]+s["mtm"])
    assert s["risk"]==pytest.approx(p["after"])


def test_quote_absent_rejects_atomically():
    d=desk()
    d.client_trade("BUY",5000,1)
    p=d.propose()
    before=d.snapshot()
    with pytest.raises(ValueError,match="Missing market quote"):
        d.approve_hedge_with_market(p,{})
    assert d.snapshot()==before


def test_stale_proposal_rejected():
    d=desk()
    d.client_trade("BUY",5000,1)
    p=d.propose()
    d.client_trade("SELL",1,1)
    before=d.snapshot()
    with pytest.raises(ValueError,match="Stale"):
        d.approve_hedge_with_market(p,market(d))
    assert d.snapshot()==before


def test_market_impact_increases_cost():
    d1=desk()
    d2=desk()
    for d in (d1,d2):
        d.client_trade("BUY",5000,theoretical_price(d.instruments["W"])+0.02)
    p1,p2=d1.propose(),d2.propose()
    s1=d1.approve_hedge_with_market(p1,market(d1,impact=0))
    s2=d2.approve_hedge_with_market(p2,market(d2,impact=1))
    assert s2["pnl"]<s1["pnl"]


@pytest.mark.parametrize("quote",[
    (11,10,10,10,0),(1,2,-1,10,0),(1,2,10,10,-1),
])
def test_bad_liquidity(quote):
    with pytest.raises(ValueError):
        Liquidity(*quote)


def test_fee_validation():
    with pytest.raises(ValueError):
        preflight((("A",1),),{"A":Liquidity(1,2,10,10)},{"A":-1})
