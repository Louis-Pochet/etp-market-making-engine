import numpy as np
import pandas as pd

from src.Risk.Portfolio_PnL import PortfolioPnL
from src.Research.Hedging_Optimization import (
    generate_scenarios,
    risk_metrics,
)


def run_policy(spots, orders, policy, risk_aversion=1.0):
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
        hedge_threshold=0,
        hedge_policy=policy,
        hedge_volatility=0.25,
        hedge_risk_aversion=risk_aversion,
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
            price = (
                fair * 1.0025
                if side == "BUY"
                else fair * 0.9975
            )

            result = desk.execute_client_order(
                "TL01", side, quantity, price, spot
            )
            record(result)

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
        "max_drawdown": float(
            np.max(np.maximum.accumulate(pnl_path) - pnl_path)
        ),
    }


def main():
    scenarios = generate_scenarios(
        n_simulations=500,
        seed=2027,
    )

    records = []

    strategies = [
        ("systematic", "threshold", 1.0),
        ("optimal_lambda_0.1", "optimal", 0.1),
        ("optimal_lambda_1", "optimal", 1.0),
        ("optimal_lambda_10", "optimal", 10.0),
    ]

    for simulation, (spots, orders) in enumerate(scenarios):
        for name, policy, risk_aversion in strategies:
            result = run_policy(
                spots,
                orders,
                policy,
                risk_aversion,
            )

            records.append({
                "simulation": simulation,
                "strategy": name,
                **result,
            })

    df = pd.DataFrame(records)
    rows = []

    for strategy, group in df.groupby("strategy", sort=False):
        metrics = risk_metrics(group["final_pnl"])

        rows.append({
            "strategy": strategy,
            **metrics,
            "mean_cost": group["hedge_costs"].mean(),
            "mean_trades": group["hedge_trades"].mean(),
            "mean_abs_delta": group["mean_abs_delta"].mean(),
            "mean_drawdown": group["max_drawdown"].mean(),
        })

    summary = pd.DataFrame(rows)

    print("\n===== OPTIMAL HEDGING MONTE CARLO =====")
    print("500 common scenarios | 100 steps | 5 bps hedge costs")
    print(summary.round(3).to_string(index=False))

    baseline = df.loc[
        df["strategy"] == "systematic"
    ].set_index("simulation")["final_pnl"]

    print("\n===== PAIRED P&L DIFFERENCES =====")

    for name, _, _ in strategies[1:]:
        alternative = df.loc[
            df["strategy"] == name
        ].set_index("simulation")["final_pnl"]

        difference = alternative - baseline

        print(
            f"{name}: "
            f"mean={difference.mean():.3f}, "
            f"std={difference.std(ddof=1):.3f}, "
            f"win_rate={(difference > 0).mean():.1%}"
        )

    summary.to_csv(
        "src/Research/optimal_hedging_summary.csv",
        index=False,
    )

    df.to_csv(
        "src/Research/optimal_hedging_scenarios.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
