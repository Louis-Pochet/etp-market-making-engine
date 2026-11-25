
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.interpolate import RegularGridInterpolator

from Black_Scholes import black_scholes, black_scholes_greeks


def main():
    # ==========================================
    # 1. SYNTHETIC MARKET DATA
    # ==========================================
    S = 100.0
    r = 0.03
    q = 0.0

    strikes = np.array([80, 90, 100, 110, 120], dtype=float)
    maturities = np.array([0.25, 0.50, 1.00, 2.00])

    # Rows = maturities, columns = strikes
    volatility_matrix = np.array([
        [0.48, 0.42, 0.36, 0.34, 0.36],
        [0.45, 0.39, 0.34, 0.32, 0.34],
        [0.42, 0.37, 0.32, 0.30, 0.31],
        [0.39, 0.35, 0.30, 0.29, 0.30],
    ])

    # ==========================================
    # 2. VOLATILITY SURFACE INTERPOLATION
    # ==========================================
    interpolator = RegularGridInterpolator(
        (maturities, strikes),
        volatility_matrix,
        method="linear",
        bounds_error=True,
    )

    # Target warrant
    target_strike = 105.0
    target_maturity = 0.75

    interpolated_iv = float(
        interpolator([[target_maturity, target_strike]])[0]
    )

    # ==========================================
    # 3. OPTION PRICING & GREEKS
    # ==========================================
    price = black_scholes(
        S, target_strike, target_maturity,
        r, interpolated_iv, "call", q
    )

    greeks = black_scholes_greeks(
        S, target_strike, target_maturity,
        r, interpolated_iv, "call", q
    )

    # ==========================================
    # 4. PROFESSIONAL REPORT
    # ==========================================
    width = 60

    def field(label, value):
        print(f"  {label:<30}{value:>24}")

    def section(title):
        print(f"\n  {title}")
        print("  " + "-" * 56)

    print("\n" + "=" * width)
    print("ETP MARKET MAKING ENGINE".center(width))
    print("VOLATILITY SURFACE & WARRANT PRICING".center(width))
    print("=" * width)

    section("CONTRACT SPECIFICATIONS")
    field("Option Type", "European Call")
    field("Spot Price", f"{S:.2f} USD")
    field("Strike", f"{target_strike:.2f} USD")
    field("Maturity", f"{target_maturity:.2f} years")
    field("Risk-Free Rate", f"{r:.2%}")

    section("SURFACE CALIBRATION")
    field("Interpolation Method", "Bilinear")
    field("Interpolated IV", f"{interpolated_iv:.4%}")
    field("Market Data", "Synthetic")

    section("PRICING")
    field("Black-Scholes Price", f"{price:.4f} USD")

    section("RISK SENSITIVITIES")
    field("Delta", f"{greeks['delta']:.6f}")
    field("Gamma", f"{greeks['gamma']:.6f}")
    field("Vega / +1 vol point", f"{greeks['vega_per_vol_point']:.6f}")
    field("Theta / calendar day", f"{greeks['theta_per_day']:.6f}")
    field("Rho / +1 rate point", f"{greeks['rho_per_rate_point']:.6f}")

    print("\n" + "=" * width)
    print("SYNTHETIC SURFACE | LINEAR INTERPOLATION".center(width))
    print("=" * width + "\n")

    # ==========================================
    # 5. 3D VOLATILITY SURFACE
    # ==========================================
    fine_strikes = np.linspace(strikes.min(), strikes.max(), 60)
    fine_maturities = np.linspace(
        maturities.min(), maturities.max(), 60
    )

    K_grid, T_grid = np.meshgrid(
        fine_strikes, fine_maturities
    )

    query_points = np.column_stack([
        T_grid.ravel(),
        K_grid.ravel(),
    ])

    IV_grid = interpolator(query_points).reshape(K_grid.shape)

    fig = plt.figure(figsize=(11, 7))
    ax = fig.add_subplot(111, projection="3d")

    surface = ax.plot_surface(
        K_grid,
        T_grid,
        IV_grid * 100,
        cmap="viridis",
        alpha=0.85,
        edgecolor="none",
    )

    ax.scatter(
        target_strike,
        target_maturity,
        interpolated_iv * 100,
        color="red",
        s=100,
        label="Target warrant",
        depthshade=False,
    )

    ax.set_title("ETP Market Making Engine | Volatility Surface")
    ax.set_xlabel("Strike (USD)")
    ax.set_ylabel("Maturity (years)")
    ax.set_zlabel("Implied Volatility (%)")

    fig.colorbar(
        surface,
        ax=ax,
        shrink=0.6,
        pad=0.12,
        label="Implied Volatility (%)",
    )

    ax.legend()
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
