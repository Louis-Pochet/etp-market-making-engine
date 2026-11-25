
import sys
from pathlib import Path

import numpy as np

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "src" / "Pricing")
)

from Black_Scholes import black_scholes, black_scholes_greeks
from Implied_Volatility import implied_volatility


S, K, T = 100.0, 105.0, 1.0
r, q, sigma = 0.03, 0.0, 0.30


def test_put_call_parity():
    call = black_scholes(S, K, T, r, sigma, "call", q)
    put = black_scholes(S, K, T, r, sigma, "put", q)

    expected = S * np.exp(-q * T) - K * np.exp(-r * T)
    assert np.isclose(call - put, expected, atol=1e-10)


def test_delta_finite_difference():
    h = 0.01
    up = black_scholes(S + h, K, T, r, sigma)
    down = black_scholes(S - h, K, T, r, sigma)

    numerical = (up - down) / (2 * h)
    analytical = black_scholes_greeks(S, K, T, r, sigma)["delta"]

    assert np.isclose(numerical, analytical, atol=1e-6)


def test_gamma_finite_difference():
    h = 0.1
    up = black_scholes(S + h, K, T, r, sigma)
    mid = black_scholes(S, K, T, r, sigma)
    down = black_scholes(S - h, K, T, r, sigma)

    numerical = (up - 2 * mid + down) / h**2
    analytical = black_scholes_greeks(S, K, T, r, sigma)["gamma"]

    assert np.isclose(numerical, analytical, atol=1e-6)


def test_implied_volatility_recovery():
    market_price = black_scholes(S, K, T, r, sigma)
    recovered_iv = implied_volatility(market_price, S, K, T, r)

    assert np.isclose(recovered_iv, sigma, atol=1e-8)
