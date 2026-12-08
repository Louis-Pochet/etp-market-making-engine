"""Integrated client-flow partial-fill accounting and regression checks."""
import pytest
from src.Research.Client_Flow_MonteCarlo import Request,simulate,requests


def one(q=3000,side="BUY"):
    return (Request(100.,side,q,.055),)


def test_partial_inventory_limit():
    r=simulate(one(),partial_fills=True,max_client_inventory=1000)
    assert r["accepted"]==1
    assert r["partial_count"]==1
    assert r["filled_quantity"]==1000
    assert r["rows"][0]["status"]=="PARTIAL"
    assert r["rows"][0]["unfilled"]==2000


def test_full_fill():
    r=simulate(one(),partial_fills=True)
    assert r["filled_quantity"]==3000
    assert r["partial_count"]==0


def test_rejected_unhedgeable():
    r=simulate(one(),partial_fills=True,hedge_depth=0,
               limits=(.01,.001,.001))
    assert r["accepted"]==0
    assert r["risk_declines"]==1
    assert r["pnl"]==pytest.approx(0)


def test_price_reject_precedes_risk():
    r=simulate((Request(100,"BUY",3000,-1),),partial_fills=True,
               max_client_inventory=0)
    assert r["price_declines"]==1 and r["risk_declines"]==0


def test_sell_partial():
    r=simulate(one(side="SELL"),partial_fills=True,max_client_inventory=1000)
    assert r["filled_quantity"]==1000
    assert r["final"]["positions"]["CLIENT_CALL_105"]==1000


def test_accounting_with_time():
    r=simulate(requests(n=8),partial_fills=True,elapsed_years=1/252,
               max_client_inventory=1000)
    assert r["pnl"]==pytest.approx(
        r["spot_pnl"]+r["theta_pnl"]+r["funding_pnl"]+
        r["client_edge"]-r["hedge_drag"])


def test_quantity_reconciliation():
    r=simulate(requests(n=8),partial_fills=True,max_client_inventory=1000)
    assert r["filled_quantity"]==sum(x["filled"] for x in r["rows"])
    assert r["requested_quantity"]==sum(x["requested"] for x in r["rows"])
    assert all(x["requested"]==x["filled"]+x["unfilled"] for x in r["rows"])


def test_default_backward_compatible():
    f=requests(n=5)
    assert simulate(f)==simulate(f,partial_fills=False)


def test_deterministic_partial():
    f=requests(n=5)
    assert simulate(f,partial_fills=True)==simulate(f,partial_fills=True)


def test_invalid_lot():
    with pytest.raises(ValueError):
        simulate(one(),partial_fills=True,client_lot_size=0)


def test_invalid_inventory():
    with pytest.raises(ValueError):
        simulate(one(),partial_fills=True,max_client_inventory=-1)


def test_invalid_flag():
    with pytest.raises(ValueError):
        simulate(one(),partial_fills=1)
