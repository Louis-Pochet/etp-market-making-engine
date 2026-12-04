"""Deterministic intraday rehedging simulation with cash/MTM reconciliation.

Run: uv run python -m src.Desk.Intraday_Rehedging
Synthetic prices, quotes and impact; no live data or real fills.
"""
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price


def simulate_intraday(spots=(100,101.5,99.0,103.0,101.0,104.0),
                      policy="threshold",delta_trigger=25.0,
                      half_spread=0.02,impact_bps_per_unit=1.0,
                      depth=5000):
    """Simulate identical client order under always/threshold/never hedge.

    Initial hedge is executed for all policies; thereafter only eligible
    policies rehedge. Marking to theoretical mid isolates market P&L from
    execution P&L; cash + MTM reconciles every step.
    """
    if policy not in ("always","threshold","never"):
        raise ValueError("Invalid hedge policy")
    if len(spots)<2 or any(not isinstance(s,(int,float)) or not 0<s<float("inf") for s in spots):
        raise ValueError("Require at least two finite positive spot observations")
    if not isinstance(delta_trigger,(int,float)) or not 0<=delta_trigger<float("inf"):
        raise ValueError("Invalid delta trigger")
    desk=make_desk()
    desk.mark_market(float(spots[0]))
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("BUY",5000,fair+0.02)
    initial_proposal=desk.propose()
    desk.approve_hedge_with_market(initial_proposal,
        synthetic_market(desk,half_spread,depth,impact_bps_per_unit))
    initial=desk.snapshot()
    rows=[{"step":0,"spot":float(spots[0]),"market_pnl":0.0,
           "execution_pnl":0.0,"hedged":True,**initial}]
    for step,spot in enumerate(spots[1:],start=1):
        previous=desk.snapshot()
        marked=desk.mark_market(float(spot))
        market_pnl=marked["pnl"]-previous["pnl"]
        do_hedge=(policy=="always" or
                  (policy=="threshold" and abs(marked["risk"][0])>delta_trigger))
        if do_hedge:
            proposal=desk.propose()
            desk.approve_hedge_with_market(proposal,
                synthetic_market(desk,half_spread,depth,impact_bps_per_unit))
        current=desk.snapshot()
        execution_pnl=current["pnl"]-marked["pnl"]
        rows.append({"step":step,"spot":float(spot),
                     "market_pnl":market_pnl,"execution_pnl":execution_pnl,
                     "hedged":do_hedge,**current})
    return {"policy":policy,"initial":initial,"rows":rows,
            "final":desk.snapshot(),"blotter":tuple(desk.blotter)}


def demo():
    spots=(100,101.5,99.0,103.0,101.0,104.0)
    runs={p:simulate_intraday(spots,policy=p)
          for p in ("never","threshold","always")}
    print("\n"+"="*88)
    print("ETP DESK | INTRADAY REHEDGING | SYNTHETIC SCENARIO")
    print("="*88)
    print("Spot path: "+" -> ".join(f"{s:.1f}" for s in spots))
    print("Initial client trade and initial hedge identical in all three policies.")
    print("Threshold policy: rehedge when absolute portfolio Delta exceeds 25 shares.")
    print("-"*88)
    print(f"{'Policy':<12}{'Rehedges':>12}{'Final Delta':>15}{'Total Fees':>15}{'Final P&L':>15}")
    for policy,run in runs.items():
        rows=run["rows"]
        n=sum(row["hedged"] for row in rows[1:])
        final=run["final"]
        print(f"{policy:<12}{n:>12d}{float(final['risk'][0]):>15.2f}{final['fees']:>15.2f}{final['pnl']:>15.2f}")
    print("-"*88)
    print("THRESHOLD POLICY | STEP-BY-STEP P&L")
    print(f"{'Step':>5}{'Spot':>9}{'Delta':>13}{'Market P&L':>15}{'Hedge P&L':>15}{'Total P&L':>15}{'Hedge?':>10}")
    for row in runs["threshold"]["rows"]:
        print(f"{row['step']:>5}{row['spot']:>9.2f}{float(row['risk'][0]):>13.2f}"
              f"{row['market_pnl']:>15.2f}{row['execution_pnl']:>15.2f}"
              f"{row['pnl']:>15.2f}{('YES' if row['hedged'] else 'NO'):>10}")
    print("Market P&L: theoretical mid-price repricing; hedge P&L: execution friction + fees.")
    print("Not a strategy backtest: deterministic path, simplified options and execution.")
    print("="*88+"\n")


if __name__=="__main__":
    demo()
