"""Same-book execution comparison and market depth invariants."""
import pytest
from src.Desk.Execution_Comparison import compare_execution,make_desk,synthetic_market


def test_pnl_ordering():
    r=compare_execution()["results"]
    assert r["theoretical"]["pnl"]>r["bid_ask"]["pnl"]>r["impact"]["pnl"]


def test_all_scenarios_same_inventory_and_risk():
    r=compare_execution()["results"]
    for name in ("bid_ask","impact"):
        assert r[name]["positions"]==r["theoretical"]["positions"]
        assert r[name]["risk"]==pytest.approx(r["theoretical"]["risk"])
        assert r[name]["fills"]==r["theoretical"]["fills"]


def test_same_fees_and_mtm():
    r=compare_execution()["results"]
    for name in ("bid_ask","impact"):
        assert r[name]["fees"]==pytest.approx(r["theoretical"]["fees"])
        assert r[name]["mtm"]==pytest.approx(r["theoretical"]["mtm"])


def test_zero_spread_zero_impact_matches_theoretical():
    r=compare_execution(half_spread=0,impact_bps_per_unit=0)["results"]
    assert r["theoretical"]["pnl"]==pytest.approx(r["bid_ask"]["pnl"])
    assert r["bid_ask"]["pnl"]==pytest.approx(r["impact"]["pnl"])


def test_depth_failure():
    with pytest.raises(ValueError,match="Insufficient liquidity"):
        compare_execution(depth=1)


def test_negative_spread_rejected():
    with pytest.raises(ValueError,match="Negative"):
        synthetic_market(make_desk(),half_spread=-0.01)


def test_wider_spread_increases_execution_cost():
    tight=compare_execution(half_spread=0.01)["results"]["bid_ask"]["pnl"]
    wide=compare_execution(half_spread=0.1)["results"]["bid_ask"]["pnl"]
    assert tight>wide


def test_increasing_impact_reduces_pnl():
    low=compare_execution(impact_bps_per_unit=0)["results"]["impact"]["pnl"]
    high=compare_execution(impact_bps_per_unit=3)["results"]["impact"]["pnl"]
    assert low>high
