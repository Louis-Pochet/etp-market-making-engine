import pytest

from src.Risk.Dynamic_Hedging import (
    dynamic_threshold,
    dynamic_hedge,
)


def test_higher_volatility_reduces_threshold():
    low = dynamic_threshold(0.15, 5, 10)
    high = dynamic_threshold(0.40, 5, 10)

    assert high < low


def test_higher_cost_increases_threshold():
    cheap = dynamic_threshold(0.25, 2, 10)
    expensive = dynamic_threshold(0.25, 10, 10)

    assert expensive > cheap


def test_higher_exposure_reduces_threshold():
    small = dynamic_threshold(0.25, 5, 5)
    large = dynamic_threshold(0.25, 5, 50)

    assert large < small


def test_dynamic_hedge_executes_when_required():
    result = dynamic_hedge(
        net_delta=-30,
        volatility=0.30,
        transaction_cost_bps=5,
    )

    assert result["hedge_trade"] == pytest.approx(30)
    assert result["net_delta_after"] == pytest.approx(0)


def test_small_delta_is_not_hedged():
    result = dynamic_hedge(
        net_delta=2,
        volatility=0.25,
        transaction_cost_bps=5,
    )

    assert result["hedge_trade"] == pytest.approx(0)


def test_invalid_volatility():
    with pytest.raises(ValueError):
        dynamic_threshold(0, 5, 10)


def test_threshold_bounds():
    threshold = dynamic_threshold(
        volatility=0.01,
        transaction_cost_bps=100,
        net_delta=0,
    )

    assert threshold == pytest.approx(30)
