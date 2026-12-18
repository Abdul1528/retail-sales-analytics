# Retail model operations

## Scheduled checks

Windows Task Scheduler runs RetailSalesAnalytics-DailyModels at 09:00 local time when the current Windows user is signed in. It runs with limited privileges and the project virtual environment, independently of PyCharm and Streamlit. The PC must be awake and the existing MySQL service and CLI profile available. A missed run is not guaranteed to catch up.

The dashboard also requests the same task when a model input no longer matches. Requests are throttled for five minutes. The scheduler ignores overlapping instances and the trainer holds a Windows file lock. Source data caches can delay change detection by up to five minutes. Use the page refresh control to fetch fresh data. A task may perform a full read-only data check even when no model changes.

## What is saved

The separate trainer calls the original analytical functions to reproduce their displayed results. It also fits matching estimators independently where the original code discards them. Tests at publication check that the reloaded estimators reproduce the relevant outputs. Changes to those original algorithms may need equivalent changes in train_models.py.

- Clustering stores the log-input scaler, K-Means models, group mappings and comparison results.
- Churn stores the full forecasting pipeline and original historical evaluation. Comparison stores separate raw and calibrated test models. These do not replace the primary churn forecast.
- Customer value stores logistic and Gamma pipelines. The existing choice of baseline is preserved.
- Gross and net weekly forecasts each store the Ridge pipeline, last four values and smoothing state.
- Market basket analysis stores verified rules. Recommendations store the trained sparse index and association rules. Its historical benchmark remains on demand.

The dashboard validates the current input fingerprint and loads precomputed results for matching inputs. Recommendations use the restored index directly. Live MySQL data is still needed to establish the match. A missing or stale model falls back to existing live calculations, which can take longer. Training does not write to the database.

## Storage and versions

Windows Local AppData under RetailSalesAnalytics/models holds the encrypted model files, timestamped release manifests, active.json and last_check.json. This directory is outside the Dropbox project. Files are compressed with joblib and protected with Windows DPAPI for the training user. Treat serialized models as trusted local code. Do not load arbitrary files or copy other users' models into this directory.

A release ID combines a UTC timestamp and a random suffix. Each entry records the input digest, training code and runtime signature, artifact checksum, creation time and version. Changes to shared training code or runtime trigger a full rebuild. Changed model inputs rebuild the affected entries. Equivalent inputs can reuse prior entries. A manifest is activated by atomic replacement only after every group verifies. Failed attempts may leave unreferenced files. Older versions are retained without automatic deletion.

The gates check integrity and computational consistency. They do not guarantee that business performance improves. Examine dashboard backtests before acting on a new dataset.

## Operations from the project root in PowerShell

Check the schedule and last result.

```powershell
Get-ScheduledTaskInfo -TaskName RetailSalesAnalytics-DailyModels
Get-Content (Join-Path $env:LOCALAPPDATA 'RetailSalesAnalytics/models/last_check.json')
```

Run a normal check or deliberately rebuild every artifact.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 dashboards/train_models.py
.\.venv\Scripts\python.exe -B -X utf8 dashboards/train_models.py --force
```

Exit codes are 0 for successful publication or verification, 1 for failure and 2 for an overlapping run. If a run fails, inspect the last check, verify MySQL and local profile access, and retry. Do not display passwords. The sidebar Model versions panel shows the active release and the latest check after a rerun.

To suspend or resume the daily task, use Disable-ScheduledTask or Enable-ScheduledTask with -TaskName RetailSalesAnalytics-DailyModels. Disabling it also prevents dashboard-triggered checks. Moving the project or replacing the virtual environment requires checking the scheduled executable, script and working directory. Rebuild locally after migration to a different Windows account.
