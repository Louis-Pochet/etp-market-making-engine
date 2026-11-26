import numpy as np
import pandas as pd

from src.Research.Hedging_Benchmark import run_strategy


def main():
    rng = np.random.default_rng(42)

    n_simulations = 500
    n_steps = 100
    volatility = 0.25
    dt = 1 / 252

    results = []

    for simulation in range(n_simulations):
        shocks = rng.normal(size=n_steps)

        log_returns = (
            -0.5 * volatility**2 * dt
            + volatility * np.sqrt(dt) * shocks
        )

        spots = 100 * np.exp(
            np.r_[0, np.cumsum(log_returns)]
        )

        for threshold in (0, 20):
            result = run_strategy(spots, threshold)
            result["simulation"] = simulation
            results.append(result)

    df = pd.DataFrame(results)

    summary = df.groupby("threshold").agg(
        mean_pnl=("final_pnl", "mean"),
        std_pnl=("final_pnl", "std"),
        min_pnl=("final_pnl", "min"),
        mean_hedge_cost=("hedge_costs", "mean"),
        mean_hedge_trades=("hedge_trades", "mean"),
        mean_abs_delta=("mean_abs_delta", "mean"),
    )

    print("\n===== MONTE CARLO HEDGING RESEARCH =====")
    print(summary.round(4).to_string())

    df.to_csv("src/Research/hedging_mc_results.csv", index=False)


if __name__ == "__main__":
    main()
