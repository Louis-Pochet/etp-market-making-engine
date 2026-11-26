from src.Risk.Hedging_Dynamic_Programming import solve_hedging_dp


def main():
    configurations = [
        (0.001, 0.25),
        (0.01, 0.25),
        (0.1, 0.25),
        (0.1, 2.0),
        (0.1, 10.0),
    ]

    deltas = [-20, -10, -5, -2, -1, 0, 1, 2, 5, 10, 20]

    print("\n===== BELLMAN POLICY SENSITIVITY =====")

    for risk_aversion, fixed_cost in configurations:
        states, values, policy = solve_hedging_dp(
            horizon=10,
            max_delta=30,
            flow_size=5,
            flow_probability=0.4,
            risk_aversion=risk_aversion,
            fixed_cost=fixed_cost,
        )

        print(
            f"\nLambda={risk_aversion} | "
            f"Fixed cost={fixed_cost} EUR"
        )
        print(" Delta | Hedge | Residual")

        for delta in deltas:
            index = int(delta - states[0])
            hedge = int(policy[0, index])

            print(
                f"{delta:6d} | "
                f"{hedge:5d} | "
                f"{delta + hedge:8d}"
            )


if __name__ == "__main__":
    main()
