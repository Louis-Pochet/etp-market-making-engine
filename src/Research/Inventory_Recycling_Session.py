"""Inventory recycling through alternating client BUY/SELL flow.

Run: uv run python -m src.Research.Inventory_Recycling_Session
Synthetic deterministic paths, not calibrated order arrivals.
"""
from math import exp
from src.Research.Client_Flow_MonteCarlo import Request,simulate

POLICIES=("fixed","inventory","inventory_risk")

def make_flow(n=12,quantity=3000):
    if isinstance(n,bool) or not isinstance(n,int) or n<1:
        raise ValueError("Invalid event count")
    if isinstance(quantity,bool) or not isinstance(quantity,int) or quantity<=0 or quantity%250:
        raise ValueError("Quantity must be a positive multiple of 250")
    # Blocks of two BUYs then two SELLs: capacity saturates and frees.
    # Mild spot fluctuations expose inventory-dependent marking.
    return tuple(Request(100*exp(.002*((i%5)-2)),
                         "BUY" if i%4<2 else "SELL",
                         quantity,.055) for i in range(n))

def run(policy="fixed",n=12,inventory_cap=1000):
    if policy not in POLICIES:
        raise ValueError("Invalid policy")
    if isinstance(inventory_cap,bool) or not isinstance(inventory_cap,int) or inventory_cap<0:
        raise ValueError("Invalid inventory cap")
    flow=make_flow(n)
    r=simulate(flow,policy=policy,partial_fills=True,
               max_client_inventory=inventory_cap,
               elapsed_years=1/252)
    if r["requested_quantity"]!=sum(x.quantity for x in flow):
        raise ArithmeticError("Request quantity mismatch")
    if r["filled_quantity"]!=sum(row["filled"] for row in r["rows"]):
        raise ArithmeticError("Fill quantity mismatch")
    inventory=0
    peak=0
    freed=0
    events=[]
    for req,row in zip(flow,r["rows"]):
        before=inventory
        inventory+=(-row["filled"] if req.side=="BUY" else row["filled"])
        if abs(inventory)>inventory_cap:
            raise ArithmeticError("Client inventory cap exceeded")
        # A reversal can close existing inventory and open the opposite side.
        # Count only the closed portion, even when absolute inventory is unchanged.
        signed_change=inventory-before
        if before*signed_change<0:
            freed+=min(abs(before),abs(signed_change))
        peak=max(peak,abs(inventory))
        events.append({"side":req.side,"requested":req.quantity,
                       "filled":row["filled"],"status":row["status"],
                       "inventory_before":before,"inventory_after":inventory,
                       "pnl":row["pnl"]})
    if inventory!=r["final"]["positions"]["CLIENT_CALL_105"]:
        raise ArithmeticError("Inventory mismatch")
    return {"policy":policy,"pnl":r["pnl"],"accepted":r["accepted"],
            "partials":r["partial_count"],"price_rejects":r["price_declines"],
            "risk_rejects":r["risk_declines"],
            "requested":r["requested_quantity"],"filled":r["filled_quantity"],
            "peak_inventory":peak,"freed_inventory":freed,
            "final_inventory":inventory,"events":tuple(events),
            "attribution":{k:r[k] for k in ("spot_pnl","theta_pnl",
                              "funding_pnl","client_edge","hedge_drag")}}

def compare(n=12,inventory_cap=1000):
    return tuple(run(p,n,inventory_cap) for p in POLICIES)

def demo():
    print("\n"+"="*113)
    print("ETP DESK | INVENTORY RECYCLING | PARTIAL FILLS | SYNTHETIC")
    print("="*113)
    print(f"{'Policy':<19}{'P&L':>11}{'Orders':>10}{'Partials':>11}"
          f"{'Qty filled':>13}{'Freed qty':>12}{'Peak inv':>11}"
          f"{'Final inv':>12}{'Risk rej':>11}")
    for r in compare():
        print(f"{r['policy']:<19}{r['pnl']:>11.2f}{r['accepted']:>10}"
              f"{r['partials']:>11}{r['filled']:>13}{r['freed_inventory']:>12}"
              f"{r['peak_inventory']:>11}{r['final_inventory']:>12}"
              f"{r['risk_rejects']:>11}")
    print("-"*113)
    print("Fixed policy event ledger (inventory is signed DESK client-product position):")
    for i,e in enumerate(run("fixed")["events"],1):
        print(f"{i:>2} {e['side']:<4} requested={e['requested']:>4}"
              f" filled={e['filled']:>4} {e['status']:<8}"
              f" inventory {e['inventory_before']:>+5} -> {e['inventory_after']:>+5}")
    print("Only client-product inventory is capped; hedge positions have separate limits.")
    print("End-of-event risk checked by bounded optimizer; no live orders.")
    print("="*113+"\n")

if __name__=="__main__":
    demo()
