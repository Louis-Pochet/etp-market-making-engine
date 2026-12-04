"""Statistical and structural checks for barrier Monte Carlo comparison."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "Research"))
from Barrier_MonteCarlo import compare_barrier_monitoring


def test_reproducibility():
    kwargs = dict(n_paths=500, max_steps=12, observation_steps=(1, 3, 12))
    assert compare_barrier_monitoring(**kwargs) == compare_barrier_monitoring(**kwargs)


@pytest.mark.parametrize("direction,barrier", [("down", 95.0), ("up", 105.0)])
def test_bridge_dominates_discrete_and_fine_grid(direction, barrier):
    rows = compare_barrier_monitoring(
        n_paths=2000, max_steps=24, observation_steps=(1, 4, 24),
        direction=direction, barrier=barrier
    )
    assert all(0 <= r["discrete"] <= r["bridge"] <= 1 for r in rows)
    assert rows[0]["discrete"] <= rows[1]["discrete"] <= rows[2]["discrete"]
    assert all(r["missed_probability"] >= -1e-12 for r in rows)


def test_already_knocked_out():
    rows = compare_barrier_monitoring(
        spot=100, barrier=101, n_paths=100, max_steps=4,
        observation_steps=(1, 4)
    )
    assert all(r["discrete"] == r["bridge"] == 1 for r in rows)


def test_invalid_frequency():
    with pytest.raises(ValueError):
        compare_barrier_monitoring(max_steps=10, observation_steps=(3,))


def test_invalid_direction():
    with pytest.raises(ValueError):
        compare_barrier_monitoring(direction="sideways")
