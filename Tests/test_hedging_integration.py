import pytest

from src.Risk.Portfolio_PnL import PortfolioPnL


def make_desk(threshold):
    return PortfolioPnL(
        positions=[{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 90,
            "financing": 90,
            "ratio": 10,
        }],
        initial_spot=100,
        hedge_cost_bps=5,
        hedge_threshold=threshold,
    )


def test_threshold_changes_client_order_hedging():
    systematic = make_desk(0)
    threshold = make_desk(20)

    for desk in (systematic, threshold):
        desk.execute_client_order("TL01", "BUY", 100, 1.01, 100)

    assert systematic.tracker.stock_hedge == pytest.approx(10)
    assert threshold.tracker.stock_hedge == pytest.approx(0)

    assert systematic.tracker.history[-1]["net_delta"] == pytest.approx(-10)
    assert threshold.tracker.history[-1]["net_delta"] == pytest.approx(-10)

    # The tracker snapshot is taken before execution of the hedge.
    assert systematic.tracker.stock_hedge + (-10) == pytest.approx(0)


def test_threshold_triggers_after_larger_order():
    desk = make_desk(20)

    desk.execute_client_order("TL01", "BUY", 100, 1.01, 100)
    assert desk.tracker.stock_hedge == pytest.approx(0)

    desk.execute_client_order("TL01", "BUY", 200, 1.01, 100)

    assert desk.tracker.stock_hedge == pytest.approx(30)
    assert desk.tracker.stock_hedge - 30 == pytest.approx(0)
