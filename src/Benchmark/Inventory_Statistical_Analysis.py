
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ttest_1samp, t
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "data" / "reports" / "inventory_quoting_results.csv"
OUTPUT = ROOT / "data" / "reports" / "inventory_statistical_analysis.csv"

BASELINE = "Fixed Quoting"
STRATEGIES = ["Inventory Low", "Inventory High"]

METRICS = {
    "final_pnl": "P&L",
    "mean_abs_inventory": "Inventory",
    "max_drawdown": "Drawdown",
    "rejected_orders": "Rejected Orders",
    "executed_orders": "Executed Orders",
}


def paired_test(differences):
    """Paired t-test and 95% confidence interval."""
    d = np.asarray(differences, dtype=float)
    d = d[np.isfinite(d)]

    n = len(d)

    if n < 2:
        raise ValueError("At least two paired observations are required.")

    mean = float(np.mean(d))
    std = float(np.std(d, ddof=1))

    if np.isclose(std, 0.0, atol=1e-12):
        if np.isclose(mean, 0.0, atol=1e-12):
            return mean, mean, mean, 1.0, n
        return mean, mean, mean, 0.0, n

    standard_error = std / np.sqrt(n)
    critical_value = t.ppf(0.975, df=n - 1)

    ci_lower = mean - critical_value * standard_error
    ci_upper = mean + critical_value * standard_error

    p_value = float(ttest_1samp(d, popmean=0).pvalue)

    return mean, ci_lower, ci_upper, p_value, n


def run_analysis():
    df = pd.read_csv(INPUT)

    results = []

    for metric, metric_label in METRICS.items():

        pivot = df.pivot(
            index=["product", "seed"],
            columns="strategy",
            values=metric,
        )

        for product in df["product"].unique():

            product_data = pivot.loc[product]

            for strategy in STRATEGIES:

                paired = product_data[
                    [BASELINE, strategy]
                ].dropna()

                differences = (
                    paired[strategy] - paired[BASELINE]
                )

                mean, low, high, p_value, n = paired_test(
                    differences
                )

                results.append({
                    "product": product,
                    "metric": metric_label,
                    "strategy": strategy,
                    "n": n,
                    "mean_difference": mean,
                    "ci_95_lower": low,
                    "ci_95_upper": high,
                    "p_value": p_value,
                })

    results = pd.DataFrame(results)

    # Holm correction within each metric family:
    # 6 products x 2 strategies = 12 tests.
    results["p_value_holm"] = np.nan
    results["significant_holm"] = False

    for metric in results["metric"].unique():

        mask = results["metric"] == metric

        rejected, adjusted_p, _, _ = multipletests(
            results.loc[mask, "p_value"],
            alpha=0.05,
            method="holm",
        )

        results.loc[mask, "p_value_holm"] = adjusted_p
        results.loc[mask, "significant_holm"] = rejected

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(OUTPUT, index=False)

    print("\n" + "=" * 85)
    print("INVENTORY-AWARE QUOTING | PAIRED STATISTICAL ANALYSIS".center(85))
    print("=" * 85)

    for metric in METRICS.values():

        subset = results[
            results["metric"] == metric
        ].copy()

        print(f"\n===== {metric.upper()} =====\n")

        print(
            subset[
                [
                    "product",
                    "strategy",
                    "mean_difference",
                    "ci_95_lower",
                    "ci_95_upper",
                    "p_value_holm",
                    "significant_holm",
                ]
            ].round(4).to_string(index=False)
        )

    print(f"\nResults saved to: {OUTPUT}")


if __name__ == "__main__":
    run_analysis()
