import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'Pricing'))


import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from Black_Scholes import black_scholes
from Implied_Volatility import implied_volatility


def main():
    # ==========================================
    # 1. MARKET PARAMETERS (SYNTHETIC DATA)
    # ==========================================
    S = 100.0
    T = 1.0
    r = 0.03
    q = 0.0

    strikes = np.array([80, 90, 100, 110, 120])
    market_vols = np.array([0.42, 0.37, 0.32, 0.30, 0.31])

    results = []

    # ==========================================
    # 2. IMPLIED VOLATILITY CALIBRATION
    # ==========================================
    for K, sigma in zip(strikes, market_vols):
        market_price = black_scholes(
            S, K, T, r, sigma, "call", q
        )

        iv = implied_volatility(
            market_price, S, K, T, r, "call", q
        )

        results.append({
            "Strike": K,
            "Option Price": market_price,
            "Implied Volatility": iv,
        })

    df = pd.DataFrame(results)

    # ==========================================
    # 3. VOLATILITY INTERPOLATION
    # ==========================================
    target_strike = 105.0

    interpolated_iv = np.interp(
        target_strike,
        df["Strike"],
        df["Implied Volatility"]
    )

    interpolated_price = black_scholes(
        S, target_strike, T, r,
        interpolated_iv, "call", q
    )

    # ==========================================
    # 4. FORMATTED REPORT
    # ==========================================
    width = 60

    print("\n" + "=" * width)
    print("ETP MARKET MAKING ENGINE".center(width))
    print("VOLATILITY SMILE & INTERPOLATION".center(width))
    print("=" * width)

    print("\n  SYNTHETIC OPTION CHAIN")
    print("  " + "-" * 56)

    display_df = df.copy()
    display_df["Strike"] = display_df["Strike"].map("{:.2f}".format)
    display_df["Option Price"] = display_df["Option Price"].map("{:.4f}".format)
    display_df["Implied Volatility"] = display_df[
        "Implied Volatility"
    ].map("{:.2%}".format)

    print(display_df.to_string(index=False))

    print("\n  INTERPOLATED OPTION PRICING")
    print("  " + "-" * 56)
    print(f"  Target Strike          : {target_strike:.2f} USD")
    print(f"  Interpolated IV        : {interpolated_iv:.2%}")
    print(f"  Black-Scholes Price    : {interpolated_price:.4f} USD")

    print("\n" + "=" * width)
    print("SYNTHETIC DATA | LINEAR IV INTERPOLATION".center(width))
    print("=" * width + "\n")

    # ==========================================
    # 5. VOLATILITY SMILE VISUALIZATION
    # ==========================================
    plt.figure(figsize=(10, 6))

    plt.plot(
        df["Strike"],
        df["Implied Volatility"] * 100,
        marker="o",
        linewidth=2,
        label="Market IV (synthetic)"
    )

    plt.scatter(
        target_strike,
        interpolated_iv * 100,
        color="red",
        marker="*",
        s=180,
        zorder=5,
        label=f"Interpolated IV: {interpolated_iv:.2%}"
    )

    plt.axvline(
        S,
        linestyle="--",
        alpha=0.5,
        label="Spot price"
    )

    plt.annotate(
        f"K = {target_strike:.0f}\nIV = {interpolated_iv:.2%}",
        xy=(target_strike, interpolated_iv * 100),
        xytext=(target_strike + 3, interpolated_iv * 100 + 3),
        arrowprops={"arrowstyle": "->"},
    )

    plt.title("ETP Market Making Engine | Volatility Smile")
    plt.xlabel("Strike (USD)")
    plt.ylabel("Implied Volatility (%)")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
