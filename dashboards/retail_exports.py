"""Downloads for aggregated dashboard tables only."""
from io import BytesIO
import streamlit as st


def safe_cells(frame):
    clean = frame.copy()
    for column in clean.select_dtypes(include=["object", "string"]):
        clean[column] = clean[column].map(
            lambda v: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v)
    return clean


@st.cache_data(max_entries=6, show_spinner=False)
def documents(frame):
    clean = safe_cells(frame)
    buf = BytesIO()
    clean.to_excel(buf, index=False, engine="openpyxl", sheet_name="Retail", freeze_panes=(1, 0))
    return clean.to_csv(index=False).encode("utf-8-sig"), buf.getvalue()


def downloads(frame, name):
    panel = st.expander("Export this table", icon=":material/download:", key="export_" + name, on_change="rerun")
    if panel.open:
        with panel:
            csv, workbook = documents(frame)
            with st.container(horizontal=True):
                st.download_button("Download CSV", csv, name + ".csv", "text/csv", on_click="ignore")
                st.download_button("Download Excel", workbook, name + ".xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   on_click="ignore")
