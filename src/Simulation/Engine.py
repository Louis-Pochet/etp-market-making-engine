import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "src" / "MarketMaking"))

from Client_Order_Flow import client_order_probabilities
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "src" / "Pricing"))
sys.path.insert(0, str(ROOT / "src" / "MarketMaking"))

from Black_Scholes import black_scholes, black_scholes_greeks
from Products import turbo_long, mini_future_long, turbo_short, mini_future_short, discount_certificate
from Inventory_Management import inventory_adjusted_quote


def simulate(
    product="option",
    stochastic=True,
    hedging=False,
    seed=42,
    n_steps=100,
    hedge_cost_bps=5.0,
    hedge_threshold=0.0,
    plot=True,
    historical_prices=None,
    base_spread_bps=50.0,
    inventory_sensitivity=0.00001,
    client_spread_sensitivity=100.0,
    client_spread_midpoint=0.01,
    max_inventory=1000,
    order_sizes=(50, 100, 150),
):
    """
    Simulate market making for an option, Turbo Long or Mini-Future Long.

    Simplifications:
    - Synthetic GBM underlying.
    - European call for the option.
    - Intrinsic-value pricing for leveraged products.
    - Discrete monitoring of knock-out/stop-loss barriers.
    - Turbo knock-out has zero residual value.
    - Mini-Future stop-loss uses a simplified residual settlement.
    - No financing accrual, FX conversion or funding costs.
    - One unit of underlying per option contract.
    """

    if product not in ("option", "turbo", "mini_future", "turbo_short", "mini_future_short", "option_put", "discount_certificate"):
        raise ValueError(
            "product must be 'option', 'turbo' or 'mini_future'"
        )

    if n_steps < 1:
        raise ValueError("n_steps must be positive.")

    if hedge_cost_bps < 0:
        raise ValueError("hedge_cost_bps must be non-negative.")

    if not np.isfinite(hedge_threshold) or hedge_threshold < 0:
        raise ValueError(
            "hedge_threshold must be finite and non-negative."
        )

    if not np.isfinite(base_spread_bps) or base_spread_bps < 0:
        raise ValueError("base_spread_bps must be finite and non-negative.")

    if (
        not np.isfinite(inventory_sensitivity)
        or inventory_sensitivity < 0
    ):
        raise ValueError(
            "inventory_sensitivity must be finite and non-negative."
        )

    if (
        not np.isfinite(client_spread_sensitivity)
        or client_spread_sensitivity < 0
    ):
        raise ValueError(
            "client_spread_sensitivity must be finite and non-negative."
        )

    if not np.isfinite(client_spread_midpoint):
        raise ValueError("client_spread_midpoint must be finite.")

    if historical_prices is not None:
        prices = np.asarray(historical_prices, dtype=float)

        if prices.ndim != 1 or len(prices) < 2:
            raise ValueError("Historical prices must contain at least 2 observations.")

        if not np.isfinite(prices).all() or (prices <= 0).any():
            raise ValueError("Historical prices must be finite and positive.")

        n_steps = len(prices) - 1

    if (
        not isinstance(order_sizes, (tuple, list))
        or not order_sizes
        or any(
            isinstance(q, bool)
            or not isinstance(q, (int, np.integer))
            or q <= 0
            for q in order_sizes
        )
    ):
        raise ValueError("order_sizes must contain positive integers.")

    market_rng = np.random.default_rng(seed)
    order_rng = np.random.default_rng(seed + 1)

    # ==========================================
    # 1. MARKET PARAMETERS
    # ==========================================
    S = float(prices[0]) if historical_prices is not None else 100.0
    K = 1.05 * S
    T = 0.75
    r = 0.03
    q = 0.0

    pricing_vol = 0.32
    realized_vol = 0.35
    mu = 0.05
    dt = 1 / 252

    # Leveraged ETP parameters
    financing_level = 0.90 * S
    ratio = 10.0
    turbo_barrier = 0.90 * S
    mini_stop_loss = 0.95 * S

    # Short products: financing and barriers above initial spot.
    short_financing_level = 1.10 * S
    short_turbo_barrier = 1.10 * S
    short_mini_stop_loss = 1.05 * S


    if (
        isinstance(max_inventory, bool)
        or not isinstance(max_inventory, int)
        or max_inventory < 0
    ):
        raise ValueError("max_inventory must be a non-negative integer.")

    # ==========================================
    # 2. PORTFOLIO STATE
    # ==========================================
    option_inventory = 0
    stock_inventory = 0.0

    product_cash = 0.0
    hedge_cash = 0.0
    total_hedge_cost = 0.0

    knocked_out = False
    stopped_out = False
    mini_liquidation_price = None
    mini_settled = False

    history = []

    # ==========================================
    # 3. SIMULATION
    # ==========================================
    for step in range(n_steps + 1):

        if historical_prices is not None:
            S = float(prices[step])

        elif step > 0 and stochastic:
            z = market_rng.standard_normal()

            S *= np.exp(
                (mu - 0.5 * realized_vol**2) * dt
                + realized_vol * np.sqrt(dt) * z
            )

        remaining_T = max(T - step * dt, 1e-6)

        # ======================================
        # 4. PRODUCT PRICING AND DELTA
        # ======================================
        if product in ("option", "option_put"):
            option_type = "put" if product == "option_put" else "call"

            fair_value = black_scholes(
                S, K, remaining_T, r,
                pricing_vol, option_type, q
            )

            greeks = black_scholes_greeks(
                S, K, remaining_T, r,
                pricing_vol, option_type, q
            )

            delta = greeks["delta"]
            vega = greeks["vega_per_vol_point"]
            product_active = True

        elif product == "discount_certificate":
            result = discount_certificate(
                spot=S,
                cap=K,
                maturity=remaining_T,
                rate=r,
                volatility=pricing_vol,
                dividend_yield=q,
            )

            fair_value = result["price"]
            delta = result["delta"]
            vega = 0.0
            product_active = True

        elif product == "turbo":
            if S <= turbo_barrier:
                knocked_out = True

            fair_value = turbo_long(
                spot=S,
                financing_level=financing_level,
                barrier=turbo_barrier,
                ratio=ratio,
                knocked_out=knocked_out,
            )

            product_active = not knocked_out
            delta = 1.0 / ratio if product_active else 0.0
            vega = 0.0

        elif product == "turbo_short":
            if S >= short_turbo_barrier:
                knocked_out = True

            fair_value = turbo_short(
                spot=S,
                financing_level=short_financing_level,
                barrier=short_turbo_barrier,
                ratio=ratio,
                knocked_out=knocked_out,
            )

            product_active = not knocked_out
            delta = -1.0 / ratio if product_active else 0.0
            vega = 0.0

        elif product == "mini_future_short":
            if not stopped_out and S >= short_mini_stop_loss:
                stopped_out = True
                mini_liquidation_price = S

            fair_value = mini_future_short(
                spot=S,
                financing_level=short_financing_level,
                stop_loss=short_mini_stop_loss,
                ratio=ratio,
                stopped_out=stopped_out,
                liquidation_price=mini_liquidation_price,
            )

            product_active = not stopped_out
            delta = -1.0 / ratio if product_active else 0.0
            vega = 0.0

        else:
            # Record liquidation price only at the first stop-loss event.
            if not stopped_out and S <= mini_stop_loss:
                stopped_out = True
                mini_liquidation_price = S

            fair_value = mini_future_long(
                spot=S,
                financing_level=financing_level,
                stop_loss=mini_stop_loss,
                ratio=ratio,
                stopped_out=stopped_out,
                liquidation_price=mini_liquidation_price,
            )

            product_active = not stopped_out
            delta = 1.0 / ratio if product_active else 0.0
            vega = 0.0

        # Once a Mini-Future has been settled, its contract
        # value remains zero on all subsequent simulation dates.
        if product in ("mini_future", "mini_future_short") and mini_settled:
            fair_value = 0.0

        # ======================================
        # 5. CUSTOMER TRADING
        # ======================================
        # Mini-Future settlement: transfer residual value to cash
        # and close the outstanding product inventory exactly once.
        settlement_cash_flow = 0.0
        valuation_for_pnl = fair_value

        if (
            product in ("mini_future", "mini_future_short")
            and stopped_out
            and not mini_settled
        ):
            settlement_cash_flow = option_inventory * fair_value
            product_cash += settlement_cash_flow
            option_inventory = 0
            mini_settled = True
            fair_value = 0.0

        order = "NONE"
        quantity = 0

        if step > 0 and product_active:
            quote = inventory_adjusted_quote(
                fair_value=fair_value,
                vega=vega,
                inventory=option_inventory,
                base_spread_bps=base_spread_bps,
                inventory_sensitivity=inventory_sensitivity,
            )
            # ======================================
            # SYNTHETIC CUSTOMER ORDER FLOW
            # BID/ASK-SENSITIVE EXECUTION MODEL
            # ======================================

            previous_spot = history[-1]["spot"]
            market_return = S / previous_spot - 1.0

            probabilities = client_order_probabilities(
                fair_value=fair_value,
                bid=quote["bid"],
                ask=quote["ask"],
                market_return=market_return,
            )

            order = order_rng.choice(
                ["BUY", "SELL", "NONE"],
                p=[
                    probabilities["BUY"],
                    probabilities["SELL"],
                    probabilities["NONE"],
                ],
            )

            if order != "NONE":
                quantity = int(order_rng.choice(order_sizes))

                # INVENTORY RISK LIMIT

                inventory_change = (
                    -quantity if order == "BUY" else quantity
                )

                proposed_inventory = (
                    option_inventory + inventory_change
                )

                if abs(proposed_inventory) > max_inventory:
                    order = "REJECTED"
                    quantity = 0

                elif order == "BUY":
                    # Customer buys -> market maker sells
                    option_inventory -= quantity
                    product_cash += quantity * quote["ask"]

                else:
                    # Customer sells -> market maker buys
                    option_inventory += quantity
                    product_cash -= quantity * quote["bid"]

        # ======================================
        # 6. DYNAMIC DELTA HEDGING
        # ======================================
        hedge_cost = 0.0
        hedge_turnover = 0.0

        if hedging:
            target_stock = -option_inventory * delta
            current_net_delta = option_inventory * delta + stock_inventory

            if (
                abs(current_net_delta) > hedge_threshold
                or (not product_active and abs(stock_inventory) > 1e-12)
            ):
                stock_trade = target_stock - stock_inventory

                hedge_turnover = abs(stock_trade) * S

                hedge_cost = (
                    hedge_turnover * hedge_cost_bps / 10000
                )

                hedge_cash -= stock_trade * S
                hedge_cash -= hedge_cost

                stock_inventory = target_stock
                total_hedge_cost += hedge_cost

        # ======================================
        # 7. P&L ATTRIBUTION
        # ======================================
        if step == 0:
            spread_pnl = 0.0
            market_pnl = 0.0
        else:
            previous = history[-1]

            # Existing positions revalued at current market prices.
            market_pnl = (
                previous["product_inventory"]
                * (valuation_for_pnl - previous["fair_value"])
                + previous["stock_inventory"]
                * (S - previous["spot"])
            )

            # Customer execution versus current fair value.
            if order == "BUY":
                spread_pnl = quantity * (quote["ask"] - fair_value)
            elif order == "SELL":
                spread_pnl = quantity * (fair_value - quote["bid"])
            else:
                spread_pnl = 0.0

        pnl = (
            product_cash
            + option_inventory * fair_value
            + hedge_cash
            + stock_inventory * S
        )

        net_delta = option_inventory * delta + stock_inventory

        gross_delta_exposure = abs(option_inventory * delta * S)
        net_delta_exposure = net_delta * S

        history.append({
            "step": step,
            "spot": S,
            "fair_value": fair_value,
            "order": order,
            "rejected_order": int(order == "REJECTED"),
            "quantity": quantity,
            "product_inventory": option_inventory,
            "stock_inventory": stock_inventory,
            "delta": delta,
            "net_delta": net_delta,
            "gross_delta_exposure": gross_delta_exposure,
            "net_delta_exposure": net_delta_exposure,
            "product_active": product_active,
            "settlement_cash_flow": settlement_cash_flow,
            "pnl": pnl,
            "spread_pnl": spread_pnl,
            "market_pnl": market_pnl,
            "hedge_cost": hedge_cost,
            "cumulative_hedge_cost": total_hedge_cost,
            "hedge_turnover": hedge_turnover,
        })

    df = pd.DataFrame(history)

    df["cumulative_spread_pnl"] = df["spread_pnl"].cumsum()
    df["cumulative_market_pnl"] = df["market_pnl"].cumsum()
    df["attributed_pnl"] = (
        df["cumulative_spread_pnl"]
        + df["cumulative_market_pnl"]
        - df["cumulative_hedge_cost"]
    )

    if not np.allclose(df["pnl"], df["attributed_pnl"], atol=1e-7):
        raise AssertionError("P&L attribution does not reconcile.")

    # RISK METRICS
    df["pnl_peak"] = df["pnl"].cummax().clip(lower=0.0)
    df["drawdown"] = df["pnl_peak"] - df["pnl"]

    max_drawdown = df["drawdown"].max()
    max_gross_delta = df["gross_delta_exposure"].max()
    max_net_delta = df["net_delta_exposure"].abs().max()

    # ==========================================
    # 8. PERFORMANCE REPORT
    # ==========================================
    print("\n" + "=" * 64)
    print("ETP MARKET MAKING ENGINE".center(64))
    print("MULTI-PRODUCT TRADING SIMULATION".center(64))
    print("=" * 64)

    print(f"  Product            : {product.upper()}")
    market_model = (
        "Historical Prices" if historical_prices is not None
        else "Stochastic GBM" if stochastic
        else "Constant Spot"
    )
    print(f"  Market Model       : {market_model}")
    print(f"  Delta Hedging      : {'ON' if hedging else 'OFF'}")
    print(f"  Trading Days       : {n_steps}")
    print(f"  Initial Spot       : {df['spot'].iloc[0]:.2f} USD")
    print(f"  Final Spot         : {S:.2f} USD")
    print(f"  Final Fair Value   : {fair_value:.4f} USD")
    print(f"  Product Active     : {product_active}")
    print(f"  Product Inventory  : {option_inventory:+d}")
    print(f"  Stock Hedge        : {stock_inventory:+.2f}")
    print(f"  Final P&L          : {pnl:+.2f} USD")
    print(f"  Spread P&L         : {df['spread_pnl'].sum():+.2f} USD")
    print(f"  Market P&L         : {df['market_pnl'].sum():+.2f} USD")
    print(f"  Total Hedge Costs  : {total_hedge_cost:.2f} USD")
    print(f"  Final Net Delta    : {net_delta:+.6f}")
    print(f"  Max Drawdown       : {max_drawdown:.2f} USD")
    print(f"  Max Gross Delta    : {max_gross_delta:.2f} USD")
    print(f"  Max Net Delta      : {max_net_delta:.2f} USD")

    print("=" * 64 + "\n")

    # ==========================================
    # 9. VISUALIZATION
    # ==========================================
    if plot:
        fig, axes = plt.subplots(
            3, 1, figsize=(10, 9), sharex=True
        )

        axes[0].plot(df["step"], df["spot"])
        axes[0].set_ylabel("Spot (USD)")
        axes[0].set_title("Underlying Price")

        axes[1].plot(
            df["step"], df["product_inventory"]
        )
        axes[1].set_ylabel("Products")
        axes[1].set_title("Market Maker Inventory")

        axes[2].plot(df["step"], df["pnl"])
        axes[2].axhline(0, linestyle="--", alpha=0.5)
        axes[2].set_ylabel("P&L (USD)")
        axes[2].set_xlabel("Trading Day")
        axes[2].set_title("Mark-to-Market P&L")

        for ax in axes:
            ax.grid(alpha=0.3)

        plt.tight_layout()
        plt.show()

    return df





