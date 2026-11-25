from pathlib import Path
import contextlib
import io
import sys

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "Simulation"))

from Engine import simulate


DATABASE = ROOT / "data" / "market_data.duckdb"
OUTPUT = ROOT / "data" / "reports"
OUTPUT.mkdir(parents=True, exist_ok=True)

PRODUCTS = ("option", "turbo", "mini_future")
WINDOW_SIZE = 101
WINDOW_STEP = 100


def load_market_data():
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        return con.execute("""
            SELECT
                instrument,
                currency,
                observation_date,
                COALESCE(adj_close, close) AS price
            FROM market_prices
            WHERE COALESCE(adj_close, close) > 0
            ORDER BY instrument, observation_date
        """).df()


def run_benchmark():
    market = load_market_data()
    results = []

    for instrument, data in market.groupby("instrument"):
        data = data.sort_values("observation_date").reset_index(drop=True)

        for start in range(0, len(data) - WINDOW_SIZE + 1, WINDOW_STEP):
            window = data.iloc[start:start + WINDOW_SIZE]
            prices = window["price"].to_numpy(dtype=float)

            if not np.isfinite(prices).all():
                continue

            initial_price = float(prices[0])
            reference_notional = 100_000.0
            contract_multiplier = 1.0

            max_contracts = max(
                1,
                int(reference_notional // (
                    initial_price * contract_multiplier
                )),
            )

            order_sizes = tuple(sorted(set(
                max(1, int(max_contracts * fraction))
                for fraction in (0.05, 0.10, 0.15)
            )))

            for product in PRODUCTS:
                for hedging in (False, True):
                    with contextlib.redirect_stdout(io.StringIO()):
                        df = simulate(
                            product=product,
                            hedging=hedging,
                            historical_prices=prices,
                            n_steps=WINDOW_SIZE - 1,
                            seed=42,
                            base_spread_bps=100,
                            client_spread_sensitivity=100,
                            max_inventory=max_contracts,
                            order_sizes=order_sizes,
                            plot=False,
                        )

                    results.append({
                        "Instrument": instrument,
                        "Currency": window["currency"].iloc[0],
                        "Initial_Price": initial_price,
                        "Reference_Notional": reference_notional,
                        "Contract_Multiplier": contract_multiplier,
                        "Max_Contracts": max_contracts,
                        "PnL_bps": (
                            df["pnl"].iloc[-1]
                            / reference_notional * 10000
                        ),
                        "Drawdown_bps": (
                            df["drawdown"].max()
                            / reference_notional * 10000
                        ),
                        "Start_Date": str(window["observation_date"].iloc[0])[:10],
                        "End_Date": str(window["observation_date"].iloc[-1])[:10],
                        "Product": product.upper(),
                        "Hedging": "ON" if hedging else "OFF",
                        "Final_PnL": df["pnl"].iloc[-1],
                        "Max_Drawdown": df["drawdown"].max(),
                        "Spread_PnL": df["spread_pnl"].sum(),
                        "Market_PnL": df["market_pnl"].sum(),
                        "Hedge_Costs": df["hedge_cost"].sum(),
                        "Trades": int(df["order"].isin(["BUY", "SELL"]).sum()),
                        "Rejected": int(df["rejected_order"].sum()),
                        "Max_Gross_Delta": df["gross_delta_exposure"].max(),
                    })

        print(f"Processed: {instrument}", flush=True)

    if not results:
        raise RuntimeError("No valid historical windows found.")

    details = pd.DataFrame(results)

    summary = (
        details.groupby(["Product", "Hedging"])
        .agg(
            Simulations=("Final_PnL", "count"),
            Mean_PnL=("Final_PnL", "mean"),
            Mean_PnL_bps=("PnL_bps", "mean"),
            Median_PnL_bps=("PnL_bps", "median"),
            Mean_Drawdown_bps=("Drawdown_bps", "mean"),
            Median_PnL=("Final_PnL", "median"),
            PnL_Std=("Final_PnL", "std"),
            Win_Rate_Pct=("Final_PnL", lambda x: 100 * (x > 0).mean()),
            Mean_Drawdown=("Max_Drawdown", "mean"),
            Mean_Hedge_Costs=("Hedge_Costs", "mean"),
            Mean_Trades=("Trades", "mean"),
        )
        .round(2)
    )

    details.to_csv(
        OUTPUT / "historical_benchmark_details.csv",
        index=False,
    )
    summary.to_csv(
        OUTPUT / "historical_benchmark_summary.csv",
    )

    print("\n===== HISTORICAL MARKET MAKING BENCHMARK =====")
    print(f"Historical scenarios: {len(details) // 6}")
    print(f"Total simulations: {len(details)}")
    print(summary.to_string())
    print("\nReports saved in data/reports/")


if __name__ == "__main__":
    run_benchmark()
