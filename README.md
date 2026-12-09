# ETP Market Making Engine

**How much should a market maker hedge its Delta?**

This Python project simulates a warrant market maker and compares two hedging rules: hedge only when risk limits are reached, or rebalance more frequently to keep Delta close to zero.

The question is simple: **does tighter hedging reduce large losses enough to justify its costs?**

## The model

A simulated market maker quotes European warrants using Black–Scholes, executes synthetic client orders, and manages its stock hedge. Prices follow a geometric Brownian motion. Each trade updates inventory, Greeks, cash and mark-to-market P&L. Hedging uses synthetic bid/ask prices and incurs execution costs.

The main experiment compares the same 1,000 market and client-flow scenarios under both policies (24 events per scenario). The Delta-5 threshold was chosen on separate training simulations, **before** this final comparison.

## What I found

| Measure, 1,000 paired simulations | Hedge at hard limits | Rehedge toward Delta 5 |
| --- | ---: | ---: |
| Average P&L of the worst 5% of sessions | −$235.89 | **−$151.48** |
| Sessions with a loss | 23.5% | 19.7% |

The difference in the worst-5% average is **+$84.41** in favor of Delta 5. A paired bootstrap gives a **95% confidence interval of [+$50.55, +$117.51]**.

There is a trade-off: Delta 5 produces **$13.63 less average P&L** per simulated session (paired 95% CI [−$22.76, −$4.50]) and **$4.68 more hedging costs**.

**Conclusion:** In this synthetic model, tighter Delta hedging significantly improves the lower tail of the P&L distribution, but reduces average P&L. It is a risk-management choice, not a free improvement.

The full experimental protocol, calculations and statistical limitations are in [the research note](docs/FINAL_STATISTICAL_STUDY.md). These results do **not** establish profitability or performance in live markets.

## Run it

Requires Python 3.14.7+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
uv sync --group dev
uv run etp-market-making-engine random-session
uv run python -m src.Research.Final_Paired_Inference
uv run python -m pytest -q
```

The random session shows a single simulated trading day with quotes, client fills, hedges and P&L. The statistical study reproduces the 1,000 paired simulations and confidence intervals; it takes several minutes. Automated regression and integration tests run in GitHub Actions.

## Project structure

- `src/Desk/`: quoting, positions, execution, hedging and P&L.
- `src/Risk/`: Greeks and risk limits.
- `src/Research/`: simulation, policy comparison and statistical inference.
- `Tests/`: unit and integration tests.

The repository focuses on Delta hedging and statistical inference. Older unrelated turbo, discount-certificate and barrier demonstrations were removed from the current tree; they remain recoverable in Git history. For implementation checks and model limitations, see [the technical audit](docs/INTEGRATION_AUDIT.md).
