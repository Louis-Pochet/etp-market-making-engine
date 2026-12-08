# Integration audit — ETP market-making research prototype

Audit date: 2026-12-08. Scope: source inspection of `src/Desk/Trading_Desk.py`, `src/Desk/Demo.py`, `src/Research/Client_Flow_MonteCarlo.py`, and `README.md`, plus user-reported execution of 529 passing tests. This is **not** a complete repository-wide code audit or a certification of production readiness.

## Verified architecture

- `TradingDesk` maintains signed positions, cash, a fill blotter, portfolio mark-to-market, and aggregated Greeks. A booked trade updates cash by `-quantity * execution_price - fee`.
- `simulate` marks the portfolio, optionally accrues financing, attempts corrective hedges, generates quotes, checks synthetic client reservation prices, and processes risk-gated client fills.
- `Demo.run` checks the final P&L attribution identity and the client inventory cap.
- `Discrete_Hedging_Study` is a separate short-European-call delta-hedging experiment, not yet integrated into the warrant desk's dynamic hedge optimizer.

## Priority findings

### P0 — Risk-limit enforcement boundary

`TradingDesk.approve_hedge` and `TradingDesk.approve_hedge_with_market` independently recalculate the candidate residual Greeks and compare them to the submitted proposal's `after` field. They do **not** independently check the candidate against `self.risk_limits` before booking. The optimizer enforces caller-supplied limits upstream, but a coherent proposal with residual risk above the desk's configured limits could pass the approval layer. The methods are also public and accept proposal dictionaries. **Action:** enforce a hard limit check in the execution approval boundary, with explicit, documented exceptions for corrective actions when an already-breached book cannot be fully restored. Add atomicity and adversarial tests.

### P0 — Unresolved corrective hedge and quoting

When `auto_rehedge=True`, `simulate` records `rehedge_status='BLOCKED'` if the marked book breaches limits and no executable corrective hedge exists, but then continues through client quoting and acceptance logic. Client trades are subject to another risk gate, yet the behavior is not a clearly specified risk-off state machine. **Action:** define risk-off policy (e.g. suspend new client executions while unresolved risk remains), surface state in event ledger, and test that no new client fills occur during an outage.

### P1 — Distinguish limits and event-time risk

The stress audit demonstrated a Delta increase from 24.919 to 60.227 against a limit of 25, with zero hedge depth and a blocked proposal. Do not equate risk-gated *new fills* with a guarantee of risk-limit compliance following exogenous spot movements. Report pretrade, posttrade and unresolved breaches separately.

### P1 — Lifecycle and market realism

The main desk refuses horizons reaching expiry; it has no exercise/settlement. It uses synthetic customer willingness, synthetic hedge quotes/depth, fixed implied volatility, and simplified funding. No actual order book, queue, market impact calibration or venue routing. **Action:** preserve these caveats in all reports; prioritize consistent accounting and failure behavior before additional models.

### P1 — Statistical reporting

The user-verified paired holdout found no statistically supported policy winner. Economic stress results are based on only 30 scenarios per case; a depth of 100 produced identical output to baseline, indicating that particular scenario was nonbinding. The zero-depth existing-position outage provides a more informative operational test. **Action:** report paired uncertainty and never infer real profitability from simulated customer reservation prices.

### P2 — Documentation drift

`README.md` still centers older 40-path findings and omits the independent holdout, economic sensitivity, zero-liquidity outage, and discrete-hedging modules. Its quick start checks out the feature branch only *after* suggesting a test run. **Action:** update the README once the P0 corrections are tested.

## Completion gates

1. **Risk gate:** no public hedge-approval method can silently book a limit-violating hedge; corrective hedging is specified and tested.
2. **Outage behavior:** explicitly documented fail-closed or risk-reducing-only client policy, with regression tests.
3. **Accounting:** invariant tests for cash, MTM, fills, fees, and P&L across fills, failed hedges, partial fills and time advances.
4. **Reproducibility:** one terminal command for an end-to-end session, a stable seed, readable risk and P&L output.
5. **Research:** uncertainty intervals for paired hedge frequencies, realistic limitations, and no parameter tuning on holdout.
6. **Presentation:** README with architecture, verified commands, results, limitations, and a concise interview narrative.

## Claims not yet justified

- Production-grade market-making system.
- Real-world alpha or positive expected profitability.
- Empirically calibrated client demand or execution.
- Complete Greek risk coverage across all market conditions.
- A global optimum for the bounded hedge optimizer.

## Next implementation order

**First:** enforce the approval boundary and specify blocked-risk client behavior, with adversarial tests. **Second:** consolidate session reports and README. **Third:** improve statistical analysis and historical-input validation without changing the untouched holdout.

## Implementation progress — 2026-12-08

- Hedge approval now checks both desk limits and any stricter proposal limits. The delta-only research comparison uses explicit permissive desk limits rather than bypassing approval. **User-verified regression baseline: 531 tests passing** after this fix.
- Unresolved post-mark Greek breaches enter a fail-closed `RISK_OFF` client execution state; an outage regression covers the zero-depth case.
- Six additional accounting invariants have been added in `Tests/test_accounting_invariants.py`, covering client cash signs, execution drag, atomic liquidity rejection, atomic client rejection, funding attribution and expiry preflight. **These six tests are awaiting local execution**.
- The end-to-end demo now includes final positions, cash, MTM, fees, fill count and Greeks in its console report.
- Still open: independently verified full suite after the accounting additions, paired uncertainty for discrete hedging, risk-reducing-only recovery workflow, and actual market data integration. Do not merge until the new suite passes.

## Statistical validation extension

The discrete-hedging study now reports normal-approximation 95% confidence intervals for path-level mean P&L and **paired** mean P&L differences versus hedging every step. It uses identical simulated GBM paths across policies and reports pre-rebalance residual Delta explicitly. Five new regression tests were added. **Awaiting local execution: 542 tests expected** based on the last user-verified 537-test baseline. A confidence interval that includes zero does not establish a performance advantage; these intervals do not capture market-model uncertainty.

## Why the example desk P&L is negative

The user-verified 12-event synthetic session reconciles to **-32.46 USD**: spot repricing **-84.15**, time decay **+3.97**, cash funding **-0.54**, client execution edge **+50.00**, hedge execution drag **-1.74**. The first-order *final* Delta cannot reconstruct spot P&L across the whole path because holdings, option Greeks and underlying prices change between events. Cash **-1746.32** plus marked portfolio value **+1713.86** reconciles to the same **-32.46** (rounded). The loss is economically possible even when end-of-event Greeks remain within limits; risk limits cap exposures, not realized P&L. Avoid changing seeds, client demand or execution assumptions solely to obtain a positive demo P&L.

## Soft-Delta hedge policy experiment (pending local validation)

Run `uv run python -m src.Research.Delta_Rehedge_Comparison`. Three policies are evaluated with identical synthetic GBM/client requests: hard-limit-only corrective rehedging, soft Delta trigger 15, and soft Delta trigger 5. All retain hard Greek limits (25,2,40), same client inventory cap, quote policy and optimizer. A trigger requests an optimizer decision; no hedge execution is guaranteed if friction outweighs the normalized risk penalty. Each strategy has its own state-dependent client fills, so differences include endogenous acceptance/position effects, not only transaction costs. Paired path-level normal-approximation 95% CIs quantify Monte Carlo uncertainty only. Five new regression tests were added; user-verified baseline remains 545 tests, with 550 expected after local execution. No strategy has yet been shown to outperform.
