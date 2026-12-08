"""Accounting and reproducibility tests for discrete hedging experiment."""
import pytest
from src.Research.Discrete_Hedging_Study import (
    call_value_delta,path,hedge_path,study,FREQUENCIES)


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
