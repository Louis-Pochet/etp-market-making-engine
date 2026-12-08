"""Adversarial client-demand and liquidity stress suite.

Run: uv run python -m src.Research.Adversarial_Stress
Tests executable pretrade constraints and price-sensitive demand.
Constructed scenarios only; no empirical calibration or tail probabilities.
"""
from math import isfinite
from src.Research.Client_Flow_MonteCarlo import Request,simulate

POLICIES=("fixed","inventory","inventory_risk")
SCENARIOS=("price_sensitive_buy","unhedgeable_buy","inventory_cap")


def flow_for(scenario,n=12):
    if scenario not in SCENARIOS:
        raise ValueError("Unknown scenario")
    if isinstance(n,bool) or not isinstance(n,int) or n<1:
        raise ValueError("Invalid event count")
    result=[]
    for i in range(n):
        if scenario=="price_sensitive_buy":
            # Reservation edge declines with time; some customers walk away.
            willingness=.028-.002*i
            qty=1500
        elif scenario=="unhedgeable_buy":
            willingness=.055
            qty=1500
        else:
            willingness=.055
            qty=15000
        result.append(Request(spot=100.,side="BUY",
                              quantity=qty,willingness=willingness))
    return tuple(result)


def run(scenario,policy,n=12):
    if scenario not in SCENARIOS or policy not in POLICIES:
        raise ValueError("Unknown scenario or policy")
    flow=flow_for(scenario,n)
    # No hedge depth + limits tighter than a single 1,500-lot trade
    # => no executable compliant hedge, hence risk rejection.
    if scenario=="unhedgeable_buy":
        depth=0
        limits=(.01,.001,.001)
    elif scenario=="inventory_cap":
        depth=0
        limits=(25.,2.,40.)
    else:
        depth=5000
        limits=(25.,2.,40.)
    r=simulate(flow,policy=policy,limits=limits,hedge_depth=depth,
               elapsed_years=1/252)
    if r["accepted"]+r["risk_declines"]+r["price_declines"]!=n:
        raise ArithmeticError("Client order count mismatch")
    a=r["spot_pnl"]+r["theta_pnl"]+r["funding_pnl"]+r["client_edge"]-r["hedge_drag"]
    if abs(a-r["pnl"])>1e-7:
        raise ArithmeticError("P&L mismatch")
    return {"scenario":scenario,"policy":policy,"pnl":r["pnl"],
            "accepted":r["accepted"],"price_declines":r["price_declines"],
            "risk_declines":r["risk_declines"],"hedges":r["hedges"],
            "client_edge":r["client_edge"],"hedge_drag":r["hedge_drag"],
            "max_end_delta":max(abs(row["risk"][0]) for row in r["rows"]),
            "limits":limits,"depth":depth}


def compare(n=12):
    return tuple(run(s,p,n) for s in SCENARIOS for p in POLICIES)


def demo():
    print("\n"+"="*113)
    print("ETP DESK | PRICE-SENSITIVE DEMAND & EXECUTION-CONSTRAINED STRESS")
    print("="*113)
    print(f"{'Scenario':<22}{'Policy':<19}{'P&L':>11}{'Fills':>9}"
          f"{'Price rej':>12}{'Risk rej':>11}{'Hedges':>10}"
          f"{'Client edge':>14}{'Max |Delta|':>14}")
    for r in compare():
        print(f"{r['scenario']:<22}{r['policy']:<19}{r['pnl']:>11.2f}"
              f"{r['accepted']:>9}{r['price_declines']:>12}"
              f"{r['risk_declines']:>11}{r['hedges']:>10}"
              f"{r['client_edge']:>14.2f}{r['max_end_delta']:>14.2f}")
    print("-"*113)
    print("Price-sensitive: willingness declines 0.002 USD/request; exogenous, not estimated.")
    print("Unhedgeable: zero hedge depth and ultra-tight Delta/Gamma/Vega limits.")
    print("Inventory cap: large one-sided client orders, zero hedge depth.")
    print("Risk rejection = no feasible hedge in bounded optimizer; not a universal infeasibility proof.")
    print("Client demand and market depth are artificial. No live execution.")
    print("="*113+"\n")


if __name__=="__main__":
    demo()
