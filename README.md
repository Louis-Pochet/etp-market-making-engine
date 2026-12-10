# ETP Market Making Engine

A Python simulation of warrant market making, with a small study of bid/ask quoting and inventory risk.

The project started as an attempt to reproduce some of the decisions made by a market-making desk: pricing a warrant, quoting two-sided prices, processing client orders and managing the resulting exposure. The final experiment looks at whether changing the quotes can improve the desk's simulated P&L without taking on more risk.

## The simulation

The engine prices European warrants with Black–Scholes and calculates their Greeks. It tracks client trades, inventory, cash, Delta hedges, transaction costs and mark-to-market P&L. The underlying follows a geometric Brownian motion.

Client orders are simulated rather than taken from an exchange. Their probability of execution depends on the distance between the quoted price and theoretical value:

`P(fill) = exp(-k × max(0, quote distance))`

The sensitivity `k = 20` is an assumption, not an estimate from real order data. This matters when interpreting the results.

## Quoting experiment

I compared a fixed quoting rule with a policy selected by grid search. Two parameters can change:

- **Half-spread:** 0.01, 0.02 or 0.03.
- **Inventory skew:** 0, 0.000002 or 0.000004.

The skew shifts the quotes in response to inventory. The selection criterion penalizes P&L variance:

`J = mean(P&L) - 0.002 × sample variance(P&L)`

The nine combinations were evaluated on 40 simulated sessions. The selected parameters were then kept fixed for a separate test of 120 sessions, each with 24 client opportunities. The fixed reference policy uses a half-spread of 0.02 and no skew.

Both policies are tested on the same simulated market and client-flow shocks. I used 2,000 paired bootstrap resamples to estimate a confidence interval for the difference in average P&L.

## Results

The grid search selected a half-spread of **0.03** and **no inventory skew**.

| Measure (120 test sessions) | Fixed quotes | Selected quotes |
| --- | ---: | ---: |
| Average P&L per session | $158.51 | $203.48 |
| P&L standard deviation | $134.51 | $130.69 |
| 5th percentile of P&L | -$74.36 | $6.52 |
| Filled volume / requested volume | 45.0% | 36.7% |
| Average hedging drag | $10.40 | $8.74 |
| Risk-adjusted objective | 122.33 | 169.33 |

The paired difference in mean P&L is **+$44.97 per session**, with a **95% bootstrap confidence interval of [$29.67, $61.53]**.

In this simulation, wider quotes lead to fewer executions but a higher average P&L. The inventory-skew parameter was not selected, so the experiment does not show a benefit from skewing quotes.

These findings are conditional on the assumptions of the simulator. The client response model is not calibrated to market data, and the experiment does not account for adverse selection, order-book queues or changing competitive quotes. The parameter grid and risk penalty were chosen for the study. The confidence interval measures uncertainty within this setup; it should not be read as evidence of live trading profitability.

## Run

Python 3.14.7+ and [uv](https://docs.astral.sh/uv/) are required.

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
uv sync --group dev

# One simulated desk session
uv run etp-market-making-engine random-session

# Quoting study
uv run python -m src.Research.Optimal_Quoting_Study

# Tests
uv run python -m pytest -q
```

The quoting study prints the training results for all nine parameter combinations, the chosen policy, the test-session statistics and the bootstrap interval.

## Code

- `src/Desk/` — quotes, positions, execution, hedging and P&L.
- `src/Risk/` — Greeks and risk limits.
- `src/Research/Client_Flow_MonteCarlo.py` — simulated client demand and trading sessions.
- `src/Research/Optimal_Quoting_Study.py` — parameter selection and out-of-sample comparison.
- `Tests/` — unit and integration tests.

Earlier work on Delta hedging is retained in [the statistical study](docs/FINAL_STATISTICAL_STUDY.md). Implementation checks and known limitations are described in [the technical audit](docs/INTEGRATION_AUDIT.md).

## Background

The project draws on standard ideas from option pricing, inventory-aware market making and simulation-based inference. It is not a direct implementation of the Avellaneda–Stoikov optimal control model.

- Black, F. & Scholes, M. (1973). [*The Pricing of Options and Corporate Liabilities*](https://doi.org/10.1086/260062). Journal of Political Economy, 81(3), 637–654.
- Avellaneda, M. & Stoikov, S. (2008). [*High-frequency trading in a limit order book*](https://doi.org/10.1080/14697680701381228). Quantitative Finance, 8(3), 217–224.
- Efron, B. (1979). [*Bootstrap Methods: Another Look at the Jackknife*](https://doi.org/10.1214/aos/1176344552). Annals of Statistics, 7(1), 1–26.
