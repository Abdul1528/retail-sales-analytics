# Retail Sales Analytics dashboard

From the project root in PyCharm’s PowerShell terminal, use the existing interpreter:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboards/retail_streamlit.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

The dashboard opens locally. Select invoice dates and markets above the KPI cards. Clearing the market filter shows all markets. The sidebar switches between MySQL and the processed CSV and can refresh the selected source.

## How it works

1. **Load data.** `retail_data.py` runs a fixed query through the saved MySQL CLI login. The `v_sales` and `v_cancellations` views already apply the project’s eligibility and duplicate rules. The query aggregates by date, country and invoice, preserving the information needed to count distinct orders after filtering.
2. **Cache the result.** `st.cache_data` holds MySQL results for five minutes. A filter change reruns the Streamlit script and slices the cached data in pandas. The local snapshot cache uses the file’s modification time, so regeneration of the processed CSV invalidates that cache.
3. **Build the figures.** Plotly receives monthly and market totals, then Streamlit embeds the interactive figures. Hover over points or bars to see values. Select a ranking measure to compare markets by net sales, gross sales or cancellation value.
4. **Reconcile metrics.** Gross sales come from eligible sales, cancellation value is shown as a positive amount, and net sales subtract cancellation value from gross sales. Orders count distinct eligible sales invoice numbers. Check the full-period totals against the KPI queries in `sql/04_business_analysis.sql` and the monthly chart against `v_monthly`.

When the MySQL CLI or server is unavailable, choose **Local snapshot** to work with the existing output in `data/processed/retail_lines.csv`.

The installed Streamlit package supplies the official `developing-with-streamlit` skill through the project’s `.agents/skills/` folder. In a new Codex turn, use that skill when extending the dashboard.
