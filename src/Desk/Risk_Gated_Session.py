"""Risk-gated synthetic ETP desk with inventory-skewed quotes.

Run: uv run python -m src.Desk.Risk_Gated_Session
Pretrade decisions are simulated and use a bounded candidate-size ladder.
"""
from dataclasses import dataclass
from math import isfinite
from copy import deepcopy
from src.Desk.Integrated_Session import DEFAULT_EVENTS
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Constrained_Hedge_Optimizer import optimize


def client_quote(desk,half_spread=0.02,inventory_skew=0.000002):
    """Shift both quotes down when desk is long, up when desk is short.

    The desk's signed CLIENT inventory drives skew; prices are per warrant.
    A floor of zero is enforced on bid; ask >= bid.
    """
    if any(not isfinite(x) or x<0 for x in (half_spread,inventory_skew)):
        raise ValueError("Invalid quoting parameters")
    fair=theoretical_price(desk.instruments[desk.client])
    mid=fair-inventory_skew*desk.positions[desk.client]
    bid=max(0.0,mid-half_spread)
    ask=max(bid,mid+half_spread)
    return {"fair":fair,"mid":mid,"bid":bid,"ask":ask}


def within(risk,limits):
    return all(abs(x)<=lim+1e-8 for x,lim in zip(risk,limits))


