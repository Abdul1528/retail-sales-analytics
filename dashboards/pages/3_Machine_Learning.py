from model_access import use_saved
from retail_exports import downloads
from retail_ui import plot
import pandas as pd
import plotly.express as px
import streamlit as st

from retail_data import MONEY_SCALE, format_gbp
from retail_insights import customers, load
from retail_clusters import compare

st.title("K-Means customer clustering")
rfm, _, end = customers(load("customers"))
st.caption(f"MySQL · {len(rfm):,} identified buyers through {end:%d %b %Y} · Gross purchases only")
with st.expander("How the model works"):
    st.write("1. Each buyer contributes three numbers — days since purchase, distinct invoices and gross spend in pounds. The existing RFM segments are reserved for comparison.")
    st.write("2. We apply log(1 + value) to reduce skew, then standardize each column to give the three features comparable weight.")
    st.write("3. K-Means alternates between assigning buyers to their nearest center and updating the centers. Each K gets 20 starts with seed 42.")
    st.write("4. Silhouette ranges from −1 to 1. Higher scores indicate better separation. Inertia measures squared distance within groups and normally falls as K increases. Neither metric predicts future behaviour.")

features = rfm[["Days", "Orders", "Gross"]].copy()
features["Gross"] = features.Gross / MONEY_SCALE
if len(features) < 3 or len(features.drop_duplicates()) < 2 or (features < 0).any().any() or features.isna().any().any():
    st.warning("Clustering requires at least three buyers, two distinct profiles and complete nonnegative RFM values.")
    st.stop()


@st.cache_data(max_entries=2, show_spinner="Comparing cluster counts across all buyers…")
def train(frame):
    return compare(frame)


scores, assignments = use_saved("clusters", features, train)
best = int(scores.loc[scores.Silhouette.idxmax(), "K"])
st.subheader("Choose the number of groups")
st.caption(f"K = {best} has the highest silhouette score among the tested models. Try another K to see whether finer groups are useful.")
k = st.segmented_control("Number of clusters (K)", scores.K.tolist(), default=best, required=True, key="clusters")
buyers = features.assign(Group=assignments[k], Segment=rfm.Segment)
profile = buyers.groupby("Group").agg(
    Buyers=("Days", "size"), Days=("Days", "median"), Orders=("Orders", "median"),
    Spend=("Gross", "median"), Revenue=("Gross", "sum")).reset_index()
score = scores.set_index("K").loc[k]
with st.grid(4, min_column_width=195):
    st.metric("Buyers assigned", f"{profile.Buyers.sum():,}", border=True)
    st.metric("Silhouette", f"{score.Silhouette:.3f}", border=True)
    st.metric("Smallest group", f"{int(score['Smallest group']):,}", border=True)
    st.metric("Gross spend", format_gbp(rfm.Gross.sum()), border=True)
with st.expander("Compare model scores"):
    st.dataframe(scores, hide_index=True, alt=f"K = {best} gives the strongest average separation.")
st.subheader("Customer profiles")
st.caption("Groups are numbered by descending median spend for each K. Days, orders and spend are medians. Revenue is the group total.")
st.dataframe(profile, hide_index=True, column_config={
    "Spend": st.column_config.NumberColumn(format="£%.2f"),
    "Revenue": st.column_config.NumberColumn(format="£%.2f")},
    alt=f"Group 1 has the highest median spend at £{profile.Spend.iloc[0]:,.2f}.")

downloads(profile, "cluster_profiles")
st.subheader("Explore purchase patterns")
axis = st.segmented_control("Horizontal axis", ["Days", "Orders"], default="Days", required=True, key="axis")
fig = px.scatter(buyers.sort_values("Group"), x=axis, y="Gross", color="Group", symbol="Group",
                 hover_data=["Days", "Orders", "Segment"], opacity=.65, render_mode="webgl",
                 log_y=bool((buyers.Gross > 0).all()), labels={"Days":"Days since last purchase",
                 "Orders":"Distinct orders", "Gross":"Gross spend (£)"})
fig.update_layout(legend=dict(orientation="h", y=1.12), height=460, margin=dict(t=65, b=25))
plot(fig, alt=f"Buyer spend against {axis.lower()} by cluster. Compare group medians in the profiles table.")
st.caption("Each point represents one buyer. Spend uses a logarithmic axis when all values are positive. Select a legend entry to hide or show a group.")
st.subheader("How do the groups compare with RFM segments?")
st.caption("Counts show where the existing business rules and the learned groups overlap. A buyer belongs to one row and one column.")
cross = pd.crosstab(buyers.Group, buyers.Segment)
chart = px.imshow(cross, text_auto=True, aspect="auto", color_continuous_scale="Teal",
                  labels={"color":"Buyers"})
chart.update_layout(margin=dict(t=10, b=15), height=220 + 35*k)
plot(chart, alt=f"The most common RFM segment in Group 1 is {cross.iloc[0].idxmax()}.")
