"""Checks for expected portfolio barrier hedge-unwind exposure."""
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "Research"))
from Portfolio_Barrier_Risk import analyze_portfolio


def test_reproducibility_and_nonnegative_exposure():
    kwargs = dict(n_paths=300, max_steps=8, observation_steps=(1, 8))
    assert analyze_portfolio(**kwargs) == analyze_portfolio(**kwargs)
    assert all(r["expected_gross_unwind_shares"] >= 0
               and r["missed_gross_unwind_shares"] >= -1e-10
               for r in analyze_portfolio(**kwargs))


def test_signed_inventory_has_same_gross_exposure():
    base = dict(n_paths=300, max_steps=8, observation_steps=(1, 8))
    positive = analyze_portfolio(positions=(("X", 95, 100, 10),), **base)
    negative = analyze_portfolio(positions=(("X", 95, -100, 10),), **base)
    assert positive[0]["expected_gross_unwind_shares"] == negative[0]["expected_gross_unwind_shares"]
    assert positive[0]["pre_ko_delta_shares"] == -negative[0]["pre_ko_delta_shares"]


def test_zero_inventory_has_zero_exposure():
    rows = analyze_portfolio(
        positions=(("X", 95, 0, 10),), n_paths=100,
        max_steps=4, observation_steps=(1, 4)
    )
    assert all(r["expected_gross_unwind_shares"] == 0 for r in rows)


@pytest.mark.parametrize("positions", [
    (), (("X", 95, 100, 10), ("X", 90, 50, 10)),
    (("X", 101, 100, 10),), (("X", 95, 100, 0),),
])
def test_invalid_portfolios(positions):
    with pytest.raises(ValueError):
        analyze_portfolio(positions=positions, n_paths=100, max_steps=4,
                          observation_steps=(1, 4))
