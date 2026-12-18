from retail_exports import downloads
from retail_ui import plot
import plotly.express as px
import streamlit as st

from retail_data import format_gbp, MONEY_SCALE
from retail_insights import load

st.title("Product analysis")
st.caption("MySQL · All stock codes, including service charges. Cancellations count in the month recorded.")
data = load("products")
months = sorted(data.Month.unique())
with st.container(horizontal=True, border=True, vertical_alignment="bottom"):
    period = st.multiselect("Invoice months", months, placeholder="All months", key="months")
    search = st.text_input("Search code or description", key="search").strip()
    measure = st.selectbox("Rank by", ["Net", "Gross", "Units", "Cancelled"], key="rank")
if period:
    data = data[data.Month.isin(period)]
if search:
    matches = (data.Code.fillna("") + " " + data.Product.fillna("")).str.contains(
        search, case=False, regex=False)
    data = data[data.Code.isin(data.loc[matches, "Code"])]
if data.empty:
    st.info("No matching products. Clear the search or select another month.")
    st.stop()
items = data.sort_values("Month").groupby("Code", dropna=False).agg(
    Product=("Product", "last"), Units=("Units", "sum"),
    Gross=("Gross", "sum"), Cancelled=("Cancelled", "sum")).reset_index()
items["Net"] = items.Gross - items.Cancelled
with st.grid(4, min_column_width=195):
    for label, value in [("Stock codes", f"{len(items):,}"), ("Units sold", f"{items.Units.sum():,}"),
                         ("Net revenue", format_gbp(items.Net.sum())),
                         ("Cancellations", format_gbp(items.Cancelled.sum()))]:
        st.metric(label, value, border=True)
money = ["Net", "Gross", "Cancelled"]
items[money] = items[money] / MONEY_SCALE
items = items.sort_values(measure, ascending=False)
top = items.head(10).copy()
top["Label"] = top.Code.fillna("?") + " · " + top.Product.fillna("Unnamed").str.slice(0, 20)
st.subheader(f"Leading stock codes by {measure.lower()}")
fig = px.bar(top, x=measure, y="Label", orientation="h", hover_name="Product",
             color_discrete_sequence=["#087E70"])
fig.update_yaxes(tickfont_size=11, autorange="reversed", title=None, automargin=True)
fig.update_xaxes(title=None, tickprefix="" if measure == "Units" else "£")
fig.update_layout(height=400, margin=dict(t=10, b=10))
plot(fig, width="stretch", alt=f"{top.Label.iloc[0]} ranks first by {measure.lower()}.")
st.subheader("Product breakdown")
st.caption("Amounts in GBP. December 2011 covers only 1–9 December. Each code shows one representative description.")
st.dataframe(items, hide_index=True, column_config={
    col: st.column_config.NumberColumn(format="£%.2f") for col in money},
    alt="Stock codes ranked by the selected measure with gross sales, cancellations and net revenue.")

downloads(items, "products_gbp")
