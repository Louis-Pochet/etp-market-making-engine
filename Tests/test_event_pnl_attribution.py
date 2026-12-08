"""Event-level attribution is exact and telescopes to the final P&L."""
import pytest
from src.Desk.Demo import run


def test_event_pnl_reconciles_every_step():
    result=run()
    rows=result["rows"]
    assert len(rows)==12
    for row in rows:
        expected=(row["step_spot_pnl"]+row["step_theta_pnl"]
                  +row["step_funding_pnl"]+row["step_client_edge"]
                  -row["step_hedge_drag"])
        assert row["step_total_pnl"]==pytest.approx(expected,abs=1e-8)
        assert row["step_spot_pnl"]==pytest.approx(
            row["delta_gamma_spot_approx"]+row["spot_approx_residual"],
            abs=1e-8)
        assert row["delta_spot_approx"]==pytest.approx(
            row["delta_before_mark"]*row["spot_change"],abs=1e-8)


def test_event_components_telescope_to_total():
    result=run()
    for key,aggregate in (
        ("step_spot_pnl","spot_pnl"),
        ("step_theta_pnl","theta_pnl"),
        ("step_funding_pnl","funding_pnl"),
        ("step_client_edge","client_edge"),
        ("step_hedge_drag","hedge_drag"),
    ):
        assert sum(row[key] for row in result["rows"])==pytest.approx(
            result[aggregate],abs=1e-8)
    assert sum(row["step_total_pnl"] for row in result["rows"])==pytest.approx(
        result["pnl"],abs=1e-8)


def test_no_opening_exposure_means_zero_first_market_spot_pnl():
    result=run()
    first=result["rows"][0]
    assert all(q==0 for q in first["positions_before_mark"].values())
    assert first["step_spot_pnl"]==pytest.approx(0.)
    assert first["delta_spot_approx"]==pytest.approx(0.)
    assert first["spot_approx_residual"]==pytest.approx(0.)
