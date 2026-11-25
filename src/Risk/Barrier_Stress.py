"""ETP portfolio barrier stress: simplified, deterministic scenarios."""

from math import isfinite


def barrier_stress(positions, spot, shocks, hedge_shares=0.0):
    """
    Stress a portfolio of Turbo and Mini-Future positions.

    qty > 0: desk long the product.
    qty < 0: desk short the product.

    Delta is expressed in underlying-share equivalents.
    Barrier hits are determined by a monotonic move from spot
    to stressed spot. No financing changes or settlement P&L.
    """
    if not isfinite(spot) or spot <= 0:
        raise ValueError("Spot must be finite and positive.")
    if not isfinite(hedge_shares):
        raise ValueError("Invalid hedge position.")

    allowed = {
        "turbo_long", "turbo_short",
        "mini_long", "mini_short",
    }

    for p in positions:
        if p["type"] not in allowed:
            raise ValueError(f"Unknown product: {p['type']}")

        values = (
            p["qty"], p["financing"],
            p["barrier"], p["ratio"],
        )
        if not all(isfinite(x) for x in values):
            raise ValueError("Non-finite position parameter.")
        if p["ratio"] <= 0 or p["barrier"] < 0:
            raise ValueError("Invalid ratio or barrier.")

        long_product = p["type"].endswith("long")
        already_stopped = (
            spot <= p["barrier"] if long_product
            else spot >= p["barrier"]
        )
        if already_stopped:
            raise ValueError(f"Already stopped: {p['id']}")

    initial_delta = sum(
        p["qty"]
        * (1 if p["type"].endswith("long") else -1)
        / p["ratio"]
        for p in positions
    )

    results = []

    for shock in shocks:
        if not isfinite(shock) or shock <= -1:
            raise ValueError("Invalid shock.")

        stressed_spot = spot * (1 + shock)
        remaining_delta = 0.0
        stopped_ids = []
        pending_minis = []

        for p in positions:
            long_product = p["type"].endswith("long")

            hit = (
                stressed_spot <= p["barrier"]
                if long_product
                else stressed_spot >= p["barrier"]
            )

            if hit:
                stopped_ids.append(p["id"])
                if p["type"].startswith("mini"):
                    pending_minis.append(p["id"])
            else:
                direction = 1 if long_product else -1
                remaining_delta += (
                    p["qty"] * direction / p["ratio"]
                )

        net_delta = remaining_delta + hedge_shares

        results.append({
            "shock": shock,
            "spot": stressed_spot,
            "stopped": stopped_ids,
            "pending_minis": pending_minis,
            "product_delta": remaining_delta,
            "net_delta": net_delta,
            "hedge_trade": -net_delta,
        })

    return initial_delta, results


if __name__ == "__main__":
    spot = 100.0

    positions = [
        {"id": "TL01", "type": "turbo_long", "qty": -2000,
         "financing": 90, "barrier": 90, "ratio": 10},
        {"id": "TL02", "type": "turbo_long", "qty": -1500,
         "financing": 95, "barrier": 98, "ratio": 10},
        {"id": "ML01", "type": "mini_long", "qty": -1000,
         "financing": 92, "barrier": 98, "ratio": 10},
        {"id": "TS01", "type": "turbo_short", "qty": 1200,
         "financing": 110, "barrier": 110, "ratio": 10},
        {"id": "MS01", "type": "mini_short", "qty": 800,
         "financing": 108, "barrier": 105, "ratio": 10},
    ]

    shocks = [x / 100 for x in range(-10, 11)]

    initial_delta, results = barrier_stress(
        positions, spot, shocks, hedge_shares=650
    )

    print("\n" + "=" * 78)
    print("                 ETP DESK | BARRIER RISK MATRIX")
    print("=" * 78)
    print(f"Initial product delta : {initial_delta:+.1f} shares")
    print("Existing hedge        : +650.0 shares")
    print("-" * 78)
    print(
        f"{'Shock':>8} {'Spot':>9} {'KO':>5} "
        f"{'ETP Delta':>12} {'Net Delta':>12} "
        f"{'Hedge Trade':>14}"
    )

    for r in results:
        print(
            f"{r['shock']:>+8.0%} "
            f"{r['spot']:>9.2f} "
            f"{len(r['stopped']):>5} "
            f"{r['product_delta']:>+12.1f} "
            f"{r['net_delta']:>+12.1f} "
            f"{r['hedge_trade']:>+14.1f}"
        )

    minus_three = next(
        r for r in results if abs(r["shock"] + 0.03) < 1e-9
    )

    assert initial_delta == -650.0
    assert set(minus_three["stopped"]) == {"TL02", "ML01"}
    assert minus_three["product_delta"] == -400.0
    assert minus_three["hedge_trade"] == -250.0

    print("-" * 78)
    print("SCENARIO -3% | Stopped:", ", ".join(minus_three["stopped"]))
    print("Pending mini settlements:", ", ".join(minus_three["pending_minis"]))
    print("\nVALIDATION PASSED")


def barrier_concentration(positions, spot):
    """
    Barrier concentration by price level and direction.

    Delta lost = signed product delta removed at the barrier.
    Hedge trade = signed shares to trade after the event,
    assuming the desk was delta-neutral beforehand.
    """
    from collections import defaultdict
    from math import isfinite

    if not isfinite(spot) or spot <= 0:
        raise ValueError("Invalid spot.")

    groups = defaultdict(lambda: {
        "products": [],
        "delta_lost": 0.0,
    })

    for p in positions:
        direction = (
            1 if p["type"].endswith("long") else -1
        )
        barrier = p["barrier"]
        ratio = p["ratio"]

        if not all(isfinite(x) for x in (
            barrier, ratio, p["qty"]
        )):
            raise ValueError("Invalid position parameters.")
        if ratio <= 0 or barrier < 0:
            raise ValueError("Invalid barrier or ratio.")

        side = "DOWN" if direction == 1 else "UP"

        if side == "DOWN" and barrier >= spot:
            raise ValueError(f"Already stopped: {p['id']}")
        if side == "UP" and barrier <= spot:
            raise ValueError(f"Already stopped: {p['id']}")

        key = (side, barrier)
        groups[key]["products"].append(p["id"])
        groups[key]["delta_lost"] += (
            p["qty"] * direction / ratio
        )

    results = []

    for (side, barrier), data in groups.items():
        delta_lost = data["delta_lost"]

        results.append({
            "direction": side,
            "barrier": barrier,
            "distance_pct": 100 * (barrier / spot - 1),
            "products": data["products"],
            "delta_lost": delta_lost,
            "hedge_trade": delta_lost,
        })

    return sorted(
        results,
        key=lambda x: abs(x["distance_pct"])
    )
