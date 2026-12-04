"""Paired Monte Carlo client response to inventory-sensitive quotes.

Run: uv run python -m src.Research.Client_Flow_MonteCarlo
Synthetic arrivals, reservation prices, and GBM paths; no empirical calibration.
"""
from dataclasses import dataclass
from math import exp,log,sqrt,isfinite
from statistics import mean,stdev
from random import Random
from src.Desk.Execution_Comparison import make_desk,synthetic_market
from src.Desk.Trading_Desk import theoretical_price
from src.Desk.Constrained_Hedge_Optimizer import optimize
from src.Desk.Risk_Gated_Session import client_quote
from src.Desk.Time_Funding_Session import advance


@dataclass(frozen=True)
class Request:
    spot: float
    side: str
    quantity: int
    willingness: float  # client's reservation price relative to BS fair


def requests(seed=2026,n=60,spot=100.,annual_vol=.32,dt=1/252):
    """Generate identical latent client demand for all policies."""
    if isinstance(n,bool) or not isinstance(n,int) or n<1:
        raise ValueError("n must be a positive integer")
    if any(not isfinite(x) or x<=0 for x in (spot,annual_vol,dt)):
        raise ValueError("Invalid GBM parameters")
    rng=Random(seed)
    result=[]
    for _ in range(n):
        spot*=exp(-.5*annual_vol**2*dt+annual_vol*sqrt(dt)*rng.gauss(0,1))
        side="BUY" if rng.random()<.5 else "SELL"
        quantity=rng.choice((250,500,750,1000,1500))
        willingness=rng.uniform(-.015,.055)
        result.append(Request(spot,side,quantity,willingness))
    return tuple(result)


def quote_for(desk,policy,half_spread=.02,skew=.000002,
              delta_skew=.000005):
    if policy not in ("fixed","inventory","inventory_risk"):
        raise ValueError("Unknown quoting policy")
    if any(not isfinite(x) or x<0 for x in (half_spread,skew,delta_skew)):
        raise ValueError("Invalid quoting parameters")
    q=client_quote(desk,half_spread,skew if policy!="fixed" else 0)
    if policy=="inventory_risk":
        # Positive desk Delta => lower quotes to encourage client BUY.
        shift=-delta_skew*desk.risk()[0]
        bid=max(0.,q["bid"]+shift)
        ask=max(bid,q["ask"]+shift)
        return {"fair":q["fair"],"bid":bid,"ask":ask}
    return q


