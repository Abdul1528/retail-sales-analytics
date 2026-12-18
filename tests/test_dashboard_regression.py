"""Offline dashboard checks. No live database or writes required."""
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1] / "dashboards"
sys.path.insert(0, str(ROOT))
from retail_baskets import apriori, fp_growth
from retail_data import summarize
from retail_exports import documents
from retail_forecast import compare
from retail_insights import retention
from retail_recommend import Recommender
from retail_ui import SECTIONS


def test_navigation():
    pages = [p for group in SECTIONS.values() for p in group]
    assert len(set(p[0] for p in pages)) == len(pages) == 11
    assert sum(p[0] == "" for p in pages) == 1
    assert all((ROOT / "pages" / p[3]).is_file() for p in pages if p[3])


def test_export_roundtrip():
    source = pd.DataFrame({"Product": ["=1+1", "Tea"], "GBP": [2.5, 15.75]})
    csv, excel = documents(source)
    assert pd.read_csv(BytesIO(csv)).GBP.sum() == 18.25
    sheet = load_workbook(BytesIO(excel)).active
    assert sheet["A2"].data_type == "s"
    assert sheet["B3"].value == 15.75
    assert source.Product.iloc[0] == "=1+1"


def test_distinct_orders():
    frame = pd.DataFrame({"gross":[30,50,0], "cancellations":[0,0,12],
                          "invoice":["A","A","B"], "is_sale":[1,1,0]})
    assert summarize(frame) == dict(gross=80, cancellations=12, net=68, orders=1)


def test_cohort_missing_and_zero():
    orders = pd.DataFrame({"Buyer":["a","a","b"],
                           "Month":pd.PeriodIndex(["2011-01","2011-03","2011-03"], freq="M")})
    table, _ = retention(orders, pd.Timestamp("2011-03-31"))
    assert table.iloc[0].tolist() == [1,0,1]
    assert pd.isna(table.iloc[1,1])


def test_unseen_sales_do_not_affect_backtest_predictions():
    series = pd.Series(np.arange(52)*10000, index=pd.date_range("2011-01-03", periods=52, freq="W-MON"))
    before = compare(series)[2].Forecast
    series.iloc[-4:] = 0
    assert before.equals(compare(series)[2].Forecast)


def test_baskets_and_exclusions():
    rows = [set("ab"), set("ab"), set("ab"), set("ac"), set("d")]
    assert apriori(rows,2) == fp_growth(rows,2) == {("a",):4, ("b",):3, ("a","b"):3}
    picks = Recommender(rows).rank(["a"], 5, exclude={"b"})
    assert {p[0] for p in picks} == {"c","d"}
