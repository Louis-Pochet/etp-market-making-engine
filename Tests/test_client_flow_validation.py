import pytest
from src.Research.Client_Flow_Validation import (
    quantile,summarize_runs,paired_difference,validate)


def test_quantile_endpoints():
    assert quantile([4,1,2],0)==1
    assert quantile([4,1,2],1)==4


def test_quantile_interpolation():
    assert quantile([0,10],.25)==pytest.approx(2.5)


def test_quantile_invalid():
    with pytest.raises(ValueError):
        quantile([],.5)


def test_summary_constant_pnl():
    r=summarize_runs([{"pnl":2,"accepted":1,"hedges":0,
                       "hedge_drag":0,"risk_declines":0}]*3)
    assert r["std_pnl"]==0 and r["p05"]==2


def test_paired_constant_shift():
    a=[{"pnl":v+5} for v in (1,2,3,4)]
    b=[{"pnl":v} for v in (1,2,3,4)]
    r=paired_difference(a,b)
    assert r["mean_difference"]==5
    assert r["ci95_low"]==5 and r["ci95_high"]==5
    assert r["win_rate"]==1


def test_paired_identical():
    a=[{"pnl":1},{"pnl":3}]
    r=paired_difference(a,a)
    assert r["mean_difference"]==0 and r["tie_rate"]==1


def test_paired_invalid_lengths():
    with pytest.raises(ValueError):
        paired_difference([{"pnl":1}],[{"pnl":1}])


def test_validation_reconciles_difference():
    r=validate(3,6)
    for p,x in r["paired"].items():
        assert x["mean_difference"]==pytest.approx(
            r["summary"][p]["mean_pnl"]-r["summary"]["fixed"]["mean_pnl"])


def test_validation_reproducible():
    assert validate(2,5)==validate(2,5)


def test_zero_skews_identical():
    r=validate(2,5,inventory_skew=0,delta_skew=0)
    for x in r["paired"].values():
        assert x["mean_difference"]==0
        assert x["tie_rate"]==1


def test_bad_scenario_count():
    with pytest.raises(ValueError):
        validate(1,5)


def test_bad_skew():
    with pytest.raises(ValueError):
        validate(2,5,inventory_skew=-1)
