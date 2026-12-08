"""Checks for desk pre-trade risk and hedge recommendation."""
import sys
from pathlib import Path
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"Risk"))
from Desk_Hedge_Monitor import Instrument,exposures,propose_hedge


def instruments():
    stock=Instrument("STOCK","stock",100)
    a=Instrument("ATM","call",100,100,0.5,0.3,multiplier=100)
    b=Instrument("OTM","call",100,110,0.25,0.3,multiplier=100)
    client=Instrument("WARRANT","call",100,105,0.5,0.3,multiplier=0.1)
    return stock,a,b,client


def test_stock_has_only_delta():
    stock,*_=instruments()
    assert stock.risk()==(1,0,0)


def test_short_call_has_negative_greeks():
    _,_,_,client=instruments()
    d,g,v=exposures([(client,-1000)])
    assert d<0 and g<0 and v<0


def test_zero_positions_no_trades():
    stock,a,b,_=instruments()
    r=propose_hedge([], (a,b),stock)
    assert all(q==0 for _,q in r["trades"])
    assert r["before"]==(0,0,0)
    assert r["after"]==(0,0,0)


def test_hedge_improves_weighted_risk_without_cost_penalty():
    stock,a,b,client=instruments()
    r=propose_hedge([(client,-5000)],(a,b),stock,cost_weight=0)
    before=sum((x/l)**2 for x,l in zip(r["before"],r["limits"]))
    after=sum((x/l)**2 for x,l in zip(r["after"],r["limits"]))
    assert after<=before+1e-12


def test_residual_reconciles_with_trades():
    stock,a,b,client=instruments()
    positions=[(client,-5000)]
    r=propose_hedge(positions,(a,b),stock)
    trades=list(zip((a,b,stock),(q for _,q in r["trades"])))
    expected=exposures(positions+trades)
    assert r["after"]==pytest.approx(expected)


def test_delta_hedge_only_when_option_lots_disabled():
    stock,a,b,client=instruments()
    r=propose_hedge([(client,-1000)],(a,b),stock,max_option_lots=0)
    assert r["trades"][0][1]==r["trades"][1][1]==0
    assert abs(r["after"][0])<=0.5


@pytest.mark.parametrize("kwargs",[
    {"limits":(0,1,1)},{"max_option_lots":-1},{"max_stock_shares":-1},
    {"stock_cost":-1},{"cost_weight":-1},
])
def test_bad_inputs(kwargs):
    stock,a,b,client=instruments()
    with pytest.raises(ValueError):
        propose_hedge([(client,-500)],(a,b),stock,**kwargs)


def test_invalid_option():
    with pytest.raises(ValueError):
        Instrument("BAD","call",100,0,0.5,0.3)
