import pytest

from src.Risk.Portfolio_Risk import PortfolioRiskTracker
from src.Risk.Portfolio_PnL import PortfolioPnL


@pytest.fixture
def positions():
    return [
        {
            "id": "TL01",
            "type": "turbo_long",
            "qty": -2000,
            "barrier": 90,
            "financing": 90,
            "ratio": 10,
        },
        {
            "id": "TL02",
            "type": "turbo_long",
            "qty": -1500,
            "barrier": 98,
            "financing": 90,
            "ratio": 10,
        },
        {
            "id": "ML01",
            "type": "mini_long",
            "qty": -1000,
            "barrier": 98,
            "financing": 90,
            "ratio": 10,
        },
        {
            "id": "TS01",
            "type": "turbo_short",
            "qty": 1200,
            "barrier": 110,
            "financing": 110,
            "ratio": 10,
        },
        {
            "id": "MS01",
            "type": "mini_short",
            "qty": 800,
            "barrier": 105,
            "financing": 110,
            "ratio": 10,
        },
    ]


def test_initial_delta_neutrality(positions):
    tracker = PortfolioRiskTracker(
        positions,
        initial_spot=100,
        stock_hedge=650,
    )

    initial = tracker.history[0]

    assert initial["product_delta"] == pytest.approx(-650)
    assert initial["net_delta"] == pytest.approx(0)


def test_barrier_is_irreversible(positions):
    tracker = PortfolioRiskTracker(
        positions,
        initial_spot=100,
        stock_hedge=650,
    )

    j1 = tracker.update(97)
    j2 = tracker.update(101)

    assert set(j1["newly_stopped"]) == {"TL02", "ML01"}
    assert j2["newly_stopped"] == []
    assert j2["product_delta"] == pytest.approx(-400)
    assert tracker.stopped_ids == {"TL02", "ML01"}


def test_hedge_rebalances_portfolio(positions):
    tracker = PortfolioRiskTracker(
        positions,
        initial_spot=100,
        stock_hedge=650,
    )

    j1 = tracker.update(97)

    assert j1["hedge_trade"] == pytest.approx(-250)

    tracker.execute_hedge(j1["hedge_trade"])

    j2 = tracker.update(101)

    assert j2["stock_hedge"] == pytest.approx(400)
    assert j2["net_delta"] == pytest.approx(0)
    assert j2["hedge_trade"] == pytest.approx(0)


def test_initial_pnl_is_zero(positions):
    desk = PortfolioPnL(
        positions,
        initial_spot=100,
        hedge_cost_bps=0,
    )

    assert desk.history[0]["pnl"] == pytest.approx(0)


def test_deferred_mini_settlement():
    positions = [
        {
            "id": "ML01",
            "type": "mini_long",
            "qty": 1000,
            "barrier": 98,
            "financing": 90,
            "ratio": 10,
        }
    ]

    desk = PortfolioPnL(
        positions,
        initial_spot=100,
        hedge_cost_bps=0,
    )

    j1 = desk.update(97)

    assert j1["pending_minis"] == ["ML01"]
    assert j1["pending_mtm"] == pytest.approx(700)
    assert j1["stock_hedge"] == pytest.approx(0)

    j2 = desk.update(
        101,
        liquidations={"ML01": 96},
    )

    assert j2["pending_minis"] == []
    assert j2["pending_mtm"] == pytest.approx(0)
    assert j2["etp_cash"] == pytest.approx(-400)

    # Initial short stock hedge: -100 shares at 100.
    # Cover at 97 -> +300 hedge P&L.
    # ETP P&L: 600 - 1000 = -400.
    # Consolidated P&L = -100.
    assert j2["pnl"] == pytest.approx(-100)


def test_settlement_cannot_be_booked_twice():
    positions = [
        {
            "id": "ML01",
            "type": "mini_long",
            "qty": 1000,
            "barrier": 98,
            "financing": 90,
            "ratio": 10,
        }
    ]

    desk = PortfolioPnL(
        positions,
        initial_spot=100,
        hedge_cost_bps=0,
    )

    desk.update(97, liquidations={"ML01": 96})

    with pytest.raises(ValueError):
        desk.update(101, liquidations={"ML01": 96})


