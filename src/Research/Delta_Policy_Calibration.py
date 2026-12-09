"""Pre-registered synthetic Delta rehedging policy calibration.

Run: uv run python -m src.Research.Delta_Policy_Calibration

Select one of three existing policies using training paths only. The holdout
is generated from a disjoint seed range and is evaluated only after selection.
This is policy tuning *inside a synthetic model*, not calibration to real data.
"""
from math import isfinite, sqrt
from statistics import mean, stdev

from src.Research.Delta_Rehedge_Comparison import compare, POLICIES
from src.Research.Delta_Rehedge_Holdout import empirical_quantile, tail_mean

TRAIN_SEED = 52026
TEST_SEED = 252026
TRAIN_PATHS = 60
TEST_PATHS = 100
EVENTS = 24
RISK_PENALTY = 0.5  # fixed before holdout: USD per USD of P&L std


def summarize(runs):
    pnls = [run["pnl"] for run in runs]
    if len(pnls) < 2:
        raise ValueError("At least two paths required")
    return {
        "mean_pnl": mean(pnls),
        "std_pnl": stdev(pnls),
        "p05": empirical_quantile(pnls, .05),
        "worst_5pct_mean": tail_mean(pnls),
        "loss_rate": sum(p < 0 for p in pnls) / len(pnls),
        "mean_hedge_drag": mean(run["hedge_drag"] for run in runs),
        "mean_rehedges": mean(run["rehedge_count"] for run in runs),
        "mean_abs_end_delta": mean(abs(run["final"]["risk"][0]) for run in runs),
    }


def calibrate(train_paths=TRAIN_PATHS, test_paths=TEST_PATHS,
              n_events=EVENTS, train_seed=TRAIN_SEED, test_seed=TEST_SEED,
              risk_penalty=RISK_PENALTY):
    for count in (train_paths, test_paths):
        if isinstance(count, bool) or not isinstance(count, int) or count < 2:
            raise ValueError("Each split needs at least two paths")
    if isinstance(n_events, bool) or not isinstance(n_events, int) or n_events < 1:
        raise ValueError("At least one event required")
    for seed in (train_seed, test_seed):
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("Seeds must be integers")
    if (train_seed < test_seed + test_paths and
            test_seed < train_seed + train_paths):
        raise ValueError("Train and holdout seed ranges must not overlap")
    if not isfinite(risk_penalty) or risk_penalty < 0:
        raise ValueError("Risk penalty must be finite and nonnegative")

    train = compare(n_scenarios=train_paths, n_events=n_events, seed=train_seed)
    train_stats = {name: summarize(runs) for name, runs in train["runs"].items()}
    # Fixed objective: mean P&L - 0.5 * standard deviation of P&L.
    # Deterministic tie break follows the declared policy order.
    scores = {name: s["mean_pnl"] - risk_penalty * s["std_pnl"]
              for name, s in train_stats.items()}
    selected = max(POLICIES, key=lambda name: scores[name])

    holdout = compare(n_scenarios=test_paths, n_events=n_events, seed=test_seed)
    holdout_stats = {name: summarize(runs) for name, runs in holdout["runs"].items()}
    diffs = [a["pnl"] - b["pnl"] for a, b in zip(
        holdout["runs"][selected], holdout["runs"]["hard_limits_only"])]
    avg = mean(diffs)
    half = 1.96 * stdev(diffs) / sqrt(len(diffs))
    return {
        "selected": selected, "risk_penalty": risk_penalty,
        "train": train_stats, "train_scores": scores,
        "holdout": holdout_stats,
        "holdout_paired_vs_hard": {"mean_difference": avg,
                                   "ci95": (avg - half, avg + half)},
        "train_seed": train_seed, "test_seed": test_seed,
        "train_paths": train_paths, "test_paths": test_paths,
        "n_events": n_events,
    }


def demo():
    result = calibrate()
    print("=" * 96)
    print("ETP DESK | DELTA HEDGING POLICY CALIBRATION | SYNTHETIC")
    print(f"Training: {result['train_paths']} paths, seed {result['train_seed']} "
          f"| Independent holdout: {result['test_paths']} paths, seed {result['test_seed']}")
    print(f"Shared client flows: {result['n_events']} events per path")
    print("Predefined selection score: mean P&L - 0.50 x P&L standard deviation.")
    print("TRAINING | choose once; no holdout tuning")
    for name in POLICIES:
        s = result["train"][name]
        print(f"  {name:<20} score={result['train_scores'][name]:>9.2f}"
              f" | mean={s['mean_pnl']:>9.2f} | std={s['std_pnl']:>9.2f}"
              f" | hedge drag={s['mean_hedge_drag']:>7.2f}")
    print(f"SELECTED: {result['selected']}")
    print("HOLDOUT | all policies shown for transparency, no reselection")
    for name in POLICIES:
        s = result["holdout"][name]
        print(f"  {name:<20} mean={s['mean_pnl']:>9.2f}"
              f" | P05={s['p05']:>9.2f} | worst 5%={s['worst_5pct_mean']:>9.2f}"
              f" | loss={s['loss_rate']:>6.1%} | drag={s['mean_hedge_drag']:>7.2f}")
    d = result["holdout_paired_vs_hard"]
    print(f"Selected vs hard-only: paired mean difference {d['mean_difference']:+.2f} USD"
          f" | normal 95% CI [{d['ci95'][0]:+.2f}, {d['ci95'][1]:+.2f}]")
    print("No evidence of superiority if CI includes zero; selected=baseline gives zero difference.")
    print("Synthetic assumptions; no real-market calibration or proven alpha.")
    print("=" * 96)


if __name__ == "__main__":
    demo()
