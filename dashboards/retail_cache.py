"""Single invoice cache used by summary, sales and forecasting."""
import streamlit as st
from retail_data import read_mysql


@st.cache_data(ttl=300, max_entries=1, show_spinner="Reading invoices from MySQL…")
def load_mysql():
    return read_mysql()
