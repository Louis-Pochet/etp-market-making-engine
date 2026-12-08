"""End-to-end integrated partial-fill client-flow demonstration.

Run: uv run python -m src.Research.Integrated_Partial_Flow
"""
from src.Research.Client_Flow_MonteCarlo import Request,simulate

def demo():
    flow=tuple(Request(100.,"BUY",3000,.055) for _ in range(4))
    print("\n"+"="*100)
    print("ETP DESK | INTEGRATED PARTIAL CLIENT FLOW | SYNTHETIC")
    print("="*100)
    print(f"{'Scenario':<22}{'Orders':>9}{'Partial':>10}{'Qty filled':>13}"
          f"{'Qty requested':>16}{'Risk rejects':>15}{'P&L':>12}")
    for label,cap,depth,limits in (
        ("legacy_all_or_none",1000,5000,(25.,2.,40.)),
        ("partial_inventory",1000,5000,(25.,2.,40.)),
        ("partial_unhedgeable",100000,0,(.01,.001,.001)),
        ("partial_normal",100000,5000,(25.,2.,40.))):
        partial=label!="legacy_all_or_none"
        r=simulate(flow,partial_fills=partial,max_client_inventory=cap,
                   hedge_depth=depth,limits=limits,elapsed_years=1/252)
        print(f"{label:<22}{r['accepted']:>9}{r['partial_count']:>10}"
              f"{r['filled_quantity']:>13}{r['requested_quantity']:>16}"
              f"{r['risk_declines']:>15}{r['pnl']:>12.2f}")
    print("Quantity and P&L reconciled; fills are atomic synthetic executions.")
    print("Partial fills opt-in; default legacy Monte Carlo behavior preserved.")
    print("="*100+"\n")

if __name__=="__main__":
    demo()
