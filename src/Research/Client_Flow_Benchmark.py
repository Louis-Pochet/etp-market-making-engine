import numpy as np
import pandas as pd

from src.Risk.Portfolio_PnL import PortfolioPnL


def run_strategy(spots, orders, threshold):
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
        hedge_threshold=threshold,
    )

    total_cost = 0.0
    hedge_trades = 0
    abs_deltas = []
    pnl_path = []

    def record_hedge(result):
        nonlocal total_cost, hedge_trades
        total_cost += result["hedge_cost"]
        hedge_trades += int(abs(result["hedge_trade"]) > 1e-12)

    for step, spot in enumerate(spots):
        spot = float(spot)

        if step > 0:
            result = desk.update(spot)
            record_hedge(result)

        for side, quantity in orders.get(step, []):
            fair = max((spot - 50) / 10, 0.0)

            # Symmetric client spread of 50 bps.
            price = (
                fair * 1.0025
                if side == "BUY"
                else fair * 0.9975
            )

            result = desk.execute_client_order(
                "TL01", side, quantity, price, spot
            )
            record_hedge(result)

        product_delta = sum(
            p["qty"] / p["ratio"]
            for p in desk.positions
            if p["id"] not in desk.tracker.stopped_ids
        )

        net_delta = product_delta + desk.tracker.stock_hedge
        abs_deltas.append(abs(net_delta))
        pnl_path.append(desk.history[-1]["pnl"])

    return {
        "threshold": threshold,
        "final_pnl": pnl_path[-1],
        "hedge_costs": total_cost,
        "hedge_trades": hedge_trades,
        "mean_abs_delta": np.mean(abs_deltas),
        "max_drawdown": np.max(
            np.maximum.accumulate(pnl_path) - pnl_path
        ),
    }


def main():
    rng = np.random.default_rng(42)

    n_simulations = 500
    n_steps = 100
    volatility = 0.25
    dt = 1 / 252

    results = []

    for simulation in range(n_simulations):
        shocks = rng.normal(size=n_steps)

        spots = 100 * np.exp(
            np.r_[
                0,
                np.cumsum(
                    -0.5 * volatility**2 * dt
                    + volatility * np.sqrt(dt) * shocks
                ),
            ]
        )

        orders = {}

        for step in range(1, n_steps + 1):
            if rng.random() < 0.4:
                side = rng.choice(["BUY", "SELL"])
                quantity = int(rng.choice([50, 100, 150]))
                orders[step] = [(side, quantity)]

        for threshold in (0, 10, 20):
            result = run_strategy(spots, orders, threshold)
            result["simulation"] = simulation
            results.append(result)

    df = pd.DataFrame(results)

    summary = df.groupby("threshold").agg(
        mean_pnl=("final_pnl", "mean"),
        std_pnl=("final_pnl", "std"),
        min_pnl=("final_pnl", "min"),
        mean_cost=("hedge_costs", "mean"),
        mean_trades=("hedge_trades", "mean"),
        mean_abs_delta=("mean_abs_delta", "mean"),
        mean_drawdown=("max_drawdown", "mean"),
    )

    print("\n===== CLIENT FLOW HEDGING RESEARCH =====")
    print(summary.round(4).to_string())

    df.to_csv(
        "src/Research/client_flow_mc_results.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
