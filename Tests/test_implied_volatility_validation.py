"""Independent validation of the existing implied-volatility solver.

Run from the project root: uv run python -m pytest Tests/ -q
"""
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src' / 'Pricing'))

from Black_Scholes import black_scholes
from Implied_Volatility import implied_volatility


@pytest.mark.parametrize('option_type', ['call', 'put'])
@pytest.mark.parametrize('strike', [80.0, 100.0, 120.0])
def test_recovers_volatility_across_strikes(option_type, strike):
    expected_sigma = 0.30
    price = black_scholes(100.0, strike, 1.0, 0.03, expected_sigma, option_type, 0.01)
    actual = implied_volatility(price, 100.0, strike, 1.0, 0.03, option_type, 0.01)
    assert actual == pytest.approx(expected_sigma, abs=1e-8)


@pytest.mark.parametrize('maturity', [0.1, 0.5, 2.0])
def test_recovers_volatility_across_maturities(maturity):
    expected_sigma = 0.24
    price = black_scholes(100.0, 100.0, maturity, 0.02, expected_sigma, 'call', 0.0)
    actual = implied_volatility(price, 100.0, 100.0, maturity, 0.02, 'call', 0.0)
    assert actual == pytest.approx(expected_sigma, abs=1e-8)


@pytest.mark.parametrize('sigma', [0.10, 0.40, 1.20])
def test_recovers_low_and_high_volatility(sigma):
    price = black_scholes(100.0, 100.0, 1.0, 0.01, sigma, 'put', 0.0)
    actual = implied_volatility(price, 100.0, 100.0, 1.0, 0.01, 'put', 0.0)
    assert actual == pytest.approx(sigma, abs=1e-8)


@pytest.mark.parametrize('market_price', [-1.0, 0.0, 101.0, np.nan, np.inf])
def test_rejects_invalid_market_prices(market_price):
    with pytest.raises(ValueError):
        implied_volatility(market_price, 100.0, 100.0, 1.0, 0.02)


@pytest.mark.parametrize('S,K,T', [(0.0, 100.0, 1.0), (100.0, 0.0, 1.0), (100.0, 100.0, 0.0)])
def test_rejects_invalid_contract_parameters(S, K, T):
    with pytest.raises(ValueError):
        implied_volatility(10.0, S, K, T, 0.02)


def test_rejects_invalid_option_type():
    with pytest.raises(ValueError):
        implied_volatility(10.0, 100.0, 100.0, 1.0, 0.02, 'digital')


def test_call_put_implied_volatility_consistency():
    sigma = 0.35
    args = (100.0, 105.0, 0.75, 0.025)
    call = black_scholes(*args, sigma, 'call', 0.01)
    put = black_scholes(*args, sigma, 'put', 0.01)
    call_iv = implied_volatility(call, *args, 'call', 0.01)
    put_iv = implied_volatility(put, *args, 'put', 0.01)
    assert call_iv == pytest.approx(put_iv, abs=1e-8)
