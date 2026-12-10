"""Inventory-aware quoting: out-of-sample economics, not just hedge frequency.

Run: uv run python -m src.Research.Inventory_Skew_Study
Synthetic client reservation prices; common random numbers; no empirical calibration.
"""
from math import ceil
from statistics import mean
import numpy as np
from src.Research.Client_Flow_MonteCarlo import requests, simulate

GRID = (0., 0.0000005, 0.000001, 0.000002, 0.000004)
SEED = 3_100_000

def run_policy(flow, skew):
    return simulate(flow, policy="inventory", inventory_skew=skew,
                    max_client_inventory=1000, partial_fills=True,
                    elapsed_years=1/252, auto_rehedge=True,
                    rehedge_delta_trigger=5.)

def generate(n, start, events):
    return tuple(requests(start + i, events) for i in range(n))

def score(runs):
    # Penalize mark-to-market dispersion; same objective for all candidate skews.
    p = np.array([r["pnl"] for r in runs])
    return float(p.mean() - .25 * p.std(ddof=1))

def bootstrap_difference(a, b, reps=2000, seed=SEED + 99):
    """Paired percentile CI on mean differences, resampling whole sessions."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape or a.ndim != 1 or len(a) < 2:
        raise ValueError("Expected paired session arrays")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(a), (reps, len(a)))
    samples = (a-b)[indices].mean(axis=1)
    return tuple(float(x) for x in np.quantile(samples, [.025, .975]))

def metrics(runs):
    p = np.array([r["pnl"] for r in runs])
    return {
        "mean_pnl": float(p.mean()),
        "p05": float(np.quantile(p, .05)),
        "hedge_drag": mean(r["hedge_drag"] for r in runs),
        "client_edge": mean(r["client_edge"] for r in runs),
        "fill_rate": mean(r["filled_quantity"]/r["requested_quantity"] for r in runs),
        "hedges": mean(r["hedges"] for r in runs),
        "price_declines": mean(r["price_declines"] for r in runs),
        "risk_declines": mean(r["risk_declines"] for r in runs),
    }

def study(train_n=80, test_n=160, events=24, bootstrap=2000):
    if min(train_n, test_n) < 2 or events < 1 or bootstrap < 100:
        raise ValueError("Invalid study size")
    train = generate(train_n, SEED, events)
    calibration = [(s, score([run_policy(f, s) for f in train])) for s in GRID]
    selected = max(calibration, key=lambda x: x[1])[0]
    # Untouched holdout; baseline and selected policy see identical latent requests.
    test = generate(test_n, SEED + 100_000, events)
    base = [run_policy(f, 0.) for f in test]
    candidate = [run_policy(f, selected) for f in test]
    keys = ("pnl", "hedge_drag", "client_edge")
    diffs = {k: [c[k]-b[k] for b, c in zip(base, candidate)] for k in keys}
    return {
        "selected": selected, "calibration": calibration,
        "baseline": metrics(base), "candidate": metrics(candidate),
        "paired": {k: {"mean": mean(diffs[k]),
                       "ci95": bootstrap_difference(
                           [c[k] for c in candidate], [b[k] for b in base],
                           bootstrap, SEED+100+i)}
                   for i, k in enumerate(keys)},
        "train_n": train_n, "test_n": test_n, "events": events,
    }

def main():
    r = study()
    print("="*78)
    print("INVENTORY-AWARE QUOTING | PAIRED OUT-OF-SAMPLE ECONOMICS | SYNTHETIC")
    print("="*78)
    print(f"Calibration: {r['train_n']} sessions | Holdout: {r['test_n']} sessions | {r['events']} events")
    print("Calibration score = mean P&L - 0.25 * standard deviation of P&L")
    for skew, value in r["calibration"]:
        print(f"  Skew {skew:.7f}: score {value:+.3f}")
    print(f"Selected skew: {r['selected']:.7f}")
    for label in ("baseline", "candidate"):
        print(f"\n{label.upper()}")
        for k, v in r[label].items():
            print(f"  {k:<17} {v:+.4f}")
    print("\nPAIRED DIFFERENCES (inventory skew minus symmetric quoting)")
    for k, value in r["paired"].items():
        lo, hi = value["ci95"]
        print(f"  {k:<17} {value['mean']:+.3f} | bootstrap 95% CI [{lo:+.3f}, {hi:+.3f}]")
    if r["selected"] == 0:
        print("RESULT: calibration chose no skew; no evidence here for an improvement.")
    else:
        lo, hi = r["paired"]["pnl"]["ci95"]
        print("RESULT: holdout mean P&L difference is",
              "positive" if lo > 0 else "negative" if hi < 0 else "inconclusive",
              "at the stated interval level.")
    print("LIMITATIONS: synthetic GBM and exogenous client willingness; no live fill model.")
    print("CI describes simulation sampling only, not real-market model uncertainty.")
    print("="*78)
    return r

if __name__ == "__main__":
    main()
