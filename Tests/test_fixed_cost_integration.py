import pytest

from src.Risk.Portfolio_PnL import PortfolioPnL


POSITION = {
    "id": "TL01",
    "type": "turbo_long",
    "qty": 0,
    "barrier": 50,
    "financing": 50,
    "ratio": 10,
}


def make_desk(policy, fixed_cost):
    return PortfolioPnL(
        positions=[POSITION],
        initial_spot=100,
        hedge_cost_bps=5,
        hedge_fixed_cost=fixed_cost,
        hedge_policy=policy,
        hedge_risk_aversion=0.1,
    )


def order(desk, quantity=100):
    return desk.execute_client_order(
        "TL01", "BUY", quantity, 5.01, 100
    )


def test_fixed_cost_charged_to_systematic():
    desk = make_desk("threshold", 0.25)
    result = order(desk)

    assert result["hedge_trade"] == pytest.approx(10)
    assert result["hedge_cost"] == pytest.approx(0.75)


def test_optimal_fixed_avoids_micro_hedge():
    desk = make_desk("optimal_fixed", 0.25)
    result = order(desk, quantity=1)

    assert result["hedge_trade"] == pytest.approx(0)
    assert result["hedge_cost"] == pytest.approx(0)


def test_fixed_cost_reduces_pnl():
    free = make_desk("threshold", 0)
    costly = make_desk("threshold", 0.25)

    result_free = order(free)
    result_costly = order(costly)

    assert result_costly["pnl"] == pytest.approx(
        result_free["pnl"] - 0.25
    )
