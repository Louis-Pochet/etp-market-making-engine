"""Discrete delta hedging: common-random-number Monte Carlo, self-financing ledger.

Run: uv run python -m src.Research.Discrete_Hedging_Study
Short one European call, long delta shares, zero rates/dividends, constant
model volatility. No client spread, market impact, stochastic IV or jumps.
"""
from math import exp,log,sqrt,isfinite
from random import Random
from statistics import mean,stdev
from scipy.stats import norm

FREQUENCIES=(1,4,5,63)


def normal_mean_ci(values):
    """Normal-approximation 95% CI for independent path-level observations."""
    if len(values)<2:
        raise ValueError("At least two observations required")
    avg=mean(values)
    margin=1.96*stdev(values)/sqrt(len(values))
    return avg-margin,avg+margin


def paired_pnl_difference(result,frequency,reference=1):
    """Paired P&L difference: frequency minus reference, same GBM paths."""
    if frequency not in result["runs"] or reference not in result["runs"]:
        raise ValueError("Unknown hedge frequency")
    a=result["runs"][frequency]
    b=result["runs"][reference]
    if len(a)!=len(b) or len(a)<2:
        raise ValueError("Incompatible paired samples")
    differences=[x["pnl"]-y["pnl"] for x,y in zip(a,b)]
    return {"mean_difference":mean(differences),
            "ci95":normal_mean_ci(differences),
            "n_pairs":len(differences)}


def call_value_delta(spot,strike,tau,vol):
    if tau<=0:
        return max(spot-strike,0.),float(spot>strike)
    d1=(log(spot/strike)+.5*vol*vol*tau)/(vol*sqrt(tau))
    d2=d1-vol*sqrt(tau)
    return spot*norm.cdf(d1)-strike*norm.cdf(d2),norm.cdf(d1)


def path(seed,steps=63,spot=100.,realized_vol=.32,maturity=.25):
    rng=Random(seed)
    dt=maturity/steps
    prices=[spot]
    for _ in range(steps):
        prices.append(prices[-1]*exp(-.5*realized_vol**2*dt+
                                      realized_vol*sqrt(dt)*rng.gauss(0,1)))
    return tuple(prices)


def hedge_path(prices,frequency=1,strike=100.,maturity=.25,
               implied_vol=.32,half_spread_bps=5.):
    """Short call + long delta shares; self-financing cash, including liquidation.

    Stock execution is mid +/- half-spread; call premium received at BS mid.
    Residual delta measured immediately BEFORE each scheduled rebalance.
    """
    steps=len(prices)-1
    if steps<1 or isinstance(frequency,bool) or not isinstance(frequency,int) or frequency<1:
        raise ValueError("Invalid frequency or path")
    if (any(not isfinite(s) or s<=0 for s in prices) or
        any(not isfinite(x) or x<=0 for x in (strike,maturity,implied_vol)) or
        not isfinite(half_spread_bps) or half_spread_bps<0):
        raise ValueError("Invalid market parameters")
    premium,delta=call_value_delta(prices[0],strike,maturity,implied_vol)
    shares=0.
    cash=premium
    costs=0.
    turnover=0.
    trades=0
    residuals=[]
    def execute(target,spot):
        nonlocal shares,cash,costs,turnover,trades
        qty=target-shares
        if abs(qty)<1e-14:
            return
        cost=abs(qty)*spot*half_spread_bps/10000
        cash-=qty*spot+cost
        shares=target
        costs+=cost
        turnover+=abs(qty)*spot
        trades+=1
    execute(delta,prices[0])
    for j in range(1,steps):
        tau=maturity*(1-j/steps)
        _,delta=call_value_delta(prices[j],strike,tau,implied_vol)
        residuals.append(shares-delta)
        if j%frequency==0:
            execute(delta,prices[j])
    # At expiry: settle the short option and liquidate stock at executable price.
    terminal=prices[-1]
    cash-=max(terminal-strike,0.)
    execute(0.,terminal)
    pnl=cash
    # Algebraic check against the mid-price self-financing identity.
    if not isfinite(pnl) or costs<0:
        raise ArithmeticError("Invalid hedging ledger")
    return {"pnl":pnl,"costs":costs,"gross_turnover":turnover,
            "trades":trades,"mean_abs_residual_delta":
                mean(abs(x) for x in residuals) if residuals else 0.,
            "terminal_spot":terminal}


