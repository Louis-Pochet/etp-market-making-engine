import math


def hedge_by_threshold(net_delta, threshold=0.0):
    """
    Determine the hedge trade required to manage delta exposure.

    A hedge is executed only when absolute net delta
    exceeds the specified threshold.

    Returns the number of underlying units to trade.
    """
    if not math.isfinite(net_delta):
        raise ValueError("Net delta must be finite")

    if not math.isfinite(threshold) or threshold < 0:
        raise ValueError("Threshold must be finite and non-negative")

    if abs(net_delta) <= threshold:
        return 0.0

    return -net_delta
