import pytest
from src.Research.Inventory_Skew_Validation import calibrate,evaluate_flows,metrics
from src.Research.Client_Flow_MonteCarlo import requests


@pytest.fixture(scope="module")
def result():
    return calibrate(n_train=3,n_test=3,n_events=5,skews=(0,0.000002))


def test_grid(result):
    assert len(result["train"])==2


def test_selected_from_grid(result):
    assert result["selected_skew"] in (0,0.000002)


def test_paired_mean_reconciles(result):
    assert result["paired"]["mean"]==pytest.approx(
        result["test_selected"]["mean_pnl"]-result["test_fixed"]["mean_pnl"])


def test_fill_rate(result):
    assert 0<=result["test_selected"]["fill_rate"]<=1


def test_disjoint_holdout(result):
    assert result["n_train"]==result["n_test"]==3


def test_zero_skew_equals_fixed():
    flows=(requests(88,3),requests(89,3))
    a=evaluate_flows(flows,0,policy="inventory")
    b=evaluate_flows(flows,0,policy="fixed")
    assert [r["pnl"] for r in a]==[r["pnl"] for r in b]
    assert metrics(a)==metrics(b)


def test_repeatable(result):
    assert calibrate(n_train=3,n_test=3,n_events=5,skews=(0,0.000002))==result


@pytest.mark.parametrize("kwargs",[
    {"n_train":1},{"n_test":1},{"n_events":0},{"cap":-1},
    {"skews":()},{"skews":(-1,)},{"risk_penalty":-1}
])
def test_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        calibrate(**kwargs)
