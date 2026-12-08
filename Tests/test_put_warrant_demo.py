"""Put-warrant integration checks: booking, pricing, risk and accounting."""
import pytest
from src.Desk.Put_Warrant_Demo import make_put_desk, run
from src.Desk.Trading_Desk import theoretical_price


def test_put_price_and_negative_delta():
    desk = make_put_desk()
    put = desk.instruments[desk.client]
    assert put.kind == "put"
    assert theoretical_price(put) > 0
    assert put.risk()[0] < 0


def test_put_round_trip_and_cash_mtm():
    result = run()
    first, second = result["events"]
    assert first["after"]["positions"]["CLIENT_PUT_105"] == 750
    assert second["after"]["positions"]["CLIENT_PUT_105"] == 0
    assert [row["side"] for row in result["events"]] == ["SELL", "BUY"]
    assert any(q for _, q in first["hedge_trades"])
    assert any(fill.kind == "HEDGE_MARKET" for fill in result["blotter"])
    assert all(q == 0 for q in result["final"]["positions"].values())
    assert all(abs(g) < 1e-8 for g in result["final"]["risk"])
    assert result["final"]["mtm"] == pytest.approx(0.0)
    assert any(q != 0 for _, q in result["unwind_trades"])
    assert result["final"]["pnl"] == pytest.approx(
        result["final"]["cash"] + result["final"]["mtm"])
    assert all(abs(v) <= limit + 1e-8 for v, limit in
               zip(result["final"]["risk"], (25, 2, 40)))


def test_put_demo_reproducible():
    assert run() == run()


def test_put_client_edge_direction():
    first, second = run()["events"]
    assert first["price"] < first["fair"]
    assert second["price"] > second["fair"]
