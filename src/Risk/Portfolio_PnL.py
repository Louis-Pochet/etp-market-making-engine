import math

from src.Risk.Portfolio_Risk import PortfolioRiskTracker
from src.Risk.Hedging_Strategy import hedge_by_threshold
from src.Risk.Optimal_Hedging import optimal_hedge
from src.Risk.Optimal_Hedging_Fixed_Cost import optimal_hedge_fixed_cost


def unit_price(position, spot):
    """Simplified active Turbo / Mini-Future price."""
    direction = 1 if position["type"].endswith("long") else -1
    financing = position["financing"]
    ratio = position["ratio"]

    return max(
        direction * (spot - financing) / ratio,
        0.0,
    )


class PortfolioPnL:
    """
    Multi-product ETP portfolio accounting.

    - Static ETP quantities
    - Persistent barrier events
    - Delta hedging with cash accounting
    - Explicit Mini-Future liquidation
    - No client order flow or financing accrual
    """


    def execute_client_order(self, product_id, side, quantity, price, spot):
        """Execute a client BUY or SELL against the desk."""
        if side not in ("BUY", "SELL"):
            raise ValueError("side must be BUY or SELL")

        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("quantity must be a positive integer")

        if not math.isfinite(price) or price < 0:
            raise ValueError("Invalid execution price")

        if not math.isfinite(spot) or spot <= 0:
            raise ValueError("Invalid spot")

        if spot != self.history[-1]["spot"]:
            raise ValueError("Order spot must match current portfolio spot")

        matches = [p for p in self.positions if p["id"] == product_id]

        if len(matches) != 1:
            raise ValueError("Unknown or duplicate product ID")

        if product_id in self.tracker.stopped_ids:
            raise ValueError("Cannot trade a stopped product")

        position = matches[0]
        desk_change = -quantity if side == "BUY" else quantity

        # Calculate the spread captured against theoretical value.
        fair_value = unit_price(position, spot)

        spread_pnl = (
            quantity * (price - fair_value)
            if side == "BUY"
            else quantity * (fair_value - price)
        )

        position["qty"] += desk_change
        self.etp_cash -= desk_change * price

        self.client_trades.append({
            "product_id": product_id,
            "side": side,
            "quantity": quantity,
            "price": price,
            "fair_value": fair_value,
            "spread_pnl": spread_pnl,
            "spot": spot,
        })

        self.cumulative_spread_pnl += spread_pnl

        # Synchronize the desk inventory with the risk tracker.
        tracker_positions = [
            p for p in self.tracker.positions
            if p["id"] == product_id
        ]
        if len(tracker_positions) != 1:
            raise ValueError("Risk tracker position mismatch")

        tracker_positions[0]["qty"] = position["qty"]

        snapshot = self.tracker.update(spot)
        hedge_trade = self._decide_hedge(
            snapshot["hedge_trade"], spot
        )
        hedge_cost = self._hedge(hedge_trade, spot)

        result = self._record(spot)
        result["client_order"] = {
            "product_id": product_id,
            "side": side,
            "quantity": quantity,
            "price": price,
        }
        result["hedge_trade"] = hedge_trade
        result["hedge_cost"] = hedge_cost

        return result

    def __init__(self, positions, initial_spot, hedge_cost_bps=0.0, hedge_threshold=0.0, hedge_policy='threshold', hedge_volatility=0.25, hedge_risk_aversion=1.0, hedge_dt=1 / 252, hedge_fixed_cost=0.0):
        self.positions = [dict(p) for p in positions]

        if not math.isfinite(hedge_cost_bps) or hedge_cost_bps < 0:
            raise ValueError("Invalid hedge cost.")

        for p in self.positions:
            if "financing" not in p:
                raise ValueError(f"Missing financing: {p['id']}")
            if not math.isfinite(p["financing"]) or p["financing"] < 0:
                raise ValueError(f"Invalid financing: {p['id']}")

        self.tracker = PortfolioRiskTracker(
            self.positions,
            initial_spot=initial_spot,
            stock_hedge=0.0,
        )

        self.hedge_cost_bps = hedge_cost_bps

        if not math.isfinite(hedge_threshold) or hedge_threshold < 0:
            raise ValueError("Invalid hedge threshold")

        self.hedge_threshold = hedge_threshold

        if hedge_policy not in ("threshold", "optimal", "optimal_fixed"):
            raise ValueError("Invalid hedge policy")

        if (
            not math.isfinite(hedge_volatility)
            or hedge_volatility <= 0
        ):
            raise ValueError("Invalid hedge volatility")

        if (
            not math.isfinite(hedge_risk_aversion)
            or hedge_risk_aversion <= 0
        ):
            raise ValueError("Invalid risk aversion")

        if not math.isfinite(hedge_dt) or hedge_dt <= 0:
            raise ValueError("Invalid hedge time step")

        if (
            not math.isfinite(hedge_fixed_cost)
            or hedge_fixed_cost < 0
        ):
            raise ValueError("Invalid fixed hedge cost")

        self.hedge_fixed_cost = hedge_fixed_cost
        self.hedge_policy = hedge_policy
        self.hedge_volatility = hedge_volatility
        self.hedge_risk_aversion = hedge_risk_aversion
        self.hedge_dt = hedge_dt

        # Initial ETP positions are booked at model fair value.
        self.etp_cash = -sum(
            p["qty"] * unit_price(p, initial_spot)
            for p in self.positions
        )

        self.hedge_cash = 0.0
        self.realized_settlements = set()
        self.pending_valuations = {}
        self.history = []

        initial_trade = -self.tracker.history[0]["product_delta"]
        self._hedge(initial_trade, initial_spot)

        self._record(initial_spot)
        self.client_trades = []
        self.cumulative_spread_pnl = 0.0

    def _decide_hedge(self, requested_trade, spot):
        """Select the hedge without modifying portfolio state."""
        net_delta = -requested_trade

        if self.hedge_policy == "threshold":
            return hedge_by_threshold(
                net_delta, self.hedge_threshold
            )

        optimizer = (
            optimal_hedge_fixed_cost
            if self.hedge_policy == "optimal_fixed"
            else optimal_hedge
        )

        parameters = {}
        if self.hedge_policy == "optimal_fixed":
            parameters["fixed_cost"] = self.hedge_fixed_cost

        result = optimizer(
            net_delta=net_delta,
            spot=spot,
            volatility=self.hedge_volatility,
            transaction_cost_bps=self.hedge_cost_bps,
            risk_aversion=self.hedge_risk_aversion,
            dt=self.hedge_dt,
            **parameters,
        )
        return result["hedge_trade"]

    def _hedge(self, shares, spot):
        proportional_cost = (
            abs(shares) * spot * self.hedge_cost_bps / 10000
        )
        fixed_cost = (
            self.hedge_fixed_cost if abs(shares) > 1e-12 else 0.0
        )
        cost = proportional_cost + fixed_cost
        self.hedge_cash -= shares * spot + cost
        self.tracker.execute_hedge(shares)
        return cost

    def update(self, spot, liquidations=None):
        """
        liquidations: {product_id: liquidation_spot}

        Liquidation prices must be provided for newly stopped
        Mini-Futures before their settlement can be booked.
        """
        liquidations = liquidations or {}

        snapshot = self.tracker.update(spot)

        # Record a provisional settlement value at first stop.
        for product_id in snapshot["newly_stopped"]:
            p = next(
                p for p in self.positions
                if p["id"] == product_id
            )

            if p["type"].startswith("mini"):
                self.pending_valuations[product_id] = (
                    p["qty"] * unit_price(p, spot)
                )

        for product_id, liquidation_spot in liquidations.items():
            if product_id not in self.tracker.pending_mini_ids:
                raise ValueError(
                    f"No pending Mini-Future: {product_id}"
                )

            if not math.isfinite(liquidation_spot) or liquidation_spot <= 0:
                raise ValueError("Invalid liquidation spot.")

            p = next(
                p for p in self.positions
                if p["id"] == product_id
            )

            residual = unit_price(p, liquidation_spot)
            self.etp_cash += p["qty"] * residual

            self.tracker.settle_mini(product_id)
            self.pending_valuations.pop(product_id, None)
            self.realized_settlements.add(product_id)

        trade = self._decide_hedge(
            snapshot["hedge_trade"], spot
        )
        hedge_cost = self._hedge(trade, spot)

        result = self._record(spot)
        result["hedge_trade"] = trade
        result["hedge_cost"] = hedge_cost

        return result

    def _record(self, spot):
        etp_mtm = 0.0

        for p in self.positions:
            if p["id"] in self.tracker.stopped_ids:
                continue

            etp_mtm += p["qty"] * unit_price(p, spot)

        pending_mtm = sum(self.pending_valuations.values())

        stock = self.tracker.stock_hedge
        hedge_mtm = stock * spot

        pnl = (
            self.etp_cash
            + self.hedge_cash
            + etp_mtm
            + pending_mtm
            + hedge_mtm
        )

        result = {
            "step": len(self.history),
            "spot": spot,
            "etp_cash": self.etp_cash,
            "hedge_cash": self.hedge_cash,
            "etp_mtm": etp_mtm,
            "pending_mtm": pending_mtm,
            "hedge_mtm": hedge_mtm,
            "stock_hedge": stock,
            "pnl": pnl,
            "pending_minis": sorted(
                self.tracker.pending_mini_ids
            ),
        }

        self.history.append(result)
        return result
