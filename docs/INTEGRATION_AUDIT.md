# Integration audit — ETP market-making research prototype

**Audit update:** 2026-12-08. **Last user-verified local suite:** 555 passing tests in 6.69 seconds. This is a review of selected source files and observed command output, **not** a complete repository-wide security audit, production certification, or independently executed CI result.

## Scope and evidence

Reviewed source: desk simulation, constrained hedge optimizer, synthetic client-flow simulator, Delta rehedge comparison, held-out validation and README. User-provided terminal output confirmed 555 passing tests and the full 100-path holdout. The research branch is `feature/brownian-bridge-barrier-risk`, pending review and merge.

## Engineering controls

| Control | Status | Evidence / qualification |
| --- | --- | --- |
| Booked positions, cash, MTM and P&L reconciliation | Implemented and locally tested | 12-event desk P&L -32.46 USD = cash -1746.32 + MTM 1713.86 (rounded) |
| Event P&L attribution | Implemented and locally tested | Exact repricing split into spot/theta/funding plus client edge minus hedge drag |
| Hard Delta/Gamma/Vega gate at hedge approval | Implemented and regression tested | Approval checks both desk limits and any stricter proposal limits |
| Partial client fills and inventory cap | Implemented and regression tested | Atomic trial executions; example cap 1,000 warrants |
| Unresolved post-mark breach | Implemented and regression tested | Fail-closed risk-off blocks new client fills; existing risk remains visible |
| Liquidity outage | Simulated and tested | Zero-depth scenario prevents hedge; does not magically eliminate existing breach |
| Soft-Delta targets | Implemented and locally tested | Feasible stricter target 15 or 5; hard-limit fallback if a strict target is blocked during an existing hard breach |
| Independent held-out comparison | Executed locally | 100 paired paths × 24 events, fixed seed 142026; no holdout retuning |
| Production/live market readiness | **Not established** | No venue routing, market calibration, complete lifecycle or operational safeguards |

## Verified economic evidence

**12-event desk:** Spot -84.15 USD; Theta +3.97; Funding -0.54; Client edge +50.00; Hedge drag -1.74; total **-32.46**. Residual Delta can cause losses between hedges even if all posttrade limits pass.

**30-path exploratory hedge comparison:** mean P&L hard-only 70.13, Delta-15 78.74, Delta-5 92.02 USD. Paired 95% CIs for mean improvements overlap zero.

**100-path independent holdout:**

| Policy | Mean P&L USD | P05 USD | Worst 5% mean USD | Loss frequency | Mean hedge drag USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hard limits | 119.75 | -113.90 | -210.28 | 25% | 3.67 |
| Soft Delta 15 | 115.17 | -93.82 | -176.64 | 25% | 5.22 |
| Soft Delta 5 | 115.26 | -84.12 | -138.56 | 19% | 8.31 |

Paired mean P&L difference versus hard limits:
- Delta 15: -4.58 USD, 95% CI [-25.30, +16.14]
- Delta 5: -4.48 USD, 95% CI [-29.50, +20.53]

**Finding:** no statistically demonstrated winner in mean P&L. Soft Delta 5 exhibited lower descriptive downside and residual risk, at greater cost. No tail-difference confidence interval has been calculated, so do not claim statistically significant tail improvement. Synthetic client willingness can produce positive average P&L without representing market alpha.

## Remaining research and engineering limitations

1. **Market realism:** no real-time order book, queue, venue routing, empirically calibrated bid/ask or client demand.
2. **Product lifecycle:** no full exercise/expiry/settlement, corporate actions or stochastic implied volatility in the main desk.
3. **Risk recovery:** risk-off blocks client trading; no partial risk-reducing recovery when a complete within-limits hedge is infeasible.
4. **Model validation:** simulated paths, fixed seeds and bounded optimizer cannot establish real-world profitability or a global optimum.
5. **Statistical inference:** tail metrics are descriptive and based on only five observations in the 100-path worst-5% subset; no confidence intervals for downside differences or model uncertainty.
6. **Independent review:** user-verified local tests do not replace CI, static analysis, code review, dependency security review or operational testing.

## Reproduce

```bash
git checkout feature/brownian-bridge-barrier-risk
uv sync
uv run python -m pytest -q
uv run python -m src.Desk.Demo
uv run python -m src.Research.Delta_Rehedge_Comparison
uv run python -m src.Research.Delta_Rehedge_Holdout
```

## Release recommendation

Treat the branch as **research-ready for code review**, not production-ready. Preserve fixed holdout seed and pre-specified thresholds; do not optimize on held-out observations. Before merging, rerun the test suite after documentation changes, review the PR diff, and confirm the README commands. No claims of real alpha, calibrated execution, or risk elimination are justified.
