
import numpy as np
from scipy.optimize import brentq

from Black_Scholes import black_scholes


def implied_volatility(
    market_price, S, K, T, r, option_type="call", q=0.0
):
    """Implied volatility from a European option market price."""

    if S <= 0 or K <= 0 or T <= 0:
        raise ValueError("S, K and T must be positive")
    if option_type not in ("call", "put"):
        raise ValueError("Invalid option type")
    if not np.isfinite(market_price):
        raise ValueError("Market price must be finite")

    discounted_spot = S * np.exp(-q * T)
    discounted_strike = K * np.exp(-r * T)

    if option_type == "call":
        lower = max(discounted_spot - discounted_strike, 0.0)
        upper = discounted_spot
    else:
        lower = max(discounted_strike - discounted_spot, 0.0)
        upper = discounted_strike

    if not lower < market_price < upper:
        raise ValueError("Price outside strict no-arbitrage bounds")

    def error(sigma):
        return black_scholes(
            S, K, T, r, sigma, option_type, q
        ) - market_price

    sigma_low = 1e-8
    sigma_high = 1.0

    while error(sigma_high) < 0 and sigma_high < 10.0:
        sigma_high *= 2

    if error(sigma_low) > 0 or error(sigma_high) < 0:
        raise ValueError("Unable to bracket implied volatility")

    return float(brentq(error, sigma_low, sigma_high))
