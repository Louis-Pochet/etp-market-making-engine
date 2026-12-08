"""Single-command, reproducible ETP market-making desk demonstration.

Run: uv run python -m src.Desk.Demo
All prices, client demand, and execution liquidity are synthetic.
"""
from src.Research.Client_Flow_MonteCarlo import requests,simulate

def run(seed=2026,n_events=12,policy="fixed",inventory_cap=1000):
    flow=requests(seed=seed,n=n_events)
    result=simulate(flow,policy=policy,max_client_inventory=inventory_cap,
                    partial_fills=True,elapsed_years=1/252,auto_rehedge=True)
    if abs(result["pnl"]-(result["spot_pnl"]+result["theta_pnl"]+
        result["funding_pnl"]+result["client_edge"]-result["hedge_drag"]))>1e-7:
        raise ArithmeticError("P&L reconciliation failed")
    if abs(result["final"]["positions"]["CLIENT_CALL_105"])>inventory_cap:
        raise ArithmeticError("Client inventory cap exceeded")
    return result

def demo():
    r=run()
    print("="*113)
    print("ETP MARKET MAKING ENGINE | END-TO-END DESK SESSION | SYNTHETIC")
    print("="*113)
    print("Product: call warrant | Client BUY = desk sells | Inventory cap: 1,000 warrants")
    print("Hedges: stock + two vanilla options | Delta/Gamma/Vega posttrade limits: 25 / 2 / 40")
    print("-"*113)
    print(f"{'#':>3} {'Spot':>9} {'Client':>7} {'Requested':>10} {'Filled':>8}"
          f" {'Status':>9} {'Bid':>10} {'Ask':>10} {'Inventory':>10} {'Delta':>9} {'P&L':>11}")
    for x in r["rows"]:
        print(f"{x['event']:>3} {x['spot']:>9.2f} {x['side']:>7}"
              f" {x['requested']:>10} {x['filled']:>8} {x['status']:>9}"
              f" {x['bid']:>10.4f} {x['ask']:>10.4f}"
              f" {x['client_inventory']:>10} {x['risk'][0]:>9.2f} {x['pnl']:>11.2f}")
    print("-"*113)
    print(f"Corrective hedges: {r['rehedge_count']} | Blocked corrective hedges: {r['rehedge_blocked']} | Risk-off events: {r['risk_off_events']}")
    print("Risk-off policy: no new client fills until all three Greeks are back within limits.")
    print(f"Client quantity: {r['filled_quantity']}/{r['requested_quantity']}"
          f" | Accepted orders: {r['accepted']} | Partials: {r['partial_count']}"
          f" | Price declines: {r['price_declines']} | Risk declines: {r['risk_declines']}")
    print("EVENT P&L AUDIT | pre-move Greeks; market repricing before client fills")
    print(f"{'#':>3} {'dSpot':>9} {'Spot P&L':>11} {'Delta approx':>13}"
          f" {'D+G approx':>12} {'Residual':>11} {'Theta':>9}"
          f" {'Funding':>9} {'Edge':>9} {'Hedge cost':>11} {'Total dPnL':>12}")
    for x in r["rows"]:
        print(f"{x['event']:>3} {x['spot_change']:>+9.2f}"
              f" {x['step_spot_pnl']:>+11.2f} {x['delta_spot_approx']:>+13.2f}"
              f" {x['delta_gamma_spot_approx']:>+12.2f}"
              f" {x['spot_approx_residual']:>+11.2f}"
              f" {x['step_theta_pnl']:>+9.2f} {x['step_funding_pnl']:>+9.2f}"
              f" {x['step_client_edge']:>+9.2f} {-x['step_hedge_drag']:>+11.2f}"
              f" {x['step_total_pnl']:>+12.2f}")
    print("Residual = exact Spot P&L minus pre-move Delta+Gamma approximation; not unexplained cash.")
    print("Spot P&L is exact repricing of previous holdings; Greeks are local approximations.")
    print(f"Spot P&L      {r['spot_pnl']:+12.2f} USD")
    print(f"Theta P&L     {r['theta_pnl']:+12.2f} USD")
    print(f"Funding P&L   {r['funding_pnl']:+12.2f} USD")
    print(f"Client edge   {r['client_edge']:+12.2f} USD")
    print(f"Hedge drag    {-r['hedge_drag']:+12.2f} USD")
    print(f"TOTAL P&L     {r['pnl']:+12.2f} USD")
    breaches=sum(any(abs(v)>lim+1e-7 for v,lim in zip(x["risk"],(25,2,40))) for x in r["rows"])
    print(f"PASS: P&L attribution and inventory cap | End-of-event Greek breaches: {breaches}")
    print(f"Final cash {r['final']['cash']:+.2f} USD | MTM {r['final']['mtm']:+.2f} USD"
          f" | Fees {r['final']['fees']:.2f} USD | Blotter fills {r['final']['fills']}")
    print("Final Greeks (Delta, Gamma, Vega/1 vol pt): "
          +", ".join(f"{float(x):+.3f}" for x in r["final"]["risk"]))
    print("Final positions: "
          +", ".join(f"{s}={q:+d}" for s,q in r["final"]["positions"].items()))
    print("Unresolved risk breaches suspend new client fills; existing risk and marked P&L remain visible.")
    print("No live orders, market calibration, queue model, or expiry settlement.")
    print("="*113)

if __name__=="__main__":
    demo()
