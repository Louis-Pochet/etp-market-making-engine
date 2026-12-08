"""Pathwise checks for barrier hedging Monte Carlo accounting."""
import sys
from pathlib import Path
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"/"Research"))
from Barrier_Hedging_PnL import simulate_barrier_hedging


def test_reproducibility_and_bridge_ko_superset():
    args=dict(n_paths=500,steps=12,seed=5)
    a=simulate_barrier_hedging(**args)
    b=simulate_barrier_hedging(**args)
    np.testing.assert_array_equal(a["pnl_difference"],b["pnl_difference"])
    assert np.all(~a["discrete"]["ko"] | a["bridge"]["ko"])
    assert np.all(a["bridge"]["ko_count"]<=1)
    assert np.all(a["discrete"]["ko_count"]<=1)


def test_zero_inventory_zero_pnl_and_cost():
    r=simulate_barrier_hedging(desk_quantity=0,n_paths=100,steps=4)
    for rule in ("discrete","bridge"):
        np.testing.assert_array_equal(r[rule]["pnl"],0)
        np.testing.assert_array_equal(r[rule]["unwind_cost"],0)


def test_hedge_cost_reduces_pnl_pathwise():
    args=dict(n_paths=500,steps=8,seed=12)
    no=simulate_barrier_hedging(hedge_cost_bps=0,**args)
    yes=simulate_barrier_hedging(hedge_cost_bps=10,**args)
    for rule in ("discrete","bridge"):
        np.testing.assert_array_equal(no[rule]["ko"],yes[rule]["ko"])
        assert np.all(yes[rule]["pnl"]<=no[rule]["pnl"]+1e-10)


def test_no_knockout_when_barrier_extremely_low():
    r=simulate_barrier_hedging(barrier=0.0001,n_paths=200,steps=4,seed=3)
    for rule in ("discrete","bridge"):
        assert not r[rule]["ko"].any()
    np.testing.assert_allclose(r["pnl_difference"],0,atol=1e-12)


@pytest.mark.parametrize("kwargs",[
    {"steps":0},{"n_paths":1},{"barrier":100},
    {"volatility":0},{"ratio":0},{"hedge_cost_bps":-1},
    {"desk_quantity":1.5},
])
def test_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        simulate_barrier_hedging(**kwargs)
