
import pandas as pd
import matplotlib.pyplot as plt

from Market_Making import generate_quote


def inventory_adjusted_quote(
    fair_value,
    vega,
    inventory,
    inventory_sensitivity=0.00001,
    base_spread_bps=50,
    vega_risk_factor=0.02,
):
    """Generate non-negative inventory-adjusted quotes."""

    if inventory_sensitivity < 0:
        raise ValueError("Inventory sensitivity must be non-negative")

    base_quote = generate_quote(
        fair_value=fair_value,
        vega=vega,
        base_spread_bps=base_spread_bps,
        vega_risk_factor=vega_risk_factor,
    )

    inventory_shift = inventory_sensitivity * inventory
    reservation_price = fair_value - inventory_shift

    raw_bid = base_quote["bid"] - inventory_shift
    raw_ask = base_quote["ask"] - inventory_shift

    bid = max(0.0, raw_bid)
    ask = max(bid, raw_ask)

    return {
        "inventory": inventory,
        "fair_value": fair_value,
        "reservation_price": reservation_price,
        "bid": bid,
        "ask": ask,
        "spread": ask - bid,
        "inventory_shift": inventory_shift,
    }


def main():
    # Reference pricing results from our previous example
    fair_value = 9.8853
    vega = 0.345164

    inventories = [-2000, -1000, -500, 0, 500, 1000, 2000]

    results = []

    for inventory in inventories:
        quote = inventory_adjusted_quote(
            fair_value=fair_value,
            vega=vega,
            inventory=inventory,
        )
        results.append(quote)

    df = pd.DataFrame(results)

    # ==========================================
    # FORMATTED REPORT
    # ==========================================
    print("\n" + "=" * 70)
    print("ETP MARKET MAKING ENGINE".center(70))
    print("INVENTORY-AWARE MARKET MAKING".center(70))
    print("=" * 70)

    print("\n  REFERENCE PRICING")
    print("  " + "-" * 66)
    print(f"  Black-Scholes Fair Value : {fair_value:.4f} USD")
    print(f"  Vega / +1 vol point      : {vega:.6f}")
    print(f"  Inventory Sensitivity    : 0.00001 USD / warrant")

    print("\n  INVENTORY SCENARIOS")
    print("  " + "-" * 66)

    display_df = df[
        ["inventory", "reservation_price", "bid", "ask", "spread"]
    ].copy()

    display_df.columns = [
        "Inventory", "Reservation", "Bid", "Ask", "Spread"
    ]

    print(display_df.to_string(
        index=False,
        formatters={
            "Reservation": "{:.4f}".format,
            "Bid": "{:.4f}".format,
            "Ask": "{:.4f}".format,
            "Spread": "{:.4f}".format,
        }
    ))

    print("\n" + "=" * 70)
    print("SYNTHETIC INVENTORY | LINEAR QUOTE ADJUSTMENT".center(70))
    print("=" * 70 + "\n")

    # ==========================================
    # VISUALIZATION
    # ==========================================
    plt.figure(figsize=(10, 6))

    plt.plot(
        df["inventory"],
        df["bid"],
        marker="o",
        label="Bid",
    )

    plt.plot(
        df["inventory"],
        df["ask"],
        marker="o",
        label="Ask",
    )

    plt.axhline(
        fair_value,
        linestyle="--",
        alpha=0.6,
        label="Black-Scholes Fair Value",
    )

    plt.axvline(
        0,
        linestyle=":",
        alpha=0.5,
    )

    plt.title("Inventory-Aware Market Making")
    plt.xlabel("Inventory (number of warrants)")
    plt.ylabel("Quote Price (USD)")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
