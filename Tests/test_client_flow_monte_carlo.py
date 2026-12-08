import pytest
from src.Research.Client_Flow_MonteCarlo import requests,simulate,compare,Request,quote_for
from src.Desk.Execution_Comparison import make_desk


def test_reproducible_requests():
    assert requests()==requests()


def test_paired_policies_share_flow():
    flow=requests(n=5)
    assert len(flow)==5
    assert all(x.quantity>0 for x in flow)


def test_quote_fixed_ignores_inventory():
    d=make_desk()
    before=quote_for(d,"fixed")
    d.client_trade("BUY",1000,before["ask"])
    assert quote_for(d,"fixed")==before


def test_inventory_quote_moves():
    d=make_desk()
    before=quote_for(d,"inventory")
    d.client_trade("BUY",1000,before["ask"])
    assert quote_for(d,"inventory")["ask"]>before["ask"]


@pytest.mark.parametrize("policy",["fixed","inventory","inventory_risk"])
def test_accounting(policy):
    r=simulate(requests(n=12),policy)
    assert r["pnl"]==pytest.approx(
        r["market_pnl"]+r["client_edge"]-r["hedge_drag"])
    assert r["accepted"]+r["price_declines"]+r["risk_declines"]==12


def test_unacceptable_buy_declined():
    r=simulate((Request(100,"BUY",100,-1),))
    assert r["accepted"]==0 and r["price_declines"]==1


def test_unacceptable_sell_declined():
    r=simulate((Request(100,"SELL",100,-1),))
    assert r["accepted"]==0 and r["price_declines"]==1


def test_risk_gate_blocks_without_hedge():
    r=simulate((Request(100,"BUY",5000,1),),
               limits=(.000001,.000001,.000001))
    assert r["risk_declines"]==1 and r["accepted"]==0


def test_comparison_deterministic():
    assert compare(2,5)==compare(2,5)


def test_bad_policy():
    with pytest.raises(ValueError):
        simulate(requests(n=1),"invalid")


def test_bad_flow():
    with pytest.raises(ValueError):
        simulate(())


def test_bad_scenario_count():
    with pytest.raises(ValueError):
        compare(1,5)


def test_bad_request():
    with pytest.raises(ValueError):
        simulate((Request(-1,"BUY",10,0),))
