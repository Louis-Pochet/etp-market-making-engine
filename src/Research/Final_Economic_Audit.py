"""Final paired economic audit: 100 independent synthetic paths, three quoting policies.

Run: uv run python -m src.Research.Final_Economic_Audit
No calibration to live client demand; profits are model-dependent.
"""
from src.Research.Inventory_MonteCarlo import evaluate, POLICIES


def audit(n_scenarios=100,n_events=24,seed=2026):
    result=evaluate(n_scenarios=n_scenarios,n_events=n_events,seed=seed,
                    inventory_cap=1000,partial_fills=True,
                    elapsed_years=1/252,auto_rehedge=True)
    for policy in POLICIES:
        summary=result["summaries"][policy]
        if summary["mean_end_risk_breaches"]>0:
            # Breaches must be visible, not hidden by a misleading PASS label.
            summary["risk_warning"]="Unresolved end-of-event risk breaches observed"
        else:
            summary["risk_warning"]="No end-of-event risk breaches observed"
    return result


def demo():
    result=audit()
    print("="*116)
    print("ETP MARKET MAKING | FINAL PAIRED ECONOMIC AUDIT | SYNTHETIC")
    print("="*116)
    print(f"{'Policy':<19}{'Mean P&L':>12}{'Std':>11}{'P05':>11}"
          f"{'Positive %':>13}{'Fill %':>11}{'Rehedges':>11}{'Breaches':>11}")
    for policy in POLICIES:
        x=result["summaries"][policy]
        print(f"{policy:<19}{x['mean_pnl']:>12.2f}{x['std_pnl']:>11.2f}"
              f"{x['p05_pnl']:>11.2f}{100*x['positive_rate']:>12.1f}%"
              f"{100*x['mean_fill_rate']:>10.1f}%{x['mean_rehedges']:>11.2f}"
              f"{x['mean_end_risk_breaches']:>11.2f}")
    print("-"*116)
    for policy,x in result["paired_vs_fixed"].items():
        print(f"{policy} - fixed: {x['mean_difference']:+.2f} USD"
              f" | paired CI95 [{x['ci95_low']:+.2f}, {x['ci95_high']:+.2f}]"
              f" | paired wins {100*x['win_rate']:.1f}%")
    print(f"{result['scenarios']} independent paths x {result['events']} events; common random numbers across policies.")
    print("Corrective hedging enabled; partial fills; inventory cap 1,000; daily funding and time decay.")
    print("Mean positive P&L under a synthetic model does not establish a profitable live trading strategy.")
    print("P05 is an empirical lower P&L quantile, not a validated VaR; CI assumes independent paths.")
    print("="*116)


if __name__=="__main__":
    demo()
