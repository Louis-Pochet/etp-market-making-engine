import numpy as np


def solve_hedging_dp(
    horizon=10,
    max_delta=30,
    flow_size=5,
    flow_probability=0.4,
    spot=100.0,
    volatility=0.25,
    cost_bps=5.0,
    fixed_cost=0.25,
    risk_aversion=0.1,
    dt=1 / 252,
):
    """
    Finite-horizon stochastic hedging via Bellman recursion.

    State: integer net delta.
    Action: integer hedge trade.
    Flow: -flow_size, 0, +flow_size.

    No terminal liquidation penalty.
    """

    if horizon < 1 or max_delta < 1:
        raise ValueError("Invalid horizon or delta range")

    if not 0 <= flow_probability <= 1:
        raise ValueError("Invalid flow probability")

    if not 1 <= flow_size <= max_delta:
        raise ValueError("Invalid flow size")

    if (
        spot <= 0 or volatility <= 0
        or dt <= 0 or risk_aversion <= 0
        or cost_bps < 0 or fixed_cost < 0
    ):
        raise ValueError("Invalid model parameters")

    states = np.arange(-max_delta, max_delta + 1)
    n = len(states)

    values = np.zeros((horizon + 1, n))
    policy = np.zeros((horizon, n), dtype=int)

    flows = [-flow_size, 0, flow_size]
    probabilities = [
        flow_probability / 2,
        1 - flow_probability,
        flow_probability / 2,
    ]

    a = risk_aversion * volatility**2 * spot**2 * dt
    b = cost_bps * spot / 10000

    for t in range(horizon - 1, -1, -1):
        for i, delta in enumerate(states):
            best_value = float("inf")
            best_trade = 0

            for residual in states:
                trade = int(residual - delta)

                execution_cost = (
                    b * abs(trade)
                    + (fixed_cost if trade != 0 else 0)
                )

                risk_cost = 0.5 * a * residual**2

                expected_future = 0.0
                feasible = True

                for flow, probability in zip(
                    flows, probabilities
                ):
                  if t == horizon - 1:
                      break
                
                for flow, probability in zip(
                    flows, probabilities
                ):
                    if probability == 0:
                        continue

                    next_delta = residual + flow

                    if abs(next_delta) > max_delta:
                        feasible = False
                        break

                    next_index = int(next_delta + max_delta)

                    expected_future += (
                        probability
                        * values[t + 1, next_index]
                    )

                if not feasible:
                    continue

                objective = (
                    execution_cost
                    + risk_cost
                    + expected_future
                )

                if objective < best_value:
                    best_value = objective
                    best_trade = trade

            values[t, i] = best_value
            policy[t, i] = best_trade

    return states, values, policy


def main():
    states, values, policy = solve_hedging_dp()

    print("\n===== STOCHASTIC HEDGING POLICY =====")
    print("Horizon: 10 periods")
    print("Flow probability: 40%")
    print("Fixed execution cost: 0.25 EUR")

    print("\nInitial optimal decisions:")
    print(" Delta | Hedge | Residual | Expected cost")

    for delta in [-20, -10, -5, 0, 5, 10, 20]:
        index = delta + 30
        trade = policy[0, index]

        print(
            f"{delta:6d} | "
            f"{trade:5d} | "
            f"{delta + trade:8d} | "
            f"{values[0, index]:13.4f}"
        )


if __name__ == "__main__":
    main()
