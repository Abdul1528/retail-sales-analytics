# Retail dashboard quality review

17 December 2026 • Local Windows environment • MySQL read-only

## Results

Streamlit returned ready for all 11 pages. All 11 export panels generated CSV and Excel controls. A separate automated test opened an in-memory workbook and read the CSV to check numeric values and formula-like text. Individual files were not downloaded through every browser button.

| Page | Check | Cached run, seconds |
|---|---|---:|
| Executive summary | £9,748,131.07 net and 19,960 orders, complete-month chart | 0.76 |
| Sales overview | Matched summary, UK filter and local snapshot | 0.39 |
| Product analysis | 3,938 codes, units ranking, text search and empty results | 0.50 |
| Sales forecasting | £1,350,164.25 forecast, gross sales and final test switch | 0.45 |
| Customer analytics | 4,338 buyers and 65.6% repeat rate, cohort and segment controls | 0.56 |
| Customer clustering | K = 2 and K = 4, both scatter axes | 0.84 |
| Churn prediction | 847 flags at 70%, switched to 85% | 0.60 |
| Model comparison | Lowest Brier 0.21708, Random Forest selection | 0.54 |
| Customer lifetime value | £1,761,725.80 baseline, two-part Champions filter | 0.59 |
| Market basket analysis | 19,773 baskets, product search and confidence threshold | 0.46 |
| Product recommendations | Basket and customer modes, historical test on demand | 0.37 |

Times are single Streamlit interaction measurements on the local test server, excluding browser painting. They are not load-test percentiles. The first summary request took 30.6 seconds. Product analysis took 36.59 seconds on first load. The recommendation test took 12.97 seconds on its first requested run. Cold database and model setup remain the largest delays.

## Coverage and limits

- All routes opened in the browser. Desktop checks covered page headings, layout width and currency clipping. Phone-width spot checks covered the summary and recommendations. No physical phone, full keyboard audit, high concurrency or deployment testing was performed.
- The temporary QA server logged one Windows connection reset (10054). No page returned an application exception during the final verification. The normal server rendered the executive page with MySQL results.
- All 15 tests passed with `.venv\Scripts\python.exe -B -m pytest tests -p no:cacheprovider -q`. Six offline regression checks cover routes, export safety, distinct invoice totals, cohort gaps, forecast leakage and recommendation exclusions. Dependency verification with `pip check` passed.
- No changes to database records, model definitions or the source pipeline. The report describes runtime and display checks, not independent revalidation of every statistical model.

## Operation

Use the root launch command in dashboards/STREAMLIT.md so Streamlit reads the project theme. The overview remains the default route. The Executive Summary uses all markets. Overview filters apply only to that page. Open Export this table for the aggregate download. On Product recommendations, turn on Show historical basket test to access its results and exports.
