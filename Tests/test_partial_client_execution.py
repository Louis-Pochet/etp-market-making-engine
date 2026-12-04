import pytest
from src.Desk.Execution_Comparison import make_desk
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Partial_Client_Execution import execute_partial


def setup(cap=100000):
    d=make_desk()
    d.max_client_inventory=cap
    p=theoretical_price(d.instruments[d.client])+.02
    return d,p


def test_partial_inventory_limit():
    d,p=setup(1000)
    r=execute_partial(d,"BUY",3000,p)
    assert r["status"]=="PARTIAL"
    assert r["filled"]==1000
    assert r["unfilled"]==2000
    assert d.positions[d.client]==-1000


def test_unhedgeable_atomic_rejection():
    d,p=setup()
    before=d.snapshot()
    r=execute_partial(d,"BUY",3000,p,limits=(.01,.001,.001),hedge_depth=0)
    assert r["status"]=="REJECTED"
    assert r["filled"]==0
    assert d.snapshot()==before
    assert d.blotter==[]


def test_full_fill():
    d,p=setup()
    r=execute_partial(d,"BUY",1000,p)
    assert r["status"]=="FILLED"
    assert r["filled"]==1000


def test_accounting():
    d,p=setup(1000)
    r=execute_partial(d,"BUY",3000,p)
    assert r["pnl_change"]==pytest.approx(d.cash+d.snapshot()["mtm"])


def test_posttrade_risk_limits():
    d,p=setup(1000)
    execute_partial(d,"BUY",3000,p)
    assert all(abs(x)<=lim+1e-8 for x,lim in zip(d.risk(),(25,2,40)))


def test_inventory_rejection_no_mutation():
    d,p=setup(0)
    before=d.snapshot()
    r=execute_partial(d,"BUY",1000,p)
    assert r["status"]=="REJECTED"
    assert d.snapshot()==before


def test_sell_side():
    d,p=setup(1000)
    r=execute_partial(d,"SELL",1000,p)
    assert r["status"]=="FILLED"
    assert d.positions[d.client]==1000


@pytest.mark.parametrize("kwargs",[
    {"requested":0},{"requested":True},{"requested":125},
    {"requested":1000,"lot_size":0},
    {"requested":1000,"hedge_depth":-1},
    {"requested":1000,"limits":(0,2,40)},
    {"requested":1000,"price":-1},
    {"requested":1000,"side":"HOLD"},
])
def test_bad_inputs(kwargs):
    d,p=setup()
    args={"side":"BUY","requested":1000,"price":p}
    args.update(kwargs)
    with pytest.raises(ValueError):
        execute_partial(d,**args)
