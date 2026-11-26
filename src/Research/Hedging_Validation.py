import numpy as np
import pandas as pd

from src.Research.Client_Flow_Benchmark import run_strategy
from src.Research.Hedging_Optimization import (
    generate_scenarios,
    risk_metrics,
)


THRESHOLDS = [0, 5, 10, 15, 20, 25, 30]
RISK_AVERSION = 0.25


def evaluate_scenarios(scenarios, sample_name):
    records = []

    for simulation, (spots, orders) in enumerate(scenarios):
        for threshold in THRESHOLDS:
            result = run_strategy(spots, orders, threshold)

            records.append({
                "sample": sample_name,
                "simulation": simulation,
                **result,
            })

    return pd.DataFrame(records)


def summarize(df):
    rows = []

    for threshold, group in df.groupby("threshold"):
        metrics = risk_metrics(group["final_pnl"])

        rows.append({
            "threshold": threshold,
            **metrics,
            "mean_cost": group["hedge_costs"].mean(),
            "mean_trades": group["hedge_trades"].mean(),
            "mean_abs_delta": group["mean_abs_delta"].mean(),
            "mean_drawdown": group["max_drawdown"].mean(),
        })

    summary = pd.DataFrame(rows)

    summary["score"] = (
        summary["mean_pnl"]
        - RISK_AVERSION * summary["std_pnl"]
    )

    return summary.sort_values("threshold").reset_index(drop=True)


def main():
    train_scenarios = generate_scenarios(
        n_simulations=500,
        seed=42,
    )

    test_scenarios = generate_scenarios(
        n_simulations=500,
        seed=2027,
    )

    train = evaluate_scenarios(train_scenarios, "train")
    test = evaluate_scenarios(test_scenarios, "test")

    train_summary = summarize(train)
    test_summary = summarize(test)

    # Selection is performed exclusively on training scenarios.
    best_threshold = int(
        train_summary.loc[
            train_summary["score"].idxmax(),
            "threshold",
        ]
    )

    print("\n===== TRAINING RESULTS =====")
    print(
        train_summary[
            ["threshold", "mean_pnl", "std_pnl", "es95_loss", "score"]
        ].round(3).to_string(index=False)
    )

    print(f"\nSELECTED THRESHOLD: {best_threshold}")

    print("\n===== OUT-OF-SAMPLE TEST RESULTS =====")
    print(
        test_summary[
            [
                "threshold",
                "mean_pnl",
                "std_pnl",
                "es95_loss",
                "prob_loss",
                "mean_cost",
                "mean_trades",
                "score",
            ]
        ].round(3).to_string(index=False)
    )

    selected = test_summary.loc[
        test_summary["threshold"] == best_threshold
    ].iloc[0]

    baseline = test_summary.loc[
        test_summary["threshold"] == 0
    ].iloc[0]

    print("\n===== OUT-OF-SAMPLE COMPARISON =====")
    print(f"Selected threshold: {best_threshold}")
    print(f"Selected strategy score: {selected['score']:.3f}")
    print(f"Baseline threshold 0 score: {baseline['score']:.3f}")
    print(f"Score difference: {selected['score'] - baseline['score']:.3f}")

    train_summary.to_csv(
        "src/Research/hedging_train_summary.csv",
        index=False,
    )
    test_summary.to_csv(
        "src/Research/hedging_test_summary.csv",
        index=False,
    )


if __name__ == "__main__":
    main()
