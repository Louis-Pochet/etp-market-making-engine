# Engineering and research validation

**Status (2026-12-09):** call- and put-warrant desk demonstrations are merged into `main` (PR #2, merge commit `54832f2`). The **559-test** suite passed locally on `main` and in GitHub Actions for PR #2. This is a targeted integration review, not a complete security audit or production certification.

## Verified desk outcomes

- **Call warrant:** 12 synthetic events; total P&L **−$32.46** = spot **−$84.15** + theta **$3.97** + funding **−$0.54** + client edge **$50.00** + hedge drag **−$1.74**. Inventory and end-of-event Greek gates passed. Passing risk limits does not imply positive P&L.
- **Put warrant:** client SELL 750 puts, stock hedge **+16** shares, client BUY 750 puts, explicit hedge unwind **−16** shares. Final P&L **+$53.94**, cash **+$53.94**, MTM **$0**, final positions and Greeks zero. The end-of-session unwind incurs an additional **$0.64** execution cost.
- **Controls:** atomic partial fills, inventory cap, constrained hedging, synthetic bid/ask and depth, cash/MTM reconciliation, risk-off handling after unresolved market moves.

## Independent Delta-rehedging holdout

100 paired paths × 24 events, fixed seed 142026; soft Delta thresholds were fixed before this holdout.

| Policy | Mean P&L | P05 | Mean of worst 5% | Loss rate | Mean hedge drag |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hard limits only | $119.75 | −$113.90 | −$210.28 | 25% | $3.67 |
| Soft Delta 15 | $115.17 | −$93.82 | −$176.64 | 25% | $5.22 |
| Soft Delta 5 | $115.26 | −$84.12 | −$138.56 | 19% | $8.31 |

Paired mean P&L difference versus hard limits: Delta 15 **−$4.58** (95% CI **[−$25.30, +$16.14]**); Delta 5 **−$4.48** (95% CI **[−$29.50, +$20.53]**). Both intervals include zero. Worst-5% means are descriptive (five observations), **not calibrated expected shortfall**; no statistical significance of tail improvement has been established.

## Reproduce

```bash
uv sync --group dev
uv run python -m pytest -q
uv run python -m src.Desk.Demo
uv run python -m src.Desk.Put_Warrant_Demo
uv run python -m src.Research.Delta_Rehedge_Holdout
```

## Remaining limitations

Synthetic order flow, GBM price paths and executable liquidity are not calibrated to market data. The main desk omits live routing, exchange queues, realistic exercise/settlement and dynamic implied-volatility surfaces. Bounded integer hedge optimization does not establish a global optimum. Risk-off may preserve an existing limit breach after a gap or liquidity outage. Tests and CI validate defined behavior, **not** live-trading readiness or tradable alpha.
