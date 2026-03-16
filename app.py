import streamlit as st
import sqlite3
import pandas as pd

st.set_page_config(page_title="Portfolio Rebalancer", layout="wide")

st.title("📊 Portfolio Rebalancing Dashboard")
st.caption("Client: Amit Sharma | Model Portfolio: Wealth Builder 2025")

conn = sqlite3.connect("model_portfolio.db")

# Load data
model = pd.read_sql_query("SELECT * FROM model_funds", conn)
holdings = pd.read_sql_query(
"SELECT * FROM client_holdings WHERE client_id='C001'", conn
)

# Portfolio value
total_value = holdings["current_value"].sum()

holdings["current_pct"] = holdings["current_value"] / total_value * 100

df = pd.merge(model, holdings, on="fund_id", how="left")

df["current_pct"] = df["current_pct"].fillna(0)
df["current_value"] = df["current_value"].fillna(0)

df["drift"] = df["allocation_pct"] - df["current_pct"]
df["amount"] = df["drift"]/100 * total_value

def action(x):
    if x > 0:
        return "BUY"
    elif x < 0:
        return "SELL"
    else:
        return "HOLD"

df["action"] = df["amount"].apply(action)

extra = holdings[
~holdings["fund_id"].isin(model["fund_id"])
]

total_buy = df[df["amount"] > 0]["amount"].sum()
total_sell = abs(df[df["amount"] < 0]["amount"].sum())
net_cash = total_buy - total_sell

# Tabs
tab1, tab2, tab3, tab4 = st.tabs([
"📈 Rebalancing Recommendation",
"💼 Current Investments",
"📜 History",
"⚙ Edit Model Portfolio"
])

# ---------------- SCREEN 1 ----------------

with tab1:

    st.subheader("Portfolio Summary")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Portfolio Value", f"₹{total_value:,.0f}")
    col2.metric("Total BUY", f"₹{total_buy:,.0f}")
    col3.metric("Total SELL", f"₹{total_sell:,.0f}")
    col4.metric("Fresh Cash Needed", f"₹{net_cash:,.0f}")

    st.divider()

    st.subheader("Rebalancing Recommendation")

    display = df[[
    "fund_name_x",
    "current_pct",
    "allocation_pct",
    "drift",
    "action",
    "amount"
    ]]

    display.columns = [
    "Fund",
    "Current %",
    "Target %",
    "Drift",
    "Action",
    "Amount (₹)"
    ]

    display["Current %"] = display["Current %"].round(2)
    display["Drift"] = display["Drift"].round(2)
    display["Amount (₹)"] = display["Amount (₹)"].round(0)

    st.dataframe(display, use_container_width=True)

    st.subheader("Portfolio Allocation Chart")

    chart_data = holdings[["fund_name","current_value"]]

    st.bar_chart(chart_data.set_index("fund_name"))

    if not extra.empty:

        st.subheader("Funds Not In Model Portfolio")

        st.dataframe(extra[["fund_name","current_value"]])

    if st.button("Save Recommendation"):

        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO rebalance_sessions
        (client_id, created_at, portfolio_value,
        total_to_buy, total_to_sell, net_cash_needed, status)
        VALUES (?, datetime('now'), ?, ?, ?, ?, 'PENDING')
        """,
        ("C001", total_value, total_buy, total_sell, net_cash)
        )

        conn.commit()

        st.success("Recommendation saved successfully!")

# ---------------- SCREEN 2 ----------------

with tab2:

    st.subheader("Amit's Current Investments")

    holdings_display = holdings[[
    "fund_name",
    "current_value"
    ]]

    holdings_display.columns = ["Fund","Current Value (₹)"]

    st.dataframe(holdings_display, use_container_width=True)

    st.metric("Total Portfolio Value", f"₹{total_value:,.0f}")

# ---------------- SCREEN 3 ----------------

with tab3:

    st.subheader("Past Rebalancing Sessions")

    history = pd.read_sql_query("""
    SELECT session_id, created_at, portfolio_value, status
    FROM rebalance_sessions
    """, conn)

    if history.empty:
        st.info("No recommendations saved yet.")
    else:
        st.dataframe(history, use_container_width=True)

# ---------------- SCREEN 4 ----------------

with tab4:

    st.subheader("Edit Recommended Allocation")

    edited = st.data_editor(model, use_container_width=True)

    total_pct = edited["allocation_pct"].sum()

    st.metric("Total Allocation", total_pct)

    if total_pct != 100:
        st.error("Allocations must add up to exactly 100%")

    if st.button("Save Plan") and total_pct == 100:

        cursor = conn.cursor()

        for index,row in edited.iterrows():

            cursor.execute("""
            UPDATE model_funds
            SET allocation_pct=?
            WHERE fund_id=?
            """,(row["allocation_pct"],row["fund_id"]))

        conn.commit()

        st.success("Plan updated successfully")