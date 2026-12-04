"""Paired Monte Carlo: Turbo knock-out hedging P&L with bridge monitoring.

Run: uv run python src/Research/Barrier_Hedging_PnL.py

Assumptions: constant-vol GBM, zero-residual Turbo Long, fixed desk inventory,
intrinsic-value entry price, no funding, no client flow. Continuous KO detection
is sampled with Brownian bridges, but hedge execution occurs at the NEXT
observation endpoint (not at the unknown barrier hitting time).
"""
import math
import numpy as np


def simulate_barrier_hedging(
    spot=100.0, barrier=95.0, financing=90.0, ratio=10.0,
    desk_quantity=1000, volatility=0.35, drift=0.03,
    horizon=1 / 12, steps=24, n_paths=20000,
    hedge_cost_bps=5.0, seed=42,
):
    """Return paired pathwise P&Ls and accounting checks for two monitoring rules.

    The same GBM endpoints and independent bridge uniforms are used in both
    strategies. Each strategy begins with desk quantity Q Turbos and an exact
    delta hedge -Q/ratio shares, then closes the hedge on KO. If not knocked
    out, remaining Turbo and hedge inventory is marked at horizon.
    """
    scalars=(spot,barrier,financing,ratio,volatility,horizon,hedge_cost_bps,drift)
    if not all(math.isfinite(x) for x in scalars):
        raise ValueError("Model parameters must be finite")
    if not (spot > barrier > 0 and financing >= 0 and ratio > 0
            and volatility > 0 and horizon > 0 and hedge_cost_bps >= 0):
        raise ValueError("Invalid spot, barrier, financing, ratio or costs")
    if isinstance(desk_quantity,bool) or not isinstance(desk_quantity,int):
        raise ValueError("desk_quantity must be an integer")
    if isinstance(steps,bool) or not isinstance(steps,int) or steps < 1:
        raise ValueError("steps must be a positive integer")
    if isinstance(n_paths,bool) or not isinstance(n_paths,int) or n_paths < 2:
        raise ValueError("n_paths must be an integer >= 2")

    rng=np.random.default_rng(seed)
    dt=horizon/steps
    # Allocate only current and previous spots, not a full path matrix.
    s=np.full(n_paths,float(spot))
    log_barrier=math.log(barrier)
    initial_price=max(spot-financing,0.0)/ratio
    initial_hedge=-desk_quantity/ratio
    initial_hedge_cost=abs(initial_hedge)*spot*hedge_cost_bps/10000

    states={}
    for rule in ("discrete","bridge"):
        states[rule]={
            "alive":np.ones(n_paths,dtype=bool),
            "stock":np.full(n_paths,initial_hedge),
            "cash":np.full(n_paths,-desk_quantity*initial_price-initial_hedge*spot-initial_hedge_cost),
            "ko_count":np.zeros(n_paths,dtype=int),
            "unwind_cost":np.zeros(n_paths),
            "unwind_turnover":np.zeros(n_paths),
        }

    for _ in range(steps):
        previous=s.copy()
        z=rng.standard_normal(n_paths)
        s=previous*np.exp((drift-0.5*volatility**2)*dt
                          +volatility*math.sqrt(dt)*z)
        u=rng.random(n_paths)
        endpoint_hit=s<=barrier
        a=np.maximum(np.log(previous)-log_barrier,0.0)
        b=np.maximum(np.log(s)-log_barrier,0.0)
        bridge_probability=np.where(endpoint_hit,1.0,
                                   np.exp(-2*a*b/(volatility**2*dt)))
        for rule,state in states.items():
            detected=endpoint_hit if rule=="discrete" else (u<bridge_probability)
            new_ko=state["alive"] & detected
            state["ko_count"]+=new_ko.astype(int)
            shares_to_buy=-state["stock"][new_ko]
            execution_spot=s[new_ko]
            turnover=np.abs(shares_to_buy)*execution_spot
            cost=turnover*hedge_cost_bps/10000
            state["cash"][new_ko]-=shares_to_buy*execution_spot+cost
            state["stock"][new_ko]=0.0
            state["unwind_cost"][new_ko]+=cost
            state["unwind_turnover"][new_ko]+=turnover
            state["alive"][new_ko]=False

    results={}
    for rule,state in states.items():
        final_turbo=np.where(state["alive"],max(0.0,1.0),0.0)
        # Vector-valued intrinsic terminal valuation for surviving contracts.
        final_turbo=np.where(state["alive"],
                             np.maximum(s-financing,0.0)/ratio,0.0)
        product_value=desk_quantity*final_turbo
        hedge_value=state["stock"]*s
        pnl=state["cash"]+product_value+hedge_value
        results[rule]={
            "pnl":pnl,
            "ko":~state["alive"],
            "ko_count":state["ko_count"],
            "cash":state["cash"],
            "product_value":product_value,
            "hedge_value":hedge_value,
            "unwind_cost":state["unwind_cost"],
            "unwind_turnover":state["unwind_turnover"],
            "initial_hedge_cost":initial_hedge_cost,
        }
    results["spot_final"]=s
    results["pnl_difference"]=results["bridge"]["pnl"]-results["discrete"]["pnl"]
    return results


def _estimate(x):
    x=np.asarray(x,dtype=float)
    mean=float(x.mean())
    se=float(x.std(ddof=1)/math.sqrt(x.size))
    return mean,(mean-1.96*se,mean+1.96*se)


def main():
    r=simulate_barrier_hedging()
    print("\n"+"="*88)
    print("ETP RESEARCH | PAIRED BARRIER HEDGING P&L".center(88))
    print("="*88)
    print("S0=100 | barrier=95 | financing=90 | Q=+1000 | ratio=10 | vol=35%")
    print("1 month | 24 observation intervals | 20,000 paths | 5 bps hedge costs")
    print("-"*88)
    for rule in ("discrete","bridge"):
        x=r[rule]
        ko,ko_ci=_estimate(x["ko"].astype(float))
        pnl,pnl_ci=_estimate(x["pnl"])
        cost,_=_estimate(x["unwind_cost"])
        print(f"{rule.upper():>10} | KO {ko:>7.2%} | mean P&L {pnl:>+10.2f} USD "
              f"| CI95 [{pnl_ci[0]:+.2f}, {pnl_ci[1]:+.2f}] | mean unwind cost {cost:.2f}")
    diff,ci=_estimate(r["pnl_difference"])
    print("-"*88)
    print(f"Paired bridge minus discrete mean P&L: {diff:+.2f} USD")
    print(f"Paired 95% CI: [{ci[0]:+.2f}, {ci[1]:+.2f}] USD")
    print("Bridge detects continuous crossings, but execution is delayed to endpoint.")
    print("This comparison is model sensitivity, NOT a claim of executable trading alpha.")
    print("="*88+"\n")


if __name__=="__main__":
    main()
