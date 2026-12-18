# Retail Sales Analytics

[![Retail analytics CI](https://github.com/Abdul1528/retail-sales-analytics/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Abdul1528/retail-sales-analytics/actions/workflows/tests.yml)

A Windows application for exploring retail revenue, customer behaviour and product combinations. The 11-page Streamlit dashboard brings together MySQL reporting, predictive models and historical tests. The supplied transaction history runs from **1 December 2010 to 9 December 2011**. All amounts are GBP.

[Open the local dashboard](http://127.0.0.1:8501/) · [Executive summary](http://127.0.0.1:8501/Executive_Summary) · [User guide](docs/dashboard-guide.md) · [Data dictionary](docs/data-dictionary.md) · [ML evaluation](docs/ml-evaluation.md) · [Portfolio checks](docs/portfolio-checks.md)

## Dashboard preview

**Executive summary** covers the full transaction history in its KPI cards. The chart compares complete months, so the nine days of December 2011 do not distort the trend.

![Executive summary showing £9.75 million in net sales and a November 2011 peak](docs/screenshots/executive.png)

| Sales overview | Sales forecasting |
|---|---|
| [![Monthly revenue and net sales by market](docs/screenshots/sales.png)](docs/screenshots/sales.png) | [![Weekly sales with a four-week projection and historical error band](docs/screenshots/forecast.png)](docs/screenshots/forecast.png) |
| Filter by date and market to compare gross sales, cancellations and net revenue. | Compare the projection with historical test errors. The shaded range reflects past errors and may miss future outcomes. |

Select either thumbnail for the full-size capture. See the [dashboard guide](docs/dashboard-guide.md) for interactive controls.

## What the analysis shows

| Question | Finding | How to use it |
|---|---|---|
| What did the business sell? | £10,642,110.80 gross less £893,979.73 in cancellations yielded £9,748,131.07 net across 19,960 sales orders. | Compare complete months. December 2011 ends on day nine. |
| Who returned? | 2,845 of 4,338 identified buyers placed multiple orders (65.6%). | Inspect retention by first observed purchase month. |
| How concentrated was spending? | The higher-spending K-Means group accounted for 85.1% of identified gross spend across 38.5% of identified buyers. | Explore customer concentration before planning outreach. |
| Which items go together? | Pink Polkadot and Red Retrospot jumbo bags shared 825 merchandise invoices. | Test a bundle before assuming incremental sales. |

Revenue includes eligible positive charges. Net sales are an analytical measure. Costs and acquisition spending are unavailable. Model estimates are historical simulations and have no observed outcomes after the data cutoff.

## Start the configured project

Use PowerShell in the project root. Keep the project virtual environment and the existing saved MySQL login. The local dashboard requires Windows, the MySQL CLI on PATH and the configured server on localhost port 3306. The regular launch command binds to loopback.

```powershell
.\.venv\Scripts\python.exe src/05_local_preflight.py
.\.venv\Scripts\python.exe -m streamlit run dashboards/retail_streamlit.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Open [Sales overview](http://127.0.0.1:8501/) and verify the net sales figure above. If the app is already running, open the link directly. Use **Ctrl+C** in the launching terminal to stop it. For offline exploration, select **Local snapshot** on Sales overview with the processed CSV available. Other analytical pages require MySQL.

## Reproduce on a new Windows machine

The reference environment uses Python 3.13.3, MySQL 8.0.44, pandas 3.1.1, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1, joblib 1.6.0, Streamlit 1.68.0 and Plotly 7.2.0. [requirements.txt](requirements.txt) lists direct dependencies. Use the [Windows lock](requirements-lock.txt) to install the complete tested package set. Run these commands in a fresh copy from its project root.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m pytest tests -p no:cacheprovider -q
```

**Try the pipeline without private data.** The tests include a [synthetic Excel-to-SQLite check](tests/test_portfolio_smoke.py) that generates six rows in a temporary folder. Full dashboard use requires the steps below. Local reports, trained artifacts and transaction files are excluded. The preflight script may report an absent local execution guide in a fresh copy. Use the setup instructions here.

1. Supply your authorized workbook at `data/raw/Online Retail.xlsx`. Raw and processed datasets are ignored by Git. Check its eight source columns against the [dictionary](docs/data-dictionary.md).
2. Run the [pipeline](src/02_retail_pipeline.py) with `.\.venv\Scripts\python.exe src/02_retail_pipeline.py`. It regenerates files in `data/processed`. Use `--output` with a separate directory for a comparison run.
3. For an empty installation, follow the [verified schema and provisioning notes](docs/data-dictionary.md#empty-database-setup). **Do not run sql/02_schema.sql as a fresh schema installer.** It expects an existing table and includes account changes.
4. Only for a new, empty destination, run `.\.venv\Scripts\python.exe src/03_load_mysql.py`. The loader requests a private password, checks counts and totals, and commits or rolls back. Skip loading on an already populated system.
5. Have the database administrator review and apply [the view definitions](sql/03_views.sql) and provision the saved read-only CLI profile. The dashboard checks the expected local account and database. Keep loader and reporting permissions separate.
6. Run the checks below, start the app and follow the [dashboard guide](docs/dashboard-guide.md). To populate saved versions, run the trainer under the same Windows account as the dashboard.

## System architecture

![Workbook through Python and MySQL to the local dashboard, with independent scheduled training and protected storage](docs/architecture.svg)

[Open full-size architecture](docs/architecture.svg)

**Data path.** The pipeline preserves all 541,909 source lines and flags repeated records. The MySQL loader is the write step. Reporting reads the views and, for some cutoffs, the base table. Page controls filter data locally. The dashboard caches invoices and analytical extracts for five minutes. The local CSV fallback bypasses MySQL on the overview.

**Model path.** A separate job checks data, code and runtime versions. It verifies saved predictions before publishing an active manifest. The dashboard reads matching results or uses its existing calculation and requests a training check. The trained recommendation index supports interactive queries. Aggregate workbooks are generated on demand.

## Database design

![The retail_lines base table and its three derived reporting views](docs/database-er.svg)

[Open full-size ER diagram](docs/database-er.svg) · [Field types, indexes, derived measures and exclusions](docs/data-dictionary.md)

The database is a transaction-line table with three views. Invoice, customer and product identifiers recur on many lines. The project has no separate dimension tables or declared foreign keys.

## Automated tests

The [GitHub Actions workflow](.github/workflows/tests.yml) runs on pushes, pull requests and manual dispatch. It uses a Windows 2025 runner with 64-bit Python 3.13.3. The pip cache speeds up downloads and the lock file determines which versions are installed. The job checks dependency compatibility before running the offline test suite.

To repeat the checks locally after installing the locked environment, run these commands from the project root.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m pytest tests -p no:cacheprovider -q
```

The workflow needs no MySQL credentials or private transaction files. The smoke tests process a synthetic workbook through SQLite and render the Streamlit sales overview with invented data. Run from a Windows account with a writable temporary folder so pytest can isolate each run. Verify the live database and interactive dashboard separately using the checks below and the [dashboard guide](docs/dashboard-guide.md).

## Verify data and code

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests -p no:cacheprovider -q
.\.venv\Scripts\python.exe src/04_validate_mysql.py --engine mysql
```

The first command runs offline tests, including Windows model storage checks. The second uses the local CLI and processed outputs for reconciliation. See [portfolio checks](docs/portfolio-checks.md) for the clean-environment results and the [dashboard QA report](reports/DASHBOARD_QA_2026-12-17.md) for the earlier 15-test milestone and UI coverage. An optional SQLite reference run with `--engine sqlite-reference` checks SQL logic independently.

The workbook binary checksum differs from an earlier reference. The earlier normalized comparison matched all 541,909 rows across the 12 output fields. The cause of the binary difference remains unresolved. Keep the original workbook and reference hash for provenance.

## Model operations

```powershell
.\.venv\Scripts\python.exe -B -X utf8 dashboards/train_models.py
Get-ScheduledTaskInfo -TaskName RetailSalesAnalytics-DailyModels
```

Training checks all eight artifact groups and skips unchanged inputs. The second command applies on the configured machine. A fresh checkout does not register a Windows task. For equivalent scheduling, use Task Scheduler to run the virtual environment's python.exe with arguments `-B -X utf8 dashboards/train_models.py`, the project root as the working directory, daily at 09:00 local time while signed in. Use limited privileges and prevent concurrent instances.

Windows DPAPI protects the local files under `%LOCALAPPDATA%\RetailSalesAnalytics\models`. Rebuild on another account. Load only trusted artifacts. See [model operations](dashboards/MODEL_OPERATIONS.md) for checks, failure handling and forced rebuilds.

## Project map

| Location | Responsibility |
|---|---|
| [src](src/) | Profiling, classification, transactional loading and reconciliation |
| [sql](sql/) | Account setup references, view definitions and analytical queries |
| [dashboards](dashboards/) | Streamlit entry point, shared UI, data access, models and training workflow |
| [pages](dashboards/pages/) | Executive, customer, product and predictive views |
| [tests](tests/) | Offline regression and lifecycle tests |
| [reports](reports/) | Historical QA, reconciliation and implementation records |
| [docs](docs/) | Diagrams, data definitions, evaluation results and usage instructions |

## License and dataset attribution

The [MIT License](LICENSE) covers this project's original software and documentation. Third-party packages retain their own licenses.

**Data source** — Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33) [Dataset]. UCI Machine Learning Repository. The dataset is licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

Download the workbook from the [UCI dataset page](https://archive.ics.uci.edu/dataset/352/online+retail) and place it at `data/raw/Online Retail.xlsx`. The repository excludes the workbook and processed transactions. The pipeline removes duplicate rows, classifies sales and cancellations, and calculates revenue. The dashboard, screenshots and reports present aggregates and model estimates derived from those records. See the [data dictionary](docs/data-dictionary.md) for definitions.

## Privacy and scope

Keep credentials, customer-level exports, raw data and serialized models private. The dashboard is designed for local use. Review authentication, access controls, data rights and report contents before publishing. Predictive results cover historical holdouts only. A model passing a storage check can still make poor forecasts.
