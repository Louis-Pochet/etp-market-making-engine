"""Reliability tests for the ETP market-making engine."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))
sys.path.insert(0, str(ROOT / "src" / "MarketMaking"))

from Engine import simulate
from Inventory_Management import inventory_adjusted_quote


@pytest.fixture(scope="module")
def simulations():
    """Run all products on a common market path."""
    return {
        product: simulate(
            product=product,
            hedging=True,
            seed=42,
            n_steps=100,
            plot=False,
        )
        for product in ("option", "turbo", "mini_future")
    }


def test_identical_market_paths(simulations):
    """All products must experience identical spot movements."""
    reference = simulations["option"]["spot"].to_numpy()

    for df in simulations.values():
        np.testing.assert_array_equal(
            df["spot"].to_numpy(),
            reference,
        )


def test_barrier_deactivation_is_permanent(simulations):
    """Knocked-out or stopped-out products cannot reactivate."""
    for product in ("turbo", "mini_future"):
        active = simulations[product]["product_active"].astype(bool)

        assert not active.iloc[-1]
        assert not (
            (~active.shift(1, fill_value=True)) & active
        ).any()


def test_quotes_are_non_negative():
    """Bid and Ask must remain non-negative and ordered."""
    for fair_value in (0.01, 0.1, 1.0, 10.0):
        for inventory in (-5000, 0, 5000):
            quote = inventory_adjusted_quote(
                fair_value=fair_value,
                vega=0.0,
                inventory=inventory,
            )

            assert 0 <= quote["bid"] <= quote["ask"]


def test_delta_hedging(simulations):
    """A fully hedged portfolio must have near-zero net delta."""
    for df in simulations.values():
        assert np.allclose(
            df["net_delta"].to_numpy(),
            0.0,
            atol=1e-8,
        )


def test_pnl_is_finite(simulations):
    """Simulated P&L must contain no NaN or infinite values."""
    for df in simulations.values():
        assert np.isfinite(df["pnl"].to_numpy()).all()


def test_mini_future_residual_value_and_no_reactivation():
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src" / "Simulation"))
    from Engine import simulate

    # Stop-loss at 95, financing level at 90.
    # The price rebounds after the stop-loss event.
    prices = [100, 98, 94, 110, 120]

    df = simulate(
        product="mini_future",
        historical_prices=prices,
        hedging=False,
        seed=42,
        plot=False,
    )

    # Active before stop-loss, permanently inactive afterward.
    assert df["product_active"].tolist() == [
        True, True, False, False, False
    ]

    # Residual settlement value is 0.40 per contract.
    # After settlement, the outstanding contract value is zero.
    assert (df["fair_value"].iloc[2:] == 0.0).all()

    # Settlement occurs at most once, including after a rebound.
    assert (df["settlement_cash_flow"].iloc[3:] == 0.0).all()

    # Product inventory remains closed after settlement.
    assert (df["product_inventory"].iloc[2:] == 0).all()

    # P&L attribution remains consistent.
    assert np.allclose(
        df["pnl"],
        df["attributed_pnl"],
        atol=1e-7,
    )

    # No customer trading after stop-loss.
    assert (df["order"].iloc[2:] == "NONE").all()

    # No residual delta exposure after deactivation.
    assert (df["delta"].iloc[2:] == 0).all()


def test_pnl_attribution_reconciliation():
    import sys
    from pathlib import Path
    import numpy as np

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src" / "Simulation"))
    from Engine import simulate

    for product in ("option", "turbo", "mini_future"):
        for hedging in (False, True):
            df = simulate(
                product=product,
                hedging=hedging,
                seed=42,
                n_steps=100,
                plot=False,
            )

            expected_pnl = (
                df["spread_pnl"].cumsum()
                + df["market_pnl"].cumsum()
                - df["hedge_cost"].cumsum()
            )

            np.testing.assert_allclose(
                df["pnl"].to_numpy(),
                expected_pnl.to_numpy(),
                atol=1e-7,
                rtol=0,
            )
