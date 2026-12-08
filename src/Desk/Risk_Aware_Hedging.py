"""Risk-aware desk hedge decision: compare no trade, stock and option hedges.

This is a pre-trade policy with HARD post-trade Greek limits when feasible.
Costs are synthetic and candidate search is restricted to two strategies.
Run: uv run python -m src.Desk.Risk_Aware_Hedging
"""
from math import isfinite
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Hedge_Policy_Comparison import stock_only_proposal
from src.Risk.Desk_Hedge_Monitor import exposures
from src.Desk.Execution_Liquidity import preflight


def assess(desk,limits=(25.0,2.0,40.0),market=None,
           option_fee=1.0,stock_fee_per_share=0.02,
           risk_weight=0.05):
    """Select lowest risk-penalty + executable cost among feasible candidates.

    Feasibility means each post-trade Greek is inside its hard limit.
    If no candidate meets all limits, return a blocked decision and DO NOT
    suggest an executable hedge. Does not change the desk.
    """
    if len(limits)!=3 or any(not isfinite(x) or x<=0 for x in limits):
        raise ValueError("Invalid hard risk limits")
    if any(not isfinite(x) or x<0 for x in (option_fee,stock_fee_per_share,risk_weight)):
        raise ValueError("Invalid policy costs")
    if market is None:
        market=synthetic_market(desk)
    current=desk.risk()
    zero={"revision":desk.revision,"trades":tuple((s,0) for s in (*desk.options,desk.stock)),
          "after":current}
    candidates={"hold":zero,"delta_only":stock_only_proposal(desk),
                "multi_greek":desk.propose()}
    choices=[]
    rejected={}
    for name,p in candidates.items():
        trades=p["trades"]
        if not all(abs(r)<=limit for r,limit in zip(p["after"],limits)):
            rejected[name]="risk limits"
            continue
        try:
            fills=preflight(trades,market,
                {s:(stock_fee_per_share if s==desk.stock else option_fee)
                 for s in (*desk.options,desk.stock)})
        except ValueError as exc:
            rejected[name]=str(exc)
            continue
        # Compare actual synthetic execution price to theoretical mid, including fees.
        cost=sum(q*(price-theoretical_price(desk.instruments[s]))+fee
                 for s,q,price,fee in fills)
        penalty=risk_weight*sum((r/l)**2 for r,l in zip(p["after"],limits))
        choices.append((cost+penalty,cost,name,p))
    if not choices:
        return {"status":"blocked","reason":"No feasible liquid hedge within hard limits",
                "before":current,"limits":tuple(limits),
                "rejected":rejected,"proposal":None}
    score,cost,name,p=min(choices,key=lambda x:(x[0],x[1],x[2]))
    return {"status":"approved_candidate","strategy":name,"proposal":p,
            "before":current,"after":p["after"],"limits":tuple(limits),
            "estimated_cost":cost,"score":score,"rejected":rejected}


def demo():
    d=make_desk()
    fair=theoretical_price(d.instruments[d.client])
    d.client_trade("BUY",5000,fair+0.02)
    print("\n"+"="*80)
    print("ETP DESK | RISK-AWARE HEDGE DECISION | SYNTHETIC")
    print("="*80)
    print("Client BUY 5,000 warrants | desk short 5,000")
    for limits in ((1000,20,200),(25,2,40),(0.01,0.001,0.001)):
        result=assess(d,limits=limits)
        print(f"Hard limits {limits} | {result['status']}")
        if result["proposal"] is not None:
            print(f"  Choice {result['strategy']} | expected execution cost {result['estimated_cost']:.2f} USD")
            print(f"  Risk before {tuple(round(x,3) for x in result['before'])}")
            print(f"  Risk after  {tuple(round(x,3) for x in result['after'])}")
            print(f"  Orders {result['proposal']['trades']}")
        else:
            print(f"  {result['reason']}; no orders submitted")
    print("No real execution; hard limits on Delta/Gamma/Vega aggregates only.")
    print("="*80+"\n")


if __name__=="__main__":
    demo()
