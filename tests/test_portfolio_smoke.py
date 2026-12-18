"""Offline end-to-end check using an invented retail workbook in pytest's temp folder."""
from pathlib import Path
import json
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def test_synthetic_workbook_to_sqlite(tmp_path):
    columns = ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
               "UnitPrice", "CustomerID", "Country"]
    sale = ["100", "A1", "Demo mug", 2, "2011-01-05", 5, 1, "UK"]
    rows = [
        sale, sale.copy(),
        ["100", "B2", "Demo box", 1, "2011-01-05", 4, 1, "UK"],
        ["101", "A1", "Demo mug", 1, "2011-02-10", 5, 1, "UK"],
        ["102", "B2", "Demo box", 2, "2011-02-11", 4, None, "France"],
        ["C103", "B2", "Demo box", -1, "2011-02-12", 4, 1, "UK"],
    ]
    source = tmp_path / "sample.xlsx"
    output = tmp_path / "processed"
    pd.DataFrame(rows, columns=columns).to_excel(source, index=False)
    for script, args in [
        ("02_retail_pipeline.py", ["--input", str(source)]),
        ("04_validate_mysql.py", ["--engine", "sqlite-reference"]),
    ]:
        subprocess.run([sys.executable, "-B", str(ROOT / "src" / script),
                        "--output", str(output), *args], check=True, cwd=tmp_path)
    metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["raw_rows"] == 6
    assert metrics["duplicate_rows"] == 1
    assert metrics["orders"] == 3
    assert metrics["net_sales"] == 23
    assert metrics["customers"] == 1
    assert metrics["repeat_customer_rate"] == 1


def test_sales_overview_without_mysql(monkeypatch):
    """Render the real overview with a synthetic invoice fixture, without a login."""
    from streamlit.testing.v1 import AppTest

    monkeypatch.syspath_prepend(str(ROOT / "dashboards"))
    import retail_cache

    frame = pd.DataFrame({
        "day": pd.to_datetime(["2011-01-01", "2011-01-31", "2011-01-31"]),
        "country": ["UK", "France", "UK"],
        "invoice": ["1", "2", "C3"],
        "is_sale": [1, 1, 0],
        "gross": [100000, 50000, 0],
        "cancellations": [0, 0, 20000],
    })
    monkeypatch.setattr(retail_cache, "load_mysql", lambda: frame.copy())
    import model_access
    monkeypatch.setattr(model_access, "model_status", lambda: None)
    app = AppTest.from_file(str(ROOT / "dashboards" / "retail_streamlit.py"), default_timeout=40)
    app.run()
    assert not app.exception
    assert [item.value for item in app.metric] == ["£15.00", "£2.00", "£13.00", "2"]
    app.multiselect(key="markets").select("UK").run()
    assert not app.exception
    assert [item.value for item in app.metric] == ["£10.00", "£2.00", "£8.00", "1"]
