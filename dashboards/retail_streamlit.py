"""Streamlit entry point for the Online Retail dashboard."""

from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from retail_exports import downloads
from retail_cache import load_mysql
from retail_ui import navigate
from retail_data import (
    MONEY_SCALE,
    SNAPSHOT,
    RetailDataError,
    filter_events,
    format_gbp,

    read_snapshot,
    revenue_breakdown,
    summarize,
)


MEASURES = {
    "net": ("Net sales", "#087e70", "solid"),
    "gross": ("Gross sales", "#687ce2", "dash"),
    "cancellations": ("Cancellation value", "#ba6331", "dot"),
}
CHART_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


@st.cache_data(show_spinner=False, max_entries=2)
def load_snapshot(version: int) -> pd.DataFrame:
    """Cache by file modification time so a regenerated CSV is picked up."""
    return read_snapshot(SNAPSHOT)


def trend_chart(monthly: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    for name in ("gross", "net", "cancellations"):
        label, color, dash = MEASURES[name]
        figure.add_scatter(
            x=monthly.index.to_timestamp(), y=monthly[name] / MONEY_SCALE,
            name=label, mode="lines+markers",
            line={"color": color, "dash": dash, "width": 3 if name == "net" else 2},
            marker={"size": 6},
            hovertemplate="%{fullData.name}: £%{y:,.2f}<extra></extra>",
        )
    figure.update_layout(
        height=310, margin={"l": 8, "r": 12, "t": 42, "b": 12},
        hovermode="x unified",
        legend={"orientation": "h", "x": 0, "y": 1.18, "yanchor": "top"},
    )
    figure.update_xaxes(tickformat="%b %y", hoverformat="%B %Y", automargin=True)
    figure.update_yaxes(tickprefix="£", title=None, automargin=True)
    return figure


def market_chart(markets: pd.DataFrame, measure: str) -> go.Figure:
    label, color, _ = MEASURES[measure]
    ranked = markets.nlargest(8, measure).sort_values(measure)
    figure = go.Figure(go.Bar(
        x=ranked[measure] / MONEY_SCALE, y=ranked.index, orientation="h",
        marker_color=color, name=label,
        hovertemplate="%{y}<br>£%{x:,.2f}<extra></extra>",
    ))
    figure.update_layout(height=310, margin={"l": 8, "r": 14, "t": 12, "b": 12})
    figure.update_xaxes(tickprefix="£", automargin=True)
    figure.update_yaxes(automargin=True)
    return figure


def main() -> None:
    st.title("Sales overview")
    st.caption("Track revenue, orders and cancellations across markets.")
    with st.sidebar:
        st.subheader("Data source")
        source = st.radio("Source", ("MySQL", "Local snapshot"), label_visibility="collapsed", key="source")
        if st.button("Refresh data", key="refresh_data", icon=":material/refresh:"):
            if source == "MySQL":
                load_mysql.clear()
            else:
                load_snapshot.clear()
        if source == "MySQL":
            st.caption("Read-only retail views. Query results are cached for five minutes.")
        else:
            st.caption("Uses the processed transaction CSV in this project.")

    try:
        with st.spinner("Loading retail data…"):
            data = load_mysql() if source == "MySQL" else load_snapshot(SNAPSHOT.stat().st_mtime_ns)
    except RetailDataError as error:
        st.error(str(error))
        if source == "MySQL":
            st.info("Select Local snapshot in the sidebar to use the processed CSV.")
        return
    except OSError:
        st.error("The processed retail snapshot could not be opened.")
        return
    if data.empty:
        st.info("This source contains no eligible sales or cancellations.")
        return

    first_day, last_day = data["day"].min().date(), data["day"].max().date()
    with st.container(horizontal=True, vertical_alignment="bottom", border=True):
        date_range = st.date_input(
            "Invoice dates", (first_day, last_day), min_value=first_day,
            max_value=last_day, format="DD/MM/YYYY", width=300, key="invoice_dates",
        )
        countries = st.multiselect(
            "Markets", sorted(data["country"].unique()), placeholder="All markets",
            width=390, key="markets",
        )
    if len(date_range) != 2:
        st.info("Choose an end date to apply the date range.")
        return

    start, end = date_range
    filtered = filter_events(data, start, end, countries)
    market_label = f"{len(countries):,} selected markets" if countries else "All markets"
    if len(countries) == 1:
        market_label = "1 selected market"
    st.caption(f"{source} · {start:%d %b %Y} to {end:%d %b %Y} · {market_label} · GBP")

    metrics = summarize(filtered)
    with st.grid(4, min_column_width=195):
        for key, label in (
            ("gross", "Gross sales"), ("cancellations", "Cancellation value"),
            ("net", "Net sales"), ("orders", "Sales orders"),
        ):
            value = f"{metrics[key]:,}" if key == "orders" else format_gbp(metrics[key])
            st.metric(label, value, border=True)
    if filtered.empty:
        st.info("No sales or cancellations match this date range and market selection.")
        return

    month_index = pd.period_range(start, end, freq="M")
    monthly = revenue_breakdown(filtered, filtered["day"].dt.to_period("M")).reindex(month_index, fill_value=0)
    markets = revenue_breakdown(filtered, filtered["country"])
    with st.grid(2, min_column_width=405):
        with st.container(border=True):
            st.subheader("Monthly revenue")
            best_month = monthly["net"].idxmax()
            st.plotly_chart(
                trend_chart(monthly), width="stretch", config=CHART_CONFIG, key="revenue_trend",
                alt=f"Highest net sales were {format_gbp(monthly.loc[best_month, 'net'])} in {best_month:%B %Y}.",
            )
            if start.day != 1 or (end + timedelta(days=1)).day != 1:
                st.caption("The selected range includes a partial month.")
        with st.container(border=True):
            st.subheader("Revenue by market")
            measure = st.segmented_control(
                "Rank by", tuple(MEASURES), format_func=lambda key: MEASURES[key][0],
                default="net", required=True, key="market_measure",
            )
            top_market = markets[measure].idxmax()
            st.plotly_chart(
                market_chart(markets, measure), width="stretch", config=CHART_CONFIG, key="market_rank",
                alt=f"{top_market} ranks first for {MEASURES[measure][0].lower()} at {format_gbp(markets.loc[top_market, measure])}.",
            )
            st.caption("Top eight markets for the selected measure.")

    st.subheader("Market breakdown")
    st.dataframe(
        markets.sort_values("net", ascending=False).div(MONEY_SCALE).reset_index(),
        column_config={
            "country": "Market",
            "gross": st.column_config.NumberColumn("Gross sales", format="£%0.2f"),
            "cancellations": st.column_config.NumberColumn("Cancellation value", format="£%0.2f"),
            "net": st.column_config.NumberColumn("Net sales", format="£%0.2f"),
        },
        hide_index=True, width="stretch",
        alt="Compare gross sales, cancellation value and net sales for each selected market.",
    )
    downloads(markets.sort_values("net", ascending=False).div(MONEY_SCALE).reset_index(), "market_sales_gbp")
    st.caption("Net sales subtract cancellation value from gross sales. Orders are distinct eligible sales invoices.")


if __name__ == "__main__":
    from model_access import model_status
    model_status()
    navigate(main)
