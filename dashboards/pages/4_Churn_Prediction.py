from model_access import use_saved
from retail_exports import downloads
from retail_ui import plot
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.metrics import roc_auc_score, brier_score_loss, confusion_matrix

from retail_insights import load
from retail_churn import evaluate, HORIZON

st.title("Customer churn prediction")
st.write("Which recent buyers are likely to go **60 days without another purchase**?")
st.caption("MySQL · Identified buyers with at least one sale in the preceding 180 days. Cancellations are excluded. Inactivity can be temporary.")


@st.cache_data(max_entries=2, show_spinner="Rebuilding historical RFM snapshots and testing predictions…")
def backtest(data):
    return evaluate(data)


orders = load("customers")
try:
    train, test, current, end = use_saved("churn", orders, backtest)
except ValueError:
    st.warning("Check for 360 days of complete order history, valid RFM values and both returning and inactive buyers.")
    st.stop()

tomorrow = pd.Timedelta(days=1)
st.subheader(f"Forecast for {end + tomorrow:%d %b %Y} – {end + HORIZON:%d %b %Y}")
st.caption(f"Historical simulation using data through {end:%d %b %Y}. Actual outcomes for this forecast are unavailable.")
threshold = st.slider("Flag buyers at or above this estimated risk (%)", 10, 95, 70, 5, key="threshold",
                      help="A lower threshold includes more buyers. The model stays fixed.")
flag = current.Risk >= threshold / 100
gap = 100 * (test.Risk.mean() - test.Inactive.mean())
if abs(gap) >= 1:
    direction = "above" if gap > 0 else "below"
    st.warning(f"On the historical test, average predicted inactivity was {abs(gap):.1f} percentage points {direction} the observed rate. Use scores to prioritize review. Individual probabilities are uncertain.")
with st.grid(4, min_column_width=195):
    st.metric("Eligible buyers", f"{len(current):,}", border=True)
    st.metric("Flagged buyers", f"{flag.sum():,}", border=True)
    st.metric("Flagged share", f"{flag.mean():.1%}", border=True)
    st.metric("Mean estimated risk", f"{current.Risk.mean():.1%}", border=True)

fig = px.histogram(current.assign(Status=flag.map({True:"Flagged", False:"Below threshold"}),
                                  Percent=current.Risk * 100), x="Percent", color="Status",
                   color_discrete_map={"Flagged":"#C45B24", "Below threshold":"#087E70"},
                   labels={"Percent":"Estimated inactivity risk (%)"})
fig.update_traces(xbins=dict(start=0, end=100, size=5), autobinx=False)
fig.add_vline(x=threshold, line_dash="dash")
fig.update_layout(height=330, bargap=.06, yaxis_title="Buyers", legend_title_text="",
                  legend=dict(orientation="h", y=1.16), margin=dict(t=55, b=15))
plot(fig, alt=f"{flag.sum():,} of {len(current):,} buyers meet the {threshold}% threshold.")
details = st.expander("Inspect flagged buyers", on_change="rerun")
if details.open:
    with details:
        detail = current.loc[flag, ["Risk", "Days", "Orders", "Gross"]].sort_values("Risk", ascending=False)
        if detail.empty:
            st.info("No buyers meet this threshold.")
        else:
            st.caption("Days since purchase, distinct invoices and gross spend come from the same 180-day window.")
            st.dataframe(detail.assign(Risk=detail.Risk * 100), column_config={
                "Risk": st.column_config.NumberColumn(format="%.1f%%"),
                "Gross": st.column_config.NumberColumn(format="£%.2f")},
                alt="Flagged buyers ordered from highest estimated risk with their purchase history.")

st.divider()
st.subheader("How well did earlier predictions perform?")
st.caption(f"Test outcomes from {end - HORIZON + tomorrow:%d %b %Y} through {end:%d %b %Y} · {len(test):,} buyers · {test.Inactive.mean():.1%} actually inactive")
predicted = test.Risk >= threshold / 100
tn, fp, fn, tp = confusion_matrix(test.Inactive, predicted, labels=[0, 1]).ravel()
auc = roc_auc_score(test.Inactive, test.Risk)
baseline = roc_auc_score(test.Inactive, test.Days)
with st.grid(4, min_column_width=195):
    st.metric("RFM ROC AUC", f"{auc:.3f}", border=True)
    st.metric("Recency-only ROC AUC", f"{baseline:.3f}", border=True)
    st.metric("Precision", f"{tp/(tp+fp):.1%}" if tp+fp else "No flags", border=True)
    st.metric("Recall", f"{tp/(tp+fn):.1%}", border=True)
st.caption("ROC AUC measures risk ranking across thresholds. Precision is the share of flagged buyers who became inactive. Recall is the share of inactive buyers we flagged.")
matrix = pd.DataFrame([[int(tp), int(fp)], [int(fn), int(tn)]],
                      index=["Flagged", "Below threshold"], columns=["Actually inactive", "Actually returned"])
st.dataframe(matrix, alt=f"At {threshold}%, {tp} correct flags, {fp} false alarms and {fn} missed inactive buyers.")


downloads(matrix.reset_index(), "churn_test")
bins = pd.cut(test.Risk, [0, .2, .4, .6, .8, 1], include_lowest=True,
              labels=["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"])
rates = test.groupby(bins, observed=True).agg(Buyers=("Days","size"), Estimated=("Risk","mean"),
                                             Observed=("Inactive","mean"))
rates.index.name = "Risk band"
st.subheader("Predicted versus observed inactivity")
chart = px.bar(rates.reset_index(), x="Risk band", y=["Estimated", "Observed"], barmode="group",
               text_auto=".0%", color_discrete_sequence=["#087E70", "#536BC1"])
chart.update_layout(height=340, yaxis_tickformat=".0%", yaxis_range=[0, 1.08],
                    yaxis_title="Inactive share", legend_title_text="", margin=dict(t=20, b=10))
plot(chart, alt=f"Mean predicted inactivity was {test.Risk.mean():.1%} versus {test.Inactive.mean():.1%} observed.")
brier = brier_score_loss(test.Inactive, test.Risk)
constant = ((test.Inactive - train.Inactive.mean()) ** 2).mean()
st.write(f"Average predicted inactivity was **{test.Risk.mean():.1%}** against **{test.Inactive.mean():.1%}** observed. "
         f"The Brier score was **{brier:.3f}** versus **{constant:.3f}** for always predicting the training inactivity rate. Lower is better.")
st.caption("One holiday-season test period provides limited evidence. Check the rates before using risk estimates for outreach. The threshold is illustrative.")
with st.expander("How training and testing work"):
    st.write(f"1. At {train.Cutoff.min():%d %b %Y} and {train.Cutoff.max():%d %b %Y}, calculate recency, frequency and gross spend from the previous 180 days including the cutoff. Label each buyer using the following 60 days.")
    st.write(f"2. Use {len(train):,} buyer snapshots. Buyers may recur at different dates. Apply log(1 + value), fit a scaler on training features and train logistic regression to estimate inactivity risk.")
    st.write(f"3. Score buyers as of {end-HORIZON:%d %b %Y} before using their next 60 days for evaluation. Compare with ranking buyers by days since purchase alone.")
    st.write("4. Refit with all three completed periods for the final forecast. The threshold changes who gets flagged without retraining. No predictions are written to MySQL.")
