from model_store import fingerprint
from model_access import saved
from retail_exports import downloads
from retail_ui import plot
from uuid import uuid4
import pandas as pd
import plotly.express as px
import streamlit as st

from retail_data import RetailDataError
from retail_recommend import (BASKET_SQL, COLUMNS, META, Recommender, evaluate,
                              extract, load_orders)

st.title("Product recommendations")
st.caption("MySQL · Explore products bought together or suggest something new from a buyer’s recent purchases.")


@st.cache_resource(ttl=300, max_entries=1, show_spinner="Indexing invoices and checking frequent product sets…")
def prepare():
    orders, names = load_orders()
    model = Recommender(orders.Items.tolist())
    return model, names, orders, uuid4().hex


@st.cache_data(ttl=300, max_entries=1, show_spinner="Testing five suggestions per later basket…")
def benchmark(_orders, version):
    return evaluate(_orders)


if st.sidebar.button("Refresh recommendations", icon=":material/refresh:"):
    extract.clear(BASKET_SQL, COLUMNS)
    extract.clear(META, ["Invoice", "Day", "Buyer"])
    prepare.clear()
    benchmark.clear()
try:
    orders, names = load_orders()
    model = saved("recommendations", orders)
    if model is None:
        model, names, orders, version = prepare()
    else:
        version = fingerprint("recommendations", orders)
except RetailDataError as error:
    st.error(str(error))
    st.stop()
except ValueError:
    st.error("Could not verify the basket history. Check the retail views.")
    st.stop()

st.caption(f"{model.n:,} merchandise baskets · {len(names):,} products · Through {orders.Day.max():%d %b %Y}")
mode = st.segmented_control("Recommendation source", ["Basket", "Customer history"],
                            default="Basket", required=True, key="rec_source")
excluded = set()
if mode == "Basket":
    default = "22386" if "22386" in names else model.codes[model.popular[0]]
    seeds = st.multiselect("Search by product code or description", model.codes, default=[default],
                           format_func=names.get, max_selections=10, key="rec_products")
    if not seeds:
        st.info("Showing popular products until you select a basket.")
else:
    buyer = st.selectbox("Customer ID", sorted(orders.Buyer.dropna().unique()), key="rec_buyer")
    history = orders[orders.Buyer == buyer]
    if history.empty:
        st.info("No identified purchase history available.")
        st.stop()
    excluded = set().union(*history.Items)
    seeds = sorted(history.Items.iloc[-1])
    st.caption(f"Using {len(seeds)} products from the latest invoice on {history.Day.iloc[-1]:%d %b %Y}. All {len(excluded)} previously bought products are excluded.")
    with st.expander("Latest basket"):
        st.text("\n".join(names[c] for c in seeds))

with st.container(horizontal=True, border=True, vertical_alignment="bottom"):
    method = st.segmented_control("Ranking method", ["Hybrid", "Cosine", "Popular"],
                                  default="Hybrid", required=True, key="rec_method")
    limit = st.slider("Suggestions", 3, 15, 5, key="rec_limit")
picks = model.rank(seeds, limit, method, excluded)
st.subheader("Suggested products")
st.caption("Scores rank products within a method. They are not purchase probabilities. Popular products fill any gaps and have no score.")
if picks:
    table = pd.DataFrame([(names[c], s, reason) for c, s, reason in picks],
                         columns=["Product", "Score", "Evidence"])
    st.write(f"**First suggestion · {table.Product.iloc[0]}**")
    st.caption(table.Evidence.iloc[0])
    st.dataframe(table, hide_index=True, column_config={
        "Score":st.column_config.NumberColumn(format="%.3f"),
        "Product":st.column_config.TextColumn(width="large"),
        "Evidence":st.column_config.TextColumn(width="large")},
        alt=f"{method} ranks {table.Product.iloc[0]} first. Evidence is shown for each product.")
else:
    st.info("All available products have already been purchased.")

with st.expander("How the rankings work"):
    st.write("1. Popular ranks by the number of merchandise invoices containing each code. One invoice contributes at most once per product.")
    st.write("2. Cosine divides shared invoices by the geometric mean of the two products’ invoice counts. Pairs with fewer than three shared invoices contribute zero. We average across the basket.")
    st.write("3. Hybrid gives equal weight to cosine and the strongest matching rule confidence. Apriori and FP-Growth must agree at 1% support. Rules use one or two starting products and require lift above one.")
    st.write("4. Suggestions exclude the selected products. Customer mode also excludes every prior purchase. Availability and current stock are unknown.")

st.divider()
if not st.toggle("Show historical basket test", key="show_benchmark", help="Run the comparison on earlier invoices when you need it."):
    st.stop()
st.subheader("Historical basket test")
st.caption("Train on earlier invoices. Reveal one random item per multi-product basket in the last 60 days and check five suggestions against the remaining items. This evaluates basket completion only.")
try:
    cutoff, count, scores = benchmark(orders, version)
except ValueError:
    st.info("Insufficient verified history for the basket test.")
    st.stop()
best = scores.loc[scores["Precision@5"].idxmax()]
st.write(f"**{int(count):,} baskets** from {cutoff:%d %b %Y}. {best.Method} had the highest precision at {best['Precision@5']:.1%}.")
fig = px.bar(scores, x="Method", y=["Precision@5","Recall@5","Hit rate"], barmode="group",
             text_auto=".1%", color_discrete_sequence=["#087E70","#536BC1","#CC782E"])
fig.update_layout(height=360, yaxis_tickformat=".0%", yaxis_title=None, legend_title=None,
                  legend=dict(orientation="h", y=1.2), margin=dict(t=55,b=15))
plot(fig, alt=f"{best.Method} led precision with {best['Precision@5']:.1%} of suggestions found in the same invoice.")
st.dataframe(scores, hide_index=True, column_config={
    col:st.column_config.NumberColumn(format="percent") for col in scores.columns[1:]},
    alt="All three methods evaluated on the same later baskets at five recommendations.")
st.caption("Precision is the share of five suggestions purchased. Recall is the share of hidden products recovered. Hit rate counts baskets with at least one match. New products use the popularity fallback. The test stays fixed when you change the controls.")

downloads(scores, "recommendation_test")
