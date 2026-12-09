# Engineering and research validation

**Status (2026-12-09):** call and put desk demos, independent hedging studies, and the final Delta-policy calibration are merged into `main` (PRs #2–#8). **582 tests** passed in GitHub Actions after the stochastic audit (PR #8). This is a targeted integration review, not a complete security audit or production certification.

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

## Final Delta-policy calibration (distinct from the earlier holdout)

The final experiment selects one policy using **60 training paths** (seed 52026), then evaluates the selected policy on **100 independent holdout paths** (seed 252026), each with 24 events. Selection maximizes the predeclared synthetic score **mean P&L − 0.5 × sample standard deviation of P&L**. The coefficient is an illustrative risk preference, **not** a market-calibrated risk aversion parameter. All policies share each simulated path's exogenous client flow.

| Policy | Training score | Holdout mean P&L | Holdout P05 | Holdout worst 5% mean | Loss rate | Mean hedge drag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hard limits only | $42.10 | $104.01 | −$162.12 | −$236.12 | 26% | $3.45 |
| Soft Delta 15 | $44.34 | $107.02 | −$116.89 | −$168.50 | 24% | $5.02 |
| **Soft Delta 5 (selected)** | **$60.69** | **$111.18** | **−$44.62** | **−$97.79** | **14%** | **$8.18** |

Selected versus hard limits: paired mean P&L difference **+$7.16**; normal-approximation 95% confidence interval **[−$18.78, +$33.10]**. The interval includes zero: **no statistically established mean-P&L advantage**. Worst-5% means use only five holdout paths per policy and are descriptive, not calibrated expected shortfall. No significance claim for differences in downside metrics. This is **synthetic policy selection**, not calibration to observed order books or prices.

## Reproduce

```bash
uv sync --group dev
uv run python -m pytest -q
uv run python -m src.Desk.Demo
uv run python -m src.Desk.Put_Warrant_Demo
uv run python -m src.Research.Delta_Policy_Calibration
uv run python -m src.Research.Delta_Rehedge_Holdout
```

## Additional independent 1,000-path stochastic audit

The frozen Delta-5 policy was evaluated on 1,000 new synthetic paths, seeds 1000000–1000999, with 24 events each and no parameter reselection. GitHub Actions executed the full experiment on 2026-12-09. Mean P&L **+$117.17** (normal-approximation 95% CI **[+$109.36, +$124.99]**), loss frequency **164/1000 = 16.4%** (Wilson 95% CI **[14.2%, 18.8%]**), P05 **−$89.48**, worst-5% mean **−$141.32**, mean hedge drag **$8.18**. The tail observations were less favorable than the earlier 100-path holdout. Regression tests confirm the random-session engine and calibration policy use identical simulation settings. This is Monte Carlo sampling uncertainty only, not validation of the model against real market data. Reproduce with `uv run python -m src.Research.Stochastic_Audit` (the full 1,000-path run is intentionally not part of routine CI).

## Final preregistered paired inference

A separate **1,000-path paired comparison** (24 events per path; new seeds 2000000–2000999) tests the previously frozen Delta-5 policy against hard-limits-only hedging. The predeclared primary difference in mean P&L across the lowest 5% outcomes is **+$84.41** (95% paired percentile-bootstrap CI **[+$50.55, +$117.51]**). This supports reduced simulated tail losses. The paired mean P&L difference is **−$13.63** (95% normal CI **[−$22.76, −$4.50]**) and mean hedge drag difference **+$4.68** (95% CI **[+$4.56, +$4.80]**). Therefore the conclusion is a conditional **tail-risk-versus-mean-P&L-and-execution-cost trade-off**, not overall dominance. Protocol, preregistration, exact execution and caveats: [FINAL_STATISTICAL_STUDY.md](FINAL_STATISTICAL_STUDY.md). Reproduce with `uv run python -m src.Research.Final_Paired_Inference`.

## Remaining limitations

Synthetic order flow, GBM price paths and executable liquidity are not calibrated to market data. The main desk omits live routing, exchange queues, realistic exercise/settlement and dynamic implied-volatility surfaces. Bounded integer hedge optimization does not establish a global optimum. Risk-off may preserve an existing limit breach after a gap or liquidity outage. Tests and CI validate defined behavior, **not** live-trading readiness or tradable alpha.
