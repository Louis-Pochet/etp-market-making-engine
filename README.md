# ETP Market Making Engine

A reproducible Python research and simulation project modelling the operational workflow of a synthetic equity-linked warrant market-making desk.

**Status:** research prototype, not a live trading system. Market data, customer requests, bid/ask liquidity and reservation prices are simulated. No live connectivity or empirically calibrated order-flow model.

## Quick start

Requirements: Python environment with `uv` and the project's dependencies installed.

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
uv sync
uv run python -m pytest -q
uv run python -m src.Desk.Demo
```

The feature work is currently on `feature/brownian-bridge-barrier-risk`, pending merge to `main`. To run the latest feature branch after cloning, use `git checkout feature/brownian-bridge-barrier-risk` before `uv sync`.

## What the desk simulation does

1. **Mark to market:** reprice a call warrant, two option hedges and an underlying stock using synthetic spot paths and Black–Scholes inputs.
2. **Quote:** compute client bid/ask prices from theoretical value, half-spread and optional inventory or Delta skew.
3. **Client response:** test the client's synthetic reservation price. Client BUY means the desk sells the warrant; client SELL means the desk buys.
4. **Pretrade gate:** attempt an atomic full or lot-sized partial fill, subject to client inventory and executable hedge constraints.
5. **Hedge:** use stock and vanilla options to manage aggregate Delta/Gamma/Vega, subject to synthetic bid/ask, depth and fees.
6. **Book and reconcile:** maintain cash, positions, marked value, funding and an auditable P&L attribution.

The simulator does not guarantee that the book remains within limits after an exogenous market move; a position can drift through a limit before the next accepted transaction.

## Reproducible demos

```bash
uv run python -m src.Desk.Demo
uv run python -m src.Research.Delta_Risk_Monitor
uv run python -m src.Research.Inventory_MonteCarlo
uv run python -m src.Research.Inventory_Skew_Validation
uv run python -m src.Research.Quote_Economics_Audit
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

## Known limitations

- No live data, exchange order book, queue priority, exchange fees or actual order routing.
- Customer requests are exogenous, with uniform synthetic willingness-to-trade rather than calibrated demand elasticity.
- Fixed implied volatility assumptions; no stochastic volatility surface, dividend/corporate-action lifecycle or expiry settlement.
- Simplified funding, liquidity, hedging and fill logic; bounded hedge search is not a global optimum.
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
