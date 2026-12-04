import pytest
from src.Research.Inventory_Recycling_Session import make_flow,run,compare


def test_flow_alternates_blocks():
    f=make_flow(8)
    assert [x.side for x in f]==["BUY","BUY","SELL","SELL"]*2


def test_invalid_n():
    with pytest.raises(ValueError):
        make_flow(0)


def test_invalid_qty():
    with pytest.raises(ValueError):
        make_flow(quantity=101)


def test_bad_policy():
    with pytest.raises(ValueError):
        run("invalid")


def test_bad_cap():
    with pytest.raises(ValueError):
        run(inventory_cap=-1)


def test_inventory_never_exceeds_cap():
    r=run(n=8)
    assert all(abs(e["inventory_after"])<=1000 for e in r["events"])


def test_inventory_recycled():
    r=run(n=8)
    assert r["freed_inventory"]>0


def test_quantity_reconciliation():
    r=run(n=8)
    assert r["filled"]==sum(e["filled"] for e in r["events"])
    assert r["requested"]==sum(e["requested"] for e in r["events"])


def test_pnl_reconciles():
    r=run(n=8)
    a=r["attribution"]
    assert r["pnl"]==pytest.approx(
        a["spot_pnl"]+a["theta_pnl"]+a["funding_pnl"]+
        a["client_edge"]-a["hedge_drag"])


def test_compare_three_policies():
    assert len(compare(n=4))==3


def test_reproducibility():
    assert run(n=4)==run(n=4)


def test_zero_inventory_cap_rejects():
    r=run(n=4,inventory_cap=0)
    assert r["filled"]==0 and r["risk_rejects"]==4


def test_cross_zero_counts_closed_inventory():
    r=run(n=8)
    # Each reversal closes 1,000 existing warrants before opening the other side.
    assert r["freed_inventory"]==3000
    assert r["events"][2]["inventory_before"]==-1000
    assert r["events"][2]["inventory_after"]==1000
