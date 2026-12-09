"""Independent out-of-sample audit of the frozen Delta-5 policy.

Usage: uv run python -m src.Research.Stochastic_Audit
The 1000 evaluation seeds are disjoint from original train/holdout ranges.
No parameter is tuned using these results.
"""
from math import ceil, sqrt
from statistics import mean, stdev

from src.Research.Random_Session import run, EVENTS
from src.Research.Delta_Rehedge_Holdout import empirical_quantile, tail_mean

AUDIT_SEED = 1_000_000
AUDIT_PATHS = 1000
TRAIN_START, TRAIN_COUNT = 52026, 60
HOLDOUT_START, HOLDOUT_COUNT = 252026, 100


def audit(n_paths=AUDIT_PATHS, seed=AUDIT_SEED, n_events=EVENTS):
    if isinstance(n_paths, bool) or not isinstance(n_paths, int) or n_paths < 2:
        raise ValueError("n_paths must be an integer >= 2")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if isinstance(n_events, bool) or not isinstance(n_events, int) or n_events < 1:
        raise ValueError("n_events must be a positive integer")
    end = seed + n_paths
    for start, count in ((TRAIN_START, TRAIN_COUNT), (HOLDOUT_START, HOLDOUT_COUNT)):
        if seed < start + count and start < end:
            raise ValueError("Audit seed range overlaps original training or holdout")
    pnls = []
    drags = []
    losses = 0
    for i in range(n_paths):
        result = run(seed + i, n_events)
        pnl = result["pnl"]
        pnls.append(pnl)
        drags.append(result["hedge_drag"])
        losses += pnl < 0
    avg, sd = mean(pnls), stdev(pnls)
    # Independent-path normal approximation for the sample mean.
    mean_ci = (avg - 1.96 * sd / sqrt(n_paths),
               avg + 1.96 * sd / sqrt(n_paths))
    p = losses / n_paths
    # Wilson score interval for the binomial loss proportion.
    z = 1.96
    denom = 1 + z*z/n_paths
    center = (p + z*z/(2*n_paths)) / denom
    half = z*sqrt(p*(1-p)/n_paths + z*z/(4*n_paths*n_paths)) / denom
    return {
        "seed": seed, "n_paths": n_paths, "n_events": n_events,
        "mean_pnl": avg, "std_pnl": sd, "mean_ci95": mean_ci,
        "losses": losses, "loss_rate": p,
        "loss_rate_ci95": (center-half, center+half),
        "p05": empirical_quantile(pnls, .05),
        "worst_5pct_mean": tail_mean(pnls),
        "min_pnl": min(pnls), "max_pnl": max(pnls),
        "mean_hedge_drag": mean(drags),
    }


def demo():
    s = audit()
    print("="*94)
    print("INDEPENDENT STOCHASTIC AUDIT | FROZEN DELTA 5 | SYNTHETIC")
    print(f"Paths: {s['n_paths']} | Events/path: {s['n_events']} | Seed range:"
          f" {s['seed']}..{s['seed']+s['n_paths']-1}")
    print(f"Mean P&L: {s['mean_pnl']:+.2f} USD | Std: {s['std_pnl']:.2f}"
          f" | Approx. 95% CI mean: [{s['mean_ci95'][0]:+.2f}, {s['mean_ci95'][1]:+.2f}]")
    print(f"Losses: {s['losses']}/{s['n_paths']} ({s['loss_rate']:.1%})"
          f" | Wilson 95% CI: [{s['loss_rate_ci95'][0]:.1%}, {s['loss_rate_ci95'][1]:.1%}]")
    print(f"P05: {s['p05']:+.2f} USD | Worst 5% mean: {s['worst_5pct_mean']:+.2f} USD")
    print(f"Min: {s['min_pnl']:+.2f} | Max: {s['max_pnl']:+.2f}"
          f" | Mean hedge drag: {s['mean_hedge_drag']:.2f} USD")
    print("Original 100-path holdout: mean +111.18 USD, loss rate 14%;"
          " compare as estimates, not guaranteed population values.")
    print("Confidence intervals quantify Monte Carlo sampling only, not model uncertainty.")
    print("No strategy re-selection, no real data, no evidence of real-world alpha.")
    print("="*94)
    return s


if __name__ == "__main__":
    demo()
