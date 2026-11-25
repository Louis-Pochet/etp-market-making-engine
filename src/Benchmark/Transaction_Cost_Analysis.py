
import sys
import io
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))

from Engine import simulate

PRODUCTS = ["option", "option_put", "turbo", "turbo_short",
            "mini_future", "mini_future_short"]

STRATEGIES = {
    "Full Hedging": (True, 0),
    "Threshold 20": (True, 20),
    "Threshold 50": (True, 50),
    "No Hedging": (False, 0),
}

COSTS_BPS = [1, 5, 10]


def run_analysis(n_scenarios=1000):
    results = []

    for product in PRODUCTS:
        for cost in COSTS_BPS:
            for seed in range(n_scenarios):
                for strategy, (hedging, threshold) in STRATEGIES.items():

                    with redirect_stdout(io.StringIO()):
                        df = simulate(
                            product=product,
                            seed=seed,
                            n_steps=100,
                            hedging=hedging,
                            hedge_threshold=threshold,
                            hedge_cost_bps=cost,
                            plot=False,
                        )

                    results.append({
                        "product": product,
                        "cost_bps": cost,
                        "seed": seed,
                        "strategy": strategy,
                        "final_pnl": df["pnl"].iloc[-1],
                        "hedge_cost": df["hedge_cost"].sum(),
                        "hedge_turnover": df["hedge_turnover"].sum(),
                    })

    return pd.DataFrame(results)


if __name__ == "__main__":
    results = run_analysis()

    summary = (
        results.groupby(["product", "cost_bps", "strategy"])
        .agg(
            mean_pnl=("final_pnl", "mean"),
            std_pnl=("final_pnl", "std"),
            mean_hedge_cost=("hedge_cost", "mean"),
            mean_turnover=("hedge_turnover", "mean"),
        )
        .round(4)
    )

    output = ROOT / "data" / "reports"
    output.mkdir(parents=True, exist_ok=True)

    results.to_csv(output / "transaction_cost_results.csv", index=False)
    summary.to_csv(output / "transaction_cost_summary.csv")

    print("\n===== TRANSACTION COST SENSITIVITY =====\n")
    print(summary.to_string())
    print(f"\nCompleted: {len(results)} simulations.")
