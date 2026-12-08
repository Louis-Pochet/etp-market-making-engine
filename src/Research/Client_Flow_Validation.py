"""Paired statistical validation of synthetic ETP quoting policies.

Run: uv run python -m src.Research.Client_Flow_Validation
Intervals are normal-approximation CIs for the mean *paired difference*,
not predictive intervals or evidence of real-world profitability.
"""
from math import sqrt,isfinite
from statistics import mean,stdev
from src.Research.Client_Flow_MonteCarlo import requests,simulate

POLICIES=("fixed","inventory","inventory_risk")


def quantile(values,p):
    """Linear-interpolated sample quantile, matching NumPy's default."""
    if not values or not 0<=p<=1:
        raise ValueError("Invalid quantile input")
    xs=sorted(values)
    position=(len(xs)-1)*p
    lo=int(position)
    fraction=position-lo
    return xs[lo]*(1-fraction)+xs[min(lo+1,len(xs)-1)]*fraction


def summarize_runs(runs):
    if len(runs)<2:
        raise ValueError("At least two independent scenarios required")
    pnl=[r["pnl"] for r in runs]
    return {"mean_pnl":mean(pnl),"std_pnl":stdev(pnl),
            "p01":quantile(pnl,.01),"p05":quantile(pnl,.05),
            "mean_fills":mean(r["accepted"] for r in runs),
            "mean_hedges":mean(r["hedges"] for r in runs),
            "mean_hedge_drag":mean(r["hedge_drag"] for r in runs),
            "mean_risk_declines":mean(r["risk_declines"] for r in runs)}


def paired_difference(left,right):
    """left minus right; 95% normal CI, valid asymptotically for iid paths."""
    if len(left)!=len(right) or len(left)<2:
        raise ValueError("Need equal-length paired samples (n>=2)")
    differences=[a["pnl"]-b["pnl"] for a,b in zip(left,right)]
    avg=mean(differences)
    se=stdev(differences)/sqrt(len(differences))
    return {"mean_difference":avg,"ci95_low":avg-1.96*se,
            "ci95_high":avg+1.96*se,
            "win_rate":sum(d>0 for d in differences)/len(differences),
            "tie_rate":sum(d==0 for d in differences)/len(differences),
            "std_difference":stdev(differences)}


def validate(n_scenarios=100,n_events=60,seed=2026,
             inventory_skew=.000002,delta_skew=.000005):
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("At least two scenarios required")
    if any(not isfinite(x) or x<0 for x in (inventory_skew,delta_skew)):
        raise ValueError("Invalid skew")
    runs={p:[] for p in POLICIES}
    for i in range(n_scenarios):
        flow=requests(seed=seed+i,n=n_events)
        for policy in POLICIES:
            runs[policy].append(simulate(
                flow,policy,inventory_skew=inventory_skew,delta_skew=delta_skew))
    return {"n_scenarios":n_scenarios,"n_events":n_events,
            "summary":{p:summarize_runs(runs[p]) for p in POLICIES},
            "paired":{p:paired_difference(runs[p],runs["fixed"])
                      for p in POLICIES[1:]}}


def demo():
    r=validate()
    print("\n"+"="*101)
    print("ETP DESK | PAIRED QUOTING VALIDATION | SYNTHETIC CLIENT DEMAND")
    print("="*101)
    print(f"{'Policy':<19}{'Mean P&L':>12}{'Std':>11}{'P01':>11}{'P05':>11}"
          f"{'Fills':>10}{'Hedges':>10}{'Hedge drag':>14}{'Risk rejects':>13}")
    for policy,x in r["summary"].items():
        print(f"{policy:<19}{x['mean_pnl']:>12.2f}{x['std_pnl']:>11.2f}"
              f"{x['p01']:>11.2f}{x['p05']:>11.2f}{x['mean_fills']:>10.2f}"
              f"{x['mean_hedges']:>10.2f}{x['mean_hedge_drag']:>14.2f}"
              f"{x['mean_risk_declines']:>13.2f}")
    print("-"*101)
    print("Paired P&L differences vs FIXED (same market paths and latent client requests)")
    for policy,x in r["paired"].items():
        print(f"  {policy:<17} mean {x['mean_difference']:+9.2f} USD"
              f" | CI95 [{x['ci95_low']:+.2f}, {x['ci95_high']:+.2f}]"
              f" | win rate {100*x['win_rate']:.1f}%")
    print(f"{r['n_scenarios']} independent seeded scenarios x {r['n_events']} requests.")
    print("Normal-approximation CI assumes independent scenarios; no calibration or funding.")
    print("P01/P05 are empirical P&L quantiles, NOT VaR of realized trading losses.")
    print("="*101+"\n")


if __name__=="__main__":
    demo()
