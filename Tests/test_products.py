import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "src" / "Pricing")
)

from Products import turbo_long, mini_future_long


def test_turbo_intrinsic_value():
    assert turbo_long(100, 90, 90, ratio=10) == pytest.approx(1.0)


def test_turbo_knockout():
    assert turbo_long(89, 90, 90, ratio=10) == 0.0
    assert turbo_long(100, 90, 90, ratio=10, knocked_out=True) == 0.0


def test_mini_future_intrinsic_value():
    assert mini_future_long(100, 90, 95, ratio=10) == pytest.approx(1.0)


def test_mini_future_stop_loss():
    assert mini_future_long(94, 90, 95, ratio=10) == 0.0
    assert mini_future_long(100, 90, 95, ratio=10, stopped_out=True) == 0.0


def test_ratio():
    assert turbo_long(100, 90, 90, ratio=5) == pytest.approx(2.0)
    assert turbo_long(100, 90, 90, ratio=10) == pytest.approx(1.0)


def test_invalid_ratio():
    with pytest.raises(ValueError):
        turbo_long(100, 90, 90, ratio=0)
