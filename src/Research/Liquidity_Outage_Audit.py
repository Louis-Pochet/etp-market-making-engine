"""Adversarial liquidity outage on an EXISTING position, not an empty book.

Run: uv run python -m src.Research.Liquidity_Outage_Audit
A market gap may create risk outside limits before any executable hedge exists.
"""
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Constrained_Hedge_Optimizer import optimize
from src.Desk.Trading_Desk import theoretical_price

LIMITS=(25.,2.,40.)


def audit(gap_spot=125.,inventory=1000):
    if gap_spot<=0 or inventory<=0 or isinstance(inventory,bool) or not isinstance(inventory,int):
        raise ValueError("Invalid stress parameters")
    desk=make_desk()
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("SELL",inventory,fair-.02)
    # First hedge the inventory under normal liquidity.
    normal=synthetic_market(desk,depth=5000)
    initial=optimize(desk,limits=LIMITS,market=normal)
    if initial["status"]!="approved_candidate":
        raise RuntimeError("Cannot establish a normally hedged opening position")
    desk.approve_hedge_with_market(initial["proposal"],normal)
    opening=desk.snapshot()
    if any(abs(x)>lim+1e-8 for x,lim in zip(opening["risk"],LIMITS)):
        raise ArithmeticError("Opening book outside risk limits")

    # Sudden market gap; outstanding hedge liquidity disappears.
    desk.mark_market(gap_spot,elapsed_years=1/252)
    pre=desk.snapshot()
    outage=synthetic_market(desk,depth=0)
    result=optimize(desk,limits=LIMITS,market=outage)
    post=desk.snapshot()
    if post!=pre:
        raise ArithmeticError("Blocked hedge mutated the desk")
    breaches=tuple(abs(x)>lim+1e-8 for x,lim in zip(pre["risk"],LIMITS))
    if result["status"]=="blocked" and any(breaches):
        status="UNRESOLVED_RISK_OUTAGE"
    elif result["status"]=="blocked":
        status="HEDGE_UNAVAILABLE_RISK_WITHIN_LIMITS"
    else:
        status="NO_HEDGE_REQUIRED_OR_ZERO_TRADE_FEASIBLE"
    return {"opening":opening,"after_gap":pre,"hedge_status":result["status"],
            "status":status,"breach_flags":breaches,
            "risk_limits":LIMITS,"state_unchanged":post==pre,
            "pnl_after_gap":pre["pnl"],"gap_spot":gap_spot}


def demo():
    r=audit()
    print("="*96)
    print("LIQUIDITY OUTAGE AUDIT | EXISTING HEDGED INVENTORY | SYNTHETIC")
    print("="*96)
    print(f"Spot gap to {r['gap_spot']:.2f} | hedge bid/ask depth 0")
    print(f"Opening Greeks: {tuple(round(float(x),3) for x in r['opening']['risk'])}")
    print(f"Post-gap Greeks: {tuple(round(float(x),3) for x in r['after_gap']['risk'])}")
    print(f"Limits: {r['risk_limits']} | breaches: {r['breach_flags']}")
    print(f"Hedge optimizer: {r['hedge_status']} | risk status: {r['status']}")
    print(f"Unchanged positions and cash after blocked proposal: {r['state_unchanged']}")
    print(f"Marked P&L after gap: {r['pnl_after_gap']:+.2f} USD")
    print("Risk may breach after a gap: refusing an unexecutable hedge does NOT neutralize exposure.")
    print("Diagnostic only: no intraday circuit breaker, exchange halt or forced liquidation.")
    print("="*96)


if __name__=="__main__":
    demo()
