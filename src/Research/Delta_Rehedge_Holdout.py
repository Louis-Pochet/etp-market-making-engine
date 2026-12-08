"""Pre-specified independent holdout for the three Delta rehedging policies.

Run: uv run python -m src.Research.Delta_Rehedge_Holdout
No threshold selection or tuning on the holdout; synthetic data only.
"""
from math import sqrt
from statistics import mean,stdev
from src.Research.Delta_Rehedge_Comparison import compare

HOLDOUT_SEED=142026
HOLDOUT_PATHS=100
HOLDOUT_EVENTS=24


def empirical_quantile(values,p):
    if not values or not 0<=p<=1:
        raise ValueError("Invalid quantile input")
    ordered=sorted(values)
    position=p*(len(ordered)-1)
    lower=int(position)
    weight=position-lower
    return ordered[lower]*(1-weight)+ordered[min(lower+1,len(ordered)-1)]*weight


def tail_mean(values,p=0.05):
    """Mean of the lowest ceil(p*n) observations, a coarse downside statistic."""
    from math import ceil
    if not values or not 0<p<=1:
        raise ValueError("Invalid tail fraction")
    ordered=sorted(values)
    return mean(ordered[:max(1,ceil(p*len(ordered)))])


def holdout(n_scenarios=HOLDOUT_PATHS,n_events=HOLDOUT_EVENTS,
            seed=HOLDOUT_SEED):
    result=compare(n_scenarios=n_scenarios,n_events=n_events,seed=seed)
    diagnostics={}
    for policy,runs in result["runs"].items():
        pnls=[r["pnl"] for r in runs]
        diagnostics[policy]={
            "mean_pnl":mean(pnls),
            "p05":empirical_quantile(pnls,0.05),
            "worst_5pct_mean":tail_mean(pnls,0.05),
            "loss_rate":sum(p<0 for p in pnls)/len(pnls),
            "mean_abs_end_delta":mean(abs(r["final"]["risk"][0]) for r in runs),
            "mean_rehedges":mean(r["rehedge_count"] for r in runs),
            "mean_hedge_drag":mean(r["hedge_drag"] for r in runs),
            "risk_off_events":sum(r["risk_off_events"] for r in runs),
        }
    return {"comparison":result,"diagnostics":diagnostics}


def demo():
    result=holdout()
    comparison=result["comparison"]
    print("="*105)
    print("ETP DESK | INDEPENDENT DELTA HEDGING HOLDOUT | SYNTHETIC")
    print(f"Pre-specified seed={comparison['seed']} | {comparison['n_scenarios']} paired paths x {comparison['n_events']} events")
    print("No policy tuning on this holdout; thresholds fixed at hard-only, 15, and 5.")
    print("-"*105)
    print(f"{'Policy':<20}{'Mean P&L':>12}{'P05':>12}{'Worst 5%':>12}{'Loss rate':>12}{'Abs Delta':>12}{'Hedges':>11}{'Drag':>10}")
    for policy,x in result["diagnostics"].items():
        print(f"{policy:<20}{x['mean_pnl']:>12.2f}{x['p05']:>12.2f}"
              f"{x['worst_5pct_mean']:>12.2f}{x['loss_rate']:>12.1%}"
              f"{x['mean_abs_end_delta']:>12.2f}{x['mean_rehedges']:>11.2f}"
              f"{x['mean_hedge_drag']:>10.2f}")
    print("Paired mean P&L difference vs hard-only (normal-approximation 95% CI):")
    for policy,x in comparison["paired"].items():
        lo,hi=x["ci95"]
        print(f"  {policy}: {x['mean_difference']:+.2f} USD | [{lo:+.2f}, {hi:+.2f}]")
    print("Worst 5% mean is a finite-sample lower-tail descriptive statistic, not calibrated ES.")
    print("Independent random seeds do not remove synthetic model or demand assumptions.")
    print("="*105)


if __name__=="__main__":
    demo()
