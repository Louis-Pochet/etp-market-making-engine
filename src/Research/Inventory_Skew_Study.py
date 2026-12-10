"""Inventory-aware quoting: out-of-sample economics, not just hedge frequency.

Run: uv run python -m src.Research.Inventory_Skew_Study
Synthetic client reservation prices; common random numbers; no empirical calibration.
"""
from math import ceil
from statistics import mean
import numpy as np
from src.Research.Client_Flow_MonteCarlo import requests, simulate

GRID = (0., 0.0000005, 0.000001, 0.000002, 0.000004)
SENSITIVITIES = (5., 20., 50.)
SEED = 3_100_000

def run_policy(flow, skew, sensitivity=20.):
    return simulate(flow, policy="inventory", inventory_skew=skew,
                    max_client_inventory=1000, partial_fills=True,
                    elapsed_years=1/252, auto_rehedge=True,
                    rehedge_delta_trigger=5., price_sensitivity=sensitivity)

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

def study(train_n=40, test_n=80, events=24, bootstrap=2000,
          sensitivities=SENSITIVITIES):
    if min(train_n, test_n) < 2 or events < 1 or bootstrap < 100:
        raise ValueError("Invalid study size")
    train = generate(train_n, SEED, events)
    test = generate(test_n, SEED + 100_000, events)
    scenarios = {}
    for i, sensitivity in enumerate(sensitivities):
        if not np.isfinite(sensitivity) or sensitivity < 0:
            raise ValueError("Invalid sensitivity")
        calibration = [(s, score([run_policy(f, s, sensitivity) for f in train]))
                       for s in GRID]
        selected = max(calibration, key=lambda x: x[1])[0]
        base = [run_policy(f, 0., sensitivity) for f in test]
        candidate = [run_policy(f, selected, sensitivity) for f in test]
        keys = ("pnl", "hedge_drag", "client_edge")
        paired = {
            k: {"mean": mean(c[k]-b[k] for b, c in zip(base, candidate)),
                "ci95": bootstrap_difference(
                    [c[k] for c in candidate], [b[k] for b in base],
                    bootstrap, SEED + 100 + i*10 + j)}
            for j, k in enumerate(keys)
        }
        scenarios[sensitivity] = {
            "selected": selected, "calibration": calibration,
            "baseline": metrics(base), "candidate": metrics(candidate),
            "paired": paired,
        }
    return {"scenarios": scenarios, "train_n": train_n,
            "test_n": test_n, "events": events, "bootstrap": bootstrap}

def main():
    r = study()
    print("="*84)
    print("INVENTORY-AWARE QUOTING | PRICE-SENSITIVE CLIENT FLOW | SYNTHETIC")
    print("="*84)
    print(f"Calibration {r['train_n']} | untouched holdout {r['test_n']} | "
          f"{r['events']} opportunities/session | {r['bootstrap']} paired bootstraps")
    print("Acceptance probability = exp(-k * max(0, quote distance to BS fair))")
    print("Calibration score = mean P&L - 0.25 * standard deviation of P&L")
    for sensitivity, result in r["scenarios"].items():
        print(f"\nCLIENT PRICE SENSITIVITY k = {sensitivity:g} | selected skew "
              f"{result['selected']:.7f}")
        for label in ("baseline", "candidate"):
            m = result[label]
            print(f"  {label:<10} P&L {m['mean_pnl']:+9.2f} | p05 {m['p05']:+9.2f}"
                  f" | fill {m['fill_rate']:.1%} | hedge drag {m['hedge_drag']:.2f}"
                  f" | client edge {m['client_edge']:.2f}")
        for k, v in result["paired"].items():
            lo, hi = v["ci95"]
            print(f"  Delta {k:<12} {v['mean']:+8.2f} | CI95 [{lo:+.2f}, {hi:+.2f}]")
        lo, hi = result["paired"]["pnl"]["ci95"]
        verdict = ("positive" if lo > 0 else "negative" if hi < 0 else "inconclusive")
        print(f"  Holdout P&L evidence: {verdict}")
    print("\nExploratory sensitivity scenarios: CIs are NOT multiple-testing adjusted.")
    print("Price sensitivity is hypothetical; latent opportunities and volumes exogenous.")
    print("No queue, adverse selection or empirical calibration; no real-world alpha claim.")
    print("="*84)
    return r

if __name__ == "__main__":
    main()
