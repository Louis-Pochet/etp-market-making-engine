"""Intraday rehedging risk, accounting and stale-quote tests."""
import pytest
from src.Desk.Intraday_Rehedging import simulate_intraday
from src.Desk.Execution_Comparison import make_desk


def test_all_policies_reconcile_cash_and_mtm():
    for policy in ("never","threshold","always"):
        run=simulate_intraday(policy=policy)
        for row in run["rows"]:
            assert row["pnl"]==pytest.approx(row["cash"]+row["mtm"])


def test_pnl_attribution_telescopes():
    for policy in ("never","threshold","always"):
        run=simulate_intraday(policy=policy)
        rows=run["rows"]
        total=sum(r["market_pnl"]+r["execution_pnl"] for r in rows[1:])
        assert run["final"]["pnl"]-run["initial"]["pnl"]==pytest.approx(total)


def test_never_does_not_rehedge():
    run=simulate_intraday(policy="never")
    assert not any(row["hedged"] for row in run["rows"][1:])
    assert run["final"]["fills"]==run["initial"]["fills"]


def test_always_checks_each_step():
    run=simulate_intraday(policy="always")
    assert all(row["hedged"] for row in run["rows"][1:])


def test_high_threshold_skips_rehedging():
    run=simulate_intraday(policy="threshold",delta_trigger=1e9)
    assert not any(row["hedged"] for row in run["rows"][1:])


def test_zero_threshold_matches_always_on_nontrivial_path():
    a=simulate_intraday(policy="always")
    b=simulate_intraday(policy="threshold",delta_trigger=0)
    assert a["final"]["pnl"]==pytest.approx(b["final"]["pnl"])


def test_market_move_invalidates_proposal_without_cash_or_fill():
    d=make_desk()
    d.client_trade("BUY",5000,1)
    p=d.propose()
    before=d.snapshot()
    after=d.mark_market(103)
    assert after["cash"]==before["cash"]
    assert after["fills"]==before["fills"]
    with pytest.raises(ValueError,match="Stale"):
        d.approve_hedge(p)


def test_mark_market_advances_maturity_and_updates_risk():
    d=make_desk()
    d.client_trade("BUY",1000,1)
    old=d.snapshot()
    new=d.mark_market(103,elapsed_years=1/252)
    assert d.instruments[d.client].maturity==pytest.approx(0.5-1/252)
    assert new["risk"]!=old["risk"]


@pytest.mark.parametrize("spots",[(100,), (100,0), (100,float("nan"))])
def test_bad_spots_rejected(spots):
    with pytest.raises(ValueError):
        simulate_intraday(spots=spots)


def test_maturity_expiry_rejected():
    d=make_desk()
    with pytest.raises(ValueError,match="Maturity"):
        d.mark_market(100,elapsed_years=0.5)


def test_bad_policy_rejected():
    with pytest.raises(ValueError,match="policy"):
        simulate_intraday(policy="sometimes")
