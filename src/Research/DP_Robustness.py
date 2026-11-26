import numpy as np
import pandas as pd

from src.Risk.Hedging_Dynamic_Programming import solve_hedging_dp
from src.Risk.Optimal_Hedging_Fixed_Cost import optimal_hedge_fixed_cost


HORIZON = 10
MAX_DELTA = 30
FLOW_SIZE = 5

SPOT = 100.0
VOLATILITY = 0.25
COST_BPS = 5.0
FIXED_COST = 0.25
RISK_AVERSION = 0.01
DT = 1 / 252

N_SIMULATIONS = 5000
PROBABILITIES = [0.2, 0.4, 0.6, 0.8]
STRATEGIES = ["systematic", "one_period", "bellman"]


def main():
    rng = np.random.default_rng(6060)

    states, values, policy = solve_hedging_dp(
        horizon=HORIZON,
        max_delta=MAX_DELTA,
        flow_size=FLOW_SIZE,
        flow_probability=0.4,
        spot=SPOT,
        volatility=VOLATILITY,
        cost_bps=COST_BPS,
        fixed_cost=FIXED_COST,
        risk_aversion=RISK_AVERSION,
        dt=DT,
    )

    a = RISK_AVERSION * VOLATILITY**2 * SPOT**2 * DT
    b = COST_BPS * SPOT / 10000

    results = []

    for probability in PROBABILITIES:
        flows = rng.choice(
            [-FLOW_SIZE, 0, FLOW_SIZE],
            size=(N_SIMULATIONS, HORIZON - 1),
            p=[
                probability / 2,
                1 - probability,
                probability / 2,
            ],
        )

        for simulation in range(N_SIMULATIONS):
            for strategy in STRATEGIES:
                delta = 0
                total_cost = 0.0
                execution_cost = 0.0
                risk_cost = 0.0
                hedge_count = 0
                abs_deltas = []

                for t in range(HORIZON):
                    if strategy == "systematic":
                        trade = -delta

                    elif strategy == "one_period":
                        decision = optimal_hedge_fixed_cost(
                            net_delta=delta,
                            spot=SPOT,
                            volatility=VOLATILITY,
                            transaction_cost_bps=COST_BPS,
                            fixed_cost=FIXED_COST,
                            risk_aversion=RISK_AVERSION,
                            dt=DT,
                        )
                        trade = decision["hedge_trade"]

                    else:
                        index = int(round(delta - states[0]))

                        if not 0 <= index < len(states):
                            raise RuntimeError(
                                f"Delta {delta} outside DP grid"
                            )

                        trade = int(policy[t, index])

                    residual = delta + trade

                    execution = (
                        b * abs(trade)
                        + (
                            FIXED_COST
                            if abs(trade) > 1e-12
                            else 0.0
                        )
                    )

                    risk = 0.5 * a * residual**2

                    total_cost += execution + risk
                    execution_cost += execution
                    risk_cost += risk
                    hedge_count += int(abs(trade) > 1e-12)
                    abs_deltas.append(abs(residual))

                    if t < HORIZON - 1:
                        delta = residual + int(flows[simulation, t])

                results.append({
                    "probability": probability,
                    "simulation": simulation,
                    "strategy": strategy,
                    "total_cost": total_cost,
                    "execution_cost": execution_cost,
                    "risk_cost": risk_cost,
                    "hedge_count": hedge_count,
                    "mean_abs_delta": np.mean(abs_deltas),
                })

    df = pd.DataFrame(results)

    summary = (
        df.groupby(["probability", "strategy"], sort=False)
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

    baseline = (
        df[df["strategy"] == "systematic"]
        [["probability", "simulation", "total_cost"]]
        .rename(columns={"total_cost": "baseline_cost"})
    )

    comparison = df.merge(
        baseline,
        on=["probability", "simulation"],
        validate="many_to_one",
    )

    comparison["savings"] = (
        comparison["baseline_cost"]
        - comparison["total_cost"]
    )

    savings = (
        comparison.groupby(["probability", "strategy"])
        ["savings"]
        .mean()
        .rename("savings_vs_systematic")
        .reset_index()
    )

    summary = summary.merge(
        savings,
        on=["probability", "strategy"],
    )

    print("\n===== BELLMAN ROBUSTNESS BENCHMARK =====")
    print(summary.round(4).to_string(index=False))

    print("\n===== BELLMAN VS ONE-PERIOD =====")

    pivot = df.pivot(
        index=["probability", "simulation"],
        columns="strategy",
        values="total_cost",
    )

    for probability in PROBABILITIES:
        subset = pivot.loc[probability]
        difference = (
            subset["one_period"] - subset["bellman"]
        )

        mean = difference.mean()
        se = difference.std(ddof=1) / np.sqrt(len(difference))

        print(
            f"Flow probability={probability:.0%} | "
            f"Saving={mean:.4f} EUR | "
            f"95% CI=[{mean - 1.96 * se:.4f}, "
            f"{mean + 1.96 * se:.4f}]"
        )

    summary.to_csv(
        "src/Research/dp_robustness_summary.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
