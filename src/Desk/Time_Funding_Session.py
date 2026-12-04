"""Financing and theta attribution on an existing trading desk.

Run: uv run python -m src.Desk.Time_Funding_Session
Assumes continuous simple cash accrual per interval (exp(rate*dt)).
Cash is a signed balance: positive earns lend rate, negative pays borrow rate.
No stock borrow, margin, dividends, exercise or expiry settlement.
"""
from math import exp,isfinite
from dataclasses import replace
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Execution_Comparison import make_desk
from src.Desk.Trading_Desk import theoretical_price


def advance(desk,spot,elapsed_years,borrow_rate=.06,lend_rate=.02):
    """Advance time and spot; accrue cash before mark. Atomic on invalid inputs."""
    if any(not isfinite(x) for x in (spot,elapsed_years,borrow_rate,lend_rate)):
        raise ValueError("Nonfinite input")
    if spot<=0 or elapsed_years<0 or borrow_rate<lend_rate or lend_rate<0:
        raise ValueError("Invalid spot, time or funding curve")
    if any(inst.kind!="stock" and inst.maturity<=elapsed_years
           for inst in desk.instruments.values()):
        raise ValueError("Expiry settlement not implemented")
    before=desk.snapshot()
    # Spot-first attribution convention: move spot at unchanged maturity,
    # then age all options at the new spot. Sum equals exact MTM change.
    spot_mtm=sum(desk.positions[sym]*theoretical_price(replace(inst,spot=spot))
                 for sym,inst in desk.instruments.items())
    spot_pnl=spot_mtm-before['mtm']
    rate=lend_rate if desk.cash>=0 else borrow_rate
    interest=desk.cash*(exp(rate*elapsed_years)-1)
    # Interest accrual is an explicit cash ledger item, not an execution fill.
    desk.cash+=interest
    desk.revision+=1
    after=desk.mark_market(spot,elapsed_years)
    mark_effect=after["mtm"]-before["mtm"]
    theta_pnl=after["mtm"]-spot_mtm
    if (abs(mark_effect-spot_pnl-theta_pnl)>1e-7 or
        abs(after["pnl"]-before["pnl"]-interest-mark_effect)>1e-7):
        raise ArithmeticError("Funding/mark P&L reconciliation failed")
    return {"before":before,"after":after,"interest":interest,
            "mark_pnl":mark_effect,"spot_pnl":spot_pnl,
            "theta_pnl":theta_pnl,"pnl_change":after["pnl"]-before["pnl"],
            "elapsed_years":elapsed_years}


def demo():
    desk=make_desk()
    inst=desk.instruments[desk.client]
    fair=theoretical_price(inst)
    desk.client_trade("BUY",5000,fair+.02)
    proposal=desk.propose()
    desk.approve_hedge(proposal)
    initial=desk.snapshot()
    print("\n"+"="*91)
    print("ETP DESK | TIME DECAY + CASH FUNDING | SYNTHETIC SCENARIO")
    print("="*91)
    print(f"Initial cash {initial['cash']:+.2f} | MTM {initial['mtm']:+.2f}"
          f" | P&L {initial['pnl']:+.2f}")
    print(f"{'Day':>5}{'Spot':>9}{'Interest':>13}{'Mark P&L':>14}"
          f"{'Total change':>16}{'Cash':>13}{'P&L':>14}")
    for day,spot in enumerate((100.,101.,99.,100.,102.),1):
        row=advance(desk,spot,1/252)
        print(f"{day:>5}{spot:>9.2f}{row['interest']:>13.4f}"
              f"{row['mark_pnl']:>14.2f}{row['pnl_change']:>16.2f}"
              f"{row['after']['cash']:>13.2f}{row['after']['pnl']:>14.2f}")
    final=desk.snapshot()
    print("-"*91)
    print(f"Final P&L {final['pnl']:+.2f} | cash+MTM"
          f" {final['cash']+final['mtm']:+.2f}")
    print("5 business-day steps; constant IV, no rehedging after initial hedge.")
    print("Illustrative funding rates: borrowing 6%, lending 2% (annualized).")
    print("Interest is applied to desk cash only; stock borrow and collateral omitted.")
    print("="*91+"\n")


if __name__=="__main__":
    demo()
