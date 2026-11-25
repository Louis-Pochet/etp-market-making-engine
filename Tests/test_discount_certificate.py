import numpy as np
import pytest

from src.Pricing.Products import discount_certificate
from src.Pricing.Black_Scholes import black_scholes


def test_discount_replication():
    S, K, T, r, sigma, q = 100, 105, 1, 0.03, 0.20, 0.01

    result = discount_certificate(S, K, T, r, sigma, q)

    expected = (
        S * np.exp(-q * T)
        - black_scholes(S, K, T, r, sigma, "call", q)
    )

    assert result["price"] == pytest.approx(expected)
    assert 0 < result["delta"] < 1


def test_discount_maturity():
    for spot, expected in [(80, 80), (100, 100), (120, 105)]:
        result = discount_certificate(
            spot, 105, 0, 0.03, 0.20
        )
        assert result["price"] == expected


def test_discount_invalid_inputs():
    with pytest.raises(ValueError):
        discount_certificate(-100, 105, 1, 0.03, 0.20)


def test_discount_delta_finite_difference():
    S, K, T, r, sigma = 100, 105, 1, 0.03, 0.20
    h = 0.001

    up = discount_certificate(S + h, K, T, r, sigma)["price"]
    down = discount_certificate(S - h, K, T, r, sigma)["price"]

    numerical_delta = (up - down) / (2 * h)
    analytical_delta = discount_certificate(
        S, K, T, r, sigma
    )["delta"]

    assert analytical_delta == pytest.approx(
        numerical_delta, abs=1e-5
    )
