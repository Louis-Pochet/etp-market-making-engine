"""Single-underlying simulated desk workflow: blotter -> risk -> approval -> fills -> P&L.

Run: uv run python -m src.Desk.Trading_Desk
No external execution, real quotes, funding or market connectivity.
"""
from dataclasses import dataclass, replace
from math import exp, log, sqrt, isfinite
from scipy.stats import norm
from src.Risk.Desk_Hedge_Monitor import Instrument, exposures, propose_hedge


def theoretical_price(inst):
    """Black-Scholes price per traded contract; stock at spot."""
    if inst.kind == "stock":
        return inst.spot * inst.multiplier
    s,k,t,v,r,q=inst.spot,inst.strike,inst.maturity,inst.volatility,inst.rate,inst.dividend
    d1=(log(s/k)+(r-q+0.5*v*v)*t)/(v*sqrt(t))
    d2=d1-v*sqrt(t)
    if inst.kind=="call":
        price=s*exp(-q*t)*norm.cdf(d1)-k*exp(-r*t)*norm.cdf(d2)
    else:
        price=k*exp(-r*t)*norm.cdf(-d2)-s*exp(-q*t)*norm.cdf(-d1)
    return price*inst.multiplier


@dataclass(frozen=True)
class Fill:
    kind: str
    symbol: str
    quantity: int  # signed desk quantity: positive buy, negative sell
    price: float
    fee: float