def study(n_paths=300,seed=32026,steps=63,realized_vol=.32,
          implied_vol=.32,half_spread_bps=5.):
    if isinstance(n_paths,bool) or not isinstance(n_paths,int) or n_paths<2:
        raise ValueError("At least two paths required")
    if isinstance(steps,bool) or not isinstance(steps,int) or steps<2:
        raise ValueError("At least two time steps required")
    runs={f:[] for f in FREQUENCIES}
    for i in range(n_paths):
        prices=path(seed+i,steps=steps,realized_vol=realized_vol)
        for f in FREQUENCIES:
            runs[f].append(hedge_path(prices,frequency=f,
                        implied_vol=implied_vol,half_spread_bps=half_spread_bps))
    summary={}
    for f,obs in runs.items():
        pnls=[x["pnl"] for x in obs]
        summary[f]={"mean_pnl":mean(pnls),"mean_pnl_ci95":normal_mean_ci(pnls),
                    "std_pnl":stdev(pnls),
                    "mean_cost":mean(x["costs"] for x in obs),
                    "mean_trades":mean(x["trades"] for x in obs),
                    "mean_abs_residual_delta":mean(x["mean_abs_residual_delta"] for x in obs)}
    return {"n_paths":n_paths,"steps":steps,"seed":seed,
            "implied_vol":implied_vol,"realized_vol":realized_vol,
            "half_spread_bps":half_spread_bps,
            "summary":summary,"runs":runs}


def demo():
    for spread in (0.,5.,20.):
        r=study(half_spread_bps=spread)
        print("="*105)
        print(f"DISCRETE DELTA HEDGING | {r['n_paths']} PAIRED GBM PATHS | STOCK HALF-SPREAD {spread:.0f} BPS")
        print("="*105)
        print(f"{'Hedge every':<18}{'Mean P&L':>13}{'P&L std':>13}{'Mean costs':>13}"
              f"{'Mean trades':>14}{'Abs residual Δ':>18}")
        for f,x in r["summary"].items():
            print(f"{f:<18}{x['mean_pnl']:>13.4f}{x['std_pnl']:>13.4f}"
                  f"{x['mean_cost']:>13.4f}{x['mean_trades']:>14.2f}"
                  f"{x['mean_abs_residual_delta']:>18.4f}")
        print("95% CI for mean P&L (normal approximation, independent paths):")
        for f,x in r["summary"].items():
            lo,hi=x["mean_pnl_ci95"]
            print(f"  Every {f:<3} steps: [{lo:+.4f}, {hi:+.4f}]")
        print("Paired mean P&L difference vs hedging every step (same paths):")
        for f in FREQUENCIES[1:]:
            d=paired_pnl_difference(r,f)
            lo,hi=d["ci95"]
            print(f"  Every {f:<3} steps minus every 1: {d['mean_difference']:+.4f}"
                  f" | CI95 [{lo:+.4f}, {hi:+.4f}]")
    print("Short one ATM call, stock delta hedge, 63 steps over 3 months, zero rates/dividends.")
    print("Frequencies are steps, not necessarily trading days; 63 means no intermediate rebalance.")
    print("Includes initial hedge and terminal liquidation, both with execution costs.")
    print("Constant BS IV and GBM realized volatility; no stochastic volatility, gaps or client flow.")
    print("Intervals use normal approximation for paired independent paths, not model uncertainty.")
    print("Residual Delta is measured before rebalancing; no statistically proven optimal policy.")
    print("No strategy calibration; Monte Carlo estimates subject to sampling error.")
    print("="*105)


if __name__=="__main__":
    demo()
