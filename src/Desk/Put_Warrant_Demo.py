"""Executable synthetic put-warrant desk scenario (no market connectivity).

Run: uv run python -m src.Desk.Put_Warrant_Demo
Client SELL = desk buys the put; client BUY = desk sells it.
"""
from src.Desk.Trading_Desk import TradingDesk, theoretical_price
from src.Desk.Execution_Comparison import synthetic_market
from src.Desk.Constrained_Hedge_Optimizer import optimize
from src.Risk.Desk_Hedge_Monitor import Instrument


def make_put_desk():
    spot = 100.0
    client = Instrument("CLIENT_PUT_105", "put", spot, 105, .5, .32, multiplier=.1)
    hedge_a = Instrument("HEDGE_PUT_100_6M", "put", spot, 100, .5, .32, multiplier=100)
    hedge_b = Instrument("HEDGE_PUT_110_3M", "put", spot, 110, .25, .32, multiplier=100)
    stock = Instrument("UNDERLYING_STOCK", "stock", spot)
    return TradingDesk(client, (hedge_a, hedge_b), stock,
                       risk_limits=(25., 2., 40.), max_client_inventory=1000)


def run():
    desk = make_put_desk()
    events = (("SELL", 750, 100.), ("BUY", 750, 99.))
    rows = []
    for side, quantity, spot in events:
        desk.mark_market(spot)
        fair = theoretical_price(desk.instruments[desk.client])
        price = fair + (.02 if side == "BUY" else -.02)
        before = desk.snapshot()
        desk.client_trade(side, quantity, price)
        market = synthetic_market(desk, half_spread=.02, depth=5000)
        decision = optimize(desk, limits=desk.risk_limits, market=market)
        if decision["status"] != "approved_candidate":
            raise RuntimeError("Put-warrant hedge not executable under synthetic limits")
        proposal = decision["proposal"]
        if any(qty for _, qty in proposal["trades"]):
            desk.approve_hedge_with_market(proposal, market)
        after = desk.snapshot()
        if any(abs(x) > limit + 1e-8 for x, limit in zip(after["risk"], desk.risk_limits)):
            raise ArithmeticError("Posttrade risk limit breached")
        if abs(after["pnl"] - after["cash"] - after["mtm"]) > 1e-8:
            raise ArithmeticError("Cash/MTM reconciliation failed")
        rows.append({"side": side, "quantity": quantity, "spot": spot,
                     "fair": fair, "price": price, "before": before,
                     "after": after, "hedge_trades": proposal["trades"]})
    if not any(qty for _, qty in rows[0]["hedge_trades"]):
        raise ArithmeticError("Opening put exposure was not hedged")
    # Risk limits permit residual positions; explicitly flatten hedge inventory.
    if desk.positions[desk.client] != 0:
        raise ArithmeticError("Client inventory not closed")
    unwind_trades = tuple((sym, -desk.positions[sym])
                          for sym in (*desk.options, desk.stock))
    proposal = {"revision": desk.revision, "trades": unwind_trades,
                "after": (0.0, 0.0, 0.0), "limits": desk.risk_limits}
    desk.approve_hedge_with_market(
        proposal, synthetic_market(desk, half_spread=.02, depth=5000))
    final = desk.snapshot()
    if any(final["positions"].values()) or any(abs(g) > 1e-8 for g in final["risk"]):
        raise ArithmeticError("Final desk inventory not flat")
    if abs(final["pnl"] - final["cash"] - final["mtm"]) > 1e-8:
        raise ArithmeticError("Final accounting mismatch")
    return {"events": tuple(rows), "final": final,
            "unwind_trades": unwind_trades, "blotter": tuple(desk.blotter)}


def demo():
    result = run()
    print("SYNTHETIC PUT WARRANT | CLIENT FLOW, HEDGING AND P&L")
    for i, row in enumerate(result["events"], 1):
        print(f"{i}. Client {row['side']} {row['quantity']} puts | spot={row['spot']:.2f}"
              f" | fair={row['fair']:.4f} | fill={row['price']:.4f}"
              f" | desk put inventory={row['after']['positions']['CLIENT_PUT_105']:+d}"
              f" | P&L={row['after']['pnl']:+.2f}")
        print(f"   Hedge trades: {row['hedge_trades']}")
    print("End-of-session hedge unwind:", result["unwind_trades"])
    s = result["final"]
    print(f"Final cash={s['cash']:+.2f} | MTM={s['mtm']:+.2f}"
          f" | P&L={s['pnl']:+.2f} | Greeks={s['risk']}")
    print("Research only: synthetic demand, prices, liquidity and fills.")


if __name__ == "__main__":
    demo()
