import math


def optimal_hedge(
    net_delta,
    spot,
    volatility,
    transaction_cost_bps,
    risk_aversion=1.0,
    dt=1 / 252,
):
    """
    One-period optimal delta hedge.

    Minimizes:
        0.5 * risk_aversion * volatility**2
        * spot**2 * dt * residual_delta**2
        + transaction_cost * spot * abs(hedge_trade)

    Assumptions:
    - Linear delta exposure
    - Constant volatility over the decision period
    - Proportional transaction costs
    - No market impact
    - No client flows during the decision period
    """

    values = (
        net_delta,
        spot,
        volatility,
        transaction_cost_bps,
        risk_aversion,
        dt,
    )

    if not all(math.isfinite(x) for x in values):
        raise ValueError("All parameters must be finite")

    if spot <= 0:
        raise ValueError("Spot must be positive")

    if volatility <= 0:
        raise ValueError("Volatility must be positive")

    if transaction_cost_bps < 0:
        raise ValueError("Transaction cost cannot be negative")

    if risk_aversion <= 0 or dt <= 0:
        raise ValueError("Risk aversion and dt must be positive")

    cost_rate = transaction_cost_bps / 10000

    risk_coefficient = (
        risk_aversion
        * volatility**2
        * spot**2
        * dt
    )

    # Optimal no-trade half-width.
    threshold = cost_rate * spot / risk_coefficient

    # Optimal residual delta is the projection
    # of current delta onto the no-trade interval.
    residual_delta = max(
        -threshold,
        min(threshold, net_delta),
    )

    hedge_trade = residual_delta - net_delta

    transaction_cost = (
        cost_rate * spot * abs(hedge_trade)
    )

    risk_penalty = (
        0.5 * risk_coefficient * residual_delta**2
    )

    return {
        "threshold": threshold,
        "hedge_trade": hedge_trade,
        "net_delta_before": net_delta,
        "net_delta_after": residual_delta,
        "transaction_cost": transaction_cost,
        "risk_penalty": risk_penalty,
        "objective_value": transaction_cost + risk_penalty,
    }
