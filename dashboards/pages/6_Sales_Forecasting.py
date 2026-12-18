from model_access import use_saved
from retail_exports import downloads
from retail_ui import plot
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from retail_data import RetailDataError
from retail_cache import load_mysql
from retail_forecast import weekly, compare

st.title("Sales forecasting")
st.caption("MySQL · Weekly sales in GBP across all markets. Net sales subtract cancellations recorded that week.")


@st.cache_data(max_entries=2, show_spinner=False)
def compare_cached(series):
    return compare(series)


def load_weeks():
    events = load_mysql()
    if events.empty:
        raise RetailDataError("No sales history available.")
    return weekly(events)


if st.sidebar.button("Refresh forecast data", icon=":material/refresh:"):
    load_mysql.clear()
try:
    weeks, end = load_weeks()
except RetailDataError as error:
    st.error(str(error))
    st.stop()

target = st.segmented_control("Forecast measure", ["Net sales", "Gross sales"],
                              default="Net sales", required=True, key="forecast_measure")
column = "net" if target == "Net sales" else "gross"
try:
    ranking, test, past, future = use_saved(column, weeks[column], compare_cached)
except ValueError as error:
    st.warning(str(error))
    st.stop()
winner = ranking.Model.iloc[0]
model = st.selectbox("Forecast model", ranking.Model.tolist(), key=f"forecast_{column}",
                     help="Models are ordered by average absolute error across five historical forecasts.")
prediction = future[model]
selected = past[past.Model == model]
validation = selected[~selected.Holdout]
final = selected[selected.Holdout]
score = test.set_index("Model").loc[model]
margin = (validation.Actual - validation.Forecast).abs().quantile(.9)
sunday = pd.Timedelta(days=6)
st.subheader(f"{prediction.index[0]:%d %b %Y} – {prediction.index[-1] + sunday:%d %b %Y}")
st.caption(f"Historical simulation · Records end {end:%d %b %Y}. We omit the reporting week and use {len(weeks)} Monday–Sunday weeks through {weeks.index[-1]+sunday:%d %b %Y}.")
with st.grid(4, min_column_width=195):
    st.metric("Four-week forecast", f"£{prediction.sum():,.2f}", border=True)
    st.metric("Average per week", f"£{prediction.mean():,.2f}", border=True)
    st.metric("Final test MAE", f"£{score.MAE:,.0f}", border=True)
    st.metric("Final test WAPE", f"{score.WAPE:.1%}", border=True)
empty = weeks.index[weeks["Recorded days"].eq(0)]
if len(empty):
    dates = ", ".join(d.strftime("%d %b %Y") for d in empty)
    st.warning(f"No transactions recorded for weeks starting {dates}. They count as zero recorded sales. A closure or missing data could distort holiday forecasts.")
st.caption("One year of data cannot establish a repeating annual holiday pattern. A flat four-week average repeats the last four complete weeks’ mean, so its forecast total equals their total.")
history = weeks[column] / 10000
fig = go.Figure()
fig.add_scatter(x=history.index, y=history, name="Recorded", line_color="#087E70")
fig.add_scatter(x=prediction.index, y=prediction+margin, line_width=0, showlegend=False, hoverinfo="skip")
fig.add_scatter(x=prediction.index, y=prediction-margin, line_width=0, fill="tonexty",
                fillcolor="rgba(93,107,210,.18)", name="Historical error range", hoverinfo="skip")
fig.add_scatter(x=prediction.index, y=prediction, name="Forecast", mode="lines+markers",
                line=dict(color="#536BC1", dash="dash"))
fig.update_layout(yaxis_tickprefix="£", hovermode="x unified", height=375, margin=dict(t=50,b=15),
                  legend=dict(orientation="h", y=1.16))
plot(fig, alt=f"{model} projects £{prediction.sum():,.2f} for four weeks. Weekly historical error range is plus or minus £{margin:,.0f}.")
st.caption(f"Shading adds and subtracts £{margin:,.0f}, the 90th percentile of 20 absolute weekly validation errors. This rough range has no guaranteed coverage. Dates mark the start of each week.")
money = st.column_config.NumberColumn(format="£%.2f")
table = pd.DataFrame({"Monday":prediction.index.date, "Forecast":prediction.values,
                      "Lower":prediction.values-margin, "Upper":prediction.values+margin})
st.dataframe(table, hide_index=True, column_config={name:money for name in ["Forecast","Lower","Upper"]},
             alt="Weekly forecast and illustrative error range for each of the next four full weeks.")


downloads(table, "sales_forecast_gbp")
st.divider()
st.subheader("How the models compared")
st.write(f"**{winner}** had the lowest weekly mean absolute error across five validation windows. We reserved the last four weeks to check that choice.")
stage = st.segmented_control("Evaluation period", ["Validation", "Final test"], default="Validation",
                             required=True, key="forecast_stage")
results = ranking if stage == "Validation" else test
st.dataframe(results, hide_index=True, column_config={"MAE":money, "RMSE":money, "Bias":money,
             "WAPE":st.column_config.NumberColumn(format="percent")},
             alt=f"{results.Model.iloc[0]} had the lowest {stage.lower()} error at £{results.MAE.iloc[0]:,.0f} per week.")
st.caption("MAE is the average absolute miss. RMSE penalizes large misses more strongly. WAPE divides absolute errors by total absolute sales. Negative bias indicates underforecasting.")
st.subheader("Historical predictions against actual sales")
st.write(f"During the final test ({final.Monday.min():%d %b} – {final.Monday.max()+sunday:%d %b %Y}), "
         f"**{model}** predicted **£{final.Forecast.sum():,.2f}** against **£{final.Actual.sum():,.2f}** recorded.")
chart = go.Figure()
chart.add_scatter(x=selected.Monday, y=selected.Actual, name="Actual", line_color="#087E70")
chart.add_scatter(x=selected.Monday, y=selected.Forecast, name="Historical forecast",
                  line=dict(color="#536BC1",dash="dash"), mode="lines+markers")
chart.add_vrect(x0=final.Monday.min(), x1=final.Monday.max()+sunday, fillcolor="gray",
                opacity=.12, line_width=0, annotation_text="Final test")
chart.update_layout(yaxis_tickprefix="£", hovermode="x unified", height=340, margin=dict(t=55,b=15),
                    legend=dict(orientation="h", y=1.2))
plot(chart, alt=f"Final test bias was £{score.Bias:,.0f} per week for {model}.")
with st.expander("How the forecasts are built"):
    st.write("1. Sum eligible sales and cancellations by calendar week. Drop the opening partial week and skip the latest reporting week.")
    st.write("2. Compare repeating the last value, averaging four weeks, exponential smoothing that weights recent weeks more, and Ridge regression using four lagged sales values.")
    st.write("3. Move the training cutoff forward four weeks at a time. Fit smoothing weights and regression scaling inside each training window. Forecast across the skipped week without using its actual sales.")
    st.write("4. Select by validation MAE, check the untouched final four weeks, then refit on all completed history. Model selection here is exploratory. The forecast dates are beyond the available data.")