def run_risk_gated_session(events=DEFAULT_EVENTS,limits=(25.0,2.0,40.0),
                           client_half_spread=0.02,inventory_skew=0.000002,
                           hedge_half_spread=0.02,hedge_depth=5000,
                           max_option_lots=15,max_stock_shares=2000):
    """Accept full/partial/reject order after executable post-trade hedge check.

    For each event, test size candidates 100%, 75%, 50%, 25%, then zero,
    in descending order. This is NOT a global maximum-fill algorithm.
    If the existing book already breaches limits, an independently feasible
    repair hedge is attempted before any new client order.
    """
    if not events:
        raise ValueError("No events")
    if len(limits)!=3 or any(not isfinite(x) or x<=0 for x in limits):
        raise ValueError("Invalid limits")
    if any(not isfinite(x) or x<0 for x in
           (client_half_spread,inventory_skew,hedge_half_spread)):
        raise ValueError("Invalid spread/skew")
    desk=make_desk()
    rows=[]
    for i,e in enumerate(events,1):
        if (not isfinite(e.spot) or e.spot<=0 or e.side not in ("BUY","SELL")
            or isinstance(e.quantity,bool) or not isinstance(e.quantity,int)
            or e.quantity<=0):
            raise ValueError("Invalid event")
        previous=desk.snapshot()
        desk.mark_market(e.spot)
        marked=desk.snapshot()
        market_pnl=marked["pnl"]-previous["pnl"]
        quote=client_quote(desk,client_half_spread,inventory_skew)
        price=quote["ask"] if e.side=="BUY" else quote["bid"]
        market=synthetic_market(desk,half_spread=hedge_half_spread,
                                depth=hedge_depth)
        # Do not accept new client risk when the existing book cannot be repaired.
        repair_status="not_needed"
        if not within(desk.risk(),limits):
            repair=optimize(desk,limits=limits,market=market,
                            max_option_lots=max_option_lots,
                            max_stock_shares=max_stock_shares)
            if repair["status"]=="blocked":
                repair_status="blocked"
            else:
                p=repair["proposal"]
                if any(q for _,q in p["trades"]):
                    desk.approve_hedge_with_market(p,market)
                repair_status="executed"
        accepted=0
        decision="REJECT"
        hedge_trades=0
        client_margin=0.0
        hedge_cost=0.0
        if repair_status!="blocked":
            candidates=sorted({e.quantity,max(1,3*e.quantity//4),
                               max(1,e.quantity//2),max(1,e.quantity//4)},
                              reverse=True)
            for size in candidates:
                trial=deepcopy(desk)
                try:
                    trial.client_trade(e.side,size,price)
                except ValueError:
                    continue
                client_snapshot=trial.snapshot()
                if within(trial.risk(),limits):
                    proposal=None
                else:
                    outcome=optimize(trial,limits=limits,market=market,
                                     max_option_lots=max_option_lots,
                                     max_stock_shares=max_stock_shares)
                    if outcome["status"]=="blocked":
                        continue
                    proposal=outcome["proposal"]
                    if any(q for _,q in proposal["trades"]):
                        trial.approve_hedge_with_market(proposal,market)
                if not within(trial.risk(),limits):
                    continue
                accepted=size
                decision="ACCEPT" if size==e.quantity else "PARTIAL"
                client_margin=client_snapshot["pnl"]-desk.snapshot()["pnl"]
                hedge_cost=client_snapshot["pnl"]-trial.snapshot()["pnl"]
                hedge_trades=sum(q!=0 for _,q in
                                 (proposal["trades"] if proposal else ()))
                desk=trial
                break
        final=desk.snapshot()
        # Repair costs, if any, are part of the execution friction component.
        repair_cost=marked["pnl"]-(final["pnl"]-client_margin+hedge_cost)
        total_hedge_cost=hedge_cost+repair_cost
        if abs(final["pnl"]-previous["pnl"]-
               (market_pnl+client_margin-total_hedge_cost))>1e-7:
            raise ArithmeticError("P&L reconciliation failure")
        rows.append({"event":i,"spot":e.spot,"side":e.side,
                     "requested":e.quantity,"accepted":accepted,
                     "decision":decision,"bid":quote["bid"],"ask":quote["ask"],
                     "risk":final["risk"],"risk_ok":within(final["risk"],limits),
                     "repair":repair_status,"hedge_trades":hedge_trades,
                     "market_pnl":market_pnl,"client_margin":client_margin,
                     "hedge_cost":total_hedge_cost,"pnl":final["pnl"]})
    final=desk.snapshot()
    return {"rows":tuple(rows),"final":final,"blotter":tuple(desk.blotter),
            "accepted":sum(r["accepted"] for r in rows),
            "requested":sum(r["requested"] for r in rows),
            "rejected":sum(r["decision"]=="REJECT" for r in rows),
            "partials":sum(r["decision"]=="PARTIAL" for r in rows),
            "market_pnl":sum(r["market_pnl"] for r in rows),
            "client_margin":sum(r["client_margin"] for r in rows),
            "hedge_cost":sum(r["hedge_cost"] for r in rows)}


def demo():
    result=run_risk_gated_session()
    print("\n"+"="*113)
    print("ETP DESK | INVENTORY QUOTING + PRETRADE RISK GATE | SYNTHETIC")
    print("="*113)
    print(f"{'Event':>5} {'Spot':>7} {'Side':>6} {'Request':>8} {'Fill':>7}"
          f" {'Decision':>9} {'Bid':>9} {'Ask':>9} {'Delta':>9}"
          f" {'Gamma':>9} {'Vega':>9} {'P&L':>10}")
    for r in result["rows"]:
        d,g,v=r["risk"]
        print(f"{r['event']:>5} {r['spot']:>7.2f} {r['side']:>6}"
              f" {r['requested']:>8} {r['accepted']:>7} {r['decision']:>9}"
              f" {r['bid']:>9.4f} {r['ask']:>9.4f} {d:>9.2f}"
              f" {g:>9.2f} {v:>9.2f} {r['pnl']:>10.2f}")
    print("-"*113)
    print(f"Accepted {result['accepted']}/{result['requested']} | Partial {result['partials']}"
          f" | Rejected {result['rejected']} | Blotter fills {len(result['blotter'])}")
    print(f"Market P&L {result['market_pnl']:+.2f} | Client margin {result['client_margin']:+.2f}"
          f" | Hedge costs {result['hedge_cost']:.2f}"
          f" | Final P&L {result['final']['pnl']:+.2f}")
    print("Simulated fixed client flow, exogenous prices, no fill-probability model.")
    print("Risk gate: finite candidate-size ladder; no partial hedge execution.")
    print("="*113+"\n")


if __name__=="__main__":
    demo()
