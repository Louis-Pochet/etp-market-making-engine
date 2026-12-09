# ETP Market Making Engine
### Quantitative Market Making · Optimal Hedging · Risk-Constrained Optimization

A Python research prototype of an **equity-linked warrant market-making desk**. It simulates client quotes and fills, inventory, option/stock hedges, Greek risk limits, execution costs and marked-to-market P&L.

**Scope:** synthetic simulation for research and education; **not** a live trading system or a claim of market profitability.

## What it does

- **Price and quote:** Black–Scholes call/put pricing, Delta/Gamma/Vega, bid/ask quotes and inventory-aware skew.
- **Trade and manage risk:** client BUY/SELL flows, partial fills, inventory caps, constrained option/stock hedges, liquidity checks and risk-off handling.
- **Account for P&L:** cash, mark-to-market, client spread, market repricing, theta, funding and hedge execution costs.
- **Evaluate policies:** paired Monte Carlo simulations, independent holdouts and discrete-hedging cost/risk studies.

## Instruments

| Instrument | Implemented scope |
| --- | --- |
| **Call warrant** | Integrated 12-event client-flow desk simulation |
| **Put warrant** | Separate client round trip, executed stock hedge and explicit final unwind |
| **Vanilla calls and puts** | Pricing, Greeks and hedge instruments |
| **Underlying stock** | Delta hedging and execution accounting |
| **Turbo Long / knock-out** | Separate barrier-risk research; not integrated into the main desk |
| **Turbo Short, discount certificates, trackers / ETFs** | Not implemented as integrated client products |

## Run locally

Requires **Python 3.14.7+** and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Louis-Pochet/etp-market-making-engine.git
cd etp-market-making-engine
uv sync --group dev
uv run python -m pytest -q
uv run python -m src.Desk.Demo
uv run python -m src.Desk.Put_Warrant_Demo
```

Or use the CLI **from a source checkout**: `uv run etp-market-making-engine calibration` (also `call-desk`, `put-desk`, `discrete-hedging`, `random-session`).

**Fresh stochastic session:** `uv run etp-market-making-engine random-session` generates a new pseudo-random GBM price path and synthetic client flow each time, using the previously selected **Delta 5** hedge policy. The terminal prints the random seed so any session can be replayed exactly with `uv run python -m src.Research.Random_Session --seed <seed>`. This separate exploratory mode does **not** change the fixed-seed training/holdout research or claim real-world predictability.

**Independent 1,000-path audit:** `uv run python -m src.Research.Stochastic_Audit` (fixed seeds 1000000–1000999, frozen Delta 5, no tuning). GitHub Actions executed this full audit on 2026-12-09: mean P&L **+$117.17** (normal-approximation 95% CI **[+$109.36, +$124.99]**), **164/1000** losses (**16.4%**, Wilson 95% CI **[14.2%, 18.8%]**), P05 **−$89.48**, worst-5% mean **−$141.32**, mean hedge drag **$8.18**. The tail estimates were worse than in the original 100-path holdout. Intervals capture sampling uncertainty, not model misspecification; these are synthetic outcomes, not market alpha.

Further reproducible research:

```bash
uv run python -m src.Research.Delta_Policy_Calibration
uv run python -m src.Research.Discrete_Hedging_Study
```

**Validation:** **592 automated tests passed** in GitHub Actions (2026-12-09), including CLI and stochastic audit regression tests. CI runs on pull requests and pushes to `main`. The [CI workflow](.github/workflows/tests.yml) runs pytest and the frozen final paired-inference study on pull requests and pushes to `main`.

## Selected results

| Experiment | Observation |
| --- | --- |
| **Call-warrant desk** | 12 events; **−$32.46** total P&L, reconciled across spot, theta, funding, client edge and hedge drag |
| **Put-warrant desk** | 750 puts bought and sold; +16 shares hedged and then unwound; **+$53.94** final P&L, zero closing inventory/Greeks |
| **Delta rehedging holdout** | 100 paired synthetic paths × 24 events; tighter Delta targets reduced observed residual risk and downside severity, but raised hedge costs |

The holdout **did not establish a statistically significant improvement in mean P&L** for tighter Delta targets. Results depend on synthetic order-flow and liquidity assumptions.

**Final research experiment:** `Delta_Policy_Calibration` selects **Delta 5** on 60 training paths using a fixed mean–risk score, then evaluates it on 100 disjoint holdout paths. Holdout mean P&L was **+$111.18** versus **+$104.01** for hard limits; the paired 95% CI for the difference **[−$18.78, +$33.10]** includes zero. This is synthetic policy selection, not market calibration or evidence of alpha.

**Final preregistered paired inference:** 1,000 new paired synthetic scenarios (24 events each) compare frozen Delta-5 against hard-limits-only hedging. The predeclared primary difference in the mean of the worst 5% P&L outcomes is **+$84.41** (Delta-5 minus baseline; 95% paired-bootstrap CI **[+$50.55, +$117.51]**): less severe simulated tail losses for Delta-5. Crucially, Delta-5 also shows **−$13.63 lower mean P&L** (paired 95% CI **[−$22.76, −$4.50]**) and **+$4.68 higher mean hedge drag** (95% CI **[+$4.56, +$4.80]**). The defensible result is a **statistically supported synthetic downside-risk / mean-return / cost trade-off**, not overall superiority or real-market alpha. See [the complete frozen protocol, inference and limitations](docs/FINAL_STATISTICAL_STUDY.md). Reproduce with `uv run python -m src.Research.Final_Paired_Inference` (full run takes several minutes).

## Code map

- `src/Desk/` — desk state, execution, hedging and runnable demonstrations.
- `src/Risk/` — instrument definitions and aggregate Greeks.
- `src/Research/` — Monte Carlo experiments, independent holdouts and barrier research.
- `Tests/` — automated regression and integration tests.
- `docs/INTEGRATION_AUDIT.md` — validation evidence, statistical interpretation and limitations.\n- `docs/FINAL_STATISTICAL_STUDY.md` — predeclared primary risk metric, paired confidence interval, complete final results and caveats.

**Optional dashboard:** `dashboard/app.py` is a legacy historical-benchmark viewer requiring a local `data/reports/historical_benchmark_details.csv` file, which is not distributed with the repository. It is not part of the reproducible core demos.

## Limitations

Client demand, prices, market paths and hedge liquidity are simulated. The main desk does not model exchange order books, live routing, calibrated volatility surfaces or complete option exercise/settlement. Hard Greek limits cannot prevent losses or eliminate risk after market gaps. This is a **tested research prototype**, not a production market-making platform.
