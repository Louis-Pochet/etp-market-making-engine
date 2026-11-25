
import sys
import io
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))

from Engine import simulate

PRODUCTS = [
    "option",
    "option_put",
    "turbo",
    "turbo_short",
    "mini_future",
    "mini_future_short",
]

QUOTING_STRATEGIES = {
    "Fixed Quoting": 0.0,
    "Inventory Low": 0.00001,
    "Inventory High": 0.00005,
}


def expected_shortfall(pnl):
    losses = -np.asarray(pnl, dtype=float)
    var95 = np.quantile(losses, 0.95)
    return float(losses[losses >= var95].mean())


def run_benchmark(n_scenarios=1000):
    results = []

    for product in PRODUCTS:
        for seed in range(n_scenarios):
            for strategy, sensitivity in QUOTING_STRATEGIES.items():

                with redirect_stdout(io.StringIO()):
                    df = simulate(
                        product=product,
                        seed=seed,
                        n_steps=100,
                        stochastic=True,
                        hedging=True,
                        hedge_threshold=0.0,
                        hedge_cost_bps=5.0,
                        inventory_sensitivity=sensitivity,
                        plot=False,
                    )

                pnl = df["pnl"]
                drawdown = pnl - pnl.cummax()

                results.append({
                    "product": product,
                    "seed": seed,
                    "strategy": strategy,
                    "final_pnl": pnl.iloc[-1],
                    "max_drawdown": -drawdown.min(),
                    "hedge_cost": df["hedge_cost"].sum(),
                    "hedge_turnover": df["hedge_turnover"].sum(),
                    "mean_abs_inventory": (
                        df["product_inventory"].abs().mean()
                    ),
                    "max_abs_inventory": (
                        df["product_inventory"].abs().max()
                    ),
                    "rejected_orders": df["rejected_order"].sum(),
                    "executed_orders": df["order"].isin(
                        ["BUY", "SELL"]
                    ).sum(),
                })

    return pd.DataFrame(results)


if __name__ == "__main__":
    results = run_benchmark()

    summary = (
        results.groupby(["product", "strategy"])
        .agg(
            mean_pnl=("final_pnl", "mean"),
            std_pnl=("final_pnl", "std"),
            mean_drawdown=("max_drawdown", "mean"),
            mean_hedge_cost=("hedge_cost", "mean"),
            mean_inventory=("mean_abs_inventory", "mean"),
            mean_rejected=("rejected_orders", "mean"),
            mean_executions=("executed_orders", "mean"),
            es_95=("final_pnl", expected_shortfall),
        )
        .round(4)
    )

    output = ROOT / "data" / "reports"
    output.mkdir(parents=True, exist_ok=True)

    results.to_csv(
        output / "inventory_quoting_results.csv",
        index=False,
    )

    summary.to_csv(
        output / "inventory_quoting_summary.csv"
    )

    print("\n===== INVENTORY-AWARE QUOTING BENCHMARK =====\n")
    print(summary.to_string())
    print(f"\nCompleted: {len(results)} simulations.")
