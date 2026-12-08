import pytest
from src.Research.Adversarial_Stress import flow_for,run,compare,SCENARIOS,POLICIES


def test_scenario_count():
    assert len(compare(n=2))==len(SCENARIOS)*len(POLICIES)


def test_declining_willingness():
    f=flow_for("price_sensitive_buy",12)
    assert f[0].willingness>f[-1].willingness


def test_unhedgeable_rejects():
    r=run("unhedgeable_buy","fixed",n=3)
    assert r["risk_declines"]==3
    assert r["accepted"]==0


def test_unhedgeable_zero_pnl():
    r=run("unhedgeable_buy","fixed",n=3)
    assert r["pnl"]==pytest.approx(0)


def test_price_sensitive_has_price_rejection():
    r=run("price_sensitive_buy","fixed",n=12)
    assert r["price_declines"]>0


def test_counts_reconcile():
    for r in compare(n=3):
        assert r["accepted"]+r["price_declines"]+r["risk_declines"]==3


def test_reproducibility():
    assert run("inventory_cap","fixed",n=3)==run("inventory_cap","fixed",n=3)


def test_nonnegative_rejections():
    for r in compare(n=2):
        assert r["risk_declines"]>=0 and r["price_declines"]>=0


def test_invalid_scenario():
    with pytest.raises(ValueError):
        flow_for("unknown")


def test_invalid_policy():
    with pytest.raises(ValueError):
        run("unhedgeable_buy","other")


def test_invalid_n():
    with pytest.raises(ValueError):
        flow_for("price_sensitive_buy",0)


def test_invalid_bool_n():
    with pytest.raises(ValueError):
        flow_for("price_sensitive_buy",True)
