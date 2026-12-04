import pytest
from src.Research.Quote_Economics_Audit import (
    reservation_accepts,direction_check,paired_diagnostics)
from src.Desk.Execution_Comparison import make_desk
from src.Research.Client_Flow_MonteCarlo import quote_for


def test_inventory_quote_direction():
    direction_check()


def test_short_inventory_bid_attracts_sells():
    desk=make_desk()
    base=quote_for(desk,"inventory")
    desk.positions[desk.client]=-1000
    shifted=quote_for(desk,"inventory")
    w=base["fair"]-base["bid"]+0.001
    assert not reservation_accepts("SELL",base["fair"],base["bid"],base["ask"],w)
    assert reservation_accepts("SELL",shifted["fair"],shifted["bid"],shifted["ask"],w)


def test_long_inventory_ask_attracts_buys():
    desk=make_desk()
    base=quote_for(desk,"inventory")
    desk.positions[desk.client]=1000
    shifted=quote_for(desk,"inventory")
    w=base["ask"]-base["fair"]-0.001
    assert not reservation_accepts("BUY",base["fair"],base["bid"],base["ask"],w)
    assert reservation_accepts("BUY",shifted["fair"],shifted["bid"],shifted["ask"],w)


def test_buy_price_monotonic():
    assert reservation_accepts("BUY",1,0.98,1.02,0.025)
    assert not reservation_accepts("BUY",1,0.98,1.03,0.025)


def test_sell_price_monotonic():
    assert reservation_accepts("SELL",1,0.98,1.02,0.025) is False
    assert reservation_accepts("SELL",1,0.98,1.02,0.015)


def test_invalid_side():
    with pytest.raises(ValueError):
        reservation_accepts("HOLD",1,1,1,0)


@pytest.fixture(scope="module")
def result():
    return paired_diagnostics(n_scenarios=3,n_events=5)


def test_counts(result):
    assert result["wins"]+result["ties"]+result["losses"]==3


def test_pnl_components(result):
    m=result["mean"]
    assert m["pnl"]==pytest.approx(
        m["client_edge"]+m["spot"]+m["theta"]+m["funding"]-m["hedge_drag"])


def test_repeatable(result):
    assert result==paired_diagnostics(n_scenarios=3,n_events=5)


def test_invalid_count():
    with pytest.raises(ValueError):
        paired_diagnostics(n_scenarios=1)
