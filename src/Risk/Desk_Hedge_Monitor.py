"""Desk-style pre-trade risk and executable hedge proposal (SIMULATION).

Run: uv run python src/Risk/Desk_Hedge_Monitor.py
Units: delta in underlying shares, gamma in shares per 1 spot unit,
vega in currency per ONE percentage-point change in implied volatility.
All positions are desk-signed; no real orders or market data are sent.
"""
from dataclasses import dataclass
from math import exp, isfinite, log, sqrt
from scipy.stats import norm


@dataclass(frozen=True)
class Instrument:
    symbol: str
    kind: str  # call, put, stock
    spot: float
    strike: float = 0.0
    maturity: float = 0.0
    volatility: float = 0.0
    rate: float = 0.0
    dividend: float = 0.0
    multiplier: float = 1.0

    def __post_init__(self):
        if self.kind not in ("call", "put", "stock"):
            raise ValueError("Unsupported instrument")
        if not all(isfinite(x) for x in (
            self.spot,self.strike,self.maturity,self.volatility,
            self.rate,self.dividend,self.multiplier)):
            raise ValueError("Nonfinite instrument parameter")
        if self.spot <= 0 or self.multiplier <= 0:
            raise ValueError("Spot and multiplier must be positive")
        if self.kind != "stock" and (
            self.strike <= 0 or self.maturity <= 0 or self.volatility <= 0
        ):
            raise ValueError("Option requires positive strike, maturity, vol")

    def risk(self):
        """Return (delta, gamma, vega_per_1vol_point), per traded contract."""
        if self.kind == "stock":
            return (self.multiplier, 0.0, 0.0)
        s,k,t,v,r,q=self.spot,self.strike,self.maturity,self.volatility,self.rate,self.dividend
        d1=(log(s/k)+(r-q+0.5*v*v)*t)/(v*sqrt(t))
        disc=exp(-q*t)
        delta=disc*(norm.cdf(d1) if self.kind=="call" else norm.cdf(d1)-1)
        gamma=disc*norm.pdf(d1)/(s*v*sqrt(t))
        vega=s*disc*norm.pdf(d1)*sqrt(t)*0.01
        return tuple(self.multiplier*x for x in (delta,gamma,vega))


def exposures(positions):
    """positions: iterable of (Instrument, signed desk quantity)."""
    total=[0.0,0.0,0.0]
    for inst,qty in positions:
        if not isfinite(qty):
            raise ValueError("Nonfinite quantity")
        for i,r in enumerate(inst.risk()):
            total[i]+=qty*r
    return tuple(total)


def propose_hedge(positions, option_hedges, stock, limits=(100.0,5.0,100.0),
                  max_option_lots=15, max_stock_shares=2000,
                  stock_cost=0.02, option_cost=1.0, cost_weight=0.002):
    """Search integer option lots and stock shares, minimizing weighted residual
    risk plus an execution-cost penalty. Supports exactly two option hedges.
    This is a bounded pre-trade decision aid, NOT an order execution engine.
    """
    if len(option_hedges)!=2 or any(x.kind=="stock" for x in option_hedges):
        raise ValueError("Supply two option hedges")
    if stock.kind!="stock" or stock.multiplier!=1:
        raise ValueError("Stock hedge must represent one share")
    if any(x.spot!=stock.spot for x in option_hedges):
        raise ValueError("Hedges must share the same underlying spot")
    if any(x.spot!=stock.spot for x,_ in positions):
        raise ValueError("Positions must share the same underlying spot")
    if any(not isfinite(x) or x<=0 for x in limits):
        raise ValueError("Risk limits must be positive and finite")
    if isinstance(max_option_lots,bool) or not isinstance(max_option_lots,int) or max_option_lots<0:
        raise ValueError("Invalid option lot limit")
    if isinstance(max_stock_shares,bool) or not isinstance(max_stock_shares,int) or max_stock_shares<0:
        raise ValueError("Invalid stock limit")
    if any(not isfinite(x) or x<0 for x in (stock_cost,option_cost,cost_weight)):
        raise ValueError("Invalid costs")
    before=exposures(positions)
    a,b=(x.risk() for x in option_hedges)
    best=None
    for qa in range(-max_option_lots,max_option_lots+1):
        for qb in range(-max_option_lots,max_option_lots+1):
            delta_pre=before[0]+qa*a[0]+qb*b[0]
            # Nearest stock hedge to delta neutrality, subject to position limit.
            qs=max(-max_stock_shares,min(max_stock_shares,round(-delta_pre)))
            after=(delta_pre+qs,
                   before[1]+qa*a[1]+qb*b[1],
                   before[2]+qa*a[2]+qb*b[2])
            cost=abs(qa)*option_cost+abs(qb)*option_cost+abs(qs)*stock_cost
            score=sum((r/l)**2 for r,l in zip(after,limits))+cost_weight*cost
            candidate=(score,cost,abs(qa)+abs(qb),abs(qs),qa,qb,qs,after)
            if best is None or candidate<best:
                best=candidate
    _,cost,_,_,qa,qb,qs,after=best
    return {
        "before":before,"after":after,
        "trades":((option_hedges[0].symbol,qa),
                  (option_hedges[1].symbol,qb),(stock.symbol,qs)),
        "estimated_execution_cost":cost,
        "limits":tuple(limits),
        "within_limits":all(abs(r)<=l for r,l in zip(after,limits)),
        "objective":best[0],
    }


def demo():
    s=100.0
    warrant=Instrument("CLIENT_CALL_105","call",s,105,0.5,0.32,multiplier=0.1)
    call_atm=Instrument("HEDGE_CALL_100_6M","call",s,100,0.5,0.32,multiplier=100)
    call_otm=Instrument("HEDGE_CALL_110_3M","call",s,110,0.25,0.32,multiplier=100)
    stock=Instrument("UNDERLYING_STOCK","stock",s)
    # Client buys 5,000 warrants: desk becomes SHORT 5,000.
    result=propose_hedge([(warrant,-5000)],(call_atm,call_otm),stock)
    print("\n"+"="*78)
    print("ETP DESK | PRE-TRADE RISK & HEDGE PROPOSAL (SIMULATION)".center(78))
    print("="*78)
    print("CLIENT BUY 5,000 CALL WARRANTS | DESK INVENTORY CHANGE -5,000")
    print("Option hedges: 100 shares/contract | underlying spot: 100")
    print("Risk units: delta shares | gamma delta/spot | vega currency/1 vol point")
    print("-"*78)
    print(f"{'Risk':<12}{'Before':>15}{'After':>15}{'Limit':>15}")
    for name,x,y,limit in zip(("Delta","Gamma","Vega"),result["before"],result["after"],result["limits"]):
        print(f"{name:<12}{x:>15.3f}{y:>15.3f}{limit:>15.3f}")
    print("-"*78)
    for symbol,quantity in result["trades"]:
        print(f"  {symbol:<30} {quantity:+d} contracts/shares")
    print(f"Estimated transaction cost: {result['estimated_execution_cost']:.2f} USD")
    print(f"Within configured limits: {result['within_limits']}")
    print("Model: BS constant IV, static Greeks, integer lot search, illustrative costs.")
    print("No live quotes, depth, fills, barrier Greeks, or real order routing.")
    print("="*78+"\n")


if __name__=="__main__":
    demo()
