from model_access import use_saved
from retail_exports import downloads
from retail_ui import plot
"""Compare historical churn probabilities without changing the original forecast."""
import plotly.express as px
import streamlit as st

from churn_comparison import compare_churn, reliability
from retail_insights import load

st.title("Model comparison")
st.caption("MySQL · 60-day purchase inactivity among identified buyers active in the preceding 180 days. This historical comparison leaves the original forecast unchanged.")


@st.cache_data(max_entries=2, show_spinner="Training three models and checking their probabilities…")
def run_comparison(data):
    return compare_churn(data)


orders = load("customers")
try:
    scores, predictions, effects, windows = use_saved("comparison", orders, run_comparison)
except ValueError:
    st.warning("Check for 360 days of order history, valid RFM features and both outcomes in each period.")
    st.stop()

test = windows.iloc[-1]
best = scores.loc[scores.Brier.idxmin()]
leader = best.Model
st.subheader("Which model estimated risk most accurately?")
st.caption(f"Test period ended {test['Outcomes through']:%d %b %Y}. Each model scored the same {test.Buyers:,} buyers. Lower Brier scores mean smaller probability errors.")
with st.grid(4, min_column_width=195):
    st.metric("Lowest Brier score", f"{best.Brier:.5f}", border=True)
    st.metric("Observed inactivity", f"{test.Inactive:.1%}", border=True)
    st.metric("Best model mean risk", f"{best['Mean risk']:.1%}", border=True)
    st.metric("Prediction gap", f"{best['Gap (pp)']:+.1f} pp", border=True)
st.write(f"**{leader} ({best.Version.lower()})** had the lowest Brier score in this period. A single seasonal test cannot establish a lasting advantage.")
st.dataframe(scores.sort_values("Brier"), hide_index=True, column_config={
    "Brier": st.column_config.NumberColumn(format="%.5f"),
    "AUC": st.column_config.NumberColumn(format="%.4f"),
    "Gap (pp)": st.column_config.NumberColumn(format="%+.2f"),
    "Mean risk": st.column_config.NumberColumn(format="percent")},
    alt=f"{leader} ({best.Version.lower()}) scored {best.Brier:.5f} on the Brier scale.")

downloads(scores.sort_values("Brier"), "model_comparison")
st.caption("ROC AUC measures ranking quality, with higher values preferred. Gap is average predicted risk minus actual inactivity in percentage points. Positive values indicate overprediction.")
with st.expander("How training, calibration and testing are separated"):
    st.dataframe(windows, hide_index=True, column_config={
        "Inactive": st.column_config.NumberColumn(format="percent")},
        alt="Three consecutive 60-day outcome periods separate training, calibration and testing.")
    st.write("1. Rebuild days since purchase, distinct invoices and gross spend at each cutoff. Use log-transformed features. Logistic Regression also standardizes them. Buyers can reappear at later cutoffs.")
    st.write("2. Train on the first period. Logistic Regression fits a linear relationship in log odds. Random Forest averages trees. Gradient Boosting adds trees that correct earlier errors.")
    st.write("3. Freeze the models and fit a sigmoid mapping on the second period. This adjusts probability estimates while usually preserving the ranking. The original churn page uses both periods for training.")
    st.write("4. Evaluate on the final period. We have already examined this period in the original churn analysis. Confirm any model choice on newer data before deployment.")

st.divider()
names = list(predictions)
model = st.selectbox("Inspect a model", names, index=names.index(leader), key="comparison_model")
pair = scores[scores.Model == model].set_index("Version")
st.subheader("Did calibration help?")
st.write(f"**{model}** moved from a Brier score of **{pair.loc['Raw','Brier']:.5f}** to **{pair.loc['Calibrated','Brier']:.5f}**. "
         f"The calibrated prediction gap is **{pair.loc['Calibrated','Gap (pp)']:+.1f} percentage points**.")
rates = reliability(predictions[model])
fig = px.line(rates, x="Predicted", y="Observed", color="Version", line_dash="Version",
              markers=True, hover_data={"Buyers":True, "Predicted":":.1%", "Observed":":.1%"},
              color_discrete_sequence=["#6478CE", "#098376"])
fig.add_shape(type="line", x0=0, y0=0, x1=1, y1=1, line=dict(dash="dot", color="gray"))
fig.update_xaxes(range=[0,1], tickformat=".0%", title="Average predicted risk")
fig.update_yaxes(range=[0,1], tickformat=".0%", title="Observed inactivity")
fig.update_layout(height=395, legend=dict(orientation="h", y=1.17), margin=dict(t=60,b=15))
plot(fig, alt=f"{model} calibrated mean risk is {pair.loc['Calibrated','Mean risk']:.1%} against {test.Inactive:.1%} observed.")
st.caption("The dotted diagonal represents perfect agreement. Points below it indicate overprediction. Each point covers a nonempty 10-percentage-point risk band. Hover for buyer counts. Small groups can be noisy.")

st.subheader("Which features matter most?")
impact = effects[effects.Model == model].sort_values("Increase")
top = impact.iloc[-1]
st.write(f"Shuffling **{top.Feature.lower()}** increased the calibrated model’s Brier score by **{top.Increase:.4f}** on average.")
bar = px.bar(impact, x="Increase", y="Feature", error_x="SD", orientation="h",
             text_auto=".4f", color_discrete_sequence=["#098376"])
bar.update_layout(height=250, margin=dict(t=10,b=15), xaxis_title="Increase in Brier score after shuffling", yaxis_title=None)
plot(bar, alt=f"{top.Feature} had the largest average effect for {model}.")
st.caption("We shuffle each test feature ten times while keeping the other two unchanged. Longer bars indicate greater reliance. Error bars show one standard deviation across shuffles. Correlated features can share importance. The results do not establish causation.")
with st.expander("Compare feature importance across models"):
    st.dataframe(effects, hide_index=True, alt="Mean Brier increase and shuffle variability for all three calibrated models.")
