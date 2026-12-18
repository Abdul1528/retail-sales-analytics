"""Shared navigation and chart presentation for the local retail workspace."""
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent
SECTIONS = {
    "Business performance": [
        ("Executive_Summary", "Executive summary", "space_dashboard", "executive.py"),
        ("", "Sales overview", "monitoring", None),
        ("Product_Analysis", "Product analysis", "inventory_2", "1_Product_Analysis.py"),
        ("Sales_Forecasting", "Sales forecasting", "timeline", "6_Sales_Forecasting.py"),
    ],
    "Customers": [
        ("Customer_Analytics", "Customer analytics", "groups", "2_Customer_Analytics.py"),
        ("Machine_Learning", "Customer clustering", "scatter_plot", "3_Machine_Learning.py"),
        ("Customer_Lifetime_Value", "Customer lifetime value", "savings", "7_Customer_Lifetime_Value.py"),
        ("Churn_Prediction", "Churn prediction", "person_search", "4_Churn_Prediction.py"),
        ("Model_Comparison", "Model comparison", "compare_arrows", "5_Model_Comparison.py"),
    ],
    "Merchandising": [
        ("Market_Basket_Analysis", "Market basket analysis", "shopping_basket", "8_Market_Basket_Analysis.py"),
        ("Product_Recommendations", "Product recommendations", "recommend", "9_Product_Recommendations.py"),
    ],
}


def navigate(overview):
    st.set_page_config(layout="wide", initial_sidebar_state="auto")
    st.logo(str(ROOT / "brand.svg"), size="large")
    sections = {}
    for section, pages in SECTIONS.items():
        sections[section] = [
            st.Page("pages/" + file if file else overview, title=label, icon=f":material/{icon}:",
                    url_path=path or None, default=not path)
            for path, label, icon, file in pages
        ]
    page = st.navigation(sections, expanded=True)
    section = next(name for name, pages in sections.items() if page in pages)
    st.caption(f"**RETAIL ANALYTICS**   /   {section}")
    page.run()


def plot(figure, *, alt, **kwargs):
    """Keep interactive hover and download controls consistent across pages."""
    figure.update_layout(hoverlabel=dict(namelength=-1), separators=".,")
    kwargs.setdefault("config", {"displaylogo": False, "displayModeBar": "hover",
                                  "modeBarButtonsToRemove": ["select2d", "lasso2d"]})
    with st.container(border=True):
        st.plotly_chart(figure, alt=alt, **kwargs)
