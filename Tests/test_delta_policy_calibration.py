"""Validation of pre-registered synthetic policy calibration."""
import pytest
from src.Research.Delta_Policy_Calibration import calibrate, summarize


def test_rejects_overlapping_seed_ranges():
    with pytest.raises(ValueError, match="overlap"):
        calibrate(train_paths=3, test_paths=3, n_events=2,
                  train_seed=10, test_seed=12)


def test_rejects_invalid_penalty_and_sample_size():
    with pytest.raises(ValueError):
        calibrate(train_paths=1, test_paths=2, n_events=2)
    with pytest.raises(ValueError):
        calibrate(train_paths=2, test_paths=2, n_events=2, risk_penalty=-1)
    with pytest.raises(ValueError):
        calibrate(train_paths=2, test_paths=2, n_events=2, risk_penalty=float("nan"))


def test_selection_reproducible_and_paired():
    kw = dict(train_paths=3, test_paths=3, n_events=3,
              train_seed=100, test_seed=200)
    a = calibrate(**kw)
    assert a == calibrate(**kw)
    assert a["selected"] == max(a["train_scores"], key=a["train_scores"].get)
    assert set(a["train"]) == set(a["holdout"])
    assert 0 <= a["holdout"][a["selected"]]["loss_rate"] <= 1
    lo, hi = a["holdout_paired_vs_hard"]["ci95"]
    assert lo <= a["holdout_paired_vs_hard"]["mean_difference"] <= hi


def test_summary_requires_multiple_paths():
    with pytest.raises(ValueError):
        summarize([])
