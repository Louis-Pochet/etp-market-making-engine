"""Predeclared synthetic stress grid; descriptive sensitivity, not new calibration.

Run: uv run python -m src.Research.Economic_Sensitivity
Uses fixed quoting policy, no parameter selection, independent seed block.
"""
from dataclasses import replace
from math import sqrt
from statistics import mean,stdev
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Client_Flow_Validation import quantile

# Each scenario changes exactly one assumption relative to baseline.
CASES=(
    ("baseline",.32,0.,.02,5000),
    ("higher_volatility",.50,0.,.02,5000),
    ("lower_willingness",.32,-.02,.02,5000),
    ("higher_hedge_spread",.32,0.,.08,5000),
    ("thin_hedge_liquidity",.32,0.,.02,100),
)


def sensitivity(n_scenarios=30,n_events=24,seed=22026):
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("At least two independent scenarios required")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("At least one event required")
    if isinstance(seed,bool) or not isinstance(seed,int) or seed<20000:
        raise ValueError("Stress seeds must be in reserved block >=20000")
    results={}
    for name,vol,shift,spread,depth in CASES:
        observations=[]
        for i in range(n_scenarios):
            flow=requests(seed=seed+i,n=n_events,annual_vol=vol)
            if shift:
                flow=tuple(replace(req,willingness=req.willingness+shift) for req in flow)
            r=simulate(flow,policy="fixed",partial_fills=True,
                       max_client_inventory=1000,elapsed_years=1/252,
                       auto_rehedge=True,hedge_half_spread=spread,
                       hedge_depth=depth)
            breaches=sum(any(abs(float(v))>lim+1e-8 for v,lim in zip(row["risk"],(25,2,40)))
                         for row in r["rows"])
            observations.append({"pnl":float(r["pnl"]),
                                 "blocked":r["rehedge_blocked"],
                                 "breaches":breaches,
                                 "fill_rate":r["filled_quantity"]/r["requested_quantity"]})
        pnls=[x["pnl"] for x in observations]
        results[name]={
            "mean_pnl":mean(pnls),
            "std_pnl":stdev(pnls),
            "p05":quantile(pnls,.05),
            "positive_rate":sum(int(x>0) for x in pnls)/n_scenarios,
            "mean_fill_rate":mean(x["fill_rate"] for x in observations),
            "blocked_hedges":sum(x["blocked"] for x in observations),
            "end_risk_breaches":sum(x["breaches"] for x in observations),
            "observations":tuple(observations),
        }
    return {"seed":seed,"n_scenarios":n_scenarios,"n_events":n_events,"cases":results}


def demo():
    r=sensitivity()
    print("="*116)
    print("ECONOMIC SENSITIVITY | FIXED QUOTING | SYNTHETIC | NO PARAMETER TUNING")
    print("="*116)
    print(f"{'Scenario':<27}{'Mean P&L':>12}{'P05':>12}{'Positive %':>13}"
          f"{'Fill %':>11}{'Blocked':>11}{'Breaches':>11}")
    for name,x in r["cases"].items():
        print(f"{name:<27}{x['mean_pnl']:>12.2f}{x['p05']:>12.2f}"
              f"{100*x['positive_rate']:>12.1f}%{100*x['mean_fill_rate']:>10.1f}%"
              f"{x['blocked_hedges']:>11}{x['end_risk_breaches']:>11}")
    print(f"{r['n_scenarios']} paths x {r['n_events']} events per case; independent stress seed block {r['seed']}.")
    print("One-at-a-time sensitivity; different volatility implies different GBM paths for same random draws.")
    print("Lower willingness is a reservation-price shift, not a calibrated demand model.")
    print("Depth is per synthetic hedge instrument; blocked hedges and breaches must be reported.")
    print("Descriptive stress grid only; no evidence of real-world profitability.")
    print("="*116)


if __name__=="__main__":
    demo()
