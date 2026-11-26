import pytest

from src.Risk.Optimal_Hedging import optimal_hedge


BASE = {
    "spot": 100,
    "volatility": 0.25,
    "transaction_cost_bps": 5,
}


def test_no_trade_inside_band():
    result = optimal_hedge(
        net_delta=0.01,
        **BASE,
    )

    assert result["hedge_trade"] == pytest.approx(0)


def test_hedge_to_boundary():
    result = optimal_hedge(
        net_delta=30,
        **BASE,
    )

    assert result["hedge_trade"] < 0
    assert result["net_delta_after"] == pytest.approx(
        result["threshold"]
    )


def test_negative_delta():
    result = optimal_hedge(
        net_delta=-30,
        **BASE,
    )

    assert result["hedge_trade"] > 0
    assert result["net_delta_after"] == pytest.approx(
        -result["threshold"]
    )


def test_higher_volatility_reduces_band():
    low = optimal_hedge(
        net_delta=10,
        spot=100,
        volatility=0.15,
        transaction_cost_bps=5,
    )

    high = optimal_hedge(
        net_delta=10,
        spot=100,
        volatility=0.40,
        transaction_cost_bps=5,
    )

    assert high["threshold"] < low["threshold"]


def test_higher_cost_increases_band():
    low = optimal_hedge(
        net_delta=10,
        spot=100,
        volatility=0.25,
        transaction_cost_bps=2,
    )

    high = optimal_hedge(
        net_delta=10,
        spot=100,
        volatility=0.25,
        transaction_cost_bps=10,
    )

    assert high["threshold"] > low["threshold"]


def test_zero_cost_full_hedge():
    result = optimal_hedge(
        net_delta=15,
        spot=100,
        volatility=0.25,
        transaction_cost_bps=0,
    )

    assert result["net_delta_after"] == pytest.approx(0)
    assert result["hedge_trade"] == pytest.approx(-15)


def test_invalid_spot():
    with pytest.raises(ValueError):
        optimal_hedge(
            net_delta=10,
            spot=0,
            volatility=0.25,
            transaction_cost_bps=5,
        )
