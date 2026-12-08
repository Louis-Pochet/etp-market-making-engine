"""Synthetic executable hedge quotes with depth, spread, impact and atomic preflight.

Prices are PER CONTRACT, including option multipliers. No real market data.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Liquidity:
    bid: float
    ask: float
    bid_size: int
    ask_size: int
    impact_bps_per_unit: float = 0.0

    def __post_init__(self):
        if not all(isfinite(x) for x in (self.bid,self.ask,self.impact_bps_per_unit)):
            raise ValueError("Nonfinite market quote")
        if self.bid<0 or self.ask<self.bid or self.impact_bps_per_unit<0:
            raise ValueError("Invalid bid/ask/impact")
        if any(isinstance(x,bool) or not isinstance(x,int) or x<0
               for x in (self.bid_size,self.ask_size)):
            raise ValueError("Invalid available size")


def preflight(trades, market, fees=None):
    """Price complete hedge before execution; reject all if any leg lacks depth.

    Positive desk quantity buys at ask; negative sells at bid.
    Impact model: adverse price adjustment proportional to abs(quantity)-1.
    Fees: mapping symbol -> nonnegative fixed fee PER UNIT.
    Returns immutable fill tuples (symbol, quantity, execution_price, fee).
    """
    fees={} if fees is None else fees
    fills=[]
    seen=set()
    for symbol,quantity in trades:
        if symbol in seen:
            raise ValueError("Duplicate hedge leg")
        seen.add(symbol)
        if isinstance(quantity,bool) or not isinstance(quantity,int):
            raise ValueError("Noninteger hedge quantity")
        if quantity==0:
            continue
        if symbol not in market:
            raise ValueError(f"Missing market quote: {symbol}")
        q=market[symbol]
        if not isinstance(q,Liquidity):
            raise ValueError("Invalid quote type")
        available=q.ask_size if quantity>0 else q.bid_size
        if abs(quantity)>available:
            raise ValueError(f"Insufficient liquidity: {symbol}")
        fee_rate=fees.get(symbol,0.0)
        if not isfinite(fee_rate) or fee_rate<0:
            raise ValueError("Invalid execution fee")
        side_price=q.ask if quantity>0 else q.bid
        adverse=side_price*q.impact_bps_per_unit*(abs(quantity)-1)/10000
        price=side_price+adverse if quantity>0 else side_price-adverse
        if price<0:
            raise ValueError("Impact exceeds executable bid")
        fills.append((symbol,quantity,price,abs(quantity)*fee_rate))
    return tuple(fills)
