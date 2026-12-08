"""Compare delta-only and multi-Greek hedging at multiple delta thresholds.

Run: uv run python -m src.Desk.Hedge_Policy_Comparison
Illustrative deterministic path, synthetic executable quotes, no live trading.
"""
from math import isfinite
from src.Desk.Execution_Comparison import make_desk, synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Risk.Desk_Hedge_Monitor import exposures


def stock_only_proposal(desk):
    """Integer share hedge; option holdings unchanged."""
    before=desk.risk()
    shares=round(-before[0])
    after=(before[0]+shares,before[1],before[2])
    return {"revision":desk.revision,"before":before,"after":after,
            "trades":((desk.options[0],0),(desk.options[1],0),
                      (desk.stock,shares))}


def run_policy(spots,style="delta_only",threshold=5.0,
               half_spread=0.02,impact_bps_per_unit=0.0,depth=5000):
    """Same initial client trade, hedge at time zero and threshold decisions.

    Repricing is at unchanged maturities and IV. Rehedges are atomic synthetic
    bid/ask fills. A triggered decision with zero orders is not counted as a fill.
    """
    if style not in ("delta_only","multi_greek"):
        raise ValueError("Invalid hedge style")
    if not isfinite(threshold) or threshold<0:
        raise ValueError("Invalid threshold")
    if len(spots)<2 or any(not isfinite(s) or s<=0 for s in spots):
        raise ValueError("Invalid spot path")
    desk=make_desk()
    if style=="delta_only":
        # Research control: intentionally leave Gamma/Vega unconstrained.
        # The production-style approval gate remains enforced; the control
        # uses explicit permissive limits rather than bypassing that gate.
        desk.risk_limits=(1e9,1e9,1e9)
    desk.mark_market(float(spots[0]))
    fair=theoretical_price(desk.instruments[desk.client])
    desk.client_trade("BUY",5000,fair+0.02)

    def hedge():
        proposal=(stock_only_proposal(desk) if style=="delta_only"
                  else desk.propose())
        if not any(q for _,q in proposal["trades"]):
            return False
        desk.approve_hedge_with_market(
            proposal,synthetic_market(desk,half_spread,depth,impact_bps_per_unit))
        return True

    hedge()
    initial=desk.snapshot()
    rows=[{"step":0,"spot":float(spots[0]),"market_pnl":0.0,
           "execution_pnl":0.0,"executed":True,**initial}]
    for step,spot in enumerate(spots[1:],1):
        previous=desk.snapshot()
        marked=desk.mark_market(float(spot))
        market_pnl=marked["pnl"]-previous["pnl"]
        executed=False
        if abs(marked["risk"][0])>threshold:
            executed=hedge()
        after=desk.snapshot()
        rows.append({"step":step,"spot":float(spot),
                     "market_pnl":market_pnl,
                     "execution_pnl":after["pnl"]-marked["pnl"],
                     "executed":executed,**after})
    return {"style":style,"threshold":threshold,"initial":initial,
            "final":desk.snapshot(),"rows":rows,
            "rehedges":sum(r["executed"] for r in rows[1:]),
            "blotter":tuple(desk.blotter)}


def compare(spots=(100,104,97,106,94,108,100),
            thresholds=(1,5,10,25)):
    return {(style,t):run_policy(spots,style,t)
            for style in ("delta_only","multi_greek") for t in thresholds}


def demo():
    spots=(100,104,97,106,94,108,100)
    results=compare(spots)
    print("\n"+"="*94)
    print("ETP DESK | HEDGE POLICY COMPARISON | DETERMINISTIC STRESS PATH")
    print("="*94)
    print("Spot: "+" -> ".join(str(s) for s in spots))
    print("All runs: same client order; hedging options priced at BS mid for MTM.")
    print("Delta-only = stock hedge; multi-Greek = two options + stock optimizer.")
    print("-"*94)
    print(f"{'Hedge style':<16}{'Threshold':>11}{'Rehedges':>12}{'Delta':>12}{'Gamma':>12}{'Fees':>12}{'P&L':>12}")
    for (style,threshold),run in results.items():
        final=run["final"]
        print(f"{style:<16}{threshold:>11.0f}{run['rehedges']:>12}"
              f"{float(final['risk'][0]):>12.2f}{float(final['risk'][1]):>12.2f}"
              f"{final['fees']:>12.2f}{final['pnl']:>12.2f}")
    print("-"*94)
    print("Note: P&L is path-specific, not evidence of optimal policy.")
    print("Delta-only is a deliberately unconstrained Gamma/Vega research control.")
    print("Its desk limits are explicitly permissive; do not use this control for live risk gating.")
    print("Prices, spread, impact and liquidity are synthetic; no market routing.")
    print("="*94+"\n")


if __name__=="__main__":
    demo()
