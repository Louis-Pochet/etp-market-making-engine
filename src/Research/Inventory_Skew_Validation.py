"""Out-of-sample quote skew selection under binding inventory constraints.

Run: uv run python -m src.Research.Inventory_Skew_Validation
Synthetic demand, paired paths, predeclared grid, single untouched holdout.
"""
from math import isfinite,sqrt
from statistics import mean,stdev
from src.Research.Client_Flow_MonteCarlo import requests,simulate
from src.Research.Client_Flow_Validation import quantile

SKEWS=(0.0,0.0000005,0.000001,0.000002,0.000004)


def evaluate_flows(flows,skew,cap=1000,policy="inventory"):
    if not flows or not isfinite(skew) or skew<0:
        raise ValueError("Invalid flows or skew")
    if isinstance(cap,bool) or not isinstance(cap,int) or cap<0:
        raise ValueError("Invalid inventory cap")
    return tuple(simulate(flow,policy=policy,inventory_skew=skew,
                          max_client_inventory=cap,partial_fills=True,
                          elapsed_years=1/252) for flow in flows)


def metrics(runs):
    pnls=[r["pnl"] for r in runs]
    return {"mean_pnl":mean(pnls),"std_pnl":stdev(pnls),
            "p05":quantile(pnls,.05),
            "fill_rate":mean(r["filled_quantity"]/r["requested_quantity"] for r in runs),
            "price_rejects":mean(r["price_declines"] for r in runs),
            "risk_rejects":mean(r["risk_declines"] for r in runs)}


def calibrate(n_train=24,n_test=24,n_events=24,seed=2026,
              cap=1000,skews=SKEWS,risk_penalty=.25):
    if any(isinstance(v,bool) or not isinstance(v,int) or v<2
           for v in (n_train,n_test)):
        raise ValueError("At least two paths per split")
    if isinstance(n_events,bool) or not isinstance(n_events,int) or n_events<1:
        raise ValueError("Invalid events")
    if isinstance(cap,bool) or not isinstance(cap,int) or cap<0:
        raise ValueError("Invalid cap")
    skews=tuple(skews)
    if not skews or any(not isfinite(s) or s<0 for s in skews):
        raise ValueError("Invalid skew grid")
    if not isfinite(risk_penalty) or risk_penalty<0:
        raise ValueError("Invalid penalty")
    train=tuple(requests(seed+i,n_events) for i in range(n_train))
    test=tuple(requests(seed+n_train+i,n_events) for i in range(n_test))
    training=[]
    for skew in skews:
        m=metrics(evaluate_flows(train,skew,cap))
        training.append({"skew":skew,"score":m["mean_pnl"]-risk_penalty*m["std_pnl"],**m})
    selected=max(training,key=lambda x:x["score"])["skew"]
    fixed=evaluate_flows(test,0,cap,"fixed")
    candidate=evaluate_flows(test,selected,cap,"inventory")
    a,b=metrics(candidate),metrics(fixed)
    differences=[x["pnl"]-y["pnl"] for x,y in zip(candidate,fixed)]
    avg=mean(differences)
    ci=1.96*stdev(differences)/sqrt(n_test)
    return {"selected_skew":selected,"train":tuple(training),
            "test_fixed":b,"test_selected":a,
            "paired":{"mean":avg,"ci95_low":avg-ci,"ci95_high":avg+ci,
                      "win_rate":sum(d>0 for d in differences)/n_test},
            "n_train":n_train,"n_test":n_test,"n_events":n_events,
            "cap":cap,"risk_penalty":risk_penalty}


def demo():
    r=calibrate()
    print("\n"+"="*100)
    print("ETP DESK | INVENTORY SKEW TRAIN/TEST | PARTIAL FILLS | SYNTHETIC")
    print("="*100)
    print(f"TRAIN {r['n_train']} | TEST {r['n_test']} | {r['n_events']} events/path | cap {r['cap']}")
    print(f"{'Skew':>14}{'Train score':>15}{'Mean P&L':>15}{'Std':>13}{'Fill %':>12}{'Price rej':>13}")
    for x in r["train"]:
        print(f"{x['skew']:>14.8f}{x['score']:>15.2f}{x['mean_pnl']:>15.2f}"
              f"{x['std_pnl']:>13.2f}{100*x['fill_rate']:>11.1f}%{x['price_rejects']:>13.2f}")
    print("-"*100)
    print(f"SELECTED TRAIN skew = {r['selected_skew']:.8f}")
    for label,key in (("TEST fixed","test_fixed"),("TEST selected","test_selected")):
        x=r[key]
        print(f"{label:<19} mean {x['mean_pnl']:>9.2f} | std {x['std_pnl']:>9.2f}"
              f" | P05 {x['p05']:>9.2f} | fill {100*x['fill_rate']:>5.1f}%")
    p=r["paired"]
    print(f"Paired selected minus fixed: {p['mean']:+.2f} USD"
          f" | CI95 [{p['ci95_low']:+.2f}, {p['ci95_high']:+.2f}]"
          f" | wins {100*p['win_rate']:.1f}%")
    print("Single holdout; no empirical calibration or multiple-testing correction.")
    print("Skew=0 is equivalent to fixed quotes; zero-width CI then is mechanical.")
    print("="*100+"\n")


if __name__=="__main__":
    demo()
