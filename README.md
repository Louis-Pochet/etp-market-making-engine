# ETP Market Making Engine

**Optimal warrant quoting under inventory risk — a synthetic, out-of-sample study.**

This Python project implements a simulated warrant market-making desk and asks a focused question: **can a quote policy chosen to balance expected P&L and P&L variance outperform a fixed bid/ask spread?**

## Trading engine

The simulator uses Black–Scholes pricing and Greeks, two-sided warrant quotes, synthetic price-sensitive client opportunities, inventory and risk limits, partial executions, Delta hedging with synthetic transaction costs, funding and cash/mark-to-market P&L. Market prices follow a geometric Brownian motion. It is an educational research environment, **not** a calibrated live trading system.

## Optimization protocol

The candidate policy jointly selects a half-spread from {0.01, 0.02, 0.03} and inventory-skew coefficient from {0, 0.000002, 0.000004}. It maximizes the training objective

`J = mean(P&L) − 0.002 × sample variance(P&L)`.

A grid search evaluates nine policies on **40 training sessions**. The selected policy is frozen and compared with a fixed half-spread of 0.02 and zero skew on **120 independent holdout sessions** of 24 client opportunities each. Both policies see identical underlying shocks and common client acceptance draws. A paired bootstrap with 2,000 resamples estimates uncertainty in the **mean P&L difference**.

The client acceptance probability is `exp(−k × max(0, quote distance to theoretical fair))`, with hypothetical sensitivity `k = 20`. This model deliberately abstracts from order queues, adverse selection and empirical order-flow calibration.

## Out-of-sample findings

| Metric (120 paired synthetic sessions) | Fixed quoting | Optimized quoting |
| --- | ---: | ---: |
| Half-spread | 0.020 | **0.030** |
| Inventory skew | 0 | **0** |
| Mean P&L per session | $158.51 | **$203.48** |
| Standard deviation of P&L | $134.51 | $130.69 |
| Risk-adjusted objective | 122.33 | **169.33** |
| 5th percentile of P&L | −$74.36 | +$6.52 |
| Filled volume / requested volume | 45.0% | 36.7% |
| Mean hedging drag | $10.40 | $8.74 |
| Mean client edge | $173.50 | $213.06 |

**Mean paired P&L difference: +$44.97 per synthetic session; paired bootstrap 95% CI [$29.67, $61.53].**

The optimized strategy trades less often but earns more per filled transaction under the assumed demand model. Importantly, the optimizer selects **zero inventory skew**: the evidence supports widening the quoted spread in this particular synthetic setting, **not** a claim that inventory skew improves profitability. The holdout objective also increases by approximately 47.00, but the bootstrap interval above applies only to the *mean P&L difference*, not to the risk-adjusted objective or the 5th percentile.

**Interpretation and limitations.** The improvement is conditional on the specified simulated order flow, market model, fixed baseline, parameter grid and risk penalty. Price sensitivity and risk aversion are hypothetical, the grid is coarse, and there is no real-market calibration or independent replication across model specifications. Statistical significance conditional on the simulator is not evidence of live trading profitability or a generally optimal market-making policy.

## Reproduce

Requires Python 3.14.7+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
uv sync --group dev
uv run etp-market-making-engine random-session
uv run python -m src.Research.Optimal_Quoting_Study
uv run python -m pytest -q
```

The random session demonstrates quoting, execution, hedging and P&L. The optimization study reports the complete training grid, selected parameters, holdout risk-return metrics and paired confidence interval. GitHub Actions runs tests and archives the study output.

## Structure

- `src/Desk/`: warrant quoting, positions, execution, hedging and P&L.
- `src/Risk/`: Greeks and risk limits.
- `src/Research/Optimal_Quoting_Study.py`: final quoting optimization and out-of-sample inference.
- `src/Research/Client_Flow_MonteCarlo.py`: common-shock simulated demand and desk engine integration.
- `Tests/`: unit, regression and integration tests.

A separate [Delta hedging study](docs/FINAL_STATISTICAL_STUDY.md) and [technical audit](docs/INTEGRATION_AUDIT.md) document earlier validation work.
