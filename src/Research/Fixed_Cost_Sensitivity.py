import pandas as pd

from src.Research.Hedging_Optimization import generate_scenarios
from src.Research.Fixed_Cost_Benchmark import (
    STRATEGIES,
    run_strategy,
)

FIXED_COSTS = [0.0, 0.10, 0.25, 0.50, 1.0, 2.0]


def main():
    scenarios = generate_scenarios(
        n_simulations=500,
        seed=4040,
    )

    rows = []

    for cost in FIXED_COSTS:
        for simulation, (spots, orders) in enumerate(scenarios):
            for strategy in STRATEGIES:
                result = run_strategy(
                    spots,
                    orders,
                    strategy,
                    fixed_cost=cost,
                )

                rows.append({
                    "fixed_cost": cost,
                    "simulation": simulation,
                    "strategy": strategy,
                    **result,
                })

    df = pd.DataFrame(rows)

    summary = (
        df.groupby(["fixed_cost", "strategy"], sort=False)
        .agg(
            mean_pnl=("final_pnl", "mean"),
            std_pnl=("final_pnl", "std"),
            mean_cost=("hedge_costs", "mean"),
            mean_trades=("hedge_trades", "mean"),
            mean_abs_delta=("mean_abs_delta", "mean"),
        )
        .reset_index()
    )

    baseline = (
        df[df["strategy"] == "systematic"]
        [["fixed_cost", "simulation", "final_pnl"]]
        .rename(columns={"final_pnl": "baseline_pnl"})
    )

    comparisons = df.merge(
        baseline,
        on=["fixed_cost", "simulation"],
        validate="many_to_one",
    )

    comparisons["pnl_difference"] = (
        comparisons["final_pnl"]
        - comparisons["baseline_pnl"]
    )

    improvements = (
        comparisons.groupby(["fixed_cost", "strategy"])
        ["pnl_difference"]
        .mean()
        .rename("improvement_vs_systematic")
        .reset_index()
    )

    summary = summary.merge(
        improvements,
        on=["fixed_cost", "strategy"],
    )

    print("\n===== FIXED COST SENSITIVITY =====")
    print(summary.round(3).to_string(index=False))

    summary.to_csv(
        "src/Research/fixed_cost_sensitivity.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
