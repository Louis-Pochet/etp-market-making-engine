"""Exact conditional GBM barrier-crossing probabilities between observations.

Under dS/S = mu dt + sigma dW with constant sigma, the log-price
conditional on two endpoints is a Brownian bridge. The conditional
crossing probability is independent of the drift mu.

These functions are risk diagnostics, not Turbo pricing formulas.
"""
from math import exp, isfinite, log


def crossing_probability(spot_start: float, spot_end: float, barrier: float,
                         volatility: float, dt: float, direction: str) -> float:
    """Probability of touching a continuously monitored barrier over (0, dt).

    direction='down': barrier below both endpoints.
    direction='up': barrier above both endpoints.
    Returns 1 if either endpoint has already touched the barrier.
    """
    if direction not in ("down", "up"):
        raise ValueError("direction must be 'down' or 'up'")
    if not all(isfinite(x) for x in (spot_start, spot_end, barrier, volatility, dt)):
        raise ValueError("All inputs must be finite")
    if min(spot_start, spot_end, barrier) <= 0 or volatility < 0 or dt <= 0:
        raise ValueError("Prices/barrier and dt must be positive; volatility >= 0")

    if direction == "down":
        if min(spot_start, spot_end) <= barrier:
            return 1.0
        a, b = log(spot_start / barrier), log(spot_end / barrier)
    else:
        if max(spot_start, spot_end) >= barrier:
            return 1.0
        a, b = log(barrier / spot_start), log(barrier / spot_end)

    if volatility == 0:
        return 0.0
    return exp(-2.0 * a * b / (volatility * volatility * dt))


def path_survival_probability(spots, barrier: float, volatility: float,
                              dt: float, direction: str) -> float:
    """Conditional survival probability across all successive GBM intervals.

    Requires at least two observed positive spot values; equal time spacing.
    """
    prices = list(spots)
    if len(prices) < 2:
        raise ValueError("At least two spot observations required")
    survival = 1.0
    for start, end in zip(prices[:-1], prices[1:]):
        survival *= 1.0 - crossing_probability(
            start, end, barrier, volatility, dt, direction
        )
    return max(0.0, min(1.0, survival))
