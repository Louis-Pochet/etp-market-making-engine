import pytest
from src.Research.Inventory_MonteCarlo import evaluate


@pytest.fixture(scope="module")
def result():
    return evaluate(n_scenarios=3,n_events=6,inventory_cap=1000)


def test_policies(result):
    assert set(result["summaries"])=={"fixed","inventory","inventory_risk"}


def test_paired(result):
    assert set(result["paired_vs_fixed"])=={"inventory","inventory_risk"}


def test_count(result):
    assert all(len(s["runs"])==3 for s in result["summaries"].values())


def test_rates(result):
    assert all(0<=r["fill_rate"]<=1 for s in result["summaries"].values()
               for r in s["runs"])


def test_inventory_limit(result):
    assert all(r["peak_inventory"]<=1000 for s in result["summaries"].values()
               for r in s["runs"])


def test_quantity_bounds(result):
    assert all(0<=r["filled_quantity"]<=r["requested_quantity"]
               for s in result["summaries"].values() for r in s["runs"])


def test_reproducibility(result):
    assert evaluate(n_scenarios=3,n_events=6,inventory_cap=1000)==result


def test_legacy_mode():
    r=evaluate(n_scenarios=2,n_events=4,partial_fills=False)
    assert all(x["partial"]==0 for s in r["summaries"].values() for x in s["runs"])


@pytest.mark.parametrize("kwargs",[
    {"n_scenarios":1},{"n_events":0},{"inventory_cap":-1},
    {"partial_fills":1},{"elapsed_years":-1}
])
def test_bad_inputs(kwargs):
    with pytest.raises(ValueError):
        evaluate(**kwargs)
