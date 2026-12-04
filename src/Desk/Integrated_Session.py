"""Integrated synthetic intraday ETP desk: client flow, hedge, blotter, P&L.

Run: uv run python -m src.Desk.Integrated_Session
Event-driven demonstration, not a production market-making system.
"""
from dataclasses import dataclass
from math import isfinite
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Constrained_Hedge_Optimizer import optimize


@dataclass(frozen=True)
class Event:
    spot: float
    side: str
    quantity: int


DEFAULT_EVENTS=(
    Event(100.0,"BUY",2500),
    Event(100.6,"BUY",2000),
    Event(99.8,"SELL",1000),
    Event(101.2,"BUY",1800),
    Event(100.4,"SELL",2400),
    Event(102.0,"BUY",1500),
    Event(101.1,"SELL",2100),
    Event(100.7,"BUY",1200),
)


def run_session(events=DEFAULT_EVENTS,limits=(25.0,2.0,40.0),
                client_half_spread=0.02,hedge_half_spread=0.02,
                max_option_lots=15,max_stock_shares=2000):
    """Mark -> book client -> optimize -> execute -> reconcile every event.

    Client orders are EXOGENOUS and always accepted within inventory cap.
    Risk limits apply to proposed POST-HEDGE book, not pre-trade client acceptance.
    A blocked hedge leaves the new client risk open and reports an alert.
    """
    if not events:
        raise ValueError("At least one client event required")
    if any(not isfinite(x) or x<0 for x in
           (client_half_spread,hedge_half_spread)):
        raise ValueError("Invalid spread")
    desk=make_desk()
    rows=[]
    initial=desk.snapshot()
    for i,event in enumerate(events,1):
        if (not isfinite(event.spot) or event.spot<=0
            or event.side not in ("BUY","SELL")
            or isinstance(event.quantity,bool)
            or not isinstance(event.quantity,int) or event.quantity<=0):
            raise ValueError("Invalid event")
        previous=desk.snapshot()
        marked=desk.mark_market(event.spot)
        market_pnl=marked["pnl"]-previous["pnl"]
        fair=theoretical_price(desk.instruments[desk.client])
        client_price=fair+(client_half_spread if event.side=="BUY"
                           else -client_half_spread)
        if client_price<0:
            raise ValueError("Negative client bid")
        client=desk.client_trade(event.side,event.quantity,client_price)
        client_margin=client["pnl"]-marked["pnl"]
        quotes=synthetic_market(desk,half_spread=hedge_half_spread)
        decision=optimize(desk,limits=limits,market=quotes,
                          max_option_lots=max_option_lots,
                          max_stock_shares=max_stock_shares)
        hedge_cost=0.0
        executed=False
        if decision["status"]=="approved_candidate":
            proposal=decision["proposal"]
            if any(q for _,q in proposal["trades"]):
                desk.approve_hedge_with_market(proposal,quotes)
                executed=True
                hedge_cost=client["pnl"]-desk.snapshot()["pnl"]
        final=desk.snapshot()
        risk_ok=all(abs(x)<=lim+1e-8
                    for x,lim in zip(final["risk"],limits))
        row={"event":i,"spot":event.spot,"side":event.side,
             "quantity":event.quantity,"market_pnl":market_pnl,
             "client_margin":client_margin,"hedge_cost":hedge_cost,
             "decision":decision["status"],"hedged":executed,
             "risk_ok":risk_ok,"pnl":final["pnl"],"cash":final["cash"],
             "mtm":final["mtm"],"fees":final["fees"],
             "risk":final["risk"],"fills":final["fills"]}
        # Accounting identity: delta P&L = mark-to-market + client
        # execution edge - hedge execution friction (including fees).
        if abs((final["pnl"]-previous["pnl"])-
               (market_pnl+client_margin-hedge_cost))>1e-7:
            raise ArithmeticError("Event P&L reconciliation failed")
        if abs(final["pnl"]-(final["cash"]+final["mtm"]))>1e-7:
            raise ArithmeticError("Cash/MTM reconciliation failed")
        rows.append(row)
    final=desk.snapshot()
    return {"rows":tuple(rows),"initial":initial,"final":final,
            "blotter":tuple(desk.blotter),
            "market_pnl":sum(r["market_pnl"] for r in rows),
            "client_margin":sum(r["client_margin"] for r in rows),
            "hedge_cost":sum(r["hedge_cost"] for r in rows),
            "risk_alerts":sum(not r["risk_ok"] for r in rows),
            "hedge_events":sum(r["hedged"] for r in rows)}


def demo():
    r=run_session()
    print("\n"+"="*111)
    print("ETP DESK | INTEGRATED INTRADAY SESSION | SYNTHETIC CLIENT FLOW")
    print("="*111)
    print(f"{'Event':>5} {'Spot':>8} {'Client':>8} {'Qty':>7} {'Hedge':>8} {'Risk OK':>9} {'Delta':>10} {'Gamma':>10} {'Vega':>10} {'P&L':>12}")
    for x in r["rows"]:
        d,g,v=x["risk"]
        print(f"{x['event']:>5} {x['spot']:>8.2f} {x['side']:>8} {x['quantity']:>7}"
              f" {('YES' if x['hedged'] else 'NO'):>8} {str(x['risk_ok']):>9}"
              f" {d:>10.2f} {g:>10.2f} {v:>10.2f} {x['pnl']:>12.2f}")
    print("-"*111)
    f=r["final"]
    print(f"Client margin {r['client_margin']:+.2f} | Market MTM {r['market_pnl']:+.2f}"
          f" | Hedge execution cost {r['hedge_cost']:.2f} | Final P&L {f['pnl']:+.2f}")
    print(f"Cash {f['cash']:.2f} + MTM {f['mtm']:.2f} = P&L {f['pnl']:.2f}")
    print(f"Hedge events {r['hedge_events']} | Risk alerts {r['risk_alerts']}"
          f" | Blotter fills {len(r['blotter'])}")
    print("Assumptions: deterministic client flow; fixed IV/maturity; BS mid; synthetic quotes.")
    print("Client orders are not pre-trade risk-gated; blocked hedges leave open exposure.")
    print("="*111+"\n")


if __name__=="__main__":
    demo()