class TradingDesk:
    """Simulation of client order booking and manual hedge approval.

    A hedge proposal never changes positions. approve_hedge executes only a
    proposal matching the current inventory revision; stale proposals fail.
    Cash accounting: cash -= signed_quantity * execution_price + fee.
    """

    def __init__(self, client_instrument, hedge_options, stock,
                 risk_limits=(100.0,5.0,100.0), max_client_inventory=100000):
        if len(hedge_options)!=2:
            raise ValueError("Exactly two hedge options required")
        instruments=(client_instrument,*hedge_options,stock)
        if len({x.symbol for x in instruments})!=4:
            raise ValueError("Instrument symbols must be unique")
        if any(x.spot!=stock.spot for x in instruments):
            raise ValueError("All instruments must share the same underlying spot")
        if not isinstance(max_client_inventory,int) or isinstance(max_client_inventory,bool) or max_client_inventory<0:
            raise ValueError("Invalid client inventory limit")
        self.instruments={x.symbol:x for x in instruments}
        self.client=client_instrument.symbol
        self.options=tuple(x.symbol for x in hedge_options)
        self.stock=stock.symbol
        self.risk_limits=risk_limits
        self.max_client_inventory=max_client_inventory
        self.positions={symbol:0 for symbol in self.instruments}
        self.cash=0.0
        self.total_fees=0.0
        self.blotter=[]
        self.revision=0

    def _book(self,kind,symbol,quantity,price,fee):
        if isinstance(quantity,bool) or not isinstance(quantity,int) or quantity==0:
            raise ValueError("Quantity must be a nonzero signed integer")
        if not isfinite(price) or price<0 or not isfinite(fee) or fee<0:
            raise ValueError("Invalid fill price or fee")
        self.positions[symbol]+=quantity
        self.cash-=quantity*price+fee
        self.total_fees+=fee
        self.blotter.append(Fill(kind,symbol,quantity,price,fee))
        self.revision+=1

    def client_trade(self,side,quantity,price):
        """side is the CLIENT side; BUY means desk sells at ask."""
        if side not in ("BUY","SELL"):
            raise ValueError("Client side must be BUY or SELL")
        if isinstance(quantity,bool) or not isinstance(quantity,int) or quantity<=0:
            raise ValueError("Client quantity must be positive integer")
        desk_quantity=-quantity if side=="BUY" else quantity
        if abs(self.positions[self.client]+desk_quantity)>self.max_client_inventory:
            raise ValueError("Client inventory limit exceeded")
        self._book("CLIENT_"+side,self.client,desk_quantity,price,0.0)
        return self.snapshot()

    def mark_market(self,spot,elapsed_years=0.0):
        """Revalue all instruments at a new spot and reduced time to expiry.

        Requires strictly positive remaining option maturity. Revaluation
        invalidates outstanding hedge proposals, but does not book cash/fills.
        """
        if not isfinite(spot) or spot<=0:
            raise ValueError("Invalid spot")
        if not isfinite(elapsed_years) or elapsed_years<0:
            raise ValueError("Invalid elapsed time")
        if any(inst.kind!="stock" and inst.maturity<=elapsed_years
               for inst in self.instruments.values()):
            raise ValueError("Maturity reached: expiry settlement not implemented")
        self.instruments={sym:replace(inst,spot=spot,
                          maturity=inst.maturity-elapsed_years if inst.kind!="stock"
                          else inst.maturity)
                          for sym,inst in self.instruments.items()}
        self.revision+=1
        return self.snapshot()

    def risk(self):
        return exposures([(inst,self.positions[sym]) for sym,inst in self.instruments.items()])

    def snapshot(self):
        mtm=sum(self.positions[sym]*theoretical_price(inst)
                for sym,inst in self.instruments.items())
        return {"revision":self.revision,"positions":dict(self.positions),
                "cash":self.cash,"mtm":mtm,"pnl":self.cash+mtm,
                "fees":self.total_fees,"risk":self.risk(),
                "fills":len(self.blotter)}

    def propose(self,**kwargs):
        positions=[(inst,self.positions[sym]) for sym,inst in self.instruments.items()]
        result=propose_hedge(positions,
            tuple(self.instruments[s] for s in self.options),
            self.instruments[self.stock],limits=self.risk_limits,**kwargs)
        return {"revision":self.revision,**result}

    def _validate_hedge_limits(self,proposal,residual):
        """Enforce desk limits and the proposal's potentially tighter limits.

        Executions that cannot restore an already-breached book must be handled
        by a separate explicitly authorized risk-reduction workflow.
        """
        limits=proposal.get("limits",self.risk_limits)
        if (len(limits)!=3 or len(self.risk_limits)!=3 or
            any(not isfinite(x) or x<=0 for x in (*limits,*self.risk_limits))):
            raise ValueError("Invalid hedge risk limits")
        if any(abs(x)>min(a,b)+1e-8
               for x,a,b in zip(residual,limits,self.risk_limits)):
            raise ValueError("Hedge proposal exceeds risk limits")

    def approve_hedge(self,proposal,option_fee=1.0,stock_fee_per_share=0.02):
        """Explicit approval; all-or-nothing validation before booking fills."""
        if proposal["revision"]!=self.revision:
            raise ValueError("Stale hedge proposal: recalculate risk")
        if any(not isfinite(x) or x<0 for x in (option_fee,stock_fee_per_share)):
            raise ValueError("Invalid execution costs")
        expected=(self.options[0],self.options[1],self.stock)
        trades=proposal["trades"]
        if len(trades)!=3 or tuple(sym for sym,_ in trades)!=expected:
            raise ValueError("Hedge instrument mismatch")
        if any(isinstance(q,bool) or not isinstance(q,int) for _,q in trades):
            raise ValueError("Hedge lots must be integer")
        # Guard against edited/tampered proposals: independently recompute
        # exact residual risk from current book and requested quantities.
        candidate=dict(self.positions)
        for sym,qty in trades:
            candidate[sym]+=qty
        residual=exposures([(inst,candidate[sym]) for sym,inst in self.instruments.items()])
        if any(abs(x-y)>1e-8 for x,y in zip(residual,proposal["after"])):
            raise ValueError("Hedge proposal residual mismatch")
        self._validate_hedge_limits(proposal,residual)
        for sym,qty in trades:
            if qty:
                inst=self.instruments[sym]
                fee=abs(qty)*(stock_fee_per_share if sym==self.stock else option_fee)
                self._book("HEDGE",sym,qty,theoretical_price(inst),fee)
        return self.snapshot()

    def approve_hedge_with_market(self,proposal,market,option_fee=1.0,
                                  stock_fee_per_share=0.02):
        """Approve and simulate complete fills at executable synthetic quotes.

        Preflight every leg before changing cash or positions. No partial fills.
        """
        from src.Desk.Execution_Liquidity import preflight
        if proposal["revision"]!=self.revision:
            raise ValueError("Stale hedge proposal: recalculate risk")
        if any(not isfinite(x) or x<0 for x in (option_fee,stock_fee_per_share)):
            raise ValueError("Invalid execution costs")
        trades=proposal["trades"]
        if len(trades)!=3 or tuple(sym for sym,_ in trades)!=(*self.options,self.stock):
            raise ValueError("Hedge instrument mismatch")
        if any(isinstance(q,bool) or not isinstance(q,int) for _,q in trades):
            raise ValueError("Hedge lots must be integer")
        candidate=dict(self.positions)
        for sym,qty in trades:
            candidate[sym]+=qty
        residual=exposures([(inst,candidate[sym]) for sym,inst in self.instruments.items()])
        if any(abs(x-y)>1e-8 for x,y in zip(residual,proposal["after"])):
            raise ValueError("Hedge proposal residual mismatch")
        self._validate_hedge_limits(proposal,residual)
        fees={sym:(stock_fee_per_share if sym==self.stock else option_fee)
              for sym in (*self.options,self.stock)}
        fills=preflight(trades,market,fees)
        for symbol,quantity,price,fee in fills:
            self._book("HEDGE_MARKET",symbol,quantity,price,fee)
        return self.snapshot()

    def reject_hedge(self,proposal):
        """No execution; return the unchanged snapshot."""
        if proposal["revision"]!=self.revision:
            raise ValueError("Stale hedge proposal")
        return self.snapshot()


