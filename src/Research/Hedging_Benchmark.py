import numpy as np
import pandas as pd

from src.Risk.Portfolio_PnL import PortfolioPnL


def run_strategy(spot_path, threshold):
    positions = [{
        "id": "TL01",
        "type": "turbo_long",
        "qty": 0,
        "barrier": 70,
        "financing": 70,
        "ratio": 10,
    }]

    desk = PortfolioPnL(
        positions=positions,
        initial_spot=float(spot_path[0]),
        hedge_cost_bps=5,
        hedge_threshold=threshold,
    )

    # Initial client purchase: desk sells 100 Turbos.
    initial_fair = (float(spot_path[0]) - 70) / 10
    initial_order = desk.execute_client_order(
        "TL01", "BUY", 100,
        initial_fair * 1.005,
        float(spot_path[0]),
    )

    hedge_costs = initial_order["hedge_cost"]
    hedge_trades = int(abs(initial_order["hedge_trade"]) > 1e-12)

    delta_exposure = []

    for spot in spot_path[1:]:
        result = desk.update(float(spot))

        hedge_costs += result["hedge_cost"]
        hedge_trades += int(abs(result["hedge_trade"]) > 1e-12)

        net_delta = (
            result["stock_hedge"]
            + desk.tracker.history[-1]["product_delta"]
        )
        delta_exposure.append(abs(net_delta))

    return {
        "threshold": threshold,
        "final_pnl": desk.history[-1]["pnl"],
        "hedge_costs": hedge_costs,
        "hedge_trades": hedge_trades,
        "mean_abs_delta": np.mean(delta_exposure),
    }


def main():
    rng = np.random.default_rng(42)

    # Simplified geometric Brownian motion.
    n_steps = 100
    volatility = 0.25
    dt = 1 / 252

    shocks = rng.normal(size=n_steps)
    log_returns = (
        -0.5 * volatility**2 * dt
        + volatility * np.sqrt(dt) * shocks
    )

    spots = 100 * np.exp(
        np.r_[0, np.cumsum(log_returns)]
    )

    results = [
        run_strategy(spots, threshold=0),
        run_strategy(spots, threshold=20),
    ]

    print("\n===== HEDGING STRATEGY BENCHMARK =====")
    print(pd.DataFrame(results).to_string(index=False))


if __name__ == "__main__":
    main()
