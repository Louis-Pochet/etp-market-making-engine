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
from src.Desk.Partial_Client_Execution import execute_partial


@dataclass(frozen=True)
class Request:
    spot: float
    side: str
    quantity: int
    willingness: float  # client's reservation price relative to BS fair
    execution_uniform: float | None = None  # independent common random number


def requests(seed=2026,n=60,spot=100.,annual_vol=.32,dt=1/252):
    """Generate identical latent client demand for all policies."""
    if isinstance(n,bool) or not isinstance(n,int) or n<1:
        raise ValueError("n must be a positive integer")
    if any(not isfinite(x) or x<=0 for x in (spot,annual_vol,dt)):
        raise ValueError("Invalid GBM parameters")
    rng=Random(seed)
    acceptance_rng=Random(seed+10_000_000)  # preserves historical GBM/order streams
    result=[]
    for _ in range(n):
        spot*=exp(-.5*annual_vol**2*dt+annual_vol*sqrt(dt)*rng.gauss(0,1))
        side="BUY" if rng.random()<.5 else "SELL"
        quantity=rng.choice((250,500,750,1000,1500))
        willingness=rng.uniform(-.015,.055)
        result.append(Request(spot,side,quantity,willingness,acceptance_rng.random()))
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
             elapsed_years=0.0,borrow_rate=.06,lend_rate=.02,
             partial_fills=False,client_lot_size=250,
             max_client_inventory=None,auto_rehedge=False,
             rehedge_delta_trigger=None,rehedge_risk_weight=0.05,
             price_sensitivity=None):
    """Reservation-price acceptance; no forced fills or risk-limit breaches.

    A BUY executes when ask <= fair+willingness; SELL when bid >=
    fair-willingness. Pretrade risk gate searches executable hedge before fill.
    Optional atomic partial fills (off by default); exact P&L reconciliation.
    """
    if not flow:
        raise ValueError("Empty flow")
    if price_sensitivity is not None and (not isfinite(price_sensitivity) or price_sensitivity<0):
        raise ValueError("Invalid price sensitivity")
    if (not isfinite(elapsed_years) or elapsed_years<0 or
        not isfinite(borrow_rate) or not isfinite(lend_rate) or
        lend_rate<0 or borrow_rate<lend_rate):
        raise ValueError("Invalid time/funding parameters")
    # Preflight entire horizon: reject expiry before any simulation begins.
    initial=make_desk()
    if any(inst.kind!="stock" and inst.maturity<=elapsed_years*len(flow)
           for inst in initial.instruments.values()):
        raise ValueError("Simulation horizon reaches option expiry")
    if (rehedge_delta_trigger is not None and
        (not isfinite(rehedge_delta_trigger) or rehedge_delta_trigger<0)):
        raise ValueError("Invalid rehedge Delta trigger")
    if not isfinite(rehedge_risk_weight) or rehedge_risk_weight<0:
        raise ValueError("Invalid rehedge risk weight")
    if not isinstance(auto_rehedge,bool):
        raise ValueError("Invalid auto_rehedge flag")
    if not isinstance(partial_fills,bool):
        raise ValueError('Invalid partial flag')
    if (isinstance(client_lot_size,bool) or not isinstance(client_lot_size,int)
        or client_lot_size<=0):
        raise ValueError('Invalid lot size')
    if max_client_inventory is not None and (
        isinstance(max_client_inventory,bool) or
        not isinstance(max_client_inventory,int) or max_client_inventory<0):
        raise ValueError('Invalid inventory cap')
    desk=make_desk()
    if max_client_inventory is not None:
        desk.max_client_inventory=max_client_inventory
    accepted=0
    partial_count=0
    filled_quantity=0
    requested_quantity=0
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
    rehedge_count=0
    rehedge_blocked=0
    risk_off_events=0
    previous_spot=desk.instruments[desk.client].spot
    for i,req in enumerate(flow,1):
        if (not isfinite(req.spot) or req.spot<=0 or
            req.side not in ("BUY","SELL") or
            isinstance(req.quantity,bool) or not isinstance(req.quantity,int)
            or req.quantity<=0 or not isfinite(req.willingness)):
            raise ValueError("Invalid request")
        requested_quantity+=req.quantity
        prior=desk.snapshot()
        cumulative_before=(spot_pnl,theta_pnl,funding_pnl,client_edge,hedge_drag)
        spot_change=req.spot-previous_spot
        delta_approx=prior["risk"][0]*spot_change
        gamma_approx=.5*prior["risk"][1]*spot_change**2
        delta_before_mark=prior["risk"][0]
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
        pretrade_risk=desk.risk()
        rehedge_status="NOT_NEEDED"
        hard_breach=any(abs(x)>lim+1e-8 for x,lim in zip(pretrade_risk,limits))
        soft_trigger=(rehedge_delta_trigger is not None and
                      abs(pretrade_risk[0])>rehedge_delta_trigger+1e-8)
        if auto_rehedge and (hard_breach or soft_trigger):
            market=synthetic_market(desk,half_spread=hedge_half_spread,depth=hedge_depth)
            # A soft trigger must change the posttrade target, not merely
            # rerun the same hard-limit optimizer.
            target_limits=(min(limits[0],rehedge_delta_trigger),*limits[1:]) if (
                soft_trigger and rehedge_delta_trigger is not None
                and rehedge_delta_trigger>0) else limits
            outcome=optimize(desk,limits=target_limits,market=market,
                             risk_weight=rehedge_risk_weight)
            if outcome["status"]=="blocked" and target_limits!=limits and hard_breach:
                # A stricter target cannot prevent hard-breach remediation.
                outcome=optimize(desk,limits=limits,market=market,
                                 risk_weight=rehedge_risk_weight)
            if outcome["status"]=="blocked":
                rehedge_status="BLOCKED" if hard_breach else "SOFT_BLOCKED"
                rehedge_blocked+=1
            else:
                proposal=outcome["proposal"]
                if any(q for _,q in proposal["trades"]):
                    before_rehedge=desk.snapshot()
                    desk.approve_hedge_with_market(proposal,market)
                    hedge_drag+=before_rehedge["pnl"]-desk.snapshot()["pnl"]
                    hedges+=1
                    rehedge_count+=1
                    rehedge_status="EXECUTED"
                else:
                    rehedge_status="NO_TRADES"
        quote=quote_for(desk,policy,half_spread,inventory_skew,delta_skew)
        price=quote["ask"] if req.side=="BUY" else quote["bid"]
        if price_sensitivity is None:
            acceptable=(price<=quote["fair"]+req.willingness
                        if req.side=="BUY"
                        else price>=quote["fair"]-req.willingness)
        else:
            # Poisson-style price response conditional on a latent client opportunity.
            # The same uniform is reused across competing quote policies.
            u=req.execution_uniform
            if u is None or not isfinite(u) or not 0<=u<1:
                raise ValueError("Intensity model requires a common uniform in [0,1)")
            distance=(price-quote["fair"] if req.side=="BUY"
                      else quote["fair"]-price)
            probability=exp(-price_sensitivity*max(0.,distance))
            acceptable=u<probability
        status="PRICE"
        event_filled=0
        risk_off=(auto_rehedge and any(abs(x)>lim+1e-8
                  for x,lim in zip(desk.risk(),limits)))
        if risk_off:
            # Fail closed: no new client fills while an unresolved breach exists.
            # Market marks and funding continue, preserving existing risk/P&L.
            status="RISK_OFF"
            risk_off_events+=1
            declined_risk+=1
        elif not acceptable:
            declined_price+=1
        elif partial_fills:
            before=desk.snapshot()
            execution=execute_partial(desk,req.side,req.quantity,price,
                limits=limits,hedge_depth=hedge_depth,
                lot_size=client_lot_size,hedge_half_spread=hedge_half_spread)
            event_filled=execution["filled"]
            if event_filled==0:
                declined_risk+=1
                status="RISK"
            else:
                accepted+=1
                partial_count+=int(event_filled<req.quantity)
                filled_quantity+=event_filled
                status=execution["status"]
                signed_qty=-event_filled if req.side=="BUY" else event_filled
                edge=-signed_qty*(price-quote["fair"])
                client_edge+=edge
                hedge_drag+=edge-execution["pnl_change"]
                hedges+=int(desk.snapshot()["fills"]-before["fills"]>1)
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
                    event_filled=req.quantity
                    filled_quantity+=event_filled
                    status="FILLED"
        final=desk.snapshot()
        if abs(final["pnl"]-(final["cash"]+final["mtm"]))>1e-7:
            raise ArithmeticError("Cash/MTM mismatch")
        step_spot=spot_pnl-cumulative_before[0]
        step_theta=theta_pnl-cumulative_before[1]
        step_funding=funding_pnl-cumulative_before[2]
        step_edge=client_edge-cumulative_before[3]
        step_drag=hedge_drag-cumulative_before[4]
        step_pnl=final["pnl"]-prior["pnl"]
        if abs(step_pnl-(step_spot+step_theta+step_funding+step_edge-step_drag))>1e-7:
            raise ArithmeticError("Event P&L attribution mismatch")
        previous_spot=req.spot
        rows.append({"event":i,"status":status,"spot":req.spot,
                     "side":req.side,"requested":req.quantity,
                     "filled":event_filled,"unfilled":req.quantity-event_filled,
                     "bid":quote["bid"],"ask":quote["ask"],
                     "pnl":final["pnl"],"risk":final["risk"],
                     "pretrade_risk":pretrade_risk,
                     "rehedge_status":rehedge_status,
                     "soft_delta_triggered":soft_trigger,
                     "hard_risk_breached_before_hedge":hard_breach,
                     "risk_off":risk_off,
                     "delta_before_mark":delta_before_mark,
                     "spot_change":spot_change,
                     "delta_spot_approx":delta_approx,
                     "delta_gamma_spot_approx":delta_approx+gamma_approx,
                     "spot_approx_residual":step_spot-delta_approx-gamma_approx,
                     "step_funding_pnl":step_funding,
                     "step_client_edge":step_edge,
                     "step_hedge_drag":step_drag,
                     "step_total_pnl":step_pnl,
                     "positions_before_mark":dict(prior["positions"]),
                     "client_inventory":desk.positions[desk.client],
                     "step_spot_pnl":(move["spot_pnl"] if elapsed_years else change),
                     "step_theta_pnl":(move["theta_pnl"] if elapsed_years else 0.0)})
    final=desk.snapshot()
    if (filled_quantity!=sum(row["filled"] for row in rows) or
        requested_quantity!=sum(row["requested"] for row in rows) or
        accepted!=sum(row["filled"]>0 for row in rows)):
        raise ArithmeticError("Client fill reconciliation mismatch")
    if (abs(market_pnl-spot_pnl-theta_pnl)>1e-7 or
        abs(final["pnl"]-(spot_pnl+theta_pnl+funding_pnl+
                          client_edge-hedge_drag))>1e-7):
        raise ArithmeticError("P&L attribution mismatch")
    return {"policy":policy,"pnl":final["pnl"],"accepted":accepted,
            "partial_count":partial_count,"filled_quantity":filled_quantity,
            "requested_quantity":requested_quantity,
            "price_declines":declined_price,"risk_declines":declined_risk,
            "hedges":hedges,"rehedge_count":rehedge_count,
            "rehedge_blocked":rehedge_blocked,
            "risk_off_events":risk_off_events,
            "client_edge":client_edge,"market_pnl":market_pnl,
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
