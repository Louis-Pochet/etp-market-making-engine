"""Portfolio barrier-risk scenario under a constant-volatility GBM.

Run: uv run python src/Research/Portfolio_Barrier_Risk.py

This is expected delta-unwind exposure, NOT realized hedging P&L.
"""
from pathlib import Path
import sys
import math

sys.path.insert(0, str(Path(__file__).resolve().parent))
from Barrier_MonteCarlo import compare_barrier_monitoring


def analyze_portfolio(
    positions=None, spot=100.0, volatility=0.35, drift=0.03,
    horizon=1 / 12, n_paths=20000, max_steps=96,
    observation_steps=(1, 4, 24, 96), seed=42,
):
    """Estimate expected gross delta hedge unwind across Turbo Long positions.

    Positions are (id, barrier, signed desk quantity, ratio). All share the
    same underlying. A signed quantity can be negative (desk short Turbo).
    The risk metric sums expected absolute *individual* hedge unwinds; it
    does not assume that barriers trigger simultaneously. Each instrument
    is estimated using the same seeded GBM path ensemble.
    """
    if positions is None:
        positions = (
            ("TURBO_95", 95.0, 1000, 10.0),
            ("TURBO_90", 90.0, -1500, 10.0),
            ("TURBO_85", 85.0, 800, 10.0),
        )
    positions = tuple(positions)
    if not positions:
        raise ValueError("Portfolio must contain at least one position")
    ids = set()
    for item in positions:
        if len(item) != 4:
            raise ValueError("Each position needs id, barrier, quantity, ratio")
        product_id, barrier, quantity, ratio = item
        if not isinstance(product_id, str) or not product_id or product_id in ids:
            raise ValueError("Product IDs must be unique nonempty strings")
        ids.add(product_id)
        if not all(math.isfinite(x) for x in (barrier, quantity, ratio)):
            raise ValueError("Position values must be finite")
        if not 0 < barrier < spot or ratio <= 0:
            raise ValueError("Long Turbo barrier must be below spot; ratio positive")
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise ValueError("Desk quantity must be an integer")

    output = []
    for product_id, barrier, quantity, ratio in positions:
        rows = compare_barrier_monitoring(
            spot=spot, barrier=barrier, volatility=volatility,
            drift=drift, horizon=horizon, n_paths=n_paths,
            max_steps=max_steps, observation_steps=observation_steps,
            direction="down", seed=seed,
        )
        delta = quantity / ratio
        for row in rows:
            output.append({
                "product_id": product_id,
                "barrier": barrier,
                "desk_quantity": quantity,
                "pre_ko_delta_shares": delta,
                "steps": row["steps"],
                "discrete_ko": row["discrete"],
                "bridge_ko": row["bridge"],
                "expected_gross_unwind_shares": abs(delta) * row["bridge"],
                "missed_gross_unwind_shares": abs(delta) * row["missed_probability"],
                "missed_gross_unwind_ci95": tuple(
                    abs(delta) * bound for bound in row["missed_ci95"]
                ),
            })
    return output


def main():
    rows = analyze_portfolio()
    print("\n" + "=" * 92)
    print("ETP RESEARCH | PORTFOLIO BARRIER DELTA RISK".center(92))
    print("=" * 92)
    print("Synthetic Turbo Long portfolio | same underlying | GBM | 20,000 paths")
    print("Metric: expected GROSS shares to unwind following KO, not P&L")
    print("-" * 92)
    print(f"{'Steps':>6} {'Product':>12} {'Desk qty':>10} {'Delta':>10} "
          f"{'KO bridge':>11} {'Exp unwind':>12} {'Missed unwind':>15}")
    for r in rows:
        print(f"{r['steps']:>6} {r['product_id']:>12} {r['desk_quantity']:>10} "
              f"{r['pre_ko_delta_shares']:>10.1f} {r['bridge_ko']:>10.2%} "
              f"{r['expected_gross_unwind_shares']:>12.2f} "
              f"{r['missed_gross_unwind_shares']:>15.2f}")
    print("-" * 92)
    for steps in sorted({r["steps"] for r in rows}):
        group = [r for r in rows if r["steps"] == steps]
        print(f"Steps {steps:>3}: sum expected gross unwind "
              f"{sum(r['expected_gross_unwind_shares'] for r in group):.2f} shares; "
              f"missed by discrete monitoring "
              f"{sum(r['missed_gross_unwind_shares'] for r in group):.2f} shares")
    print("=" * 92)
    print("Do not interpret sums as net hedge flow or realized P&L.")
    print("No liquidity, gap, funding, transaction-cost or execution model.\n")


if __name__ == "__main__":
    main()