def test_client_buy_updates_inventory_hedge_and_pnl():
    desk = PortfolioPnL(
        [{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 90,
            "financing": 90,
            "ratio": 10,
        }],
        initial_spot=100,
        hedge_cost_bps=0,
    )

    result = desk.execute_client_order(
        product_id="TL01",
        side="BUY",
        quantity=100,
        price=1.01,
        spot=100,
    )

    assert desk.positions[0]["qty"] == -100
    assert result["etp_cash"] == pytest.approx(101)
    assert result["stock_hedge"] == pytest.approx(10)
    assert result["pnl"] == pytest.approx(1)


def test_client_round_trip_captures_spread():
    desk = PortfolioPnL(
        [{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 90,
            "financing": 90,
            "ratio": 10,
        }],
        initial_spot=100,
        hedge_cost_bps=0,
    )

    desk.execute_client_order("TL01", "BUY", 100, 1.01, 100)
    result = desk.execute_client_order("TL01", "SELL", 100, 0.99, 100)

    assert desk.positions[0]["qty"] == 0
    assert result["stock_hedge"] == pytest.approx(0)
    assert result["pnl"] == pytest.approx(2)


def test_client_order_rejected_after_barrier():
    desk = PortfolioPnL(
        [{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 98,
            "financing": 90,
            "ratio": 10,
        }],
        initial_spot=100,
        hedge_cost_bps=0,
    )

    desk.update(97)

    with pytest.raises(ValueError):
        desk.execute_client_order("TL01", "BUY", 100, 0.80, 97)


def test_simulation_net_delta_after_client_hedging():
    from src.Simulation.Engine import simulate_portfolio

    positions = [{
        "id": "TL01",
        "type": "turbo_long",
        "qty": 0,
        "barrier": 90,
        "financing": 90,
        "ratio": 10,
    }]

    df = simulate_portfolio(
        positions=positions,
        spot_path=[100, 100, 100],
        client_orders_by_step={
            1: [{
                "product_id": "TL01",
                "side": "BUY",
                "quantity": 100,
            }],
            2: [{
                "product_id": "TL01",
                "side": "SELL",
                "quantity": 100,
            }],
        },
        hedge_cost_bps=0,
        plot=False,
    )

    assert df["stock_hedge"].tolist() == [0, 10, 0]
    assert df["net_delta"].tolist() == pytest.approx([0, 0, 0])
    assert df["pnl"].iloc[-1] == pytest.approx(0.40)


def test_client_spread_pnl_reconciliation():
    desk = PortfolioPnL(
        [{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 90,
            "financing": 90,
            "ratio": 10,
        }],
        initial_spot=100,
        hedge_cost_bps=0,
    )

    desk.execute_client_order("TL01", "BUY", 100, 1.0025, 100)
    result = desk.execute_client_order(
        "TL01", "SELL", 100, 0.9985, 100
    )

    assert len(desk.client_trades) == 2

    assert desk.client_trades[0]["spread_pnl"] == pytest.approx(0.25)
    assert desk.client_trades[1]["spread_pnl"] == pytest.approx(0.15)

    assert desk.cumulative_spread_pnl == pytest.approx(0.40)
    assert result["pnl"] == pytest.approx(0.40)

    assert (
        result["pnl"] - desk.cumulative_spread_pnl
    ) == pytest.approx(0)


def test_pnl_reconciliation_with_market_move_and_costs():
    desk = PortfolioPnL(
        [{
            "id": "TL01",
            "type": "turbo_long",
            "qty": 0,
            "barrier": 90,
            "financing": 90,
            "ratio": 10,
        }],
        initial_spot=100,
        hedge_cost_bps=5,
    )

    desk.execute_client_order(
        "TL01", "BUY", 100, 1.01, 100
    )

    desk.update(102)

    result = desk.execute_client_order(
        "TL01", "SELL", 100, 1.19, 102
    )

    assert len(desk.client_trades) == 2

    # Spread: +1 on BUY, +1 on SELL.
    assert desk.cumulative_spread_pnl == pytest.approx(2)

    # The ETP inventory is closed and the stock hedge unwound.
    assert desk.positions[0]["qty"] == 0
    assert result["stock_hedge"] == pytest.approx(0)

    # Cash and mark-to-market must reconcile exactly.
    reconstructed_pnl = (
        result["etp_cash"]
        + result["hedge_cash"]
        + result["etp_mtm"]
        + result["hedge_mtm"]
        + result["pending_mtm"]
    )

    assert result["pnl"] == pytest.approx(reconstructed_pnl)

    # Spread P&L is not the same as total P&L
    # when hedge execution costs are present.
    assert result["pnl"] < desk.cumulative_spread_pnl
