"""Partial client-order execution with atomic pretrade risk and hedge checks.

Run: uv run python -m src.Desk.Partial_Client_Execution
Synthetic market only. Quantity ladder is bounded, not a global optimum.
"""
from copy import deepcopy
from math import isfinite
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Constrained_Hedge_Optimizer import optimize


def execute_partial(desk,side,requested,price,limits=(25.,2.,40.),
                    hedge_depth=5000,lot_size=250,hedge_half_spread=.02):
    """Try descending multiples of lot_size; commit first executable size.

    No mutation on rejection; no partial hedge legs; no hidden fallback to
    unconstrained execution. A fresh synthetic hedge market is built per trial.
    The method does not optimize the price or guarantee maximum integer fill.
    """
    if side not in ("BUY","SELL"):
        raise ValueError("Invalid client side")
    if isinstance(requested,bool) or not isinstance(requested,int) or requested<=0:
        raise ValueError("Invalid requested quantity")
    if isinstance(lot_size,bool) or not isinstance(lot_size,int) or lot_size<=0:
        raise ValueError("Invalid lot size")
    if requested<lot_size or requested%lot_size:
        raise ValueError("Requested quantity must be a multiple of lot size")
    if isinstance(hedge_depth,bool) or not isinstance(hedge_depth,int) or hedge_depth<0:
        raise ValueError("Invalid hedge depth")
    if any(not isfinite(x) or x<0 for x in (price,hedge_half_spread)):
        raise ValueError("Invalid price or spread")
    if len(limits)!=3 or any(not isfinite(x) or x<=0 for x in limits):
        raise ValueError("Invalid limits")
    original=desk.snapshot()
    inventory_blocked=0
    hedge_blocked=0
    for qty in range(requested,0,-lot_size):
        trial=deepcopy(desk)
        try:
            trial.client_trade(side,qty,price)
        except ValueError as exc:
            if "inventory limit" not in str(exc):
                raise
            inventory_blocked+=1
            continue
        market=synthetic_market(trial,half_spread=hedge_half_spread,
                                depth=hedge_depth)
        result=optimize(trial,limits=limits,market=market)
        if result["status"]=="blocked":
            hedge_blocked+=1
            continue
        proposal=result["proposal"]
        if any(q for _,q in proposal["trades"]):
            trial.approve_hedge_with_market(proposal,market)
        if any(abs(x)>lim+1e-8 for x,lim in zip(trial.risk(),limits)):
            raise ArithmeticError("Posttrade risk limit breach")
        desk.__dict__.update(trial.__dict__)
        filled=qty
        return {"status":"FILLED" if qty==requested else "PARTIAL",
                "requested":requested,"filled":filled,
                "unfilled":requested-filled,"inventory_blocked":inventory_blocked,
                "hedge_blocked":hedge_blocked,"snapshot":desk.snapshot(),
                "pnl_change":desk.snapshot()["pnl"]-original["pnl"]}
    if desk.snapshot()!=original:
        raise ArithmeticError("Rejected order mutated desk")
    return {"status":"REJECTED","requested":requested,"filled":0,
            "unfilled":requested,"inventory_blocked":inventory_blocked,
            "hedge_blocked":hedge_blocked,"snapshot":original,"pnl_change":0.}


def demo():
    print("\n"+"="*96)
    print("ETP DESK | PARTIAL CLIENT ORDER EXECUTION | SYNTHETIC")
    print("="*96)
    print(f"{'Scenario':<24}{'Requested':>11}{'Filled':>10}{'Unfilled':>11}"
          f"{'Status':>12}{'P&L change':>15}{'Risk checks':>13}")
    for label,inv_cap,depth,limits in (
        ("inventory_limited",1000,5000,(25.,2.,40.)),
        ("unhedgeable",100000,0,(.01,.001,.001)),
        ("normal",100000,5000,(25.,2.,40.))):
        desk=make_desk()
        desk.max_client_inventory=inv_cap
        price=theoretical_price(desk.instruments[desk.client])+.02
        r=execute_partial(desk,"BUY",3000,price,limits=limits,
                          hedge_depth=depth)
        print(f"{label:<24}{r['requested']:>11}{r['filled']:>10}"
              f"{r['unfilled']:>11}{r['status']:>12}"
              f"{r['pnl_change']:>15.2f}"
              f"{r['inventory_blocked']+r['hedge_blocked']:>13}")
    print("Atomic trial-and-commit; integer ladder 250 warrants; synthetic hedges.")
    print("Hedge blocked combines risk infeasibility and liquidity failure.")
    print("No real execution or probabilistic client response.")
    print("="*96+"\n")


if __name__=="__main__":
    demo()
