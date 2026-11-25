import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'Pricing'))


from Black_Scholes import black_scholes, black_scholes_greeks
from Implied_Volatility import implied_volatility


def main():
    # Synthetic European Call example
    underlying = "NVIDIA (synthetic)"
    currency = "USD"

    S = 100.0
    K = 105.0
    T = 1.0
    r = 0.03
    q = 0.0
    market_price = 13.0

    iv = implied_volatility(market_price, S, K, T, r, "call", q)
    fair_value = black_scholes(S, K, T, r, iv, "call", q)
    greeks = black_scholes_greeks(S, K, T, r, iv, "call", q)

    width = 58

    def field(label, value):
        print(f"  {label:<30}{value:>24}")

    def section(title):
        print(f"\n  {title}")
        print("  " + "-" * (width - 4))

    print("\n" + "=" * width)
    print("ETP MARKET MAKING ENGINE".center(width))
    print("OPTION PRICING & RISK REPORT".center(width))
    print("=" * width)

    section("CONTRACT SPECIFICATIONS")
    field("Underlying", underlying)
    field("Option Type", "European Call")
    field("Spot", f"{S:.2f} {currency}")
    field("Strike", f"{K:.2f} {currency}")
    field("Maturity", f"{T:.2f} years")
    field("Risk-free Rate", f"{r:.2%}")
    field("Dividend Yield", f"{q:.2%}")

    section("MARKET & VALUATION")
    field("Observed Option Price", f"{market_price:.4f} {currency}")
    field("Implied Volatility", f"{iv:.4%}")
    field("Model Fair Value", f"{fair_value:.4f} {currency}")
    field("Calibration Residual", f"{fair_value-market_price:+.10f}")

    section("RISK SENSITIVITIES")
    field("Delta", f"{greeks['delta']:.6f}")
    field("Gamma", f"{greeks['gamma']:.6f}")
    field("Vega / +1 vol point", f"{greeks['vega_per_vol_point']:.6f}")
    field("Theta / calendar day", f"{greeks['theta_per_day']:.6f}")
    field("Rho / +1 rate point", f"{greeks['rho_per_rate_point']:.6f}")

    print("\n" + "=" * width)
    print("MODEL: BLACK-SCHOLES-MERTON".center(width))
    print("SYNTHETIC DATA - NOT LIVE MARKET QUOTES".center(width))
    print("=" * width + "\n")


if __name__ == "__main__":
    main()
