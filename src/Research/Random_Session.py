"""Fresh synthetic market-making session on every invocation.

The fixed-seed calibration experiment is deliberately untouched.
Run: uv run etp-market-making-engine random-session
Replay: uv run python -m src.Research.Random_Session --seed <printed-seed>
"""

import argparse
import secrets

from src.Research.Client_Flow_MonteCarlo import requests, simulate

EVENTS = 24
SELECTED_DELTA_TRIGGER = 5.0


def run(seed: int, n_events: int = EVENTS):
    """Simulate one stochastic path using the preselected Delta-5 policy."""
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("Seed must be an integer")
    if isinstance(n_events, bool) or not isinstance(n_events, int) or n_events < 1:
        raise ValueError("n_events must be a positive integer")
    flow = requests(seed=seed, n=n_events)
    result = simulate(
        flow,
        policy="fixed",
        limits=(25.0, 2.0, 40.0),
        partial_fills=True,
        max_client_inventory=1000,
        elapsed_years=1 / 252,
        auto_rehedge=True,
        rehedge_delta_trigger=SELECTED_DELTA_TRIGGER,
    )
    return result


def demo(argv=None):
    parser = argparse.ArgumentParser(description="Fresh synthetic market-making session")
    parser.add_argument("--seed", type=int, default=None,
                        help="Replay a specific session; omitted means a new random seed")
    parser.add_argument("--events", type=int, default=EVENTS)
    args = parser.parse_args(argv)
    seed = args.seed if args.seed is not None else secrets.randbits(64)
    result = run(seed, args.events)
    print("=" * 104)
    print("QUANTITATIVE MARKET MAKING | RANDOM STOCHASTIC SESSION | SYNTHETIC")
    print(f"Seed: {seed} | Events: {args.events} | Hedging policy: Delta 5 (fixed from prior calibration)")
    print("-" * 104)
    print(f"{'Event':>5} {'Spot':>9} {'Client':>6} {'Req':>6} {'Filled':>7} {'Status':>12}"
          f" {'Rehedge':>12} {'Delta':>10} {'P&L USD':>12}")
    for row in result["rows"]:
        print(f"{row['event']:>5} {row['spot']:>9.2f} {row['side']:>6}"
              f" {row['requested']:>6} {row['filled']:>7} {row['status']:>12}"
              f" {row['rehedge_status']:>12} {row['risk'][0]:>10.2f} {row['pnl']:>12.2f}")
    print("-" * 104)
    print(f"Final P&L: {result['pnl']:+.2f} USD | Client fills: {result['accepted']}"
          f" | Filled units: {result['filled_quantity']}/{result['requested_quantity']}")
    print(f"Corrective rehedges: {result['rehedge_count']} | Hedge drag: {result['hedge_drag']:.2f} USD"
          f" | Risk-off events: {result['risk_off_events']}")
    print(f"Final Greeks (Delta, Gamma, Vega/1 vol pt): {result['final']['risk']}")
    print(f"Replay: uv run python -m src.Research.Random_Session --seed {seed}")
    print("New seed = new pseudo-random prices and client orders; same seed = identical replay.")
    print("Synthetic GBM/client demand/liquidity; no real-market calibration or guaranteed profits.")
    print("=" * 104)
    return result


if __name__ == "__main__":
    demo()
