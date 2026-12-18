# Portfolio preparation and reproduction

[README](../README.md) · [Data dictionary](data-dictionary.md) · [Dashboard guide](dashboard-guide.md)

## What the public source tree needs

| Path | Contents |
|---|---|
| README.md, requirements.txt, requirements-lock.txt | Entry point and Windows environment specifications |
| .streamlit/config.toml | Project appearance settings |
| src/ | Profiling, transformation, MySQL loading and reconciliation |
| sql/ | Reviewed SQL references, templates, reporting views and analysis |
| dashboards/ | Local app, model implementations, training and operating instructions |
| docs/ | Architecture, physical schema, field definitions, evaluation and usage |
| reports/DASHBOARD_QA_2026-12-17.md | Selected aggregate quality review |
| tests/ | Regression, storage lifecycle and synthetic reproduction checks |

Start with [the architecture diagram](architecture.svg). Follow the [transaction pipeline](../src/02_retail_pipeline.py) into the [reporting views](../sql/03_views.sql), then inspect [model evaluation](ml-evaluation.md). The repository layout keeps the entry point and the scheduled training job at their existing paths.

## Reproduce without a private dataset

Run these commands from a clean source copy on Windows x64 with CPython 3.13.3. Use a new environment outside any existing installation. No MySQL service or customer files are required for the offline suite.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m pytest tests -p no:cacheprovider -q
```

For a short demonstration, run the following two tests.

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_portfolio_smoke.py -q
```

- An invented six-line workbook includes one duplicate, one cancellation and an anonymous purchase. The pipeline should produce three sale invoices and £23 net sales. SQLite checks the processed CSV against independent SQL calculations.
- The Streamlit test injects three synthetic records at the invoice-loading boundary. The actual overview should display £13 net across two sale invoices and £8 across one after selecting UK. This check exercises the page and its filter without accessing a real login or model registry.

The full app and its business results still require the authorized data and local MySQL setup described in the [README](../README.md). SQLite checks query logic only. The offline suite cannot certify live database permissions, task scheduling, hosted deployment or model performance on new data.

## Dependency policy

**Verification on 17 December 2026.** A separate Windows x64 virtual environment installed all 132 locked distributions using CPython 3.13.3. All 15 direct requirements matched the lock. The dependency check reported no conflicts. The offline suite passed 20 tests with zero skips in a clean copy that excluded private data, local configuration and trained models. Streamlit theme configuration was included. A new MySQL server and Windows task were outside this test.

The direct specification pins the packages used for processing, database access, visualization, models, exploration and testing. The Windows lock captures the complete working distribution set excluding pip. It includes optional notebook dependencies. It is a version lock, without wheel hashes. A package version being pinned does not establish freedom from vulnerabilities.

For a future upgrade, install candidate versions in a separate environment, run the checks above and compare the candidate metrics with the [evaluation report](ml-evaluation.md). Review the lock diff for local paths and private indexes. Updating a runtime used by the training signature can trigger model rebuilding. Preserve the current environment until tests pass.

## Release checks

1. Keep source workbooks, all customer-level outputs, private SQL scratch work, machine settings, assistant state, local reports and model binaries outside the public candidate. Review any additional screenshots, notebook outputs and archives manually.
2. Review database bootstrap instructions. The schema reference assumes an existing table. Use the verified definition in the [dictionary](data-dictionary.md) for a new installation.
3. Review rights to publish the code, diagrams, product names and aggregate results. Provide dataset acquisition instructions only for a source whose provenance has been confirmed. No license or rights grant is implied.
4. Inspect the exact proposed public files and review any prior history if importing an existing repository. Ignore rules do not remove tracked files or scrub previous commits.
5. Obtain release approval before any external sharing, remote creation or push.
