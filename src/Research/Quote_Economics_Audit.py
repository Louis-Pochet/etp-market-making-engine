"""Economic audit of synthetic client quoting and inventory risk.

Run: uv run python -m src.Research.Quote_Economics_Audit
No policy is changed; diagnostics are designed to expose model limitations.
"""
from statistics import mean
from src.Desk.Execution_Comparison import make_desk
from src.Research.Client_Flow_MonteCarlo import Request,quote_for,simulate,requests
from src.Research.Inventory_Skew_Validation import calibrate

def reservation_accepts(side,fair,bid,ask,willingness):
    if side=="BUY":
        return ask<=fair+willingness
    if side=="SELL":
        return bid>=fair-willingness
    raise ValueError("Invalid client side")

def direction_check():
    desk=make_desk()
    baseline=quote_for(desk,"inventory")
    desk.positions[desk.client]=-1000
    short=quote_for(desk,"inventory")
    desk.positions[desk.client]=1000
    long=quote_for(desk,"inventory")
    # Short desk raises bid to attract SELL; long desk lowers ask to attract BUY.
    assert short["bid"]>baseline["bid"]>long["bid"]
    assert short["ask"]>baseline["ask"]>long["ask"]
    return {"baseline_bid":baseline["bid"],"short_bid":short["bid"],
            "baseline_ask":baseline["ask"],"long_ask":long["ask"]}

def paired_diagnostics(n_scenarios=24,n_events=24,seed=2050,skew=.0000005,cap=1000):
    if n_scenarios<2 or n_events<1 or skew<0 or cap<0:
        raise ValueError("Invalid audit inputs")
    results=[]
    for i in range(n_scenarios):
        flow=requests(seed+i,n_events)
        fixed=simulate(flow,"fixed",partial_fills=True,
                       max_client_inventory=cap,elapsed_years=1/252)
        dynamic=simulate(flow,"inventory",inventory_skew=skew,
                         partial_fills=True,max_client_inventory=cap,
                         elapsed_years=1/252)
        results.append({
            "pnl":dynamic["pnl"]-fixed["pnl"],
            "client_edge":dynamic["client_edge"]-fixed["client_edge"],
            "spot":dynamic["spot_pnl"]-fixed["spot_pnl"],
            "theta":dynamic["theta_pnl"]-fixed["theta_pnl"],
            "funding":dynamic["funding_pnl"]-fixed["funding_pnl"],
            "hedge_drag":dynamic["hedge_drag"]-fixed["hedge_drag"],
            "quantity":dynamic["filled_quantity"]-fixed["filled_quantity"]})
    for x in results:
        assert abs(x["pnl"]-(x["client_edge"]+x["spot"]+x["theta"]+
                            x["funding"]-x["hedge_drag"]))<1e-7
    return {"wins":sum(x["pnl"]>1e-8 for x in results),
            "ties":sum(abs(x["pnl"])<=1e-8 for x in results),
            "losses":sum(x["pnl"]< -1e-8 for x in results),
            "mean":{k:mean(x[k] for x in results) for k in results[0]},
            "scenarios":n_scenarios}

def demo():
    d=direction_check()
    r=paired_diagnostics()
    print("\n"+"="*96)
    print("ETP DESK | QUOTE ECONOMICS AUDIT | SYNTHETIC")
    print("="*96)
    print("Direction: short inventory -> higher bid to attract client SELL;",
          "long inventory -> lower ask to attract client BUY.")
    print(f"Bid fixed {d['baseline_bid']:.6f}, short {d['short_bid']:.6f}"
          f" | Ask fixed {d['baseline_ask']:.6f}, long {d['long_ask']:.6f}")
    print(f"Paired paths {r['scenarios']} | wins {r['wins']}"
          f" | ties {r['ties']} | losses {r['losses']}")
    for k,v in r["mean"].items():
        print(f"  Difference dynamic - fixed {k:<14} {v:+.4f}")
    print("Client demand is exogenous, with uniform reservation willingness and no queue.")
    print("A better price changes deterministic acceptance, not arrival probability or flow size.")
    print("End-of-path marked P&L is sensitive to different inventory/hedge holdings.")
    print("These diagnostics are not causal evidence of live desk performance.")
    print("="*96+"\n")

if __name__=="__main__":
    demo()
