"""Paired-path Monte Carlo reproducibility and accounting summaries."""
import numpy as np
import pytest
from src.Research.Hedge_Policy_MonteCarlo import gbm_paths,monte_carlo,summarize


def test_seed_reproducibility():
    assert np.array_equal(gbm_paths(3,3,seed=7),gbm_paths(3,3,seed=7))


def test_different_seeds_change_paths():
    assert not np.array_equal(gbm_paths(3,3,seed=7),gbm_paths(3,3,seed=8))


def test_paths_positive_and_start_at_spot():
    p=gbm_paths(4,5,spot=123,seed=1)
    assert p.shape==(4,6)
    assert np.all(p>0)
    assert np.all(p[:,0]==123)


def test_zero_vol_zero_drift_flat_paths():
    assert np.all(gbm_paths(3,4,annual_vol=0,annual_drift=0)==100)


def test_summary_exact_mean_and_quantile():
    s=summarize([0,10,20,30])
    assert s["mean"]==15
    assert s["p05"]==pytest.approx(1.5)
    assert s["p01"]<=s["p05"]<=s["median"]


def test_common_paths_and_all_policies():
    r=monte_carlo(n_paths=3,n_steps=2,thresholds=(1,5),seed=7)
    assert len(r["outcomes"])==4
    assert r["paths"].shape==(3,3)
    for result in r["outcomes"].values():
        assert len(result["path_pnl"])==3
        assert np.isfinite(result["pnl"]["mean"])


def test_identical_seed_identical_policy_results():
    a=monte_carlo(n_paths=2,n_steps=1,thresholds=(5,),seed=7)
    b=monte_carlo(n_paths=2,n_steps=1,thresholds=(5,),seed=7)
    assert a["outcomes"]==b["outcomes"]


def test_flat_path_no_rehedging_with_positive_threshold():
    r=monte_carlo(n_paths=2,n_steps=2,thresholds=(5,),
                  annual_vol=0,seed=7)
    assert all(x["rehedges"]==0 for x in r["outcomes"].values())


@pytest.mark.parametrize("kwargs",[
    {"n_paths":1},{"n_steps":0},{"annual_vol":-1}])
def test_bad_simulation_parameters(kwargs):
    with pytest.raises(ValueError):
        monte_carlo(**kwargs)


def test_bad_thresholds():
    with pytest.raises(ValueError):
        monte_carlo(thresholds=(-1,))


def test_summary_requires_multiple_observations():
    with pytest.raises(ValueError):
        summarize([1])
