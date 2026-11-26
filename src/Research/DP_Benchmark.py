import numpy as np
import pandas as pd

from src.Risk.Hedging_Dynamic_Programming import solve_hedging_dp
from src.Risk.Optimal_Hedging_Fixed_Cost import optimal_hedge_fixed_cost


def main():
    horizon = 10
    max_delta = 30
    flow_size = 5
    flow_probability = 0.4

    spot = 100.0
    volatility = 0.25
    cost_bps = 5.0
    fixed_cost = 0.25
    risk_aversion = 0.01
    dt = 1 / 252

    n_simulations = 5000
    rng = np.random.default_rng(5050)

    states, values, policy = solve_hedging_dp(
        horizon=horizon,
        max_delta=max_delta,
        flow_size=flow_size,
        flow_probability=flow_probability,
        spot=spot,
        volatility=volatility,
        cost_bps=cost_bps,
        fixed_cost=fixed_cost,
        risk_aversion=risk_aversion,
        dt=dt,
    )

    # Same future client flows for every policy.
    flows = rng.choice(
        [-flow_size, 0, flow_size],
        size=(n_simulations, horizon - 1),
        p=[
            flow_probability / 2,
            1 - flow_probability,
            flow_probability / 2,
        ],
    )

    a = risk_aversion * volatility**2 * spot**2 * dt
    b = cost_bps * spot / 10000

    rows = []

    for simulation in range(n_simulations):
        for strategy in ["systematic", "one_period", "bellman"]:
            delta = 0
            total_cost = 0.0
            execution_costs = 0.0
            risk_costs = 0.0
            hedge_count = 0
            abs_deltas = []

            for t in range(horizon):
                if strategy == "systematic":
                    trade = -delta

                elif strategy == "one_period":
                    result = optimal_hedge_fixed_cost(
                        net_delta=delta,
                        spot=spot,
                        volatility=volatility,
                        transaction_cost_bps=cost_bps,
                        fixed_cost=fixed_cost,
                        risk_aversion=risk_aversion,
                        dt=dt,
                    )
                    trade = result["hedge_trade"]

                else:
                    index = int(delta + max_delta)
                    trade = int(policy[t, index])

                residual = delta + trade

                execution = (
                    b * abs(trade)
                    + (fixed_cost if abs(trade) > 1e-12 else 0.0)
                )
                risk = 0.5 * a * residual**2

                execution_costs += execution
                risk_costs += risk
                total_cost += execution + risk
                hedge_count += int(abs(trade) > 1e-12)
                abs_deltas.append(abs(residual))

                if t < horizon - 1:
                    delta = residual + int(flows[simulation, t])

            rows.append({
                "simulation": simulation,
                "strategy": strategy,
                "total_cost": total_cost,
                "execution_cost": execution_costs,
                "risk_cost": risk_costs,
                "hedge_count": hedge_count,
                "mean_abs_delta": np.mean(abs_deltas),
            })

    df = pd.DataFrame(rows)

    summary = (
        df.groupby("strategy", sort=False)
        .agg(
            mean_total_cost=("total_cost", "mean"),
            std_total_cost=("total_cost", "std"),
            mean_execution_cost=("execution_cost", "mean"),
            mean_risk_cost=("risk_cost", "mean"),
            mean_hedges=("hedge_count", "mean"),
            mean_abs_delta=("mean_abs_delta", "mean"),
        )
        .reset_index()
    )

    print("\n===== MULTI-PERIOD HEDGING BENCHMARK =====")
    print(summary.round(4).to_string(index=False))

    pivot = df.pivot(
        index="simulation",
        columns="strategy",
        values="total_cost",
    )

    print("\n===== PAIRED COST SAVINGS VS SYSTEMATIC =====")

    for strategy in ["one_period", "bellman"]:
        savings = pivot["systematic"] - pivot[strategy]
        mean = savings.mean()
        se = savings.std(ddof=1) / np.sqrt(n_simulations)

        print(
            f"{strategy}: mean={mean:.4f}, "
            f"95% CI=[{mean - 1.96 * se:.4f}, "
            f"{mean + 1.96 * se:.4f}], "
            f"win_rate={(savings > 0).mean():.1%}"
        )

    print("\n===== BELLMAN VS ONE-PERIOD =====")

    savings = pivot["one_period"] - pivot["bellman"]
    mean = savings.mean()
    se = savings.std(ddof=1) / np.sqrt(n_simulations)

    print(
        f"Bellman cost saving: {mean:.4f} EUR | "
        f"95% CI=[{mean - 1.96 * se:.4f}, "
        f"{mean + 1.96 * se:.4f}]"
    )

    summary.to_csv(
        "src/Research/dp_benchmark_summary.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
