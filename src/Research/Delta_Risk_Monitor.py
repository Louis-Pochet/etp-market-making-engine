"""Paired Delta exposure audit: inventory quoting versus fixed.

Run: uv run python -m src.Research.Delta_Risk_Monitor
Spot P&L is exact revaluation, not Delta * dS approximation.
"""
from math import isfinite
from statistics import mean
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Client_Flow_Validation import paired_difference

def inspect(flow,policy="fixed",cap=1000,skew=.0000005,delta_limit=25):
    if not isfinite(delta_limit) or delta_limit<=0:
        raise ValueError("Invalid Delta limit")
    result=simulate(flow,policy=policy,inventory_skew=skew,
                    max_client_inventory=cap,partial_fills=True,
                    elapsed_years=1/252)
    rows=result["rows"]
    spot=sum(r["step_spot_pnl"] for r in rows)
    theta=sum(r["step_theta_pnl"] for r in rows)
    if abs(spot-result["spot_pnl"])>1e-7 or abs(theta-result["theta_pnl"])>1e-7:
        raise ArithmeticError("Per-event P&L does not reconcile")
    return {"policy":policy,"pnl":result["pnl"],
            "spot_pnl":result["spot_pnl"],"theta_pnl":result["theta_pnl"],
            "client_edge":result["client_edge"],"hedge_drag":result["hedge_drag"],
            "funding_pnl":result["funding_pnl"],
            "filled_quantity":result["filled_quantity"],
            "max_abs_delta":max(abs(r["risk"][0]) for r in rows),
            "mean_abs_delta":mean(abs(r["risk"][0]) for r in rows),
            "mean_abs_pretrade_delta":mean(abs(r["pretrade_risk"][0]) for r in rows),
            "posttrade_delta_breaches":sum(abs(r["risk"][0])>delta_limit+1e-8 for r in rows),
            "pretrade_delta_breaches":sum(abs(r["pretrade_risk"][0])>delta_limit+1e-8 for r in rows),
            "events":tuple({"spot":r["spot"],"side":r["side"],"filled":r["filled"],
                            "delta_before_mark":r["delta_before_mark"],
                            "delta_pretrade":r["pretrade_risk"][0],
                            "delta_posttrade":r["risk"][0],
                            "spot_pnl":r["step_spot_pnl"],
                            "theta_pnl":r["step_theta_pnl"],
                            "inventory":r["client_inventory"]} for r in rows)}

def compare(n_scenarios=24,n_events=24,seed=2050,cap=1000,skew=.0000005):
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("Need at least two scenarios")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("Invalid event count")
    flows=(requests(seed+i,n_events) for i in range(n_scenarios))
    fixed=[]
    dynamic=[]
    for flow in flows:
        fixed.append(inspect(flow,"fixed",cap,skew))
        dynamic.append(inspect(flow,"inventory",cap,skew))
    fields=("pnl","spot_pnl","theta_pnl","client_edge","hedge_drag",
            "funding_pnl","filled_quantity","max_abs_delta",
            "mean_abs_delta","mean_abs_pretrade_delta",
            "posttrade_delta_breaches","pretrade_delta_breaches")
    def avg(runs):
        return {key:mean(r[key] for r in runs) for key in fields}
    return {"fixed":avg(fixed),"inventory":avg(dynamic),
            "paired":paired_difference(dynamic,fixed),
            "n_scenarios":n_scenarios,"n_events":n_events,
            "cap":cap,"skew":skew}

def demo():
    result=compare()
    a,b=result["fixed"],result["inventory"]
    print("\n"+"="*101)
    print("ETP DESK | DELTA RISK MONITOR | PAIRED SYNTHETIC SCENARIOS")
    print("="*101)
    print(f"{result['n_scenarios']} paired scenarios x {result['n_events']} events; cap {result['cap']}; skew {result['skew']:.8f}")
    print(f"{'Metric':<32}{'Fixed':>17}{'Inventory':>17}{'Difference':>17}")
    for key in ("pnl","spot_pnl","theta_pnl","client_edge","funding_pnl",
                "hedge_drag","filled_quantity","mean_abs_delta",
                "max_abs_delta","mean_abs_pretrade_delta",
                "pretrade_delta_breaches","posttrade_delta_breaches"):
        print(f"{key:<32}{a[key]:>17.3f}{b[key]:>17.3f}{b[key]-a[key]:>+17.3f}")
    p=result["paired"]
    print("-"*101)
    print(f"Paired P&L difference {p['mean_difference']:+.2f} USD"
          f" | CI95 [{p['ci95_low']:+.2f}, {p['ci95_high']:+.2f}]")
    print("Pretrade Delta measured after spot/time mark and before client trade.")
    print("Posttrade Delta measured after any accepted hedge. No intra-step breach monitoring.")
    print("Spot P&L uses exact mark-to-market repricing; NOT an isolated causal Delta effect.")
    print("="*101+"\n")

if __name__=="__main__":
    demo()
