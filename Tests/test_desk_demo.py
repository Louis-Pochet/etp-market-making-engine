import pytest
from src.Desk.Demo import run


@pytest.fixture(scope="module")
def result():
    return run()


def test_session_has_events(result):
    assert len(result["rows"])==12


def test_reproducible(result):
    assert run()==result


def test_quantity_reconciliation(result):
    assert result["filled_quantity"]==sum(x["filled"] for x in result["rows"])


def test_pnl_reconciliation(result):
    assert result["pnl"]==pytest.approx(
        result["spot_pnl"]+result["theta_pnl"]+result["funding_pnl"]+
        result["client_edge"]-result["hedge_drag"])


def test_inventory_limit(result):
    assert all(abs(x["client_inventory"])<=1000 for x in result["rows"])


def test_risk_limits(result):
    assert all(all(abs(v)<=lim+1e-7 for v,lim in zip(x["risk"],(25,2,40)))
               for x in result["rows"])


def test_fill_statuses(result):
    assert all(x["status"] in ("FILLED","PARTIAL","RISK","PRICE") for x in result["rows"])


def test_inventory_policy():
    assert run(n_events=3,policy="inventory")["policy"]=="inventory"
