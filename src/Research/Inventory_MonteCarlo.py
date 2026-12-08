"""Paired Monte Carlo for dynamic inventory and optional partial client fills.

Run: uv run python -m src.Research.Inventory_MonteCarlo
All demand, volatility, and liquidity assumptions are synthetic.
"""
from math import isfinite
from statistics import mean,stdev
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Client_Flow_Validation import quantile,paired_difference

POLICIES=("fixed","inventory","inventory_risk")

def evaluate(n_scenarios=40,n_events=24,seed=2026,inventory_cap=1000,
             partial_fills=True,elapsed_years=1/252,auto_rehedge=False):
    """Use identical latent demand per scenario for all quoting policies.

    Note: identical requests do not imply identical executed trades.
    Confidence intervals describe Monte Carlo sampling under this model only.
    """
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("At least two scenarios required")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("At least one event required")
    if isinstance(inventory_cap,bool) or not isinstance(inventory_cap,int) or inventory_cap<0:
        raise ValueError("Invalid inventory cap")
    if not isinstance(auto_rehedge,bool):
        raise ValueError("Invalid auto_rehedge flag")
    if not isinstance(partial_fills,bool):
        raise ValueError("Invalid partial flag")
    if not isfinite(elapsed_years) or elapsed_years<0:
        raise ValueError("Invalid elapsed years")
    runs={p:[] for p in POLICIES}
    for i in range(n_scenarios):
        flow=requests(seed=seed+i,n=n_events)
        for policy in POLICIES:
            result=simulate(flow,policy=policy,partial_fills=partial_fills,
                            max_client_inventory=inventory_cap,
                            elapsed_years=elapsed_years,
                            auto_rehedge=auto_rehedge)
            inventory=0
            closed=0
            peak=0
            for req,row in zip(flow,result["rows"]):
                change=-row["filled"] if req.side=="BUY" else row["filled"]
                if inventory*change<0:
                    closed+=min(abs(inventory),abs(change))
                inventory+=change
                peak=max(peak,abs(inventory))
                if abs(inventory)>inventory_cap:
                    raise ArithmeticError("Inventory cap exceeded")
            if inventory!=result["final"]["positions"]["CLIENT_CALL_105"]:
                raise ArithmeticError("Inventory reconciliation failed")
            runs[policy].append({
                "pnl":result["pnl"],"fill_rate":result["filled_quantity"]/result["requested_quantity"],
                "accepted":result["accepted"],"partial":result["partial_count"],
                "risk_rejects":result["risk_declines"],
                "price_rejects":result["price_declines"],
                "closed_inventory":closed,"peak_inventory":peak,
                "hedge_drag":result["hedge_drag"],
                "rehedge_count":result["rehedge_count"],
                "rehedge_blocked":result["rehedge_blocked"],
                "end_risk_breaches":sum(any(abs(v)>lim+1e-8 for v,lim in zip(row["risk"],(25,2,40))) for row in result["rows"]),
                "funding_pnl":result["funding_pnl"],
                "filled_quantity":result["filled_quantity"],
                "requested_quantity":result["requested_quantity"]})
    summaries={}
    for policy,observations in runs.items():
        pnls=[r["pnl"] for r in observations]
        summaries[policy]={
            "mean_pnl":mean(pnls),"std_pnl":stdev(pnls),
            "positive_rate":sum(int(x>0) for x in pnls)/len(pnls),
            "mean_rehedges":mean(r["rehedge_count"] for r in observations),
            "mean_rehedge_blocked":mean(r["rehedge_blocked"] for r in observations),
            "mean_end_risk_breaches":mean(r["end_risk_breaches"] for r in observations),
            "p05_pnl":quantile(pnls,.05),"p01_pnl":quantile(pnls,.01),
            "mean_fill_rate":mean(r["fill_rate"] for r in observations),
            "mean_accepted":mean(r["accepted"] for r in observations),
            "mean_partials":mean(r["partial"] for r in observations),
            "mean_risk_rejects":mean(r["risk_rejects"] for r in observations),
            "mean_price_rejects":mean(r["price_rejects"] for r in observations),
            "mean_closed_inventory":mean(r["closed_inventory"] for r in observations),
            "mean_peak_inventory":mean(r["peak_inventory"] for r in observations),
            "mean_hedge_drag":mean(r["hedge_drag"] for r in observations),
            "runs":tuple(observations)}
    paired={}
    for policy in POLICIES[1:]:
        paired[policy]=paired_difference(
            runs[policy],
            runs["fixed"])
    return {"scenarios":n_scenarios,"events":n_events,
            "inventory_cap":inventory_cap,"partial_fills":partial_fills,
            "auto_rehedge":auto_rehedge,
            "summaries":summaries,"paired_vs_fixed":paired}


def demo():
    result=evaluate()
    print("\n"+"="*117)
    print("ETP DESK | PAIRED INVENTORY MONTE CARLO | PARTIAL FILLS | SYNTHETIC")
    print("="*117)
    print(f"{'Policy':<19}{'Mean P&L':>12}{'Std':>11}{'P05':>11}"
          f"{'Fill %':>11}{'Partials':>11}{'Closed inv':>13}"
          f"{'Risk rej':>11}{'Price rej':>11}")
    for policy,r in result["summaries"].items():
        print(f"{policy:<19}{r['mean_pnl']:>12.2f}{r['std_pnl']:>11.2f}"
              f"{r['p05_pnl']:>11.2f}{100*r['mean_fill_rate']:>10.1f}%"
              f"{r['mean_partials']:>11.2f}{r['mean_closed_inventory']:>13.1f}"
              f"{r['mean_risk_rejects']:>11.2f}{r['mean_price_rejects']:>11.2f}")
    print("-"*117)
    for policy,r in result["paired_vs_fixed"].items():
        print(f"{policy} minus fixed: mean {r['mean_difference']:+.2f} USD"
              f" | 95% CI [{r['ci95_low']:+.2f}, {r['ci95_high']:+.2f}]")
    print(f"{result['scenarios']} paired paths x {result['events']} requests; cap {result['inventory_cap']} warrants.")
    print("Normal-approximation CIs, no multiple-comparison adjustment; synthetic assumptions.")
    print("No live execution or empirically calibrated order flow.")
    print("="*117+"\n")


if __name__=="__main__":
    demo()
