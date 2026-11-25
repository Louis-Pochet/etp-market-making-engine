
from scipy.stats import ttest_1samp
from statsmodels.stats.multitest import multipletests
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

path = ROOT / "data/reports/hedging_benchmark_results.csv"
df = pd.read_csv(path)

pivot = df.pivot(
    index=["product", "seed"],
    columns="strategy",
    values="final_pnl",
)

comparisons = []

for product in df["product"].unique():
    data = pivot.loc[product]

    baseline = data["Full Hedging"]

    for strategy in ["Threshold 20", "Threshold 50", "No Hedging"]:
        difference = data[strategy] - baseline

        n = len(difference)
        mean = difference.mean()
        std = difference.std(ddof=1)

        standard_error = std / np.sqrt(n)

        ci_lower = mean - 1.96 * standard_error
        ci_upper = mean + 1.96 * standard_error

        comparisons.append({
            "product": product,
            "strategy": strategy,
            "mean_pnl_difference": mean,
            "ci_95_lower": ci_lower,
            "ci_95_upper": ci_upper,
            "significant_95": not (ci_lower <= 0 <= ci_upper),
            "p_value": ttest_1samp(difference, popmean=0).pvalue,
        })

results = pd.DataFrame(comparisons)

results["p_value_holm"] = multipletests(
    results["p_value"],
    alpha=0.05,
    method="holm",
)[1]

results["significant_holm"] = (
    results["p_value_holm"] < 0.05
)

print("\n===== PAIRED STRATEGY COMPARISON =====\n")
print(results.round(4).to_string(index=False))

output = ROOT / "data/reports/statistical_comparison.csv"
results.to_csv(output, index=False)
