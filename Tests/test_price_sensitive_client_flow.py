"""Price-sensitive demand model: common random numbers and monotonic acceptance."""
from dataclasses import replace
from src.Research.Client_Flow_MonteCarlo import Request, requests, simulate

def test_common_uniform_reproducible_without_changing_original_stream():
    a = requests(2026, 8)
    b = requests(2026, 8)
    assert a == b
    assert all(0 <= r.execution_uniform < 1 for r in a)

def test_price_sensitivity_zero_accepts_all_price_opportunities():
    flow = (Request(100., "BUY", 250, -.5, .99),)
    result = simulate(flow, price_sensitivity=0.)
    assert result["price_declines"] == 0

def test_price_sensitivity_large_rejects_expensive_quotes():
    flow = (Request(100., "BUY", 250, .5, .5),)
    result = simulate(flow, price_sensitivity=100.)
    assert result["price_declines"] == 1

def test_legacy_reservation_mode_unchanged():
    flow = (Request(100., "BUY", 250, -.5),)
    assert simulate(flow)["price_declines"] == 1