def demo():
    s=100.0
    warrant=Instrument("CLIENT_CALL_105","call",s,105,0.5,0.32,multiplier=0.1)
    atm=Instrument("HEDGE_CALL_100_6M","call",s,100,0.5,0.32,multiplier=100)
    otm=Instrument("HEDGE_CALL_110_3M","call",s,110,0.25,0.32,multiplier=100)
    stock=Instrument("UNDERLYING_STOCK","stock",s)
    desk=TradingDesk(warrant,(atm,otm),stock)
    fair=theoretical_price(warrant)
    before=desk.client_trade("BUY",5000,fair+0.02)
    proposal=desk.propose()
    after=desk.approve_hedge(proposal)
    print("\n"+"="*72)
    print("ETP TRADING DESK | CLIENT TRADE -> RISK -> HEDGE -> P&L")
    print("="*72)
    print(f"Client BUY 5,000 warrants @ {fair+0.02:.4f} | fair {fair:.4f}")
    print(f"Before hedge: risk {tuple(round(x,3) for x in before['risk'])} | P&L {before['pnl']:.2f}")
    print("Hedge proposal (explicitly approved in this demo):")
    for sym,qty in proposal["trades"]:
        print(f"  {sym:<30} {qty:+d}")
    print(f"After hedge:  risk {tuple(round(x,3) for x in after['risk'])} | P&L {after['pnl']:.2f}")
    print(f"Cash {after['cash']:.2f} | MTM {after['mtm']:.2f} | Fees {after['fees']:.2f}")
    print(f"Blotter: {after['fills']} fills | Limits respected: {proposal['within_limits']}")
    print("SIMULATION ONLY: fills at theoretical prices, no real market liquidity.")
    print("="*72+"\n")


if __name__=="__main__":
    from src.Desk.Execution_Comparison import demo as execution_comparison_demo
    execution_comparison_demo()
