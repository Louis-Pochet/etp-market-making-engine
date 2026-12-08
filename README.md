# ETP Market Making Engine

**Synthetic equity-linked warrant market-making research prototype** — pricing, quoting, inventory management, risk-gated client fills, executable hedging, event-level P&L accounting and paired Monte Carlo policy comparisons.

> Research and education only. Not a live trading system, a calibrated market model or evidence of tradable alpha.

## Quick start

Requires Python, [uv](https://docs.astral.sh/uv/) and the project dependencies.

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
uv sync
uv run python -m pytest -q
uv run python -m src.Desk.Demo
uv run python -m src.Desk.Put_Warrant_Demo
uv run python -m src.Research.Delta_Rehedge_Comparison
uv run python -m src.Research.Delta_Rehedge_Holdout
```

**Verified on local `main` (2026-12-08): 555 tests passed in 6.73 seconds.** The added put-warrant scenario and CI workflow are new changes and must pass their own verification.

## Product scope

- **Integrated client market making:** European-style call warrant (12-event demo), plus a separate synthetic **put-warrant** round-trip with executable stock/vanilla-option hedges, Greek gates and cash/MTM reconciliation.
- **Vanilla option analytics:** Black–Scholes call and put prices and Delta/Gamma/Vega; stock as a hedge.
- **Separate barrier research:** Turbo Long knock-out monitoring and hedge-unwind scenarios, **not** an integrated live Turbo desk.
- **Not implemented as integrated client products:** Turbo Short, discount certificates, trackers or ETFs.

## Model workflow

1. **Mark:** reprice a call warrant, two option hedges and stock with Black–Scholes inputs and a synthetic underlying path.
2. **Quote:** calculate client bid/ask around theoretical value, optionally skewed by inventory and aggregate Delta.
3. **Accept:** evaluate synthetic customer reservation prices; client BUY means the desk sells the warrant.
4. **Gate:** attempt full or atomic lot-sized partial fills within the warrant inventory cap and executable hedge limits.
5. **Hedge:** use integer vanilla-option lots and stock shares, with synthetic bid/ask, liquidity, impact and fees. Approval independently checks desk and proposal Greek limits.
6. **Risk-off:** after an unresolved post-mark limit breach, block new client fills; preserve existing exposure and marked P&L.
7. **Reconcile:** report positions, cash, MTM, funding, transaction costs, Greeks, client fills and event-level P&L.

```text
Total P&L = Spot P&L + Theta P&L + Funding P&L
            + Client edge - Hedge drag
```

Spot and Theta contributions are derived from sequential repricing. Pre-move Delta/Gamma approximations are diagnostics, not substitutes for exact repricing.

## Verified desk demonstration

The 12-event seeded demo finishes at **-32.46 USD**, reconciling:

| Component | USD |
| --- | ---: |
| Spot repricing | -84.15 |
| Theta | +3.97 |
| Funding | -0.54 |
| Client execution edge | +50.00 |
| Hedge execution drag | -1.74 |
| **Total P&L** | **-32.46** |

The desk accepted 2,500 of 8,750 requested warrants and finished within its configured Greek limits. Negative P&L is possible despite passing risk gates: the desk retained market exposure between hedges.

## Delta hedge policy research

Three policies share identical exogenous GBM/client requests, a 1,000-warrant inventory cap, hard Greek limits (Delta 25, Gamma 2, Vega 40) and synthetic execution assumptions. Soft Delta thresholds 15 and 5 act as stricter *feasible posttrade targets* for corrective hedging; an optimizer decision is not a guaranteed fill.

**Exploratory set: 30 paired paths × 24 events (seed 42026).**

| Policy | Mean P&L | Std P&L | Mean corrective hedges | Mean hedge drag |
| --- | ---: | ---: | ---: | ---: |
| Hard limits only | 70.13 | 127.73 | 2.50 | 3.02 |
| Soft Delta 15 | 78.74 | 114.34 | 6.70 | 4.20 |
| Soft Delta 5 | 92.02 | 110.26 | 11.43 | 7.39 |

Paired 95% normal-approximation CIs versus hard limits include zero for both alternatives.

**Independent held-out set: 100 paired paths × 24 events (seed 142026).** The thresholds were not retuned on this holdout.

| Policy | Mean P&L | P05 | Mean of worst 5% P&L | Loss frequency | Mean abs final Delta | Mean hedges | Mean drag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hard limits only | 119.75 | -113.90 | -210.28 | 25% | 14.24 | 2.31 | 3.67 |
| Soft Delta 15 | 115.17 | -93.82 | -176.64 | 25% | 12.04 | 7.02 | 5.22 |
| Soft Delta 5 | 115.26 | -84.12 | -138.56 | 19% | 7.09 | 11.54 | 8.31 |

Paired mean P&L differences vs hard limits:
- Delta 15: **-4.58 USD**, 95% CI **[-25.30, +16.14]**
- Delta 5: **-4.48 USD**, 95% CI **[-29.50, +20.53]**

**Interpretation:** more reactive hedging increased costs and reduced observed residual Delta and downside severity in this synthetic holdout. Neither alternative demonstrated a statistically significant improvement in *mean* P&L. Lower-tail statistics are descriptive; no confidence intervals were estimated for tail differences, so statistical significance of tail improvement is **not established**. Positive average synthetic P&L depends on the artificial customer willingness model.

## Other research modules

```bash
uv run python -m src.Research.Inventory_MonteCarlo
uv run python -m src.Research.Independent_Holdout
uv run python -m src.Research.Economic_Sensitivity
uv run python -m src.Research.Liquidity_Outage_Audit
uv run python -m src.Research.Discrete_Hedging_Study
```

The independent inventory-quoting holdout did not establish a policy winner. The zero-depth liquidity outage illustrates an unresolved post-mark Greek breach and fail-closed client handling. The separate short-European-call delta-hedging study compares hedging frequency, residual Delta, turnover and transaction costs on paired simulated paths.

## Boundaries and limitations

- All customer orders, reservation prices, underlying paths and hedge liquidity are synthetic, not empirically calibrated.
- No live data, order-book queue, exchange routing, real execution or exchange-specific fee model.
- Fixed implied volatilities; no stochastic volatility surface, corporate-action lifecycle, exercise or expiry settlement in the main desk.
- Simplified funding and fill mechanics; finite integer hedge search, not an unconstrained global optimum.
- Hard risk limits constrain accepted hedges and client fills, not exogenous market gaps; zero liquidity can leave breaches unresolved.
- Risk-off blocks new client executions rather than supporting risk-reducing-only flow or operational escalation.
- Statistical intervals capture Monte Carlo sampling uncertainty **within the model**, not model risk or real-market profitability.

## Interview summary

**Problem:** A warrant market maker earns client spread while managing inventory, changing option Greeks and execution costs.

**Build:** A deterministic Python desk state machine with atomic fills, hard Greek gates, constrained option/stock hedging, auditable cash/MTM and paired Monte Carlo validation.

**Finding:** Tightening the Delta target can reduce residual risk and simulated downside, but incurs additional execution costs. On independent paths the mean P&L improvement was not statistically established.

**Next step:** market-data validation, realistic order-flow/liquidity calibration and additional downside uncertainty analysis before making market-performance claims.

For the engineering audit and outstanding research limitations, see [docs/INTEGRATION_AUDIT.md](docs/INTEGRATION_AUDIT.md).
