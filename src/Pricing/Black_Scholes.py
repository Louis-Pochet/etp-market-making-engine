
import numpy as np
from scipy.stats import norm


def black_scholes(S, K, T, r, sigma, option_type="call", q=0.0):
    """Black-Scholes-Merton price for a European option."""

    if S <= 0 or K <= 0 or T < 0 or sigma < 0:
        raise ValueError("Invalid pricing parameters")
    if option_type not in ("call", "put"):
        raise ValueError("Option type must be 'call' or 'put'")

    if T == 0:
        return float(max(S - K, 0) if option_type == "call"
                     else max(K - S, 0))

    if sigma == 0:
        forward = S * np.exp((r - q) * T)
        payoff = max(forward - K, 0) if option_type == "call" else max(K - forward, 0)
        return float(np.exp(-r * T) * payoff)

    d1 = (np.log(S / K) + (r - q + sigma**2 / 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)

    if option_type == "call":
        return float(
            S * np.exp(-q * T) * norm.cdf(d1)
            - K * np.exp(-r * T) * norm.cdf(d2)
        )

    return float(
        K * np.exp(-r * T) * norm.cdf(-d2)
        - S * np.exp(-q * T) * norm.cdf(-d1)
    )


def black_scholes_greeks(S, K, T, r, sigma, option_type="call", q=0.0):
    """Analytical Greeks with explicit reporting conventions."""

    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        raise ValueError("Greeks require S, K, T and sigma > 0")
    if option_type not in ("call", "put"):
        raise ValueError("Option type must be 'call' or 'put'")

    sqrt_T = np.sqrt(T)
    disc_q = np.exp(-q * T)
    disc_r = np.exp(-r * T)

    d1 = (np.log(S / K) + (r - q + sigma**2 / 2) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    pdf = norm.pdf(d1)

    gamma = disc_q * pdf / (S * sigma * sqrt_T)
    vega = S * disc_q * pdf * sqrt_T

    if option_type == "call":
        delta = disc_q * norm.cdf(d1)
        theta = (
            -S * disc_q * pdf * sigma / (2 * sqrt_T)
            - r * K * disc_r * norm.cdf(d2)
            + q * S * disc_q * norm.cdf(d1)
        )
        rho = K * T * disc_r * norm.cdf(d2)
    else:
        delta = disc_q * (norm.cdf(d1) - 1)
        theta = (
            -S * disc_q * pdf * sigma / (2 * sqrt_T)
            + r * K * disc_r * norm.cdf(-d2)
            - q * S * disc_q * norm.cdf(-d1)
        )
        rho = -K * T * disc_r * norm.cdf(-d2)

    return {
        "delta": float(delta),
        "gamma": float(gamma),
        "vega_per_vol_point": float(vega / 100),
        "theta_per_day": float(theta / 365),
        "rho_per_rate_point": float(rho / 100),
    }
