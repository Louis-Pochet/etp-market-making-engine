# Final frozen statistical study — paired hedging risk

## Question and decision rule (fixed before observing these new results)

Does the already-selected soft-Delta-5 hedging rule improve the **lower 5% mean of synthetic session P&L** compared with hard-Greek-limits-only hedging? A higher lower-tail mean represents less severe losses.

**Primary estimand:** ES-like empirical 5% lower-tail mean P&L for Delta-5 **minus** the corresponding hard-only value. These are averages of the worst ceil(0.05 × N) observations in each arm, not an analytical or real-world expected shortfall. Positive is favorable. Report the two-sided 95% **paired percentile bootstrap** interval (2,000 resamples of entire scenario pairs, bootstrap RNG seed 8912026). Declare support for improvement only if the **lower bound is strictly positive**; support for deterioration only if upper bound is strictly negative; otherwise report inconclusive. The percentile bootstrap is approximate and can have imperfect coverage for extreme tails.

**Frozen design:** N=1,000 previously uninspected paired GBM/client-flow scenarios, seeds 2000000..2000999, 24 client events each. Both strategies see identical exogenous scenario inputs. The risk limits are (Delta 25, Gamma 2, Vega 40), partial fills and synthetic liquidity as in the original calibration. The selected threshold is fixed at 5; hard-only uses no soft target. No tuning on this sample.

**Secondary, explicitly non-confirmatory:** paired mean P&L difference and paired mean hedge execution drag difference, both with approximate normal 95% intervals; descriptive loss rates. Do not selectively promote secondary results to the primary claim. The study does not adjust for multiple secondary comparisons.

**Interpretation:** If the primary interval excludes zero, that supports a conditional effect *under the simulated GBM, order-flow, liquidity and cost assumptions*, not evidence of live-market profitability. If it contains zero, do not claim a statistically established improvement. The fixed 1,000-path audit of Delta-5 alone is not a paired comparison and cannot establish superiority. Random-number seeds and scenario generation are reproducible; Monte Carlo sampling intervals do not capture misspecification of the synthetic model.

## Reproduction

```bash
uv run python -m src.Research.Final_Paired_Inference
```

This full experiment is also executed as a separate GitHub Actions job; it is deliberately not run within unit tests. Do not change the sample size, seeds, bootstrap count or primary criterion based on the observed output.

## Final results

Pending execution of the frozen experiment. The code and inference protocol above were committed before observing the full-sample result.
