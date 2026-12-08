"""Liquidity outage tests: distinguish blocked execution from risk compliance."""
import pytest
from src.Research.Liquidity_Outage_Audit import audit,LIMITS


@pytest.fixture(scope="module")
def result():
    return audit()


def test_opening_position_exists(result):
    assert result["opening"]["positions"]["CLIENT_CALL_105"]==1000


def test_opening_risk_within_limits(result):
    assert all(abs(v)<=lim+1e-8 for v,lim in zip(result["opening"]["risk"],LIMITS))


def test_outage_does_not_mutate_portfolio(result):
    assert result["state_unchanged"]


def test_breach_flags_match_marked_exposures(result):
    assert result["breach_flags"]==tuple(
        abs(v)>lim+1e-8 for v,lim in zip(result["after_gap"]["risk"],LIMITS))


def test_status_is_explicit(result):
    if any(result["breach_flags"]):
        assert result["status"]=="UNRESOLVED_RISK_OUTAGE"
        assert result["hedge_status"]=="blocked"


def test_invalid_gap():
    with pytest.raises(ValueError):
        audit(gap_spot=0)


def test_invalid_inventory():
    with pytest.raises(ValueError):
        audit(inventory=True)
