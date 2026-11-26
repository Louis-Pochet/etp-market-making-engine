import math


def optimal_hedge_fixed_cost(
    net_delta,
    spot,
    volatility,
    transaction_cost_bps,
    fixed_cost=0.25,
    risk_aversion=1.0,
    dt=1 / 252,
):
    """
    One-period optimal hedging with proportional
    and fixed execution costs.

    Compares:
    - No hedge
    - Optimal non-zero hedge

    Returns the decision minimizing total objective.
    """

    values = (
        net_delta,
        spot,
        volatility,
        transaction_cost_bps,
        fixed_cost,
        risk_aversion,
        dt,
    )

    if not all(math.isfinite(x) for x in values):
        raise ValueError("All parameters must be finite")

    if spot <= 0 or volatility <= 0:
        raise ValueError("Invalid spot or volatility")

    if transaction_cost_bps < 0 or fixed_cost < 0:
        raise ValueError("Execution costs cannot be negative")

    if risk_aversion <= 0 or dt <= 0:
        raise ValueError("Invalid risk parameters")

    a = risk_aversion * volatility**2 * spot**2 * dt
    b = transaction_cost_bps * spot / 10000

    threshold = b / a

    # Candidate: optimal residual delta when trading.
    residual = max(
        -threshold,
        min(threshold, net_delta),
    )

    candidate_trade = residual - net_delta

    no_trade_objective = 0.5 * a * net_delta**2

    if candidate_trade == 0:
        trade_objective = float("inf")
    else:
        trade_objective = (
            0.5 * a * residual**2
            + b * abs(candidate_trade)
            + fixed_cost
        )

    if trade_objective < no_trade_objective:
        hedge_trade = candidate_trade
        net_delta_after = residual
        objective = trade_objective
    else:
        hedge_trade = 0.0
        net_delta_after = net_delta
        objective = no_trade_objective

    execution_cost = (
        b * abs(hedge_trade)
        + (fixed_cost if hedge_trade != 0 else 0.0)
    )

    return {
        "hedge_trade": hedge_trade,
        "net_delta_before": net_delta,
        "net_delta_after": net_delta_after,
        "threshold": threshold,
        "execution_cost": execution_cost,
        "objective_value": objective,
    }
