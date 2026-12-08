"""Constrained integer hedge search using synthetic executable quotes.

Enumerates two option lots, then optimizes integer stock quantity within hard
Delta bounds. Only feasible and fully liquid hedges can be proposed.
Run: uv run python -m src.Desk.Constrained_Hedge_Optimizer
"""
from math import ceil,floor,isfinite
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Execution_Liquidity import preflight


def optimize(desk,limits=(25.0,2.0,40.0),market=None,
             max_option_lots=15,max_stock_shares=2000,
             option_fee=1.0,stock_fee_per_share=0.02,risk_weight=0.05):
    """Minimize executable friction + normalized quadratic residual risk.

    Exact over bounded option-lot grid and stock choices via convex
    piecewise-quadratic minimization. A quote's impact is proportional
    to quantity-1, so execution friction is quadratic per side.
    """
    if len(limits)!=3 or any(not isfinite(x) or x<=0 for x in limits):
        raise ValueError("Invalid risk limits")
    if any(isinstance(v,bool) or not isinstance(v,int) or v<0
           for v in (max_option_lots,max_stock_shares)):
        raise ValueError("Invalid position bounds")
    if any(not isfinite(v) or v<0 for v in
           (option_fee,stock_fee_per_share,risk_weight)):
        raise ValueError("Invalid costs")
    if market is None:
        market=synthetic_market(desk)
    before=desk.risk()
    symbols=(*desk.options,desk.stock)
    ra,rb,rs=(desk.instruments[s].risk() for s in symbols)
    if rs[0]<=0 or rs[1]!=0 or rs[2]!=0:
        raise ValueError("Expected positive-delta stock hedge")
    mids={s:theoretical_price(desk.instruments[s]) for s in symbols}
    fees={s:(stock_fee_per_share if s==desk.stock else option_fee) for s in symbols}

    def friction(fills):
        return sum(q*(price-mids[s])+fee for s,q,price,fee in fills)

    best=None
    for qa in range(-max_option_lots,max_option_lots+1):
        for qb in range(-max_option_lots,max_option_lots+1):
            gamma=before[1]+qa*ra[1]+qb*rb[1]
            vega=before[2]+qa*ra[2]+qb*rb[2]
            if abs(gamma)>limits[1]+1e-10 or abs(vega)>limits[2]+1e-10:
                continue
            try:
                option_fills=preflight(((symbols[0],qa),(symbols[1],qb)),
                                      market,fees)
            except ValueError:
                continue
            option_cost=friction(option_fills)
            delta=before[0]+qa*ra[0]+qb*rb[0]
            lo=max(-max_stock_shares,ceil((-limits[0]-delta)/rs[0]-1e-10))
            hi=min(max_stock_shares,floor((limits[0]-delta)/rs[0]+1e-10))
            if lo>hi:
                continue
            quote=market[desk.stock]
            lo=max(lo,-quote.bid_size)
            hi=min(hi,quote.ask_size)
            if lo>hi:
                continue
            # Stock friction for n>0:
            # n*(ask-mid+fee) + ask*impact/10000*n*(n-1).
            # For n<0, use m=-n and bid:
            # m*(mid-bid+fee) + bid*impact/10000*m*(m-1).
            # Each sign region is convex when impact>=0 and mid lies
            # within the synthetic bid/ask; evaluate stationary point,
            # boundaries and zero for robust integer rounding.
            candidates={lo,hi}
            for sign in (-1,1):
                low=max(lo,0) if sign==1 else max(-hi,0)
                high=max(hi,0) if sign==1 else max(-lo,0)
                if low>high:
                    continue
                side=quote.ask if sign==1 else quote.bid
                linear=(side-mids[desk.stock] if sign==1
                        else mids[desk.stock]-side)+stock_fee_per_share
                impact=side*quote.impact_bps_per_unit/10000
                # residual delta = delta + sign*rs[0]*m
                weight=risk_weight/(limits[0]**2)
                denom=2*(impact+weight*rs[0]**2)
                optimum=(-(linear-impact+2*weight*delta*sign*rs[0])/denom
                         if denom>0 else low)
                for m in (low,high,floor(optimum),ceil(optimum)):
                    m=max(low,min(high,m))
                    candidates.add(sign*int(m))
            for qs in candidates:
                after=(delta+qs*rs[0],gamma,vega)
                if any(abs(x)>lim+1e-8 for x,lim in zip(after,limits)):
                    continue
                trades=((symbols[0],qa),(symbols[1],qb),(symbols[2],qs))
                try:
                    stock_fills=preflight(((symbols[2],qs),),market,fees)
                except ValueError:
                    continue
                cost=option_cost+friction(stock_fills)
                penalty=risk_weight*sum((x/lim)**2 for x,lim in zip(after,limits))
                score=cost+penalty
                key=(score,cost,abs(qa)+abs(qb)+abs(qs),qa,qb,qs)
                if best is None or key<best[0]:
                    best=(key,{"revision":desk.revision,"before":before,
                        "after":after,"trades":trades,"limits":tuple(limits),
                        "within_limits":True,"estimated_execution_cost":cost,
                        "objective":score})
    if best is None:
        return {"status":"blocked","reason":"No feasible liquid hedge within search bounds",
                "proposal":None,"before":before,"limits":tuple(limits)}
    return {"status":"approved_candidate","proposal":best[1],
            "before":before,"after":best[1]["after"],
            "estimated_cost":best[1]["estimated_execution_cost"],
            "score":best[1]["objective"],"limits":tuple(limits)}


def demo():
    d=make_desk()
    fair=theoretical_price(d.instruments[d.client])
    d.client_trade("BUY",5000,fair+0.02)
    print("\n"+"="*82)
    print("ETP DESK | HARD-CONSTRAINED INTEGER HEDGE OPTIMIZER | SYNTHETIC")
    print("="*82)
    for limits in ((1000,20,200),(25,2,40),(0.01,0.001,0.001)):
        r=optimize(d,limits=limits)
        print(f"Limits {limits} | {r['status']}")
        if r["proposal"]:
            print(f"  Orders {r['proposal']['trades']}")
            print(f"  Residual risk {tuple(round(float(x),3) for x in r['after'])}")
            print(f"  Execution cost {r['estimated_cost']:.2f} USD")
        else:
            print(f"  {r['reason']}")
    print("Search: integer options + stock; no live routing or portfolio netting across underlyings.")
    print("="*82+"\n")


if __name__=="__main__":
    demo()
