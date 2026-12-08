"""Predeclared independent holdout: do not tune parameters on these paths.

Run: uv run python -m src.Research.Independent_Holdout
The seeds are disjoint from the exploratory 2026..2125 sample.
"""
from math import sqrt
from statistics import mean,stdev
from src.Research.Inventory_MonteCarlo import evaluate,POLICIES


def holdout(n_scenarios=100,n_events=24,seed=12026):
    if not isinstance(seed,int) or isinstance(seed,bool) or seed<10000:
        raise ValueError("Holdout seed must be >=10000, disjoint from exploratory seeds")
    result=evaluate(n_scenarios=n_scenarios,n_events=n_events,seed=seed,
                    inventory_cap=1000,partial_fills=True,
                    elapsed_years=1/252,auto_rehedge=True)
    stats={}
    for policy in POLICIES:
        s=result["summaries"][policy]
        pnls=[float(r["pnl"]) for r in s["runs"]]
        n=len(pnls)
        halfwidth=1.96*stdev(pnls)/sqrt(n)
        stats[policy]={
            "mean_pnl":mean(pnls),
            "mean_ci95":(mean(pnls)-halfwidth,mean(pnls)+halfwidth),
            "positive_rate":s["positive_rate"],
            "p05":s["p05_pnl"],
            "std_pnl":s["std_pnl"],
            "mean_fill_rate":s["mean_fill_rate"],
            "total_blocked_rehedges":sum(r["rehedge_blocked"] for r in s["runs"]),
            "total_end_risk_breaches":sum(r["end_risk_breaches"] for r in s["runs"]),
        }
    return {"seed":seed,"n_scenarios":n_scenarios,"n_events":n_events,
            "stats":stats,"paired_vs_fixed":result["paired_vs_fixed"]}


def demo():
    r=holdout()
    print("="*105)
    print("INDEPENDENT HOLDOUT | SYNTHETIC ETP MARKET MAKING | NO RETUNING")
    print("="*105)
    print(f"Seed {r['seed']} | {r['n_scenarios']} independent paths x {r['n_events']} events")
    print(f"{'Policy':<19}{'Mean':>11}{'Mean CI95':>29}{'P05':>12}{'Positive %':>13}{'Breaches':>11}")
    for policy,x in r["stats"].items():
        lo,hi=x["mean_ci95"]
        print(f"{policy:<19}{x['mean_pnl']:>11.2f}"
              f"  [{lo:>9.2f}, {hi:>9.2f}]{x['p05']:>12.2f}"
              f"{100*x['positive_rate']:>12.1f}%{x['total_end_risk_breaches']:>11}")
        if x["total_blocked_rehedges"]:
            print(f"WARNING: {policy} has {x['total_blocked_rehedges']} blocked corrective hedges")
    print("-"*105)
    for policy,x in r["paired_vs_fixed"].items():
        print(f"{policy} - fixed: {x['mean_difference']:+.2f} USD"
              f" | paired CI95 [{x['ci95_low']:+.2f}, {x['ci95_high']:+.2f}]")
    print("CI95 uses asymptotic normal approximation; no multiplicity correction.")
    print("Fixed policy was preferred on exploratory sample, NOT selected on this holdout.")
    print("Synthetic GBM with fixed IV and exogenous client willingness; no order-book, calibration or live P&L.")
    print("No changes to pricing, client flow, or strategy parameters should follow this holdout inspection.")
    print("="*105)


if __name__=="__main__":
    demo()
