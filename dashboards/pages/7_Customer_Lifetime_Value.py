from model_access import use_saved
from retail_exports import downloads
from retail_ui import plot
import pandas as pd
import plotly.express as px
import streamlit as st

from retail_clv import analyze, HORIZON
from retail_insights import load

st.title("Customer lifetime value")
st.caption("MySQL · A 60-day gross revenue proxy for CLV. Full customer lifetimes, margins and acquisition costs are unavailable. Anonymous purchases and cancellations are excluded.")


@st.cache_data(max_entries=2, show_spinner="Rebuilding RFM histories and testing customer value estimates…")
def calculate(data):
    return analyze(data)


data = load("customers")
try:
    buyers, test, end = use_saved("clv", data, calculate)
except ValueError:
    st.warning("Check for 360 days of valid sales history and buyers with both zero and positive future spend.")
    st.stop()

methods = {"Recent spending": "Baseline", "Two-part RFM": "Expected"}
errors = {name: (test[key] - test.Actual).abs().mean() for name, key in methods.items()}
best = min(errors, key=errors.get)
day = pd.Timedelta(days=1)
st.subheader(f"Estimated purchases · {end+day:%d %b %Y} – {end+HORIZON:%d %b %Y}")
st.caption(f"Historical simulation for {len(buyers):,} buyers active during the 180 days through {end:%d %b %Y}. Outcomes beyond that date are unknown.")
method = st.segmented_control("Estimation method", list(methods), default=best, required=True, key="clv_method")
key = methods[method]
actual = test.Actual.sum()
gap = test[key].sum() / actual - 1 if actual else None
if gap is not None:
    st.warning(f"On the holiday-season test, {method} estimated {abs(gap):.1%} {'below' if gap < 0 else 'above'} actual sales. Treat these values as exploratory.")
segments = st.multiselect("RFM segments from the last 180 days", sorted(buyers.Segment.unique()),
                          placeholder="All segments", key="clv_segments")
subset = buyers[buyers.Segment.isin(segments)] if segments else buyers
ranked = subset.sort_values(key, ascending=False).copy()
ranked["Projected"] = ranked.Historical + ranked[key]
total = ranked[key].sum()
with st.grid(4, min_column_width=195):
    for label, value in [("Eligible buyers", f"{len(ranked):,}"),
                         ("Observed spend to date", f"£{ranked.Historical.sum():,.2f}"),
                         ("Next 60 days", f"£{total:,.2f}"),
                         ("Per buyer · 60 days", f"£{ranked[key].mean():,.2f}")]:
        st.metric(label, value, width=280, border=True)
st.caption("Observed spend covers all available history for the selected buyers. Only the latest 180 days feed the estimates. RFM segments can differ from the full-history Customer Analytics page.")

summary = ranked.groupby("Segment").agg(Buyers=("Days","size"), Estimated=(key,"sum"),
                                        Average=(key,"mean")).reset_index().sort_values("Estimated")
st.subheader("Where is the expected revenue concentrated?")
fig = px.bar(summary, x="Estimated", y="Segment", orientation="h", text_auto=".3s",
             hover_data={"Buyers":True, "Average":":,.2f", "Estimated":":,.2f"},
             color_discrete_sequence=["#087E70"])
fig.update_xaxes(title="Estimated 60-day revenue", tickprefix="£")
fig.update_yaxes(title=None)
fig.update_layout(height=220+28*len(summary), margin=dict(t=15,b=15))
plot(fig, alt=f"{summary.Segment.iloc[-1]} has the largest estimated total at £{summary.Estimated.iloc[-1]:,.2f}.")
money = st.column_config.NumberColumn(format="£%.2f")
st.dataframe(summary.sort_values("Estimated", ascending=False), hide_index=True,
             column_config={"Estimated":money,"Average":money}, alt="Buyer counts, expected total and per-buyer amounts for each segment.")

downloads(summary.sort_values("Estimated", ascending=False), "customer_segments_gbp")
st.subheader("Buyer estimates")
st.caption("Projected combines recorded spend since the dataset began with the selected 60-day estimate. Gross is the 180-day input. Days measures recency.")
cols = ["Segment", "Days", "Orders", "Gross", "Historical"]
if key == "Expected":
    st.caption("Probability is the chance of positive spend. Conditional is the estimated 60-day spend among buyers who spend.")
    cols += ["Probability", "Conditional"]
cols += [key, "Projected"]
st.dataframe(ranked[cols], height=320, column_config={
    **{c:money for c in ["Gross","Historical","Conditional",key,"Projected"]},
    "Probability":st.column_config.NumberColumn(format="percent")},
    alt="Buyers ranked by estimated future purchases with RFM inputs and historical spend.")
st.divider()
st.subheader("How accurate were the estimates?")
st.caption(f"All {len(test):,} eligible test buyers · {end-HORIZON+day:%d %b %Y} – {end:%d %b %Y}. Segment filters above affect the forecast only.")
st.write(f"**{best}** had the smaller mean absolute error per buyer. We used this single test to choose the default. Check performance on another period before relying on it.")
report = pd.DataFrame([{"Method":name, "MAE":errors[name], "Estimated":test[c].sum(),
                        "Actual":actual, "Bias per buyer":(test[c]-test.Actual).mean()}
                       for name,c in methods.items()])
st.dataframe(report, hide_index=True, column_config={c:money for c in report.columns[1:]},
             alt=f"{best} had the lowest error at £{errors[best]:,.2f} per buyer.")
bands = pd.qcut(test[key].rank(method="first"), 5, labels=["Lowest","2","3","4","Highest"])
groups = test.groupby(bands, observed=True)[[key,"Actual"]].mean().rename(columns={key:"Estimated"})
groups.index.name = "Predicted value group"
chart = px.bar(groups.reset_index(), x="Predicted value group", y=["Estimated","Actual"],
               barmode="group", color_discrete_sequence=["#536BC1","#087E70"])
chart.update_layout(yaxis_title="Mean spend per buyer", yaxis_tickprefix="£", legend_title_text="",
                    height=340, margin=dict(t=20,b=15))
plot(chart, alt=f"Highest predicted fifth averaged £{groups.Actual.iloc[-1]:,.2f} actual against £{groups.Estimated.iloc[-1]:,.2f} predicted.")
with st.expander("How both estimates work"):
    st.write("1. For each cutoff, count days since last purchase, distinct invoices and gross spend during the preceding 180 days. Buyers with no future orders receive zero spend in completed outcome windows.")
    st.write("2. Recent spending divides 180-day gross by three. This assumes the same pace for 60 more days.")
    st.write("3. The two-part model multiplies the probability of positive spend from logistic regression by estimated spend among paying buyers from Gamma regression. Both use log-transformed, standardized RFM inputs.")
    st.write(f"4. Train at {end-3*HORIZON:%d %b %Y} and {end-2*HORIZON:%d %b %Y} using the next 60 days as outcomes. Test at {end-HORIZON:%d %b %Y}, then refit on all three completed periods. The chart groups test buyers into five equally sized bands by predicted value.")
