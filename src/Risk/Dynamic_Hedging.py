import math

from src.Risk.Hedging_Strategy import hedge_by_threshold


def dynamic_threshold(
    volatility,
    transaction_cost_bps,
    net_delta,
    base_threshold=10.0,
    reference_volatility=0.25,
    reference_cost_bps=5.0,
    delta_scale=50.0,
    min_threshold=0.0,
    max_threshold=30.0,
):
    """
    Adaptive delta-hedging threshold.

    Volatility is annualized and expressed as a decimal.
    Transaction costs are expressed in basis points.
    Net delta is measured in underlying units.
    """

    values = (
        volatility,
        transaction_cost_bps,
        net_delta,
        base_threshold,
        reference_volatility,
        reference_cost_bps,
        delta_scale,
        min_threshold,
        max_threshold,
    )

    if not all(math.isfinite(x) for x in values):
        raise ValueError("All parameters must be finite")

    if volatility <= 0 or reference_volatility <= 0:
        raise ValueError("Volatility must be positive")

    if transaction_cost_bps < 0 or reference_cost_bps <= 0:
        raise ValueError("Invalid transaction costs")

    if base_threshold < 0 or delta_scale <= 0:
        raise ValueError("Invalid threshold parameters")

    if min_threshold < 0 or max_threshold < min_threshold:
        raise ValueError("Invalid threshold bounds")

    volatility_factor = reference_volatility / volatility

    cost_factor = transaction_cost_bps / reference_cost_bps

    inventory_factor = 1 / (1 + abs(net_delta) / delta_scale)

    threshold = (
        base_threshold
        * volatility_factor
        * cost_factor
        * inventory_factor
    )

    return max(
        min_threshold,
        min(max_threshold, threshold),
    )


def dynamic_hedge(
    net_delta,
    volatility,
    transaction_cost_bps,
    **kwargs,
):
    threshold = dynamic_threshold(
        volatility=volatility,
        transaction_cost_bps=transaction_cost_bps,
        net_delta=net_delta,
        **kwargs,
    )

    hedge_trade = hedge_by_threshold(net_delta, threshold)

    return {
        "threshold": threshold,
        "hedge_trade": hedge_trade,
        "net_delta_before": net_delta,
        "net_delta_after": net_delta + hedge_trade,
    }
