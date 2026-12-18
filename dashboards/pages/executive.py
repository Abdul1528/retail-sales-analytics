from retail_exports import downloads
import plotly.graph_objects as go
import streamlit as st

from retail_cache import load_mysql
from retail_data import MONEY_SCALE, RetailDataError, format_gbp, revenue_breakdown, summarize

st.title("Executive summary")
if st.sidebar.button("Refresh sales data", icon=":material/refresh:"):
    load_mysql.clear()
try:
    sales = load_mysql()
except RetailDataError as error:
    st.error(str(error))
    st.info("Open Sales overview and choose Local snapshot for offline analysis.")
    st.stop()
if sales.empty:
    st.info("No eligible invoices are available.")
    st.stop()

first, last = sales.day.min(), sales.day.max()
totals = summarize(sales)
monthly = revenue_breakdown(sales, sales.day.dt.to_period("M"))
complete = monthly.loc[(monthly.index.start_time >= first) & (monthly.index.end_time.normalize() <= last)]
markets = revenue_breakdown(sales, sales.country).sort_values("net", ascending=False)
st.caption(f"MySQL · {first:%d %b %Y} – {last:%d %b %Y} · All markets · GBP")
with st.grid(4, min_column_width=195):
    for key, label in [("net", "Net sales"), ("gross", "Gross sales"),
                       ("cancellations", "Cancellations"), ("orders", "Orders")]:
        value = f"{totals[key]:,}" if key == "orders" else format_gbp(totals[key])
        st.metric(label, value, border=True)

if not complete.empty:
    peak = complete.net.idxmax()
    with st.container(border=True):
        st.subheader("Monthly sales")
        st.write(f"**{peak:%B %Y}** led complete months with **{format_gbp(complete.loc[peak, 'net'])}** in net sales.")
        fig = go.Figure(go.Bar(x=complete.index.strftime("%b %y"), y=complete.net / MONEY_SCALE,
                         marker_color=["#057569" if p == peak else "#7296AD" for p in complete.index],
                         hovertemplate="%{x} · £%{y:,.2f}<extra></extra>", name="Net sales"))
        fig.update_layout(height=285, margin=dict(t=5,b=10,l=5,r=5), yaxis_tickprefix="£")
        st.plotly_chart(fig, config={"displaylogo":False}, alt=f"Highest complete month was {peak:%B %Y}.")
        if len(complete) < len(monthly):
            st.caption("Full-period totals include partial months. This chart excludes them.")

st.subheader("Business priorities")
with st.grid(3, min_column_width=252):
    with st.container(border=True):
        st.caption("MARKET CONCENTRATION")
        share = markets.net.iloc[0] / totals["net"] if totals["net"] else None
        st.subheader(str(markets.index[0]))
        if share is not None:
            st.write(f"The leading market contributed **{share:.1%}** of net sales. Review the mix in Sales overview.")
        st.write(f"Compare demand across **{len(markets)} markets** before allocating inventory.")
    with st.container(border=True):
        st.caption("CANCELLATIONS")
        if totals["gross"]:
            st.subheader(f"{totals['cancellations']/totals['gross']:.1%} of gross sales")
        st.write("Rank products by cancellation value to identify stock codes worth investigating.")
        st.page_link("pages/1_Product_Analysis.py", label="Review products", icon=":material/arrow_forward:")
    with st.container(border=True):
        st.caption("ORDER VALUE")
        if totals["orders"]:
            st.subheader(f"£{totals['gross']/MONEY_SCALE/totals['orders']:,.2f} per order")
        st.write("Explore common product combinations before testing bundles to increase gross order value.")
        st.page_link("pages/8_Market_Basket_Analysis.py",label="Explore baskets", icon=":material/arrow_forward:")
with st.expander("Monthly figures and definitions"):
    st.caption("Net sales equal gross sales less recorded cancellations. Orders count distinct sale invoices. Figures include anonymous purchases.")
    rows = monthly.copy() / MONEY_SCALE
    rows.index = monthly.index.astype(str)
    rows.index.name = "Month"
    st.dataframe(rows, column_config={c:st.column_config.NumberColumn(format="£%.2f") for c in rows},
                 alt="All months of gross sales, recorded cancellations and net sales, including partial months.")

downloads(rows.reset_index(), "monthly_sales_gbp")
