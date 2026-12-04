"""Out-of-sample inventory-skew calibration with paired scenarios.

Run: uv run python -m src.Research.Quote_Calibration
Synthetic demand only. Training selection never uses test paths.
"""
from math import sqrt,isfinite
from statistics import mean,stdev
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Client_Flow_Validation import quantile

DEFAULT_SKEWS=(0.0,0.0000005,0.000001,0.000002,0.000004)


def score(results,risk_penalty=0.25):
    """Mean P&L minus risk_penalty times sample standard deviation."""
    if len(results)<2 or not isfinite(risk_penalty) or risk_penalty<0:
        raise ValueError("Invalid score inputs")
    pnl=[r["pnl"] for r in results]
    return mean(pnl)-risk_penalty*stdev(pnl)


def evaluate(flows,skew,policy="inventory"):
    if not flows or not isfinite(skew) or skew<0:
        raise ValueError("Invalid calibration inputs")
    return tuple(simulate(flow,policy=policy,inventory_skew=skew)
                 for flow in flows)


def calibrate(n_train=30,n_test=30,n_events=60,seed=2026,
              skews=DEFAULT_SKEWS,risk_penalty=.25):
    """Choose skew only on train; report independent held-out comparison.

    Train and test use disjoint seeds and common random numbers within each
    split. Grid and objective are pre-specified, not tuned on test outcomes.
    """
    if any(isinstance(n,bool) or not isinstance(n,int) or n<2
           for n in (n_train,n_test)):
        raise ValueError("At least two paths per split required")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("Invalid event count")
    skews=tuple(skews)
    if not skews or any(not isfinite(s) or s<0 for s in skews):
        raise ValueError("Invalid skew grid")
    if not isfinite(risk_penalty) or risk_penalty<0:
        raise ValueError("Invalid risk penalty")
    train=tuple(requests(seed+i,n_events) for i in range(n_train))
    test=tuple(requests(seed+n_train+i,n_events) for i in range(n_test))
    training=[]
    for skew in skews:
        runs=evaluate(train,skew)
        training.append({"skew":skew,"score":score(runs,risk_penalty),
                         "mean_pnl":mean(r["pnl"] for r in runs)})
    best=max(training,key=lambda x:x["score"])
    baseline=evaluate(test,0.0,policy="fixed")
    selected=evaluate(test,best["skew"])
    diffs=[a["pnl"]-b["pnl"] for a,b in zip(selected,baseline)]
    avg=mean(diffs)
    half_width=1.96*stdev(diffs)/sqrt(n_test)
    return {"selected_skew":best["skew"],"train":tuple(training),
            "test":{"fixed_mean":mean(r["pnl"] for r in baseline),
                    "selected_mean":mean(r["pnl"] for r in selected),
                    "paired_mean":avg,
                    "ci95_low":avg-half_width,
                    "ci95_high":avg+half_width,
                    "win_rate":sum(d>0 for d in diffs)/n_test,
                    "fixed_p05":quantile([r["pnl"] for r in baseline],.05),
                    "selected_p05":quantile([r["pnl"] for r in selected],.05),
                    "fixed_fills":mean(r["accepted"] for r in baseline),
                    "selected_fills":mean(r["accepted"] for r in selected)},
            "n_train":n_train,"n_test":n_test,"n_events":n_events,
            "risk_penalty":risk_penalty}


def demo():
    r=calibrate()
    print("\n"+"="*91)
    print("ETP DESK | OUT-OF-SAMPLE QUOTE SKEW CALIBRATION | SYNTHETIC")
    print("="*91)
    print(f"Train: {r['n_train']} paths | Test: {r['n_test']} unseen paths"
          f" | {r['n_events']} requests/path")
    print(f"{'Inventory skew':>17} {'Training score':>18} {'Training mean P&L':>20}")
    for x in r["train"]:
        print(f"{x['skew']:>17.8f} {x['score']:>18.2f} {x['mean_pnl']:>20.2f}")
    t=r["test"]
    print("-"*91)
    print(f"Selected skew: {r['selected_skew']:.8f} (TRAIN ONLY)")
    print(f"TEST fixed mean P&L: {t['fixed_mean']:.2f} USD"
          f" | selected: {t['selected_mean']:.2f} USD")
    print(f"TEST paired selected minus fixed: {t['paired_mean']:+.2f} USD"
          f" | CI95 [{t['ci95_low']:+.2f}, {t['ci95_high']:+.2f}]")
    print(f"TEST win rate: {100*t['win_rate']:.1f}%"
          f" | P05 fixed {t['fixed_p05']:.2f}, selected {t['selected_p05']:.2f}")
    print(f"TEST average fills: fixed {t['fixed_fills']:.2f}"
          f" | selected {t['selected_fills']:.2f}")
    print("Training objective = mean P&L - 0.25 * sample P&L standard deviation.")
    print("Synthetic flows, static IV/maturity, no funding; CI uses normal approximation.")
    print("Single holdout split: NOT proof of live performance or robust parameter stability.")
    print("="*91+"\n")


if __name__=="__main__":
    demo()
