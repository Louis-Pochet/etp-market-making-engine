import pytest

from src.Risk.Hedging_Strategy import hedge_by_threshold


@pytest.mark.parametrize(
    "net_delta, threshold, expected",
    [
        (-15, 20, 0),
        (15, 20, 0),
        (-20, 20, 0),
        (-35, 20, 35),
        (35, 20, -35),
        (-15, 0, 15),
    ],
)
def test_threshold_hedging(net_delta, threshold, expected):
    assert hedge_by_threshold(net_delta, threshold) == pytest.approx(expected)


def test_negative_threshold_rejected():
    with pytest.raises(ValueError):
        hedge_by_threshold(10, -1)
