
import sys
from pathlib import Path

# Import the existing pricing engine
PRICING_PATH = Path(__file__).resolve().parents[1] / "Pricing"
sys.path.insert(0, str(PRICING_PATH))

from Black_Scholes import black_scholes, black_scholes_greeks


def generate_quote(
    fair_value,
    vega,
    base_spread_bps=50,
    vega_risk_factor=0.02,
):
    """
    Generate a symmetric Bid/Ask quote.

    base_spread_bps: spread in basis points of fair value
    vega_risk_factor: additional spread per unit of
                      vega (per 1 volatility percentage point)
    """

    if fair_value <= 0:
        raise ValueError("Fair value must be positive")
    if base_spread_bps < 0 or vega_risk_factor < 0:
        raise ValueError("Spread parameters must be non-negative")

    base_spread = fair_value * base_spread_bps / 10000
    risk_spread = abs(vega) * vega_risk_factor

    total_spread = base_spread + risk_spread

    bid = fair_value - total_spread / 2
    ask = fair_value + total_spread / 2

    if bid < 0:
        raise ValueError("Negative bid: spread too wide")

    return {
        "bid": bid,
        "ask": ask,
        "mid": fair_value,
        "spread": total_spread,
        "spread_bps": total_spread / fair_value * 10000,
        "base_spread": base_spread,
        "risk_spread": risk_spread,
    }


def main():
    # Synthetic European Call
    S = 100.0
    K = 105.0
    T = 0.75
    r = 0.03
    q = 0.0
    sigma = 0.32

    fair_value = black_scholes(
        S, K, T, r, sigma, "call", q
    )

    greeks = black_scholes_greeks(
        S, K, T, r, sigma, "call", q
    )

    quote = generate_quote(
        fair_value=fair_value,
        vega=greeks["vega_per_vol_point"],
        base_spread_bps=50,
        vega_risk_factor=0.02,
    )

    width = 60

    def field(label, value):
        print(f"  {label:<30}{value:>24}")

    def section(title):
        print(f"\n  {title}")
        print("  " + "-" * 56)

    print("\n" + "=" * width)
    print("ETP MARKET MAKING ENGINE".center(width))
    print("BID / ASK QUOTATION REPORT".center(width))
    print("=" * width)

    section("CONTRACT")
    field("Option Type", "European Call")
    field("Spot", f"{S:.2f} USD")
    field("Strike", f"{K:.2f} USD")
    field("Maturity", f"{T:.2f} years")
    field("Implied Volatility", f"{sigma:.2%}")

    section("MODEL VALUATION")
    field("Black-Scholes Fair Value", f"{fair_value:.4f} USD")
    field("Delta", f"{greeks['delta']:.6f}")
    field("Vega / +1 vol point", f"{greeks['vega_per_vol_point']:.6f}")

    section("MARKET MAKER QUOTATION")
    field("BID", f"{quote['bid']:.4f} USD")
    field("ASK", f"{quote['ask']:.4f} USD")
    field("MID", f"{quote['mid']:.4f} USD")
    field("Bid-Ask Spread", f"{quote['spread']:.4f} USD")
    field("Spread (bps of mid)", f"{quote['spread_bps']:.2f} bps")

    section("SPREAD COMPONENTS")
    field("Base Spread", f"{quote['base_spread']:.4f} USD")
    field("Vega Risk Add-on", f"{quote['risk_spread']:.4f} USD")

    print("\n" + "=" * width)
    print("SIMULATED QUOTES | NOT EXECUTABLE MARKET PRICES".center(width))
    print("=" * width + "\n")


if __name__ == "__main__":
    main()
