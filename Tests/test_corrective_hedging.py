"""Corrective hedge regression tests."""
import pytest
from src.Research.Client_Flow_MonteCarlo import Request,simulate


def flow():
    return (Request(101.74,"SELL",250,.055),
            Request(103.38,"SELL",1500,.055),
            Request(103.91,"SELL",1000,.055),
            Request(101.34,"SELL",500,.055),
            Request(102.80,"BUY",250,.055),
            Request(103.61,"SELL",750,.055),
            Request(103.53,"SELL",1000,.055),
            Request(109.51,"SELL",250,.055),
            Request(111.83,"BUY",500,.055),
            Request(113.32,"SELL",1500,.055),
            Request(114.56,"BUY",250,.055),
            Request(112.74,"SELL",1000,.055))


def run(**kwargs):
    return simulate(flow(),partial_fills=True,max_client_inventory=1000,
                    elapsed_years=1/252,auto_rehedge=True,**kwargs)


def test_pnl_reconciles_with_corrective_hedges():
    r=run()
    assert r["pnl"]==pytest.approx(r["spot_pnl"]+r["theta_pnl"]+
        r["funding_pnl"]+r["client_edge"]-r["hedge_drag"])


def test_rehedge_event_count():
    r=run()
    assert r["rehedge_count"]==sum(
        x["rehedge_status"]=="EXECUTED" for x in r["rows"])
    assert r["rehedge_blocked"]==sum(
        x["rehedge_status"]=="BLOCKED" for x in r["rows"])


def test_corrective_hedges_do_not_change_client_inventory_cap():
    r=run()
    assert all(abs(x["client_inventory"])<=1000 for x in r["rows"])


def test_rehedge_is_deterministic():
    assert run()==run()


def test_zero_depth_reports_blocked_if_needed():
    r=run(hedge_depth=0)
    assert r["rehedge_count"]==0
    assert r["pnl"]==pytest.approx(r["spot_pnl"]+r["theta_pnl"]+
        r["funding_pnl"]+r["client_edge"]-r["hedge_drag"])


def test_invalid_flag():
    with pytest.raises(ValueError):
        simulate(flow(),auto_rehedge="yes")


def test_legacy_mode_remains_available():
    r=simulate(flow(),auto_rehedge=False)
    assert r["rehedge_count"]==0
    assert r["rehedge_blocked"]==0
