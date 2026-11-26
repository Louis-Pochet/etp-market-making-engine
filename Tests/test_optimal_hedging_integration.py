import pytest

from src.Risk.Portfolio_PnL import PortfolioPnL


def make_desk(policy):
    return PortfolioPnL(
        positions=[
            {
                "id": "TL01",
                "type": "turbo_long",
                "qty": 0,
                "barrier": 50,
                "financing": 50,
                "ratio": 10,
            }
        ],
        initial_spot=100,
        hedge_cost_bps=5,
        hedge_policy=policy,
    )


def test_optimal_policy_leaves_residual_delta():
    desk = make_desk("optimal")

    result = desk.execute_client_order(
        product_id="TL01",
        side="BUY",
        quantity=100,
        price=5.01,
        spot=100,
    )

    product_delta = -100 / 10

    net_delta = (
        product_delta + desk.tracker.stock_hedge
    )

    assert result["hedge_trade"] > 0
    assert result["hedge_trade"] < 10
    assert net_delta > -10
    assert net_delta < 0


def test_threshold_policy_fully_hedges():
    desk = make_desk("threshold")

    result = desk.execute_client_order(
        product_id="TL01",
        side="BUY",
        quantity=100,
        price=5.01,
        spot=100,
    )

    assert result["hedge_trade"] == pytest.approx(10)

    net_delta = (
        -100 / 10 + desk.tracker.stock_hedge
    )

    assert net_delta == pytest.approx(0)


def test_invalid_policy():
    with pytest.raises(ValueError):
        make_desk("unknown")
