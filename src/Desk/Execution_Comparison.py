"""Reproducible three-scenario comparison using identical client trade and hedge lots.

Run: uv run python -m src.Desk.Execution_Comparison
All prices and liquidity are synthetic; no live market connectivity.
"""
from src.Desk.Trading_Desk import TradingDesk, theoretical_price
from src.Desk.Execution_Liquidity import Liquidity
from src.Risk.Desk_Hedge_Monitor import Instrument


def make_desk():
    s=100.0
    warrant=Instrument("CLIENT_CALL_105","call",s,105,0.5,0.32,multiplier=0.1)
    atm=Instrument("HEDGE_CALL_100_6M","call",s,100,0.5,0.32,multiplier=100)
    otm=Instrument("HEDGE_CALL_110_3M","call",s,110,0.25,0.32,multiplier=100)
    stock=Instrument("UNDERLYING_STOCK","stock",s)
    return TradingDesk(warrant,(atm,otm),stock)


def synthetic_market(desk,half_spread=0.02,depth=5000,impact_bps_per_unit=0.0):
    """Fixed absolute half-spread in dollars per traded contract."""
    if half_spread<0:
        raise ValueError("Negative half-spread")
    market={}
    for sym in (*desk.options,desk.stock):
        fair=theoretical_price(desk.instruments[sym])
        if fair<half_spread:
            raise ValueError("Half-spread exceeds fair price")
        market[sym]=Liquidity(fair-half_spread,fair+half_spread,
                              depth,depth,impact_bps_per_unit)
    return market


def compare_execution(half_spread=0.02,impact_bps_per_unit=1.0,depth=5000):
    """Return snapshots for theoretical, bid/ask and impacted executions.

    All scenarios use exactly the same client order, optimized hedge and fees.
    Differences in P&L therefore arise only from execution price assumptions.
    """
    desks=[make_desk() for _ in range(3)]
    fair=theoretical_price(desks[0].instruments[desks[0].client])
    for d in desks:
        d.client_trade("BUY",5000,fair+0.02)
    proposals=[d.propose() for d in desks]
    assert all(p["trades"]==proposals[0]["trades"] for p in proposals)
    results={}
    results["theoretical"]=desks[0].approve_hedge(proposals[0])
    results["bid_ask"]=desks[1].approve_hedge_with_market(
        proposals[1],synthetic_market(desks[1],half_spread,depth,0.0))
    results["impact"]=desks[2].approve_hedge_with_market(
        proposals[2],synthetic_market(desks[2],half_spread,depth,impact_bps_per_unit))
    return {"results":results,"proposal":proposals[0],
            "market":synthetic_market(desks[2],half_spread,depth,impact_bps_per_unit),
            "initial_fair":fair}


def demo():
    data=compare_execution()
    p=data["proposal"]
    r=data["results"]
    print("\n"+"="*78)
    print("ETP DESK | EXECUTION COMPARISON | 5,000 CLIENT CALL WARRANTS")
    print("="*78)
    print("CLIENT BUY 5,000 | DESK SHORT 5,000 | SAME HEDGE IN ALL SCENARIOS")
    print("Hedge quantities (positive=desk buy; negative=desk sell):")
    for sym,qty in p["trades"]:
        quote=data["market"][sym]
        print(f"  {sym:<27} {qty:+5d} | bid {quote.bid:10.4f} ask {quote.ask:10.4f} | bid/ask depth {quote.bid_size}/{quote.ask_size}")
    print("-"*78)
    print(f"{'Scenario':<20}{'Cash':>13}{'MTM':>13}{'Fees':>11}{'P&L':>12}")
    for name in ("theoretical","bid_ask","impact"):
        s=r[name]
        print(f"{name:<20}{s['cash']:>13.2f}{s['mtm']:>13.2f}{s['fees']:>11.2f}{s['pnl']:>12.2f}")
    print("-"*78)
    print(f"Bid/ask incremental cost : {r['theoretical']['pnl']-r['bid_ask']['pnl']:.2f} USD")
    print(f"Impact incremental cost  : {r['bid_ask']['pnl']-r['impact']['pnl']:.2f} USD")
    print(f"Total execution drag     : {r['theoretical']['pnl']-r['impact']['pnl']:.2f} USD")
    print("Synthetic fixed spreads and depth; no partial fills, live quotes or routing.")
    print("="*78+"\n")


if __name__=="__main__":
    demo()
