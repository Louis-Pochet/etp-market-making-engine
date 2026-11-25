
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "MarketMaking"))

from Client_Order_Flow import client_order_probabilities


def test_probabilities_sum_to_one():
    p = client_order_probabilities(
        fair_value=10.0,
        bid=9.95,
        ask=10.05,
    )

    assert abs(sum(p.values()) - 1.0) < 1e-12


def test_lower_ask_increases_buy_probability():
    original = client_order_probabilities(
        fair_value=10.0,
        bid=9.95,
        ask=10.05,
    )

    improved = client_order_probabilities(
        fair_value=10.0,
        bid=9.95,
        ask=10.00,
    )

    assert improved["BUY"] > original["BUY"]


def test_higher_bid_increases_sell_probability():
    original = client_order_probabilities(
        fair_value=10.0,
        bid=9.95,
        ask=10.05,
    )

    improved = client_order_probabilities(
        fair_value=10.0,
        bid=10.00,
        ask=10.05,
    )

    assert improved["SELL"] > original["SELL"]


def test_zero_value_no_execution():
    p = client_order_probabilities(
        fair_value=0.0,
        bid=0.0,
        ask=0.0,
    )

    assert p["NONE"] == 1.0
