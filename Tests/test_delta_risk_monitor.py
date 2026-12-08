import pytest
from src.Research.Client_Flow_MonteCarlo import Request
from src.Research.Delta_Risk_Monitor import inspect,compare


@pytest.fixture(scope="module")
def result():
    return inspect((Request(100,"BUY",500,.055),Request(101,"SELL",500,.055)))


def test_event_count(result):
    assert len(result["events"])==2


def test_spot_and_theta_present(result):
    assert all("spot_pnl" in e and "theta_pnl" in e for e in result["events"])


def test_delta_observations(result):
    assert all("delta_pretrade" in e and "delta_posttrade" in e for e in result["events"])


def test_posttrade_delta_within_limit(result):
    assert result["posttrade_delta_breaches"]==0


def test_delta_max_bound(result):
    assert result["max_abs_delta"]>=result["mean_abs_delta"]


def test_pnl_reconciliation(result):
    assert result["pnl"]==pytest.approx(
        result["spot_pnl"]+result["theta_pnl"]+
        result["funding_pnl"]+result["client_edge"]-result["hedge_drag"])


def test_event_spot_reconciles(result):
    assert sum(e["spot_pnl"] for e in result["events"])==pytest.approx(result["spot_pnl"])


def test_event_theta_reconciles(result):
    assert sum(e["theta_pnl"] for e in result["events"])==pytest.approx(result["theta_pnl"])


def test_paired_comparison():
    r=compare(n_scenarios=2,n_events=3)
    assert r["paired"]["mean_difference"]==pytest.approx(
        r["inventory"]["pnl"]-r["fixed"]["pnl"])


def test_repeatable():
    assert compare(n_scenarios=2,n_events=3)==compare(n_scenarios=2,n_events=3)


def test_bad_limit():
    with pytest.raises(ValueError):
        inspect((Request(100,"BUY",500,.055),),delta_limit=0)


def test_bad_scenarios():
    with pytest.raises(ValueError):
        compare(n_scenarios=1)


def test_bad_events():
    with pytest.raises(ValueError):
        compare(n_events=0)
