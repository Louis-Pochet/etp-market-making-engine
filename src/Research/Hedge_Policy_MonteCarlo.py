"""Paired Monte Carlo comparison of desk hedge policies (synthetic GBM).

Run: uv run python -m src.Research.Hedge_Policy_MonteCarlo
No historical calibration, stochastic volatility, funding, expiry or live fills.
"""
from math import exp,sqrt,isfinite
import numpy as np
from src.Desk.Hedge_Policy_Comparison import run_policy


def gbm_paths(n_paths=40,n_steps=6,spot=100.0,annual_vol=0.32,
              annual_drift=0.0,dt=1/252,seed=2026):
    if (isinstance(n_paths,bool) or not isinstance(n_paths,int) or n_paths<2
        or isinstance(n_steps,bool) or not isinstance(n_steps,int) or n_steps<1):
        raise ValueError("Invalid simulation dimensions")
    if any(not isfinite(x) for x in (spot,annual_vol,annual_drift,dt)):
        raise ValueError("Nonfinite GBM parameter")
    if spot<=0 or annual_vol<0 or dt<=0:
        raise ValueError("Invalid GBM parameter")
    rng=np.random.default_rng(seed)
    z=rng.standard_normal((n_paths,n_steps))
    log_returns=(annual_drift-0.5*annual_vol**2)*dt+annual_vol*sqrt(dt)*z
    paths=np.concatenate((np.full((n_paths,1),spot),
        spot*np.exp(np.cumsum(log_returns,axis=1))),axis=1)
    return paths


def summarize(values):
    a=np.asarray(values,dtype=float)
    if a.ndim!=1 or len(a)<2 or not np.all(np.isfinite(a)):
        raise ValueError("Require finite sample with at least two observations")
    return {"mean":float(a.mean()),"std":float(a.std(ddof=1)),
            "p01":float(np.quantile(a,0.01)),
            "p05":float(np.quantile(a,0.05)),
            "median":float(np.median(a))}


def monte_carlo(n_paths=40,n_steps=6,thresholds=(1,5,10,25),
                annual_vol=0.32,seed=2026,half_spread=0.02,
                impact_bps_per_unit=0.0):
    """Common random paths across policies; report absolute final P&L.

    Repricing currently holds option maturity and IV fixed during paths;
    stochastic paths use GBM increments, but do not accrue funding.
    """
    if not thresholds or any(not isfinite(t) or t<0 for t in thresholds):
        raise ValueError("Invalid thresholds")
    paths=gbm_paths(n_paths=n_paths,n_steps=n_steps,
                    annual_vol=annual_vol,seed=seed)
    outcomes={}
    for style in ("delta_only","multi_greek"):
        for threshold in thresholds:
            pnl=[]; rehedges=[]; fees=[]; friction=[]; delta=[]
            for path in paths:
                r=run_policy(tuple(map(float,path)),style,threshold,
                             half_spread=half_spread,
                             impact_bps_per_unit=impact_bps_per_unit)
                pnl.append(r["final"]["pnl"])
                rehedges.append(r["rehedges"])
                fees.append(r["final"]["fees"])
                # Execution P&L includes spread, impact and fees on hedge fills.
                friction.append(-sum(row["execution_pnl"] for row in r["rows"][1:]))
                delta.append(abs(r["final"]["risk"][0]))
            outcomes[(style,threshold)]={
                "pnl":summarize(pnl),"rehedges":float(np.mean(rehedges)),
                "fees":float(np.mean(fees)),
                "incremental_hedge_execution_cost":float(np.mean(friction)),
                "abs_final_delta":float(np.mean(delta)),
                "path_pnl":tuple(pnl)}
    return {"paths":paths,"outcomes":outcomes,"seed":seed,
            "n_paths":n_paths,"n_steps":n_steps}


def demo():
    data=monte_carlo()
    print("\n"+"="*111)
    print("ETP DESK | PAIRED MONTE CARLO | SYNTHETIC GBM | COMMON RANDOM PATHS")
    print("="*111)
    print(f"Paths {data['n_paths']} | steps {data['n_steps']} | seed {data['seed']} | annual vol 32%")
    print("Same simulated spot paths and client trade for all 8 policies.")
    print("P01/P05 are lower-tail P&L quantiles, NOT calibrated market VaR.")
    print("-"*111)
    print(f"{'Style':<15}{'Threshold':>10}{'Mean P&L':>13}{'Std P&L':>13}{'P05':>13}{'P01':>13}{'Rehedges':>11}{'Fees':>11}")
    for (style,threshold),r in data["outcomes"].items():
        p=r["pnl"]
        print(f"{style:<15}{threshold:>10g}{p['mean']:>13.2f}{p['std']:>13.2f}"
              f"{p['p05']:>13.2f}{p['p01']:>13.2f}{r['rehedges']:>11.2f}{r['fees']:>11.2f}")
    print("-"*111)
    print("Caveats: small illustrative sample; fixed maturity/IV; no funding or client-flow dynamics.")
    print("Optimizer is soft-constrained; executions and quotes are synthetic.")
    print("="*111+"\n")


if __name__=="__main__":
    demo()
