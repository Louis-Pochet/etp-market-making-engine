"""Accounting and reproducibility tests for discrete hedging experiment."""
import pytest
from src.Research.Discrete_Hedging_Study import (
    call_value_delta,path,hedge_path,study,FREQUENCIES,
    normal_mean_ci,paired_pnl_difference)


def test_atm_delta_between_zero_and_one():
    value,delta=call_value_delta(100,100,.25,.32)
    assert value>0
    assert 0<delta<1


def test_path_is_deterministic():
    assert path(3)==path(3)


def test_zero_cost_pnl_independent_of_spread_parameter():
    p=path(42)
    a=hedge_path(p,frequency=4,half_spread_bps=0)
    b=hedge_path(p,frequency=4,half_spread_bps=5)
    assert a["pnl"]-b["pnl"]==pytest.approx(b["costs"],abs=1e-10)


def test_costs_monotonically_reduce_pnl_same_path():
    p=path(43)
    values=[hedge_path(p,frequency=1,half_spread_bps=x) for x in (0,5,20)]
    assert values[0]["pnl"]>=values[1]["pnl"]>=values[2]["pnl"]


def test_no_intermediate_hedging_has_two_stock_trades():
    r=hedge_path(path(12),frequency=63)
    assert r["trades"]==2


def test_constant_spot_zero_vol_path_is_self_financing():
    prices=(100.,)*64
    r=hedge_path(prices,frequency=1,half_spread_bps=0)
    assert r["pnl"]==pytest.approx(call_value_delta(100,100,.25,.32)[0])


def test_summary_frequency_set():
    r=study(n_paths=3,seed=32026)
    assert set(r["summary"])==set(FREQUENCIES)


def test_study_deterministic():
    assert study(n_paths=3,seed=32026)==study(n_paths=3,seed=32026)


def test_invalid_frequency():
    with pytest.raises(ValueError):
        hedge_path(path(1),frequency=0)


def test_invalid_cost():
    with pytest.raises(ValueError):
        hedge_path(path(1),half_spread_bps=-1)


def test_invalid_paths():
    with pytest.raises(ValueError):
        study(n_paths=1)


def test_shared_terminal_spot_across_policies():
    r=study(n_paths=3)
    for i in range(3):
        assert len({r["runs"][f][i]["terminal_spot"] for f in FREQUENCIES})==1


def test_normal_mean_ci_constant_values():
    assert normal_mean_ci([2.,2.,2.])==pytest.approx((2.,2.))


def test_normal_mean_ci_rejects_one_sample():
    with pytest.raises(ValueError):
        normal_mean_ci([1.])


def test_paired_difference_is_exact_on_same_path():
    r=study(n_paths=5,seed=12,half_spread_bps=20.)
    d=paired_pnl_difference(r,5,reference=1)
    expected=[x["pnl"]-y["pnl"] for x,y in zip(r["runs"][5],r["runs"][1])]
    assert d["mean_difference"]==pytest.approx(sum(expected)/len(expected))
    assert d["n_pairs"]==5
    assert d["ci95"][0]<=d["mean_difference"]<=d["ci95"][1]


def test_paired_self_comparison_zero():
    r=study(n_paths=3)
    d=paired_pnl_difference(r,1,1)
    assert d["mean_difference"]==pytest.approx(0.)
    assert d["ci95"]==pytest.approx((0.,0.))


def test_summary_includes_mean_pnl_ci():
    r=study(n_paths=3)
    for x in r["summary"].values():
        assert x["mean_pnl_ci95"][0]<=x["mean_pnl"]<=x["mean_pnl_ci95"][1]
