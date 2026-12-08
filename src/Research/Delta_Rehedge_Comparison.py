"""Paired soft-Delta hedging study; identical exogenous flows and hard risk limits.

Run: uv run python -m src.Research.Delta_Rehedge_Comparison
All prices, customer willingness and execution liquidity are synthetic.
"""
from math import sqrt
from statistics import mean, stdev
from src.Research.Client_Flow_MonteCarlo import requests, simulate

POLICIES={
    "hard_limits_only":None,
    "soft_delta_15":15.0,
    "soft_delta_5":5.0,
}


def compare(n_scenarios=30,n_events=24,seed=42026):
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("At least two independent scenarios required")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("At least one event required")
    runs={name:[] for name in POLICIES}
    for i in range(n_scenarios):
        flow=requests(seed=seed+i,n=n_events)
        for name,trigger in POLICIES.items():
            runs[name].append(simulate(
                flow,policy="fixed",limits=(25.,2.,40.),
                partial_fills=True,max_client_inventory=1000,
                elapsed_years=1/252,auto_rehedge=True,
                rehedge_delta_trigger=trigger))
    summaries={}
    for name,obs in runs.items():
        pnls=[x["pnl"] for x in obs]
        summaries[name]={
            "mean_pnl":mean(pnls),
            "std_pnl":stdev(pnls),
            "p05":sorted(pnls)[max(0,int(0.05*len(pnls))-1)],
            "mean_corrective_hedges":mean(x["rehedge_count"] for x in obs),
            "mean_soft_triggers":mean(sum(row["soft_delta_triggered"] for row in x["rows"]) for x in obs),
            "mean_soft_blocked":mean(sum(row["rehedge_status"]=="SOFT_BLOCKED" for row in x["rows"]) for x in obs),
            "mean_hedge_drag":mean(x["hedge_drag"] for x in obs),
            "mean_filled_quantity":mean(x["filled_quantity"] for x in obs),
            "risk_off_events":sum(x["risk_off_events"] for x in obs),
        }
    paired={}
    baseline=runs["hard_limits_only"]
    for name in ("soft_delta_15","soft_delta_5"):
        differences=[a["pnl"]-b["pnl"] for a,b in zip(runs[name],baseline)]
        avg=mean(differences)
        half_width=1.96*stdev(differences)/sqrt(len(differences))
        paired[name]={"mean_difference":avg,"ci95":(avg-half_width,avg+half_width)}
    return {"runs":runs,"summary":summaries,"paired":paired,
            "n_scenarios":n_scenarios,"n_events":n_events,"seed":seed}


def demo():
    result=compare()
    print("="*105)
    print("ETP DESK | PAIRED DELTA REHEDGING COMPARISON | SYNTHETIC")
    print(f"{result['n_scenarios']} shared paths x {result['n_events']} events | hard Greek limits (25, 2, 40)")
    print("Soft Delta thresholds are enforced as feasible posttrade targets; hard limits remain fallback.")
    print("-"*105)
    print(f"{'Policy':<20}{'Mean P&L':>13}{'Std P&L':>13}{'P05*':>12}"
          f"{'Rehedges':>12}{'Hedge drag':>14}{'Mean fill qty':>15}")
    for name,x in result["summary"].items():
        print(f"{name:<20}{x['mean_pnl']:>13.2f}{x['std_pnl']:>13.2f}"
              f"{x['p05']:>12.2f}{x['mean_corrective_hedges']:>12.2f}"
              f"{x['mean_hedge_drag']:>14.2f}{x['mean_filled_quantity']:>15.1f}")
    print("Soft-trigger diagnostics (mean events per path):")
    for name,x in result["summary"].items():
        print(f"  {name}: triggers={x['mean_soft_triggers']:.2f} | blocked={x['mean_soft_blocked']:.2f}")
    print("Paired differences versus hard_limits_only (normal-approximation 95% CI):")
    for name,x in result["paired"].items():
        lo,hi=x["ci95"]
        print(f"  {name}: {x['mean_difference']:+.2f} USD | [{lo:+.2f}, {hi:+.2f}]")
    print("*P05 is a coarse empirical order statistic; use more paths for tail inference.")
    print("Same synthetic client flow; no market calibration or live trading.")
    print("No soft-trigger result proves superiority outside these assumptions.")
    print("="*105)


if __name__=="__main__":
    demo()
