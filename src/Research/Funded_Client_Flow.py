"""Paired Monte Carlo quoting comparison with time decay and cash funding.

Run: uv run python -m src.Research.Funded_Client_Flow
Synthetic assumptions; no margin, stock borrow or expiry settlement.
"""
from statistics import mean
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Client_Flow_Validation import summarize_runs,paired_difference

POLICIES=("fixed","inventory","inventory_risk")


def compare(n_scenarios=30,n_events=40,seed=2026,dt=1/252,
            borrow_rate=.06,lend_rate=.02,inventory_skew=.000002,
            delta_skew=.000005):
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("At least two independent scenarios required")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("At least one request required")
    results={p:[] for p in POLICIES}
    for i in range(n_scenarios):
        flow=requests(seed=seed+i,n=n_events,dt=dt)
        for policy in POLICIES:
            results[policy].append(simulate(
                flow,policy,inventory_skew=inventory_skew,delta_skew=delta_skew,
                elapsed_years=dt,borrow_rate=borrow_rate,lend_rate=lend_rate))
    return {"summary":{p:summarize_runs(results[p]) for p in POLICIES},
            "funding":{p:mean(x["funding_pnl"] for x in results[p])
                       for p in POLICIES},
            "attribution":{p:{key:mean(x[key] for x in results[p])
                              for key in ("spot_pnl","theta_pnl","funding_pnl",
                                          "client_edge","hedge_drag")}
                           for p in POLICIES},
            "paired":{p:paired_difference(results[p],results["fixed"])
                      for p in POLICIES[1:]},
            "n_scenarios":n_scenarios,"n_events":n_events}


def demo():
    r=compare()
    print("\n"+"="*101)
    print("ETP DESK | FUNDED CLIENT FLOW MONTE CARLO | SYNTHETIC")
    print("="*101)
    print(f"{'Policy':<19}{'Mean P&L':>13}{'Std':>13}{'P05':>13}"
          f"{'Mean funding':>16}{'Fills':>12}{'Hedges':>12}")
    for policy,x in r["summary"].items():
        print(f"{policy:<19}{x['mean_pnl']:>13.2f}{x['std_pnl']:>13.2f}"
              f"{x['p05']:>13.2f}{r['funding'][policy]:>16.2f}"
              f"{x['mean_fills']:>12.2f}{x['mean_hedges']:>12.2f}")
    print("-"*101)
    print("MEAN P&L ATTRIBUTION (spot-first mark convention; USD)")
    print(f"{'Policy':<19}{'Spot':>12}{'Theta':>12}{'Funding':>12}"
          f"{'Client edge':>15}{'Hedge drag':>15}{'Reconciled':>15}")
    for policy,a in r["attribution"].items():
        total=a["spot_pnl"]+a["theta_pnl"]+a["funding_pnl"]+a["client_edge"]-a["hedge_drag"]
        print(f"{policy:<19}{a['spot_pnl']:>12.2f}{a['theta_pnl']:>12.2f}"
              f"{a['funding_pnl']:>12.2f}{a['client_edge']:>15.2f}"
              f"{a['hedge_drag']:>15.2f}{total:>15.2f}")
    print("-"*101)
    for policy,x in r["paired"].items():
        print(f"{policy} minus fixed: {x['mean_difference']:+.2f} USD"
              f" | paired CI95 [{x['ci95_low']:+.2f}, {x['ci95_high']:+.2f}]")
    print(f"{r['n_scenarios']} paired scenarios x {r['n_events']} business-day requests")
    print("Constant IV, Black-Scholes; cash funding only; no expiry settlement.")
    print("No real market data or calibrated client demand. No claim of live profitability.")
    print("="*101+"\n")


if __name__=="__main__":
    demo()
