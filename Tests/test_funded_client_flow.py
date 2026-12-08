import pytest
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Funded_Client_Flow import compare


def test_default_backwards_compatible():
    flow=requests(seed=3,n=4)
    a=simulate(flow)
    b=simulate(flow,elapsed_years=0)
    assert a==b
    assert a["funding_pnl"]==0


def test_funded_reconciles():
    r=simulate(requests(seed=3,n=6),elapsed_years=1/252)
    assert r["pnl"]==pytest.approx(
        r["market_pnl"]+r["funding_pnl"]+r["client_edge"]-r["hedge_drag"])


def test_funding_nonzero_after_trades():
    r=simulate(requests(seed=2026,n=30),elapsed_years=1/252)
    assert r["funding_pnl"]!=0


def test_zero_rates_zero_funding():
    r=simulate(requests(seed=3,n=8),elapsed_years=1/252,
               borrow_rate=0,lend_rate=0)
    assert r["funding_pnl"]==0


def test_elapsed_time_affects_result():
    flow=requests(seed=3,n=10)
    a=simulate(flow)
    b=simulate(flow,elapsed_years=1/252)
    assert a["pnl"]!=b["pnl"]


def test_expiry_horizon_rejected():
    with pytest.raises(ValueError,match="expiry"):
        simulate(requests(seed=3,n=64),elapsed_years=1/252)


@pytest.mark.parametrize("kwargs",[
    {"elapsed_years":-1},
    {"elapsed_years":float("nan")},
    {"borrow_rate":-.01},
    {"lend_rate":-.01},
    {"borrow_rate":.01,"lend_rate":.02},
])
def test_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        simulate(requests(seed=3,n=2),**kwargs)


def test_compare_reproducible():
    assert compare(2,3)==compare(2,3)


def test_compare_has_three_policies():
    r=compare(2,3)
    assert set(r["summary"])=={"fixed","inventory","inventory_risk"}


def test_compare_bad_count():
    with pytest.raises(ValueError):
        compare(n_scenarios=1)
