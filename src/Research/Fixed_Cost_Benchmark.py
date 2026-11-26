import numpy as np
import pandas as pd

from src.Risk.Portfolio_PnL import PortfolioPnL
from src.Research.Hedging_Optimization import (
    generate_scenarios,
    risk_metrics,
)


STRATEGIES = ["systematic", "optimal", "optimal_fixed"]


def run_strategy(spots, orders, strategy, fixed_cost=0.25):
    policy = "threshold" if strategy == "systematic" else strategy

    desk = PortfolioPnL(
        positions=[{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 50,
            "financing": 50,
            "ratio": 10,
        }],
        initial_spot=float(spots[0]),
        hedge_cost_bps=5,
        hedge_fixed_cost=fixed_cost,
        hedge_threshold=0,
        hedge_policy=policy,
        hedge_volatility=0.25,
        hedge_risk_aversion=0.1,
        hedge_dt=1 / 252,
    )

    costs = 0.0
    trades = 0
    abs_deltas = []
    pnl_path = []

    def record(result):
        nonlocal costs, trades
        costs += result["hedge_cost"]
        trades += int(abs(result["hedge_trade"]) > 1e-12)

    for step, spot in enumerate(spots):
        spot = float(spot)

        if step > 0:
            record(desk.update(spot))

        for side, quantity in orders.get(step, []):
            fair = max((spot - 50) / 10, 0.0)
            price = fair * (
                1.0025 if side == "BUY" else 0.9975
            )

            record(desk.execute_client_order(
                "TL01", side, quantity, price, spot
            ))

        product_delta = sum(
            p["qty"] / p["ratio"]
            for p in desk.positions
            if p["id"] not in desk.tracker.stopped_ids
        )

        net_delta = product_delta + desk.tracker.stock_hedge

        abs_deltas.append(abs(net_delta))
        pnl_path.append(desk.history[-1]["pnl"])

    pnl_path = np.asarray(pnl_path)

    return {
        "final_pnl": float(pnl_path[-1]),
        "hedge_costs": costs,
        "hedge_trades": trades,
        "mean_abs_delta": float(np.mean(abs_deltas)),
        "max_drawdown": float(np.max(
            np.maximum.accumulate(pnl_path) - pnl_path
        )),
    }


def main():
    scenarios = generate_scenarios(
        n_simulations=500,
        seed=3030,
    )

    rows = []

    for simulation, (spots, orders) in enumerate(scenarios):
        for strategy in STRATEGIES:
            result = run_strategy(spots, orders, strategy)

            rows.append({
                "simulation": simulation,
                "strategy": strategy,
                **result,
            })

    df = pd.DataFrame(rows)
    summary = []

    for strategy, group in df.groupby("strategy", sort=False):
        metrics = risk_metrics(group["final_pnl"])

        summary.append({
            "strategy": strategy,
            **metrics,
            "mean_cost": group["hedge_costs"].mean(),
            "mean_trades": group["hedge_trades"].mean(),
            "mean_abs_delta": group["mean_abs_delta"].mean(),
            "mean_drawdown": group["max_drawdown"].mean(),
        })

    summary = pd.DataFrame(summary)

    print("\n===== FIXED-COST HEDGING BENCHMARK =====")
    print(summary.round(3).to_string(index=False))

    pivot = df.pivot(
        index="simulation",
        columns="strategy",
        values="final_pnl",
    )

    print("\n===== PAIRED DIFFERENCES VS SYSTEMATIC =====")

    for strategy in STRATEGIES[1:]:
        diff = pivot[strategy] - pivot["systematic"]
        mean = diff.mean()
        se = diff.std(ddof=1) / np.sqrt(len(diff))

        print(
            f"{strategy}: "
            f"mean={mean:.3f}, "
            f"95% CI=[{mean - 1.96 * se:.3f}, "
            f"{mean + 1.96 * se:.3f}], "
            f"win_rate={(diff > 0).mean():.1%}"
        )

    summary.to_csv(
        "src/Research/fixed_cost_summary.csv",
        index=False,
    )

    df.to_csv(
        "src/Research/fixed_cost_scenarios.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
