"""Brownian bridge tests: analytical properties and edge cases."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "Risk"))
from Brownian_Bridge import crossing_probability, path_survival_probability


def test_down_barrier_formula():
    p = crossing_probability(100, 98, 90, 0.3, 1 / 252, "down")
    expected = math.exp(-2 * math.log(100 / 90) * math.log(98 / 90)
                        / (0.3 ** 2 / 252))
    assert p == pytest.approx(expected)


def test_up_down_symmetry_in_log_space():
    p_down = crossing_probability(100, 98, 90, 0.3, 1 / 252, "down")
    p_up = crossing_probability(1 / 100, 1 / 98, 1 / 90, 0.3, 1 / 252, "up")
    assert p_down == pytest.approx(p_up)


def test_endpoint_touch_is_certain():
    assert crossing_probability(100, 89, 90, 0.3, 1 / 252, "down") == 1
    assert crossing_probability(100, 111, 110, 0.3, 1 / 252, "up") == 1


def test_zero_volatility_without_touch():
    assert crossing_probability(100, 99, 90, 0, 1 / 252, "down") == 0


def test_probability_increases_with_volatility():
    low = crossing_probability(100, 99, 95, 0.2, 1 / 252, "down")
    high = crossing_probability(100, 99, 95, 0.6, 1 / 252, "down")
    assert 0 <= low < high <= 1


def test_path_survival_product():
    spots = [100, 99, 98]
    p1 = crossing_probability(100, 99, 95, 0.4, 1 / 252, "down")
    p2 = crossing_probability(99, 98, 95, 0.4, 1 / 252, "down")
    assert path_survival_probability(spots, 95, 0.4, 1 / 252, "down") == pytest.approx(
        (1 - p1) * (1 - p2)
    )


@pytest.mark.parametrize("kwargs", [
    dict(spot_start=-1, spot_end=99, barrier=90, volatility=0.3, dt=1, direction="down"),
    dict(spot_start=100, spot_end=99, barrier=90, volatility=-0.3, dt=1, direction="down"),
    dict(spot_start=100, spot_end=99, barrier=90, volatility=0.3, dt=0, direction="down"),
    dict(spot_start=100, spot_end=99, barrier=90, volatility=0.3, dt=1, direction="invalid"),
])
def test_invalid_inputs(kwargs):
    with pytest.raises(ValueError):
        crossing_probability(**kwargs)
