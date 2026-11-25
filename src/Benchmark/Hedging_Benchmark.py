
import sys
from pathlib import Path
from contextlib import redirect_stdout
import io

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))

from Engine import simulate


STRATEGIES = {
    "Full Hedging": {"hedging": True, "hedge_threshold": 0.0},
    "Threshold 20": {"hedging": True, "hedge_threshold": 20.0},
    "Threshold 50": {"hedging": True, "hedge_threshold": 50.0},
    "No Hedging": {"hedging": False, "hedge_threshold": 0.0},
}

PRODUCTS = [
    "option",
    "option_put",
    "turbo",
    "turbo_short",
    "mini_future",
    "mini_future_short",
]


def expected_shortfall(pnl, confidence=0.95):
    losses = -np.asarray(pnl, dtype=float)
    var = np.quantile(losses, confidence)
    return float(losses[losses >= var].mean())


def run_benchmark(n_scenarios=1000):
    results = []

    for product in PRODUCTS:
        for seed in range(n_scenarios):
            for strategy, parameters in STRATEGIES.items():

                # Suppress individual simulation reports
                with redirect_stdout(io.StringIO()):
                    df = simulate(
                        product=product,
                        seed=seed,
                        n_steps=100,
                        stochastic=True,
                        plot=False,
                        **parameters,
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
                    "mean_abs_delta": df["net_delta"].abs().mean(),
                    "max_abs_delta": df["net_delta"].abs().max(),
                    "rejected_orders": df["rejected_order"].sum(),
                    "knockout": int(
                        not bool(df["product_active"].iloc[-1])
                    ),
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
            mean_hedge_turnover=("hedge_turnover", "mean"),
            mean_abs_delta=("mean_abs_delta", "mean"),
            knockout_rate=("knockout", "mean"),
            es_95=("final_pnl", expected_shortfall),
        )
    )

    summary["pnl_risk_ratio"] = (
        summary["mean_pnl"]
        / summary["std_pnl"].replace(0, np.nan)
    )

    summary = summary.round(4)

    print("\n===== HEDGING STRATEGY BENCHMARK =====\n")
    print(summary.to_string())

    output = ROOT / "data" / "reports"
    output.mkdir(parents=True, exist_ok=True)

    results.to_csv(
        output / "hedging_benchmark_results.csv",
        index=False,
    )

    summary.to_csv(
        output / "hedging_benchmark_summary.csv"
    )

    print(f"\nBenchmark completed: {len(results)} simulations.")
