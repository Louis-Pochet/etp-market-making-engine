import pytest

from src.Risk.Optimal_Hedging_Fixed_Cost import (
    optimal_hedge_fixed_cost,
)


BASE = {
    "spot": 100,
    "volatility": 0.25,
    "transaction_cost_bps": 5,
    "risk_aversion": 0.1,
}


def test_zero_delta_no_trade():
    result = optimal_hedge_fixed_cost(
        net_delta=0,
        **BASE,
    )
    assert result["hedge_trade"] == 0


def test_small_delta_no_trade():
    result = optimal_hedge_fixed_cost(
        net_delta=0.1,
        fixed_cost=0.25,
        **BASE,
    )
    assert result["hedge_trade"] == 0


def test_large_delta_hedged():
    result = optimal_hedge_fixed_cost(
        net_delta=20,
        fixed_cost=0.25,
        **BASE,
    )
    assert result["hedge_trade"] < 0


def test_higher_fixed_cost_reduces_trading():
    cheap = optimal_hedge_fixed_cost(
        net_delta=2,
        fixed_cost=0,
        **BASE,
    )
    expensive = optimal_hedge_fixed_cost(
        net_delta=2,
        fixed_cost=100,
        **BASE,
    )

    assert abs(expensive["hedge_trade"]) <= abs(
        cheap["hedge_trade"]
    )


def test_zero_fixed_cost_matches_original():
    from src.Risk.Optimal_Hedging import optimal_hedge

    original = optimal_hedge(
        net_delta=10,
        **BASE,
    )

    extended = optimal_hedge_fixed_cost(
        net_delta=10,
        fixed_cost=0,
        **BASE,
    )

    assert extended["hedge_trade"] == pytest.approx(
        original["hedge_trade"]
    )


def test_invalid_fixed_cost():
    with pytest.raises(ValueError):
        optimal_hedge_fixed_cost(
            net_delta=10,
            fixed_cost=-1,
            **BASE,
        )
