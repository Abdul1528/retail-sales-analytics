"""Read-only data access and aggregation for the retail dashboard."""

from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import shutil
import subprocess

import pandas as pd


SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "processed" / "retail_lines.csv"
MONEY_COLUMNS = ["gross", "cancellations"]
MONEY_SCALE = 10_000
ORDER_KEYS = ["day", "country", "invoice", "is_sale"]
EVENT_COLUMNS = ORDER_KEYS + MONEY_COLUMNS

# One row per date, market and invoice per view. Keep the invoice number so
# distinct order counts stay correct when several dates or markets are selected.
SALES_SQL = """
WITH events AS (
    SELECT DATE(InvoiceDate) AS event_day, Country, InvoiceNo, 1 AS is_sale,
           CAST(SUM(amount) * 10000 AS SIGNED) AS gross, 0 AS cancellations
    FROM v_sales
    GROUP BY DATE(InvoiceDate), Country, InvoiceNo
    UNION ALL
    SELECT DATE(InvoiceDate), Country, InvoiceNo, 0,
           0, CAST(-SUM(amount) * 10000 AS SIGNED)
    FROM v_cancellations
    GROUP BY DATE(InvoiceDate), Country, InvoiceNo
)
SELECT JSON_ARRAY(event_day, Country, InvoiceNo, is_sale, gross, cancellations)
FROM events
"""


class RetailDataError(Exception):
    """A data access problem with a credential-safe message."""


def _mysql_problem(stderr: str) -> RetailDataError:
    if "(10013)" in stderr:
        return RetailDataError("Windows blocked access to local MySQL. Run the dashboard in a terminal with localhost access.")
    match = re.search(r"\bERROR\s+(\d+)\b", stderr)
    code = match.group(1) if match else ""
    if code in {"2002", "2003"}:
        return RetailDataError("MySQL could not be reached on localhost:3306. Check the MySQL80 service and local access.")
    if code == "1045":
        return RetailDataError("MySQL rejected the saved login. Check the existing read-only login profile in the MySQL CLI.")
    if code in {"1044", "1049", "1142", "1146", "1356"}:
        return RetailDataError("The retail views are missing or inaccessible to the saved read-only login.")
    return RetailDataError("The MySQL CLI could not load retail data. Check the saved read-only connection.")


def read_mysql() -> pd.DataFrame:
    mysql = shutil.which("mysql")
    if mysql is None:
        raise RetailDataError("MySQL CLI was not found on PATH. Use the same terminal as the existing MySQL integration.")

    # Check the account selected by the saved profile in the same CLI session.
    # All SQL is fixed, and widget input is filtered later in Python.
    sql = "SELECT DATABASE(), CURRENT_USER();\n" + SALES_SQL
    command = [
        mysql, "--no-defaults", "--login-path=retail_ai",
        "--host=localhost", "--port=3306", "--database=retail_sales_analytics",
        "--connect-timeout=5", "--default-character-set=utf8mb4",
        "--batch", "--skip-column-names", "--raw", "--execute=" + sql,
    ]
    try:
        result = subprocess.run(
            command, capture_output=True, encoding="utf-8", errors="replace",
            timeout=60, check=False,
        )
    except subprocess.TimeoutExpired:
        raise RetailDataError("The MySQL query timed out. Retry when the service is available.") from None
    except OSError:
        raise RetailDataError("The MySQL CLI could not be started.") from None

    if result.returncode:
        raise _mysql_problem(result.stderr)

    identity, _, rows = result.stdout.partition("\n")
    if identity != "retail_sales_analytics\tretail_ai@localhost":
        raise RetailDataError("The saved profile returned an unexpected database or account.")

    try:
        events = pd.DataFrame((json.loads(row) for row in rows.split("\n") if row), columns=EVENT_COLUMNS)
        events["day"] = pd.to_datetime(events["day"], format="%Y-%m-%d")
        events["country"] = events["country"].fillna("Unspecified")
        events[MONEY_COLUMNS] = events[MONEY_COLUMNS].astype("int64")
    except (TypeError, ValueError):
        raise RetailDataError("MySQL returned data in an unexpected format.") from None
    return events


def read_snapshot(path: Path) -> pd.DataFrame:
    source_columns = ["InvoiceDate", "Country", "InvoiceNo", "duplicate_flag", "amount", "transaction_type"]
    try:
        lines = pd.read_csv(
            path, usecols=source_columns,
            dtype={"InvoiceNo": "string", "Country": "string", "duplicate_flag": "boolean"},
            keep_default_na=False, na_values=[""],
        )
        eligible = lines.loc[~lines["duplicate_flag"].fillna(True) &
                             lines["transaction_type"].isin(["sale", "cancellation"])].copy()
        sale = eligible["transaction_type"].eq("sale")
        amount = eligible["amount"].mul(MONEY_SCALE).round().astype("int64")
        events = pd.DataFrame({
            "day": pd.to_datetime(eligible["InvoiceDate"]).dt.normalize(),
            "country": eligible["Country"].fillna("Unspecified"),
            "invoice": eligible["InvoiceNo"],
            "is_sale": sale,
            "gross": amount.where(sale, 0),
            "cancellations": -amount.where(~sale, 0),
        })
        return events.groupby(ORDER_KEYS, as_index=False, dropna=False)[MONEY_COLUMNS].sum()
    except (OSError, TypeError, ValueError):
        raise RetailDataError("The processed retail snapshot is missing or could not be read.") from None


def filter_events(events: pd.DataFrame, start: date, end: date, countries: list[str]) -> pd.DataFrame:
    date_match = events["day"].between(pd.Timestamp(start), pd.Timestamp(end))
    market_match = events["country"].isin(countries) if countries else True
    return events.loc[date_match & market_match]


def summarize(events: pd.DataFrame) -> dict[str, int]:
    gross = int(events["gross"].sum())
    cancellations = int(events["cancellations"].sum())
    return {
        "gross": gross,
        "cancellations": cancellations,
        "net": gross - cancellations,
        "orders": events.loc[events["is_sale"].eq(1), "invoice"].nunique(),
    }


def revenue_breakdown(events: pd.DataFrame, periods: pd.Series) -> pd.DataFrame:
    totals = events.groupby(periods, sort=True)[MONEY_COLUMNS].sum()
    totals["net"] = totals["gross"] - totals["cancellations"]
    return totals


def format_gbp(amount: int) -> str:
    pounds = Decimal(int(amount)) / MONEY_SCALE
    return f"−£{abs(pounds):,.2f}" if pounds < 0 else f"£{pounds:,.2f}"
