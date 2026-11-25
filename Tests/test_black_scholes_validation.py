import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src' / 'Pricing'))

from Black_Scholes import black_scholes, black_scholes_greeks


@pytest.mark.parametrize('S,K,T,r,q,sigma', [
    (100., 100., 1., .03, .01, .20),
    (120., 100., .5, .05, .02, .35),
    (80., 100., 2., -.01, 0., .40),
])
def test_put_call_parity(S, K, T, r, q, sigma):
    call = black_scholes(S, K, T, r, sigma, 'call', q)
    put = black_scholes(S, K, T, r, sigma, 'put', q)
    expected = S * np.exp(-q * T) - K * np.exp(-r * T)
    assert call - put == pytest.approx(expected, abs=1e-10)


@pytest.mark.parametrize('option_type', ['call', 'put'])
def test_analytical_greeks_against_finite_differences(option_type):
    S, K, T, r, q, sigma = 100., 105., .75, .03, .01, .28
    hS, hT, hr, hv = .01, 1e-4, 1e-4, 1e-4

    def price(s=S, t=T, rate=r, vol=sigma):
        return black_scholes(s, K, t, rate, vol, option_type, q)

    g = black_scholes_greeks(S, K, T, r, sigma, option_type, q)
    delta_fd = (price(s=S+hS) - price(s=S-hS)) / (2*hS)
    gamma_fd = (price(s=S+hS) - 2*price() + price(s=S-hS)) / hS**2
    vega_fd = (price(vol=sigma+hv) - price(vol=sigma-hv)) / (2*hv) / 100
    rho_fd = (price(rate=r+hr) - price(rate=r-hr)) / (2*hr) / 100
    theta_fd = -(price(t=T+hT) - price(t=T-hT)) / (2*hT) / 365

    assert g['delta'] == pytest.approx(delta_fd, abs=1e-6)
    assert g['gamma'] == pytest.approx(gamma_fd, abs=1e-6)
    assert g['vega_per_vol_point'] == pytest.approx(vega_fd, abs=1e-6)
    assert g['rho_per_rate_point'] == pytest.approx(rho_fd, abs=1e-6)
    assert g['theta_per_day'] == pytest.approx(theta_fd, abs=1e-6)


@pytest.mark.parametrize('option_type,expected', [('call', 10.), ('put', 0.)])
def test_expiry_payoff(option_type, expected):
    assert black_scholes(110., 100., 0., .03, .2, option_type) == pytest.approx(expected)


@pytest.mark.parametrize('option_type', ['call', 'put'])
def test_zero_volatility_discounted_forward_payoff(option_type):
    S, K, T, r, q = 100., 105., 1., .04, .01
    F = S * np.exp((r-q)*T)
    payoff = max(F-K, 0) if option_type == 'call' else max(K-F, 0)
    assert black_scholes(S, K, T, r, 0., option_type, q) == pytest.approx(np.exp(-r*T)*payoff)


@pytest.mark.parametrize('params', [
    (0., 100., 1., .03, .2),
    (100., 0., 1., .03, .2),
    (100., 100., -1., .03, .2),
    (100., 100., 1., .03, -.2),
])
def test_invalid_inputs(params):
    with pytest.raises(ValueError):
        black_scholes(*params)


def test_invalid_option_type():
    with pytest.raises(ValueError):
        black_scholes(100., 100., 1., .03, .2, 'invalid')


def test_greeks_require_positive_maturity_and_volatility():
    with pytest.raises(ValueError):
        black_scholes_greeks(100., 100., 0., .03, .2)
    with pytest.raises(ValueError):
        black_scholes_greeks(100., 100., 1., .03, 0.)
