import numpy as np
import pandas as pd

from src.Research.Client_Flow_Benchmark import run_strategy


def risk_metrics(pnl):
    pnl = np.asarray(pnl, dtype=float)
    losses = -pnl

    # Historical 95% VaR and Expected Shortfall.
    var95 = np.quantile(losses, 0.95)
    es95 = losses[losses >= var95].mean()

    return {
        "mean_pnl": pnl.mean(),
        "std_pnl": pnl.std(ddof=1),
        "var95_loss": var95,
        "es95_loss": es95,
        "prob_loss": np.mean(pnl < 0),
    }


def generate_scenarios(n_simulations=500, seed=42):
    rng = np.random.default_rng(seed)

    n_steps = 100
    volatility = 0.25
    dt = 1 / 252

    scenarios = []

    for _ in range(n_simulations):
        shocks = rng.normal(size=n_steps)

        log_returns = (
            -0.5 * volatility**2 * dt
            + volatility * np.sqrt(dt) * shocks
        )

        spots = 100 * np.exp(
            np.r_[0, np.cumsum(log_returns)]
        )

        orders = {}

        for step in range(1, n_steps + 1):
            if rng.random() < 0.4:
                side = rng.choice(["BUY", "SELL"])
                quantity = int(rng.choice([50, 100, 150]))
                orders[step] = [(side, quantity)]

        scenarios.append((spots, orders))

    return scenarios


def main():
    thresholds = [0, 5, 10, 15, 20, 25, 30]
    scenarios = generate_scenarios()

    records = []

    for simulation, (spots, orders) in enumerate(scenarios):
        for threshold in thresholds:
            result = run_strategy(spots, orders, threshold)

            records.append({
                "simulation": simulation,
                **result,
            })

    df = pd.DataFrame(records)

    summary_rows = []

    for threshold, group in df.groupby("threshold"):
        metrics = risk_metrics(group["final_pnl"])

        summary_rows.append({
            "threshold": threshold,
            **metrics,
            "mean_cost": group["hedge_costs"].mean(),
            "mean_trades": group["hedge_trades"].mean(),
            "mean_abs_delta": group["mean_abs_delta"].mean(),
            "mean_drawdown": group["max_drawdown"].mean(),
        })

    summary = pd.DataFrame(summary_rows)

    # Illustrative risk-adjusted score, not a Sharpe ratio.
    # Penalizes P&L variability.
    summary["risk_adjusted_score"] = (
        summary["mean_pnl"] - 0.25 * summary["std_pnl"]
    )

    print("\n===== HEDGING THRESHOLD OPTIMIZATION =====")
    print(summary.round(3).to_string(index=False))

    best = summary.loc[summary["risk_adjusted_score"].idxmax()]

    print("\n===== BEST THRESHOLD UNDER ILLUSTRATIVE SCORE =====")
    print(f"Threshold: {int(best['threshold'])}")
    print(f"Mean P&L: {best['mean_pnl']:.2f}")
    print(f"P&L standard deviation: {best['std_pnl']:.2f}")
    print(f"95% Expected Shortfall (loss): {best['es95_loss']:.2f}")

    df.to_csv(
        "src/Research/hedging_optimization_paths.csv",
        index=False,
    )

    summary.to_csv(
        "src/Research/hedging_optimization_summary.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
