import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))
sys.path.insert(0, str(ROOT / "src" / "Pricing"))

from Engine import simulate
from Products import turbo_short, mini_future_short


@pytest.mark.parametrize(
    "product",
    ["turbo_short", "mini_future_short"],
)
def test_short_trading_and_hedging(product, capsys):
    df = simulate(
        product=product,
        historical_prices=np.full(101, 100.0),
        hedging=True,
        seed=42,
        plot=False,
        max_inventory=1000,
        order_sizes=(50, 100),
        client_spread_sensitivity=0.0,
        hedge_cost_bps=5.0,
    )

    assert (df["order"].isin(["BUY", "SELL"])).any()
    assert (df["product_inventory"] != 0).any()

    # Short products have negative Delta before termination.
    assert np.allclose(df["delta"], -0.1)

    # Hedge offsets the product inventory Delta.
    assert np.allclose(df["net_delta"], 0.0, atol=1e-10)

    assert np.allclose(
        df["stock_inventory"],
        -df["product_inventory"] * df["delta"],
        atol=1e-10,
    )

    # P&L accounting must reconcile at every step.
    assert np.allclose(
        df["pnl"],
        df["attributed_pnl"],
        atol=1e-7,
    )

    assert df["cumulative_hedge_cost"].iloc[-1] >= 0


def test_turbo_short_knockout():
    assert turbo_short(100, 110, 110, 10) == 1.0
    assert turbo_short(110, 110, 110, 10) == 0.0
    assert turbo_short(90, 110, 110, 10, knocked_out=True) == 0.0


def test_mini_short_residual():
    assert mini_future_short(100, 110, 105, 10) == 1.0

    assert mini_future_short(
        106, 110, 105, 10,
        stopped_out=True,
        liquidation_price=107,
    ) == pytest.approx(0.3)
