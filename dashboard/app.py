from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "reports" / "historical_benchmark_details.csv"

st.set_page_config(
    page_title="ETP Market Making Engine",
    page_icon="📈",
    layout="wide",
)

st.title("ETP Market Making Engine")
st.caption(
    "Historical underlying prices | Synthetic customer order flow | "
    "Simulated market-making performance"
)

@st.cache_data
def load_data():
    return pd.read_csv(DATA)

if not DATA.is_file():
    st.error(
        "Optional historical benchmark data are not included in this repository. "
        "Generate or supply data/reports/historical_benchmark_details.csv "
        "before using this legacy dashboard."
    )
    st.stop()

try:
    df = load_data()
except (OSError, ValueError, pd.errors.ParserError) as exc:
    st.error(f"Cannot read the optional benchmark dataset: {exc}")
    st.stop()

required_columns = {
    "Instrument", "Product", "Hedging", "PnL_bps",
    "Final_PnL", "Drawdown_bps", "Start_Date",
}
missing = required_columns.difference(df.columns)
if missing:
    st.error(f"Benchmark dataset is missing columns: {', '.join(sorted(missing))}")
    st.stop()

st.sidebar.header("Strategy Filters")

instruments = st.sidebar.multiselect(
    "Underlying",
    sorted(df["Instrument"].unique()),
    default=sorted(df["Instrument"].unique()),
)

products = st.sidebar.multiselect(
    "Product",
    sorted(df["Product"].unique()),
    default=sorted(df["Product"].unique()),
)

hedging = st.sidebar.multiselect(
    "Delta Hedging",
    ["OFF", "ON"],
    default=["OFF", "ON"],
)

filtered = df[
    df["Instrument"].isin(instruments)
    & df["Product"].isin(products)
    & df["Hedging"].isin(hedging)
].copy()

if filtered.empty:
    st.warning("No simulations match the selected filters.")
    st.stop()

st.subheader("Performance Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Simulations", len(filtered))
c2.metric("Mean P&L", f"{filtered['PnL_bps'].mean():,.2f} bps")
c3.metric("Win Rate", f"{(filtered['Final_PnL'] > 0).mean():.1%}")
c4.metric("Mean Drawdown", f"{filtered['Drawdown_bps'].mean():,.2f} bps")

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("P&L by Product and Hedging")

    grouped = (
        filtered.groupby(["Product", "Hedging"], as_index=False)
        ["PnL_bps"].mean()
    )

    fig = px.bar(
        grouped,
        x="Product",
        y="PnL_bps",
        color="Hedging",
        barmode="group",
        labels={"PnL_bps": "Mean P&L (bps)"},
    )

    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("P&L Distribution")

    fig = px.box(
        filtered,
        x="Product",
        y="PnL_bps",
        color="Hedging",
        points="outliers",
    )

    st.plotly_chart(fig, use_container_width=True)

left, right = st.columns(2)

with left:
    st.subheader("Average Maximum Drawdown")

    grouped = (
        filtered.groupby(["Product", "Hedging"], as_index=False)
        ["Drawdown_bps"].mean()
    )

    fig = px.bar(
        grouped,
        x="Product",
        y="Drawdown_bps",
        color="Hedging",
        barmode="group",
    )

    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Performance by Underlying")

    grouped = (
        filtered.groupby(["Instrument", "Product"], as_index=False)
        ["PnL_bps"].median()
    )

    fig = px.bar(
        grouped,
        x="Instrument",
        y="PnL_bps",
        color="Product",
        barmode="group",
        labels={"PnL_bps": "Median P&L (bps)"},
    )

    st.plotly_chart(fig, use_container_width=True)

st.divider()

st.subheader("Simulation Results")

st.dataframe(
    filtered.sort_values(
        ["Instrument", "Start_Date", "Product", "Hedging"]
    ),
    use_container_width=True,
    hide_index=True,
)

st.download_button(
    "Download Filtered Results",
    filtered.to_csv(index=False),
    file_name="market_making_results.csv",
    mime="text/csv",
)

st.caption(
    "Research simulation only. Customer orders, product parameters "
    "and execution probabilities are synthetic. Results are not "
    "live trading performance. P&L values are in the underlying's "
    "price currency and are not normalized across instruments."
)
