import pytest
from src.Research.Quote_Calibration import calibrate,score,evaluate
from src.Research.Client_Flow_MonteCarlo import requests


def test_score_constant():
    assert score([{"pnl":5},{"pnl":5}])==5


def test_score_penalizes_dispersion():
    assert score([{"pnl":0},{"pnl":10}])<5


def test_evaluate_zero_skew_equals_fixed():
    flows=(requests(seed=1,n=3),requests(seed=2,n=3))
    inventory=evaluate(flows,0)
    fixed=evaluate(flows,0,policy="fixed")
    for left,right in zip(inventory,fixed):
        assert left["policy"]=="inventory"
        assert right["policy"]=="fixed"
        assert {k:v for k,v in left.items() if k!="policy"}=={k:v for k,v in right.items() if k!="policy"}


def test_calibrate_reproducible():
    assert calibrate(2,2,4,skews=(0,0.000002))==calibrate(
        2,2,4,skews=(0,0.000002))


def test_selected_from_grid():
    r=calibrate(2,2,4,skews=(0,0.000001))
    assert r["selected_skew"] in (0,0.000001)


def test_paired_mean_reconciles():
    t=calibrate(3,3,5,skews=(0,0.000002))["test"]
    assert t["paired_mean"]==pytest.approx(
        t["selected_mean"]-t["fixed_mean"])


def test_zero_skew_exact_holdout_match():
    t=calibrate(2,2,5,skews=(0,))["test"]
    assert t["paired_mean"]==0
    assert t["ci95_low"]==0
    assert t["ci95_high"]==0


def test_bad_training_size():
    with pytest.raises(ValueError):
        calibrate(1,2,5)


def test_bad_test_size():
    with pytest.raises(ValueError):
        calibrate(2,1,5)


def test_bad_grid():
    with pytest.raises(ValueError):
        calibrate(2,2,5,skews=(-1,))


def test_empty_grid():
    with pytest.raises(ValueError):
        calibrate(2,2,5,skews=())


def test_bad_penalty():
    with pytest.raises(ValueError):
        calibrate(2,2,5,risk_penalty=-1)