def simulate(flow,policy="fixed",limits=(25.,2.,40.),
             half_spread=.02,inventory_skew=.000002,delta_skew=.000005,
             hedge_half_spread=.02,hedge_depth=5000,
             elapsed_years=0.0,borrow_rate=.06,lend_rate=.02):
    """Reservation-price acceptance; no forced fills or risk-limit breaches.

    A BUY executes when ask <= fair+willingness; SELL when bid >=
    fair-willingness. Pretrade risk gate searches executable hedge before fill.
    No partial client fills. Mark-to-market and transaction edge reconciled.
    """
    if not flow:
        raise ValueError("Empty flow")
    if (not isfinite(elapsed_years) or elapsed_years<0 or
        not isfinite(borrow_rate) or not isfinite(lend_rate) or
        lend_rate<0 or borrow_rate<lend_rate):
        raise ValueError("Invalid time/funding parameters")
    # Preflight entire horizon: reject expiry before any simulation begins.
    initial=make_desk()
    if any(inst.kind!="stock" and inst.maturity<=elapsed_years*len(flow)
           for inst in initial.instruments.values()):
        raise ValueError("Simulation horizon reaches option expiry")
    desk=make_desk()
    accepted=0
    declined_price=0
    declined_risk=0
    hedges=0
    client_edge=0.
    hedge_drag=0.
    market_pnl=0.
    funding_pnl=0.
    spot_pnl=0.
    theta_pnl=0.
    rows=[]
    for i,req in enumerate(flow,1):
        if (not isfinite(req.spot) or req.spot<=0 or
            req.side not in ("BUY","SELL") or
            isinstance(req.quantity,bool) or not isinstance(req.quantity,int)
            or req.quantity<=0 or not isfinite(req.willingness)):
            raise ValueError("Invalid request")
        prior=desk.snapshot()
        if elapsed_years:
            move=advance(desk,req.spot,elapsed_years,borrow_rate,lend_rate)
            funding_pnl+=move["interest"]
            market_pnl+=move["mark_pnl"]
            spot_pnl+=move["spot_pnl"]
            theta_pnl+=move["theta_pnl"]
        else:
            desk.mark_market(req.spot)
            marked=desk.snapshot()
            change=marked["pnl"]-prior["pnl"]
            market_pnl+=change
            spot_pnl+=change
        quote=quote_for(desk,policy,half_spread,inventory_skew,delta_skew)
        price=quote["ask"] if req.side=="BUY" else quote["bid"]
        acceptable=(price<=quote["fair"]+req.willingness
                    if req.side=="BUY"
                    else price>=quote["fair"]-req.willingness)
        status="PRICE"
        if not acceptable:
            declined_price+=1
        else:
            from copy import deepcopy
            trial=deepcopy(desk)
            try:
                trial.client_trade(req.side,req.quantity,price)
            except ValueError:
                declined_risk+=1
                status="RISK"
            else:
                client_snapshot=trial.snapshot()
                market=synthetic_market(trial,half_spread=hedge_half_spread,
                                        depth=hedge_depth)
                outcome=optimize(trial,limits=limits,market=market)
                if outcome["status"]=="blocked":
                    declined_risk+=1
                    status="RISK"
                else:
                    proposal=outcome["proposal"]
                    if any(q for _,q in proposal["trades"]):
                        trial.approve_hedge_with_market(proposal,market)
                        hedges+=1
                    client_edge+=client_snapshot["pnl"]-desk.snapshot()["pnl"]
                    hedge_drag+=client_snapshot["pnl"]-trial.snapshot()["pnl"]
                    desk=trial
                    accepted+=1
                    status="FILLED"
        final=desk.snapshot()
        if abs(final["pnl"]-(final["cash"]+final["mtm"]))>1e-7:
            raise ArithmeticError("Cash/MTM mismatch")
        rows.append({"event":i,"status":status,"spot":req.spot,
                     "side":req.side,"bid":quote["bid"],"ask":quote["ask"],
                     "pnl":final["pnl"],"risk":final["risk"]})
    final=desk.snapshot()
    if (abs(market_pnl-spot_pnl-theta_pnl)>1e-7 or
        abs(final["pnl"]-(spot_pnl+theta_pnl+funding_pnl+
                          client_edge-hedge_drag))>1e-7):
        raise ArithmeticError("P&L attribution mismatch")
    return {"policy":policy,"pnl":final["pnl"],"accepted":accepted,
            "price_declines":declined_price,"risk_declines":declined_risk,
            "hedges":hedges,"client_edge":client_edge,"market_pnl":market_pnl,
            "hedge_drag":hedge_drag,"funding_pnl":funding_pnl,
            "spot_pnl":spot_pnl,"theta_pnl":theta_pnl,
            "final":final,"rows":tuple(rows)}


def compare(n_scenarios=20,n_events=60,seed=2026):
    if isinstance(n_scenarios,bool) or not isinstance(n_scenarios,int) or n_scenarios<2:
        raise ValueError("Need at least two scenarios")
    policies=("fixed","inventory","inventory_risk")
    results={p:[] for p in policies}
    for i in range(n_scenarios):
        flow=requests(seed=seed+i,n=n_events)
        for p in policies:
            results[p].append(simulate(flow,p))
    return {p:{"mean_pnl":mean(x["pnl"] for x in runs),
               "std_pnl":stdev(x["pnl"] for x in runs),
               "mean_fills":mean(x["accepted"] for x in runs),
               "mean_hedges":mean(x["hedges"] for x in runs),
               "mean_price_declines":mean(x["price_declines"] for x in runs),
               "mean_risk_declines":mean(x["risk_declines"] for x in runs),
               "runs":tuple(runs)} for p,runs in results.items()}


def demo():
    results=compare()
    print("\n"+"="*91)
    print("ETP DESK | PAIRED CLIENT FLOW MONTE CARLO | SYNTHETIC RESERVATION PRICES")
    print("="*91)
    print(f"{'Policy':<19}{'Mean P&L':>13}{'Std P&L':>13}{'Avg fills':>13}"
          f"{'Avg hedges':>13}{'Price reject':>14}{'Risk reject':>14}")
    for p,r in results.items():
        print(f"{p:<19}{r['mean_pnl']:>13.2f}{r['std_pnl']:>13.2f}"
              f"{r['mean_fills']:>13.2f}{r['mean_hedges']:>13.2f}"
              f"{r['mean_price_declines']:>14.2f}{r['mean_risk_declines']:>14.2f}")
    print("20 paired paths x 60 latent requests; fixed IV/maturity; no calibrated demand.")
    print("Acceptance uses deterministic reservation prices, not real customer behaviour.")
    print("="*91+"\n")


if __name__=="__main__":
    demo()
