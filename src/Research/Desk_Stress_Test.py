"""Deterministic desk stress tests: one-sided flow, gap moves, thin liquidity.

Run: uv run python -m src.Research.Desk_Stress_Test
These are constructed scenarios, not probabilistic tail-risk estimates.
"""
from math import exp,isfinite
from src.Research.Client_Flow_MonteCarlo import Request,simulate

POLICIES=("fixed","inventory","inventory_risk")
SCENARIOS=("one_sided_buy","down_gap","thin_liquidity")


def stress_flow(scenario,n=12):
    if scenario not in SCENARIOS:
        raise ValueError("Unknown stress scenario")
    if isinstance(n,bool) or not isinstance(n,int) or n<1:
        raise ValueError("n must be a positive integer")
    flow=[]
    for i in range(n):
        if scenario=="one_sided_buy":
            spot=100.
            side="BUY"
            qty=1500
        elif scenario=="down_gap":
            spot=100.*(.88 if i>=n//2 else 1.)
            side="BUY" if i%4 else "SELL"
            qty=1500
        else:
            spot=100.*exp(.025*((-1)**i))
            side="BUY" if i%3 else "SELL"
            qty=1500
        flow.append(Request(spot,side,qty,.055))
    return tuple(flow)


def run_stress(scenario,policy, n=12,elapsed_years=1/252,
               hedge_depth=None,limits=(25.,2.,40.)):
    if scenario not in SCENARIOS or policy not in POLICIES:
        raise ValueError("Unknown stress or policy")
    depth=(1 if scenario=="thin_liquidity" else 5000) if hedge_depth is None else hedge_depth
    if isinstance(depth,bool) or not isinstance(depth,int) or depth<0:
        raise ValueError("Invalid depth")
    if len(limits)!=3 or any(not isfinite(x) or x<=0 for x in limits):
        raise ValueError("Invalid risk limits")
    result=simulate(stress_flow(scenario,n),policy=policy,
                    hedge_depth=depth,limits=limits,
                    elapsed_years=elapsed_years)
    pnl=[0.]+[row["pnl"] for row in result["rows"]]
    running_peak=pnl[0]
    max_drawdown=0.
    for value in pnl:
        running_peak=max(running_peak,value)
        max_drawdown=max(max_drawdown,running_peak-value)
    max_delta=max(abs(row["risk"][0]) for row in result["rows"])
    max_gamma=max(abs(row["risk"][1]) for row in result["rows"])
    max_vega=max(abs(row["risk"][2]) for row in result["rows"])
    # These are observed end-of-event exposures, not pre-trade intraday maxima.
    breaches=sum(any(abs(r)>l+1e-8 for r,l in zip(row["risk"],limits))
                 for row in result["rows"])
    return {"scenario":scenario,"policy":policy,"pnl":result["pnl"],
            "max_drawdown":max_drawdown,"accepted":result["accepted"],
            "price_declines":result["price_declines"],
            "risk_declines":result["risk_declines"],
            "hedges":result["hedges"],"hedge_drag":result["hedge_drag"],
            "max_abs_delta":max_delta,"max_abs_gamma":max_gamma,
            "max_abs_vega":max_vega,"end_event_breaches":breaches,
            "attribution":{k:result[k] for k in
                           ("spot_pnl","theta_pnl","funding_pnl",
                            "client_edge","hedge_drag")}}


def compare(n=12):
    return tuple(run_stress(s,p,n=n) for s in SCENARIOS for p in POLICIES)


def demo():
    results=compare()
    print("\n"+"="*113)
    print("ETP DESK | DETERMINISTIC STRESS TEST | SYNTHETIC")
    print("="*113)
    print(f"{'Scenario':<19}{'Policy':<19}{'P&L':>11}{'Max DD':>11}"
          f"{'Fills':>8}{'Risk rej':>10}{'Price rej':>11}"
          f"{'Hedge drag':>13}{'Max |Delta|':>13}{'Breaches':>10}")
    for r in results:
        print(f"{r['scenario']:<19}{r['policy']:<19}{r['pnl']:>11.2f}"
              f"{r['max_drawdown']:>11.2f}{r['accepted']:>8}"
              f"{r['risk_declines']:>10}{r['price_declines']:>11}"
              f"{r['hedge_drag']:>13.2f}{r['max_abs_delta']:>13.2f}"
              f"{r['end_event_breaches']:>10}")
    print("One-sided flow, -12% down gap, and depth=1 thin-liquidity scenarios.")
    print("Breaches measure END-OF-EVENT exposure only; no intraday path maxima.")
    print("No liquidation, margin calls, implied-vol shocks or stock-borrow charges.")
    print("Stress P&L is scenario-specific, NOT VaR, ES or a tail probability estimate.")
    print("="*113+"\n")


if __name__=="__main__":
    demo()
