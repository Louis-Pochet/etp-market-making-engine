"""Statistical audit regression and exact matching of calibration/random-session settings."""
import pytest

from src.Research.Stochastic_Audit import audit
from src.Research.Random_Session import run
from src.Research.Client_Flow_MonteCarlo import requests, simulate
from src.Research.Delta_Rehedge_Comparison import POLICIES


def test_random_session_matches_calibration_simulation():
    seed = 12731
    direct = simulate(
        requests(seed=seed, n=5), policy="fixed", limits=(25., 2., 40.),
        partial_fills=True, max_client_inventory=1000,
        elapsed_years=1/252, auto_rehedge=True,
        rehedge_delta_trigger=POLICIES["soft_delta_5"],
    )
    via_cli = run(seed, 5)
    assert via_cli["pnl"] == direct["pnl"]
    assert via_cli["rows"] == direct["rows"]
    assert via_cli["hedge_drag"] == direct["hedge_drag"]


def test_audit_is_reproducible_and_statistically_consistent():
    a = audit(n_paths=5, seed=1000000, n_events=4)
    b = audit(n_paths=5, seed=1000000, n_events=4)
    assert a == b
    assert a["losses"] == round(a["loss_rate"]*5)
    assert a["mean_ci95"][0] <= a["mean_pnl"] <= a["mean_ci95"][1]
    assert a["loss_rate_ci95"][0] <= a["loss_rate"] <= a["loss_rate_ci95"][1]


@pytest.mark.parametrize("kwargs", [
    {"n_paths": 1}, {"n_paths": True},
    {"seed": 52026}, {"seed": 252026},
    {"seed": 51900, "n_paths": 200},
    {"n_events": 0},
])
def test_audit_rejects_invalid_or_leaking_splits(kwargs):
    with pytest.raises(ValueError):
        audit(**kwargs)
