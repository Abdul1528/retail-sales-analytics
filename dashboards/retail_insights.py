"""Fixed read-only extracts for the two analysis pages."""
import json
import subprocess

import numpy as np
import pandas as pd
import streamlit as st

from retail_data import RetailDataError, _mysql_problem

PRODUCTS = """
WITH retail_events AS (
 SELECT StockCode, Description, InvoiceDate, Quantity, amount, 1 sold FROM v_sales
 UNION ALL
 SELECT StockCode, Description, InvoiceDate, Quantity, amount, 0 FROM v_cancellations
), totals AS (
 SELECT DATE_FORMAT(InvoiceDate,'%Y-%m') period_key, StockCode sku,
 MAX(Description) label, SUM(IF(sold,Quantity,0)) units,
 SUM(IF(sold,amount,0)) gross, SUM(IF(sold,0,-amount)) cancelled
 FROM retail_events GROUP BY period_key, sku
)
SELECT JSON_ARRAY(period_key,sku,label,CAST(units AS SIGNED),
 CAST(gross*10000 AS SIGNED),CAST(cancelled*10000 AS SIGNED)) FROM totals
"""
CUSTOMERS = """
WITH orders AS (
 SELECT CustomerID, InvoiceNo, MAX(InvoiceDate) purchased, SUM(amount) spend
 FROM v_sales WHERE CustomerID IS NOT NULL GROUP BY CustomerID, InvoiceNo
)
SELECT JSON_ARRAY(CustomerID,DATE(purchased),CAST(spend*10000 AS SIGNED),
 (SELECT DATE(MAX(InvoiceDate)) FROM retail_lines)) FROM orders
"""
QUERIES = {
    "products": (PRODUCTS, ["Month", "Code", "Product", "Units", "Gross", "Cancelled"]),
    "customers": (CUSTOMERS, ["Buyer", "Day", "Spend", "End"]),
}


@st.cache_data(ttl=300, max_entries=4, show_spinner="Reading retail data from MySQL…")
def extract(sql, columns):
    try:
        result = subprocess.run([
            "mysql", "--no-defaults", "--login-path=retail_ai", "--host=localhost",
            "--port=3306", "--database=retail_sales_analytics", "--connect-timeout=5",
            "--default-character-set=utf8mb4", "--batch", "--raw", "--skip-column-names",
            "--execute=SELECT DATABASE(), CURRENT_USER(); " + sql,
        ], capture_output=True, encoding="utf-8", timeout=60)
        if result.returncode:
            raise _mysql_problem(result.stderr)
        account, _, rows = result.stdout.partition("\n")
        if account != "retail_sales_analytics\tretail_ai@localhost":
            raise RetailDataError("Unexpected MySQL account or database.")
        return pd.DataFrame([json.loads(s) for s in rows.split("\n") if s], columns=columns)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        raise RetailDataError("Check local MySQL availability and the saved CLI profile.") from None


def load(name):
    if st.sidebar.button("Refresh MySQL data", icon=":material/refresh:"):
        extract.clear(*QUERIES[name])
    try:
        data = extract(*QUERIES[name])
    except RetailDataError as error:
        st.error(str(error))
        st.stop()
    if data.empty:
        st.info("No matching transactions in MySQL.")
        st.stop()
    return data


def customers(orders):
    orders = orders.copy()
    orders["Day"] = pd.to_datetime(orders.Day)
    end = pd.Timestamp(orders.End.iloc[0])
    orders["Month"] = orders.Day.dt.to_period("M")
    rfm = orders.groupby("Buyer").agg(
        Last=("Day", "max"), Orders=("Day", "size"), Gross=("Spend", "sum"),
        Cohort=("Month", "min"))
    rfm["Days"] = (end - rfm.Last).dt.days + 1
    r, f, m = [np.ceil(5 * rfm[col].rank(method="average", pct=True, ascending=col != "Days"))
               .astype(int) for col in ("Days", "Orders", "Gross")]
    rfm["RFM"] = r.astype(str) + f.astype(str) + m.astype(str)
    rfm["Segment"] = np.select(
        [(r >= 4) & (f >= 4) & (m >= 4), (r <= 2) & ((f >= 4) | (m >= 4)),
         r <= 2, f >= 4, (r >= 4) & (rfm.Orders == 1)],
        ["Champions", "At risk", "Dormant", "Loyal", "Recent first purchase"],
        default="Other active")
    return rfm, orders, end


def retention(orders, end):
    active = orders[["Buyer", "Month"]].drop_duplicates().copy()
    first = active.groupby("Buyer").Month.transform("min")
    age = active.Month.astype(int) - first.astype(int)
    counts = pd.crosstab(first, age)
    last = end.to_period("M").ordinal
    counts = counts.reindex(columns=range(last - first.min().ordinal + 1), fill_value=0)
    calendar = counts.index.asi8[:, None] + counts.columns.to_numpy()
    return counts.where(calendar <= last), calendar == last
