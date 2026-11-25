import math


def portfolio_risk(positions, spot, stock_hedge=0.0):
    """
    Aggregate delta risk for active leveraged ETP positions.

    Assumptions:
    - One common underlying.
    - Linear delta while active: +/- 1 / ratio.
    - Barriers monitored at the supplied spot.
    - No financing accrual or settlement cash flows.
    - A position that has already knocked out must be
      removed or marked inactive by the caller.
    """

    if not math.isfinite(spot) or spot <= 0:
        raise ValueError("Spot must be positive and finite.")

    if not math.isfinite(stock_hedge):
        raise ValueError("Stock hedge must be finite.")

    supported = {
        "turbo_long": 1,
        "mini_long": 1,
        "turbo_short": -1,
        "mini_short": -1,
    }

    details = []
    total_delta = 0.0

    for position in positions:
        product_id = position["id"]
        product_type = position["type"]
        quantity = position["qty"]
        ratio = position["ratio"]
        barrier = position["barrier"]
        active = position.get("active", True)

        if product_type not in supported:
            raise ValueError(f"Unsupported product: {product_type}")

        if not all(
            math.isfinite(x)
            for x in (quantity, ratio, barrier)
        ):
            raise ValueError(f"Invalid parameters: {product_id}")

        if ratio <= 0 or barrier <= 0:
            raise ValueError(f"Invalid ratio/barrier: {product_id}")

        direction = supported[product_type]

        barrier_triggered = (
            spot <= barrier
            if direction == 1
            else spot >= barrier
        )

        is_active = bool(active) and not barrier_triggered

        unit_delta = direction / ratio if is_active else 0.0
        position_delta = quantity * unit_delta

        total_delta += position_delta

        details.append({
            "id": product_id,
            "type": product_type,
            "quantity": quantity,
            "active": is_active,
            "delta": position_delta,
        })

    net_delta = total_delta + stock_hedge

    return {
        "spot": spot,
        "positions": details,
        "product_delta": total_delta,
        "stock_hedge": stock_hedge,
        "net_delta": net_delta,
        "target_stock_hedge": -total_delta,
        "hedge_trade": -net_delta,
    }


class PortfolioRiskTracker:
    """
    Stateful barrier monitoring for a multi-product ETP portfolio.

    Tracks irreversible knock-outs and stop-loss events.
    Does not execute hedge trades or settle Mini-Futures.
    """

    def __init__(self, positions, initial_spot, stock_hedge=0.0):
        import copy

        self.positions = copy.deepcopy(positions)
        self.stock_hedge = float(stock_hedge)
        self.history = []
        self.stopped_ids = set()
        self.pending_mini_ids = set()

        if not math.isfinite(initial_spot) or initial_spot <= 0:
            raise ValueError("Invalid initial spot.")
        if not math.isfinite(self.stock_hedge):
            raise ValueError("Invalid stock hedge.")

        ids = [p["id"] for p in self.positions]
        if len(ids) != len(set(ids)):
            raise ValueError("Product IDs must be unique.")

        for p in self.positions:
            if p["type"] not in (
                "turbo_long", "turbo_short",
                "mini_long", "mini_short"
            ):
                raise ValueError(f"Unsupported product: {p['type']}")

            if not p.get("active", True):
                self.stopped_ids.add(p["id"])

                if p["type"].startswith("mini"):
                    self.pending_mini_ids.add(p["id"])

        self.update(initial_spot)

    def update(self, spot):
        if not math.isfinite(spot) or spot <= 0:
            raise ValueError("Spot must be positive and finite.")

        newly_stopped = []

        for p in self.positions:
            if p["id"] in self.stopped_ids:
                p["active"] = False
                continue

            direction = (
                1 if p["type"].endswith("long") else -1
            )

            hit = (
                spot <= p["barrier"]
                if direction == 1
                else spot >= p["barrier"]
            )

            if hit:
                p["active"] = False
                self.stopped_ids.add(p["id"])
                newly_stopped.append(p["id"])

                if p["type"].startswith("mini"):
                    self.pending_mini_ids.add(p["id"])

        result = portfolio_risk(
            self.positions,
            spot=spot,
            stock_hedge=self.stock_hedge
        )

        snapshot = {
            "step": len(self.history),
            "spot": spot,
            "product_delta": result["product_delta"],
            "stock_hedge": result["stock_hedge"],
            "net_delta": result["net_delta"],
            "target_stock_hedge": result["target_stock_hedge"],
            "hedge_trade": result["hedge_trade"],
            "newly_stopped": newly_stopped,
            "stopped_ids": sorted(self.stopped_ids),
            "pending_mini_ids": sorted(self.pending_mini_ids),
        }

        self.history.append(snapshot)
        return snapshot

    def execute_hedge(self, shares):
        """
        Record a hedge trade, without modelling cash or costs.
        """
        if not math.isfinite(shares):
            raise ValueError("Hedge trade must be finite.")

        self.stock_hedge += shares

    def settle_mini(self, product_id):
        """
        Mark a stopped Mini-Future as settled.
        Cash settlement is outside this risk-only module.
        """
        if product_id not in self.pending_mini_ids:
            raise ValueError("Mini-Future is not pending settlement.")

        self.pending_mini_ids.remove(product_id)
