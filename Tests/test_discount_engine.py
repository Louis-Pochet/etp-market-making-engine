import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))

from Engine import simulate


def test_discount_trading_and_hedging():
    df = simulate(
        product="discount_certificate",
        historical_prices=np.full(101, 100.0),
        hedging=True,
        seed=42,
        plot=False,
        max_inventory=1000,
        order_sizes=(50, 100),
        client_spread_sensitivity=0.0,
    )

    assert (df["fair_value"] > 0).all()
    assert ((df["delta"] > 0) & (df["delta"] < 1)).all()
    assert (df["product_inventory"] != 0).any()
    assert np.allclose(df["net_delta"], 0.0, atol=1e-10)
    assert np.allclose(
        df["pnl"], df["attributed_pnl"], atol=1e-7
    )


def test_discount_without_hedging():
    df = simulate(
        product="discount_certificate",
        historical_prices=np.full(101, 100.0),
        hedging=False,
        seed=42,
        plot=False,
    )

    assert (df["stock_inventory"] == 0).all()
    assert np.isfinite(df["pnl"]).all()
