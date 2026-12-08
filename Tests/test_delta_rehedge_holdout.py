"""Tests for independent Delta hedge holdout diagnostics."""
import pytest
from src.Research.Delta_Rehedge_Holdout import empirical_quantile,tail_mean,holdout


def test_empirical_quantile_interpolates():
    assert empirical_quantile([10,0,20,30],0.5)==pytest.approx(15.)
    assert empirical_quantile([10,0,20,30],0)==0
    assert empirical_quantile([10,0,20,30],1)==30


def test_tail_mean_uses_lowest_observations():
    assert tail_mean([3,-5,2,-1,8],0.4)==pytest.approx(-3.)


def test_invalid_tail_inputs():
    with pytest.raises(ValueError):
        tail_mean([],0.05)
    with pytest.raises(ValueError):
        empirical_quantile([1],1.1)


def test_holdout_reproducible_and_paired():
    a=holdout(n_scenarios=2,n_events=3,seed=300)
    b=holdout(n_scenarios=2,n_events=3,seed=300)
    assert a==b
    for name,stats in a["diagnostics"].items():
        assert 0<=stats["loss_rate"]<=1
        assert stats["worst_5pct_mean"]<=stats["p05"]+1e-10
        assert stats["mean_rehedges"]>=0
        assert stats["mean_hedge_drag"]>=-1e-8
