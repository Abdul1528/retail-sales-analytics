from retail_exports import downloads
from retail_ui import plot
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from retail_data import format_gbp, MONEY_SCALE
from retail_insights import customers, load, retention

st.title("Customer analytics")
rfm, orders, end = customers(load("customers"))
st.caption(f"MySQL · Identified buyers through {end:%d %b %Y} · Gross purchases exclude cancellations and anonymous orders.")
repeat = rfm.Orders.gt(1)
with st.grid(4, min_column_width=195):
    for label, value in [("Buyers", f"{len(rfm):,}"), ("Repeat buyers", f"{repeat.sum():,}"),
                         ("Repeat rate", f"{repeat.mean():.1%}"), ("Gross spend", format_gbp(rfm.Gross.sum()))]:
        st.metric(label, value, border=True)
st.subheader("RFM segments")
st.caption("Recency measures days since the last purchase as of the day after the data ends. Frequency counts distinct invoices. Monetary value measures gross spend.")
summary = rfm.groupby("Segment").agg(Buyers=("Orders", "size"), Orders=("Orders", "sum"),
                                     Gross=("Gross", "sum"), Median_days=("Days", "median")).reset_index()
summary["Gross"] /= MONEY_SCALE
metric = st.segmented_control("Compare segments by", ["Buyers", "Gross", "Orders"],
                              default="Buyers", required=True, key="metric")
summary = summary.sort_values(metric, ascending=False)
fig = px.bar(summary, y="Segment", x=metric, orientation="h", text_auto=".3s",
             color_discrete_sequence=["#087E70"], hover_data=["Buyers", "Orders", "Median_days", "Gross"])
fig.update_yaxes(autorange="reversed", title=None)
fig.update_xaxes(title=None, tickprefix="£" if metric == "Gross" else "")
fig.update_layout(height=300, margin=dict(t=10, b=10))
plot(fig, alt=f"{summary.Segment.iloc[0]} leads by {metric.lower()}.")
details = st.expander("Segment rules and buyer details", on_change="rerun")
if details.open:
    with details:
        st.write("Each score runs from 1 to 5 by percentile, with ties sharing their average rank. Recent purchases, more orders and higher spend score higher.")
        st.caption("First matching rule wins. Champions score 4+ on all three. At risk have R ≤ 2 and F or M ≥ 4. Dormant have R ≤ 2. Loyal have F ≥ 4. Recent first purchase means R ≥ 4 with one order. Remaining buyers are grouped as Other active.")
        selected = st.multiselect("Filter buyer details by segment", summary.Segment.tolist(), key="segments")
        detail = rfm[rfm.Segment.isin(selected)] if selected else rfm
        st.dataframe(detail[["Segment", "RFM", "Days", "Orders", "Gross"]].assign(
            Gross=detail.Gross / MONEY_SCALE).sort_values("Gross", ascending=False),
            column_config={"Gross": st.column_config.NumberColumn(format="£%.2f")},
            alt="Individual buyers with RFM scores, days since purchase, orders and gross spend.")
st.divider()
st.subheader("Monthly cohort retention")
st.caption("Each row groups buyers by first observed purchase month. M0 is the original group. Later cells count buyers who purchased that month, even after a gap. Blank cells are unobserved.")
mode = st.segmented_control("Show retention as", ["Share", "Buyers"], default="Share",
                            required=True, key="mode")
counts, final_month = retention(orders, end)
share = counts.div(counts[0], axis=0)
values = share if mode == "Share" else counts
labels = values.map(lambda v: "" if v != v else (f"{v:.1%}" if mode == "Share" else f"{v:.0f}"))
if not end.is_month_end:
    labels = labels.mask(final_month, labels + "*")
    st.caption(f"* Partial month through {end:%d %b %Y}. Compare with care.")
rows = [f"{p:%b %Y} ({int(n)})" for p, n in counts[0].items()]
heat = go.Figure(go.Heatmap(z=values.to_numpy(), text=labels.to_numpy(), texttemplate="%{text}",
    x=[f"M{i}" for i in counts.columns], y=rows, colorscale="Teal", zmin=0,
    zmax=1 if mode == "Share" else None, showscale=False, xgap=2, ygap=2,
    customdata=counts.to_numpy(), hoverongaps=False,
    hovertemplate="%{y} · %{x}<br>%{customdata:.0f} buyers · %{text}<extra></extra>"))
heat.update_yaxes(autorange="reversed", automargin=True)
heat.update_xaxes(side="top")
heat.update_layout(height=70 + 34 * len(rows), margin=dict(t=35, b=10))
plot(heat, alt="Monthly activity by first purchase cohort. Full values follow in the accessible table.")
with st.expander("Cohort data table"):
    labels.index = rows
    labels.columns = [f"M{i}" for i in counts.columns]
    st.dataframe(labels, alt="Monthly retention by cohort, with starting buyer counts in parentheses.")

downloads(labels.reset_index(), "cohort_retention")
