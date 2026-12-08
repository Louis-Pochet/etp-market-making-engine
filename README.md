# ETP Market Making Engine

A reproducible Python research and simulation project modelling the operational workflow of a synthetic equity-linked warrant market-making desk.

**Status:** research prototype, not a live trading system. Market data, customer requests, bid/ask liquidity and reservation prices are simulated. No live connectivity or empirically calibrated order-flow model.

## Quick start

Requirements: Python environment with `uv` and the project's dependencies installed.

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
git checkout feature/brownian-bridge-barrier-risk
uv sync
uv run python -m pytest -q
uv run python -m src.Desk.Demo
```

The latest feature work is on `feature/brownian-bridge-barrier-risk`, pending validation and merge to `main`.

## What the desk simulation does

1. **Mark to market:** reprice a call warrant, two option hedges and an underlying stock using synthetic spot paths and Black–Scholes inputs.
2. **Quote:** compute client bid/ask prices from theoretical value, half-spread and optional inventory or Delta skew.
3. **Client response:** test the client's synthetic reservation price. Client BUY means the desk sells the warrant; client SELL means the desk buys.
4. **Pretrade gate:** attempt an atomic full or lot-sized partial fill, subject to client inventory and executable hedge constraints.
5. **Hedge:** use stock and vanilla options to manage aggregate Delta/Gamma/Vega, subject to synthetic bid/ask, depth and fees. The approval boundary checks both desk limits and any stricter proposal limits.
6. **Risk-off:** after an unresolved post-mark breach, suspend new client executions; keep existing exposure and marked P&L visible.\n7. **Book and reconcile:** maintain cash, positions, marked value, funding and an auditable P&L attribution.

The simulator does not guarantee that the book remains within limits after an exogenous market move; a position can drift through a limit before the next accepted transaction.

## Reproducible demos

```bash
uv run python -m src.Desk.Demo
uv run python -m src.Research.Delta_Risk_Monitor
uv run python -m src.Research.Inventory_MonteCarlo
uv run python -m src.Research.Inventory_Skew_Validation
uv run python -m src.Research.Quote_Economics_Audit\nuv run python -m src.Research.Independent_Holdout\nuv run python -m src.Research.Economic_Sensitivity\nuv run python -m src.Research.Liquidity_Outage_Audit\nuv run python -m src.Research.Discrete_Hedging_Study
```

The main desk demo runs 12 seeded client requests, with a 1,000-warrant inventory cap, optional partial fills, a synthetic hedge market and daily funding/theta accrual. It prints an event ledger and reconciles final P&L.

## Key accounting identity

```text
Total P&L = Spot P&L + Theta P&L + Funding P&L
            + Client edge - Hedge drag
```

Spot and Theta are obtained from sequential exact revaluations, not from a first-order Delta approximation. Hedge drag includes the execution impact of the synthetic hedge implementation. All quantities and contract multipliers are defined in the Python instruments; the example is not calibrated to a real warrant listing.

## Research findings and interpretation

In one 40-path paired inventory Monte Carlo (24 requests per path, 1,000-warrant cap), the fixed quoting policy averaged $142.01 P&L versus $115.55 for inventory-skewed quoting. The paired mean difference was -$26.45, with a normal-approximation 95% confidence interval [-$53.99, +$1.09]. This is **not** evidence that fixed quotes outperform inventory-aware quotes in live markets.

In a separate 24-train/24-test calibration, a small positive inventory skew was selected on training paths, but underperformed fixed quoting on the untouched test paths. Results are sensitive to the artificial demand process, parameter grid, hedging rules and small simulation samples.

## Additional validation results (synthetic only)\n\n- Independent holdout (100 paired paths, 24 events): fixed quoting mean P&L $131.53, inventory $133.18, inventory-risk $132.16; paired 95% confidence intervals for both alternatives versus fixed included zero. No demonstrated policy winner.\n- Economic sensitivity (30 paths per scenario): lower client willingness reduced mean fill rate from 38.1% to 16.8%; higher realized volatility worsened the fifth percentile of P&L. These are descriptive small-sample stress results, not calibration.\n- Zero-depth liquidity outage: Delta rose from 24.919 to 60.227 against a limit of 25 following a spot gap to 125; corrective hedge was blocked and the marked book remained unchanged.\n- Discrete hedging (300 paired paths, short ATM European call, 63 steps, zero transaction costs): per-step delta rebalancing had P&L standard deviation $0.7772 versus $5.2117 without intermediate rebalancing. At 20 bps stock half-spread, per-step rebalancing cost averaged $0.7056 versus $0.4326 for rebalancing every five steps. No statistical superiority claim without paired uncertainty analysis.\n\nSee `docs/INTEGRATION_AUDIT.md` for remaining completion gates.\n\n## Known limitations

- No live data, exchange order book, queue priority, exchange fees or actual order routing.
- Customer requests are exogenous, with uniform synthetic willingness-to-trade rather than calibrated demand elasticity.
- Fixed implied volatility assumptions; no stochastic volatility surface, dividend/corporate-action lifecycle or expiry settlement.
- Simplified funding, liquidity, hedging and fill logic; bounded hedge search is not a global optimum.\n- Risk-off currently suspends new client executions rather than allowing risk-reducing-only client flow; no supervisory escalation or exchange halt integration.\n- The execution approval boundary requires a fully within-limits resulting book; a dedicated partial corrective hedge workflow for unresolvable breaches is not yet implemented.
- Confidence intervals quantify uncertainty *within the synthetic model*, not model risk or out-of-sample market profitability.
- The system is a research prototype and should not be used for real trading.

## Interview explanation

**Problem:** A market maker must quote two-sided prices, manage inventory and hedge a changing options portfolio while respecting risk and liquidity constraints.

**Implementation:** A Python desk state machine processes synthetic client orders, applies price acceptance and pretrade risk checks, executes partial fills and synthetic hedges, and reconciles P&L across spot, time decay, funding and execution.

**Result:** Paired Monte Carlo and held-out calibration show that inventory-aware quotes can increase fills without increasing profitability under these assumptions.

**What I learned:** Good inventory management cannot be evaluated on fill rate alone; execution economics, residual Greeks, demand assumptions and out-of-sample validation matter.

## Tests

```bash
uv run python -m pytest -q
```

Run the test suite after each change. The latest feature additions must be validated locally before claiming a final passing count.
