"""Final study: optimize warrant bid/ask spread and inventory skew on training paths.

Run: uv run python -m src.Research.Optimal_Quoting_Study
Uses the existing desk engine, Black-Scholes pricing, fills, hedge optimizer,
funding and exact cash/MTM P&L. Synthetic price-sensitive client opportunities.
"""
from statistics import mean
import numpy as np
from src.Research.Client_Flow_MonteCarlo import requests, simulate

TRAIN_SEED = 4_100_000
TEST_SEED = 4_200_000
SPREADS = (.01, .02, .03)
SKEWS = (0., .000002, .000004)
BASELINE = (.02, 0.)
SENSITIVITY = 20.
RISK_AVERSION = .002  # USD^-1, variance penalty

def run(flow, spread, skew, sensitivity=SENSITIVITY):
    return simulate(
        flow, policy="inventory", half_spread=spread, inventory_skew=skew,
        price_sensitivity=sensitivity, max_client_inventory=1000,
        partial_fills=True, elapsed_years=1/252, auto_rehedge=True,
        rehedge_delta_trigger=5.)

def objective(pnls, risk_aversion):
    a = np.asarray(pnls, dtype=float)
    if a.ndim != 1 or len(a) < 2 or not np.isfinite(a).all():
        raise ValueError("Need at least two finite P&Ls")
    if not np.isfinite(risk_aversion) or risk_aversion < 0:
        raise ValueError("Invalid risk aversion")
    return float(a.mean() - risk_aversion*a.var(ddof=1))

def summary(runs, risk_aversion):
    p = np.array([r["pnl"] for r in runs])
    return {
        "mean_pnl": float(p.mean()), "std_pnl": float(p.std(ddof=1)),
        "objective": objective(p, risk_aversion),
        "p05": float(np.quantile(p, .05)),
        "fill_rate": mean(r["filled_quantity"]/r["requested_quantity"] for r in runs),
        "hedge_drag": mean(r["hedge_drag"] for r in runs),
        "client_edge": mean(r["client_edge"] for r in runs),
        "hedges": mean(r["hedges"] for r in runs),
    }

def paired_ci(a, b, reps=2000, seed=4_300_000):
    diff = np.asarray(a, float)-np.asarray(b, float)
    if diff.ndim != 1 or len(diff) < 2 or not np.isfinite(diff).all() or reps < 100:
        raise ValueError("Invalid paired bootstrap inputs")
    rng = np.random.default_rng(seed)
    means = np.empty(reps)
    for i in range(reps):
        means[i] = diff[rng.integers(len(diff), size=len(diff))].mean()
    return tuple(float(x) for x in np.quantile(means, [.025, .975]))

def study(n_train=40, n_test=120, events=24, risk_aversion=RISK_AVERSION,
          sensitivity=SENSITIVITY, bootstrap=2000):
    if min(n_train, n_test) < 2 or events < 1 or bootstrap < 100:
        raise ValueError("Invalid study size")
    train = tuple(requests(TRAIN_SEED+i, events) for i in range(n_train))
    grid = []
    for spread in SPREADS:
        for skew in SKEWS:
            pnls = [run(f, spread, skew, sensitivity)["pnl"] for f in train]
            grid.append((spread, skew, objective(pnls, risk_aversion)))
    selected = max(grid, key=lambda x: x[2])[:2]
    # Frozen selection before any test observations are inspected.
    test = tuple(requests(TEST_SEED+i, events) for i in range(n_test))
    baseline = [run(f, *BASELINE, sensitivity) for f in test]
    optimized = [run(f, *selected, sensitivity) for f in test]
    base_pnl = np.array([x["pnl"] for x in baseline])
    opt_pnl = np.array([x["pnl"] for x in optimized])
    return {
        "grid": tuple(grid), "selected": selected, "baseline_params": BASELINE,
        "baseline": summary(baseline, risk_aversion),
        "optimized": summary(optimized, risk_aversion),
        "mean_pnl_difference": float((opt_pnl-base_pnl).mean()),
        "mean_pnl_ci95": paired_ci(opt_pnl, base_pnl, bootstrap),
        "objective_difference": objective(opt_pnl, risk_aversion) -
                                objective(base_pnl, risk_aversion),
        "n_train": n_train, "n_test": n_test, "events": events,
        "sensitivity": sensitivity, "risk_aversion": risk_aversion,
    }

def main():
    r = study()
    print("="*88)
    print("OPTIMAL WARRANT QUOTING | OUT-OF-SAMPLE RISK-RETURN STUDY | SYNTHETIC")
    print("="*88)
    print(f"Training {r['n_train']} | untouched holdout {r['n_test']} | "
          f"{r['events']} opportunities/session | price sensitivity {r['sensitivity']}")
    print(f"Objective: mean P&L - {r['risk_aversion']} * sample variance(P&L)")
    print("Training grid: (half-spread, inventory skew, objective)")
    for spread, skew, value in r["grid"]:
        print(f"  {spread:.3f} | {skew:.7f} | {value:+.2f}")
    print(f"Selected: half-spread {r['selected'][0]:.3f}, skew {r['selected'][1]:.7f}")
    for label in ("baseline", "optimized"):
        m = r[label]
        print(f"\n{label.upper()}:")
        for key, value in m.items():
            print(f"  {key:<16} {value:+.3f}")
    lo, hi = r["mean_pnl_ci95"]
    print(f"\nHoldout paired mean P&L difference: {r['mean_pnl_difference']:+.2f}"
          f" | 95% bootstrap CI [{lo:+.2f}, {hi:+.2f}]")
    print(f"Holdout risk-adjusted objective difference: {r['objective_difference']:+.2f}")
    print("Optimization success in-sample is not evidence of out-of-sample dominance.")
    print("Synthetic exogenous client opportunities; hypothetical price sensitivity;")
    print("no adverse selection, queue position or real market calibration.")
    print("="*88)
    return r

if __name__ == "__main__":
    main()
