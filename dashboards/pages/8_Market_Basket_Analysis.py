from model_access import saved
from retail_exports import downloads
from retail_ui import plot
import plotly.express as px
import streamlit as st

from retail_baskets import BASKET_SQL, COLUMNS, mine
from retail_data import RetailDataError
from retail_insights import extract

st.title("Market basket analysis")
st.caption("MySQL · Products purchased on the same invoice. Anonymous sales are included. Each stock code counts once per basket.")


@st.cache_data(ttl=300, show_spinner="Checking Apriori and FP-Growth against the same invoices…")
def results():
    return mine(extract(BASKET_SQL, COLUMNS))


if st.sidebar.button("Refresh basket data", icon=":material/refresh:"):
    extract.clear(BASKET_SQL, COLUMNS)
    results.clear()
try:
    stored = saved("baskets", extract(BASKET_SQL, COLUMNS))
    n, products, lines, counts, rules = stored if stored is not None else results()
except (RetailDataError, ValueError) as error:
    st.error(str(error))
    st.stop()

with st.grid(4, min_column_width=195):
    for label, value in [("Baskets", f"{n:,}"), ("Product codes", f"{products:,}"),
                         ("Products per basket", f"{lines/n:.1f}"), ("Rules before filters", f"{len(rules):,}")]:
        st.metric(label, value, border=True)
st.caption(f"Apriori and FP-Growth agree at 1% minimum support · {counts[1]:,} individual products, {counts[2]:,} pairs and {counts[3]:,} triples.")
with st.expander("How baskets and rules are calculated"):
    st.write("1. Start with positive quantities in the deduplicated sales view. Exclude postage, carriage, manual entries, fees, samples, bad-debt adjustments and gift vouchers. Keep single-product baskets in the denominator.")
    st.write("2. Apriori removes candidate sets with infrequent subsets. FP-Growth builds a prefix tree and mines smaller conditional trees. We check every count before displaying results.")
    st.write("3. For each pair or triple, predict one product from the remaining products. Support is the share of all baskets containing the entire set. Confidence is the share of baskets with the starting products that also contain the suggested product.")
    st.write("4. Lift divides confidence by the suggested product’s overall purchase rate. A lift above 1 indicates positive association. The arrow describes a conditional rate, not purchase order or causation.")
st.subheader("Explore cross-selling opportunities")
with st.container(horizontal=True, border=True, vertical_alignment="bottom"):
    support = st.slider("Minimum support (%)", 1.0, 5.0, 1.0, .1, key="basket_support")
    confidence = st.slider("Minimum confidence (%)", 0, 100, 30, 5, key="basket_confidence")
    lift = st.slider("Minimum lift", 0.0, 30.0, 1.0, .5, key="basket_lift")
with st.container(horizontal=True, border=True, vertical_alignment="bottom"):
    size = st.segmented_control("Product sets", ["Pairs", "Triples", "Both"], default="Pairs",
                                required=True, key="basket_size")
    rank = st.selectbox("Rank by", ["Baskets", "Confidence", "Lift"], key="basket_rank")
    query = st.text_input("Starting product code or name", key="basket_search").strip()
left, right = rules.columns[:2]
view = rules[(rules.Support >= support/100) & (rules.Confidence >= confidence/100) &
             (rules.Lift >= lift)]
if size != "Both":
    view = view[view.Size == (2 if size == "Pairs" else 3)]
if query:
    view = view[view[left].str.contains(query, regex=False, case=False)]
if view.empty:
    st.info("No matching rules. Reduce the minimums, choose another set size or clear the search.")
    st.stop()
view = view.sort_values([rank, "Support", "Confidence"] if rank != "Confidence" else [rank, "Support"],
                        ascending=False).reset_index(drop=True)
st.caption(f"{len(view):,} directional rules. The two directions of a pair can have different confidence.")
st.subheader("Read a rule")
i = st.selectbox("Inspect a ranked rule", range(min(100, len(view))),
                 format_func=lambda j: f"{j+1}. {view.at[j,left]} → {view.at[j,right]}")
row = view.iloc[i]
st.write(f"Of the baskets containing **{row[left]}**, **{row.Confidence:.1%}** also contained **{row[right]}**.")
st.write(f"The full set appeared in **{row.Baskets:,}** baskets ({row.Support:.2%} of all baskets). "
         f"The suggested product appeared **{row.Lift:.2f}×** as often in these starting baskets as in all baskets.")
st.subheader("Reach and strength")
fig = px.scatter(view, x="Support", y="Confidence", color="Lift", hover_name=left,
                 hover_data={right:True, "Baskets":True, "Support":":.2%", "Confidence":":.1%", "Lift":":.2f"},
                 color_continuous_scale="Teal", render_mode="svg")
fig.update_traces(marker_size=10, opacity=.8)
fig.update_xaxes(tickformat=".1%")
fig.update_yaxes(tickformat=".0%")
fig.update_layout(height=380, margin=dict(t=10,b=10))
plot(fig, alt=f"{len(view)} matching rules with support up to {view.Support.max():.2%} and confidence up to {view.Confidence.max():.1%}.")
st.caption("Each point represents a rule. Hover for the products and counts. Some points overlap.")
st.subheader("Ranked rules")
display = view.drop(columns="Size").copy()
for col in ["Support", "Confidence"]:
    display[col] = display[col] * 100
st.dataframe(display, hide_index=True, column_config={"Confidence":st.column_config.NumberColumn(format="%.2f%%"),
             "Support":st.column_config.NumberColumn(format="%.2f%%"), "Lift":st.column_config.NumberColumn(format="%.2f")},
             alt=f"Rules ranked by {rank.lower()}, with both products, invoice counts, support, confidence and lift.")

downloads(display.rename(columns={"Support":"Support (%)","Confidence":"Confidence (%)"}), "basket_rules")
