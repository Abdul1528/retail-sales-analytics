"""Windows model lifecycle checks with synthetic data and an isolated store."""
import sys
from pathlib import Path

import pandas as pd
import pytest

if sys.platform != "win32":
    pytest.skip("Local model vault requires Windows DPAPI", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboards"))
import train_models as job
import model_store as store


def test_versions_and_atomic_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    monkeypatch.setattr(store, "FAMILIES", ("net", "gross"))
    amounts = pd.Series(range(1, 53), index=pd.date_range("2020-01-06", periods=52, freq="W-MON"))
    net = amounts.copy()
    monkeypatch.setattr(job, "inputs", lambda: [("net", net), ("gross", amounts)])
    assert job.run()["changed"] == ["net", "gross"]
    first = store.manifest()
    assert job.run()["status"] == "Unchanged"
    net.iloc[0] += 1
    assert job.run()["changed"] == ["net"]
    second = store.manifest()
    assert first["release"] != second["release"]
    assert first["entries"]["gross"] == second["entries"]["gross"]
    assert store.read(first["entries"]["net"])[1]["ridge"] is not None
    net.iloc[1] += 1
    monkeypatch.setattr(job, "verify", lambda *args: pytest.fail("simulated validation failure"))
    with pytest.raises(pytest.fail.Exception):
        job.run()
    assert store.manifest() == second


def test_damaged_artifact_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    entry = store.save("churn", "20261217T090000Z-00000000", "data", "code", [1], {})
    path = tmp_path / entry["file"]
    payload = path.read_bytes()
    path.write_bytes(payload[:-1] + bytes([payload[-1] ^ 1]))
    with pytest.raises(ValueError):
        store.read(entry)


def test_order_fingerprint():
    rows = pd.DataFrame({"Buyer":["a","b"], "Spend":[10,20]})
    digest = store.fingerprint("churn", rows)
    assert store.fingerprint("churn", rows.iloc[::-1]) == digest
    rows.loc[0,"Spend"] += 1
    assert store.fingerprint("churn", rows) != digest