def simulate_portfolio(
    positions,
    spot_path,
    liquidations_by_step=None,
    hedge_cost_bps=0.0,
    plot=False,
    client_orders_by_step=None,
):
    """
    Multi-product ETP portfolio simulation.

    Sequence per step:
    1. Update market and process barrier events.
    2. Process deferred Mini-Future settlements.
    3. Execute client orders and rebalance delta.
    4. Record consolidated P&L.

    Orders use explicit execution prices.
    Automatic bid/ask generation will be integrated separately.
    """
    from src.Risk.Portfolio_PnL import PortfolioPnL

    prices = np.asarray(spot_path, dtype=float)

    if prices.ndim != 1 or len(prices) < 2:
        raise ValueError("spot_path must contain at least two prices")

    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("Invalid spot path")

    if not positions:
        raise ValueError("Portfolio cannot be empty")

    liquidations_by_step = (
        {} if liquidations_by_step is None
        else liquidations_by_step
    )
    client_orders_by_step = (
        {} if client_orders_by_step is None
        else client_orders_by_step
    )

    desk = PortfolioPnL(
        positions=positions,
        initial_spot=float(prices[0]),
        hedge_cost_bps=hedge_cost_bps,
    )

    # One consolidated record per market step.
    records = [dict(desk.history[-1])]
    consolidated_risk_snapshots = [dict(desk.tracker.history[-1])]
    records[0]["client_orders_count"] = 0
    records[0]["client_volume"] = 0

    for step, spot in enumerate(prices[1:], start=1):
        spot = float(spot)

        desk.update(
            spot,
            liquidations=liquidations_by_step.get(step, {}),
        )

        orders = client_orders_by_step.get(step, [])

        if not isinstance(orders, list):
            raise ValueError("Orders must be supplied as a list")

        volume = 0

        for order in orders:
            required = {"product_id", "side", "quantity"}

            if not isinstance(order, dict) or not required.issubset(order):
                raise ValueError("Invalid client order")

            product_id = order["product_id"]
            side = order["side"]

            if "price" in order:
                execution_price = order["price"]
            else:
                from src.Risk.Portfolio_PnL import unit_price

                matches = [
                    p for p in desk.positions
                    if p["id"] == product_id
                ]
                if len(matches) != 1:
                    raise ValueError("Unknown product")

                position = matches[0]

                if product_id in desk.tracker.stopped_ids:
                    raise ValueError("Cannot quote a stopped product")

                fair = unit_price(position, spot)

                # 50 bps of full bid/ask spread.
                spread_bps = 50.0
                half_spread = fair * spread_bps / 20000.0

                # Positive desk inventory lowers both quotes.
                inventory_skew = (
                    position["qty"] * 0.00001
                )

                bid = max(
                    0.0,
                    fair - half_spread - inventory_skew,
                )
                ask = max(
                    bid,
                    fair + half_spread - inventory_skew,
                )

                execution_price = (
                    ask if side == "BUY" else bid
                )

            desk.execute_client_order(
                product_id=product_id,
                side=side,
                quantity=order["quantity"],
                price=execution_price,
                spot=spot,
            )

            volume += order["quantity"]

        # Keep the final state at this spot, not intermediate
        # accounting records generated by each transaction.
        record = dict(desk.history[-1])
        record["step"] = step
        record["client_orders_count"] = len(orders)
        record["client_volume"] = volume
        records.append(record)
        consolidated_risk_snapshots.append(
            dict(desk.tracker.history[-1])
        )

    df = pd.DataFrame(records)

    df["pnl_change"] = df["pnl"].diff().fillna(0.0)

    # Risk tracker history contains intermediate snapshots
    # when orders occur, so use the latest snapshot for each
    # consolidated portfolio record.
    #
    # Each recorded hedge is the result of the corresponding
    # latest risk update at that step.
    risk_snapshots = desk.tracker.history

    # Actual net delta from the final risk state at each step.
    # Risk snapshots are generated by both market updates
    # and client executions.
    # Risk snapshots are recorded before hedge execution.
    # The actual post-trade net delta is:
    # product delta + executed stock hedge.
    df["net_delta"] = [
        snapshot["product_delta"] + hedge
        for snapshot, hedge in zip(
            consolidated_risk_snapshots,
            df["stock_hedge"],
            strict=True,
        )
    ]

    print("\n" + "=" * 78)
    print("ETP MARKET MAKING ENGINE".center(78))
    print("MULTI-PRODUCT CLIENT FLOW SIMULATION".center(78))
    print("=" * 78)

    display = df[
        [
            "step",
            "spot",
            "client_orders_count",
            "client_volume",
            "stock_hedge",
            "pnl",
        ]
    ].copy()

    print(display.to_string(
        index=False,
        formatters={
            "spot": "{:.2f}".format,
            "stock_hedge": "{:+.0f}".format,
            "pnl": "{:+.2f}".format,
        },
    ))

    print("-" * 78)
    print(f"Final P&L       : {df['pnl'].iloc[-1]:+.2f}")
    print(f"Final Stock Hedge: {df['stock_hedge'].iloc[-1]:+.0f}")
    print(f"Total Orders    : {df['client_orders_count'].sum()}")
    print(f"Total Volume    : {df['client_volume'].sum()}")
    print(f"Stopped Products: {sorted(desk.tracker.stopped_ids)}")
    print(f"Pending Minis   : {sorted(desk.tracker.pending_mini_ids)}")
    print("=" * 78)

    if plot:
        fig, axes = plt.subplots(
            3, 1, figsize=(10, 9), sharex=True
        )

        axes[0].plot(df["step"], df["spot"])
        axes[0].set_ylabel("Underlying")

        axes[1].plot(df["step"], df["stock_hedge"])
        axes[1].set_ylabel("Stock Hedge")

        axes[2].plot(df["step"], df["pnl"])
        axes[2].axhline(0, linestyle="--")
        axes[2].set_ylabel("P&L")
        axes[2].set_xlabel("Step")

        for ax in axes:
            ax.grid(alpha=0.3)

        plt.tight_layout()
        plt.show()

    return df


if __name__ == "__main__":
    simulate(product="option", hedging=False)
