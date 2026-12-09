"""Frozen, paired out-of-sample inference: Delta-5 vs hard limits.

Primary estimand: difference in lower-tail 5% mean P&L (Delta-5 minus hard-only).
A positive value means less severe downside under the selected policy.
The paired percentile bootstrap resamples entire scenario pairs, never events.
The primary comparison, sample size, seeds and method are fixed before execution.
All conclusions are conditional on synthetic GBM, client demand and liquidity.
"""
import argparse
from math import ceil, sqrt
from statistics import mean, stdev

import numpy as np

from src.Research.Client_Flow_MonteCarlo import requests, simulate
from src.Research.Delta_Rehedge_Holdout import tail_mean

PATHS = 1000
EVENTS = 24
START_SEED = 2_000_000  # disjoint from all prior calibration/audit samples
BOOTSTRAPS = 2000
BOOTSTRAP_SEED = 8_912_026
ALPHA = 0.05
LIMITS = (25.0, 2.0, 40.0)


def paired_sample(n_paths=PATHS, n_events=EVENTS, seed=START_SEED):
    if type(n_paths) is not int or n_paths < 20:
        raise ValueError("n_paths must be an integer >= 20 (at least one 5% tail path)")
    if type(n_events) is not int or n_events < 1:
        raise ValueError("n_events must be a positive integer")
    if type(seed) is not int or seed < START_SEED:
        raise ValueError("seed must be >= 2000000 to avoid previously inspected samples")
    baseline, selected, drag_baseline, drag_selected = [], [], [], []
    for i in range(n_paths):
        flow = requests(seed=seed + i, n=n_events)
        runs = []
        for trigger in (None, 5.0):
            runs.append(simulate(
                flow, policy="fixed", limits=LIMITS, partial_fills=True,
                max_client_inventory=1000, elapsed_years=1/252,
                auto_rehedge=True, rehedge_delta_trigger=trigger))
        baseline.append(runs[0]["pnl"])
        selected.append(runs[1]["pnl"])
        drag_baseline.append(runs[0]["hedge_drag"])
        drag_selected.append(runs[1]["hedge_drag"])
    return {"baseline": np.asarray(baseline, dtype=float),
            "delta5": np.asarray(selected, dtype=float),
            "drag_baseline": np.asarray(drag_baseline, dtype=float),
            "drag_delta5": np.asarray(drag_selected, dtype=float)}


def infer(sample, bootstrap_reps=BOOTSTRAPS, bootstrap_seed=BOOTSTRAP_SEED):
    if type(bootstrap_reps) is not int or bootstrap_reps < 100:
        raise ValueError("At least 100 bootstrap resamples required")
    if type(bootstrap_seed) is not int or bootstrap_seed < 0:
        raise ValueError("bootstrap_seed must be nonnegative integer")
    arrays = [np.asarray(sample[k], dtype=float) for k in
              ("baseline", "delta5", "drag_baseline", "drag_delta5")]
    n = len(arrays[0])
    if n < 20 or any(len(a) != n or not np.isfinite(a).all() for a in arrays):
        raise ValueError("All four paired arrays must be finite, same length >= 20")
    base, selected, drag_base, drag_selected = arrays
    difference = selected - base
    drag_diff = drag_selected - drag_base
    k = ceil(ALPHA*n)
    es_base = float(np.mean(np.partition(base, k-1)[:k]))
    es_selected = float(np.mean(np.partition(selected, k-1)[:k]))
    primary = es_selected - es_base
    rng = np.random.default_rng(bootstrap_seed)
    boot = np.empty(bootstrap_reps)
    for i in range(bootstrap_reps):
        ix = rng.integers(0, n, size=n)
        b, s = base[ix], selected[ix]
        boot[i] = np.mean(np.partition(s, k-1)[:k]) - np.mean(np.partition(b, k-1)[:k])
    lo, hi = np.quantile(boot, (0.025, 0.975))
    mean_diff = float(np.mean(difference))
    mean_half = 1.96 * float(np.std(difference, ddof=1)) / sqrt(n)
    drag_mean = float(np.mean(drag_diff))
    drag_half = 1.96 * float(np.std(drag_diff, ddof=1)) / sqrt(n)
    # Bootstrap tail-CI is primary; mean/drag normal CIs are secondary/descriptive.
    return {
        "n": n, "primary_es5_difference": primary,
        "es5_baseline": es_base, "es5_delta5": es_selected,
        "primary_ci95": (float(lo), float(hi)),
        "primary_conclusion": ("improvement" if lo > 0 else
                               "deterioration" if hi < 0 else "inconclusive"),
        "mean_difference": mean_diff,
        "mean_ci95": (mean_diff-mean_half, mean_diff+mean_half),
        "hedge_drag_difference": drag_mean,
        "hedge_drag_ci95": (drag_mean-drag_half, drag_mean+drag_half),
        "loss_rate_baseline": float(np.mean(base < 0)),
        "loss_rate_delta5": float(np.mean(selected < 0)),
        "bootstrap_reps": bootstrap_reps,
    }


def demo(argv=None):
    parser = argparse.ArgumentParser(description="Frozen synthetic paired risk inference")
    parser.add_argument("--paths", type=int, default=PATHS)
    parser.add_argument("--events", type=int, default=EVENTS)
    parser.add_argument("--seed", type=int, default=START_SEED)
    parser.add_argument("--bootstrap", type=int, default=BOOTSTRAPS)
    args = parser.parse_args(argv)
    result = infer(paired_sample(args.paths, args.events, args.seed),
                   bootstrap_reps=args.bootstrap)
    print("="*88)
    print("FINAL PAIRED INFERENCE | DELTA 5 VS HARD LIMITS | SYNTHETIC")
    print(f"Predeclared: {args.paths} paired paths x {args.events} events | seed {args.seed}"
          f" | {args.bootstrap} paired bootstrap resamples")
    print("Primary: difference in lower 5% mean P&L (positive = less severe losses)")
    print(f"ES-like tail mean: hard {result['es5_baseline']:+.2f} USD"
          f" | Delta 5 {result['es5_delta5']:+.2f} USD")
    print(f"PRIMARY difference: {result['primary_es5_difference']:+.2f} USD"
          f" | paired bootstrap 95% CI [{result['primary_ci95'][0]:+.2f},"
          f" {result['primary_ci95'][1]:+.2f}]"
          f" | {result['primary_conclusion'].upper()}")
    print(f"Secondary paired mean P&L difference: {result['mean_difference']:+.2f} USD"
          f" | normal 95% CI [{result['mean_ci95'][0]:+.2f},"
          f" {result['mean_ci95'][1]:+.2f}]")
    print(f"Secondary mean hedge-drag difference: {result['hedge_drag_difference']:+.2f} USD"
          f" | normal 95% CI [{result['hedge_drag_ci95'][0]:+.2f},"
          f" {result['hedge_drag_ci95'][1]:+.2f}]")
    print(f"Loss frequency: hard {result['loss_rate_baseline']:.1%}"
          f" | Delta 5 {result['loss_rate_delta5']:.1%}")
    print("95% percentile bootstrap is approximate, particularly for 5% tails;"
          " no multiple-comparison claims for secondary metrics.")
    print("Simulation-only inference; no real-world alpha, no model-risk CI.")
    print("="*88)
    return result


if __name__ == "__main__":
    demo()
