"""User-scoped Windows storage. No dashboard uploads or arbitrary artifact paths."""
import ctypes as ct
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

import joblib

BASE = Path(__file__).resolve().parent
ROOT = Path(os.environ["LOCALAPPDATA"]) / "RetailSalesAnalytics" / "models"
FAMILIES = ("clusters", "churn", "comparison", "clv", "net", "gross", "baskets", "recommendations")
FILES = ["retail_" + part + ".py" for part in
         ("data", "insights", "clusters", "churn", "clv", "forecast", "baskets", "recommend")]
FILES += ["churn_comparison.py", "model_store.py", "train_models.py"]
RUNTIME = {name: version(name) for name in ("pandas", "numpy", "scikit-learn", "scipy", "joblib")}
RUNTIME["python"] = sys.version.split()[0]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def signature():
    digest = sha256(json.dumps(RUNTIME, sort_keys=True).encode())
    for name in FILES:
        digest.update((BASE / name).read_bytes())
    return digest.hexdigest()


def fingerprint(kind, frame):
    if kind == "baskets":
        frame = frame.assign(Invoices=frame.Invoices.map(lambda v: tuple(sorted(set(v)))))
    if kind == "recommendations":
        frame = frame.assign(Items=frame.Items.map(lambda v: tuple(sorted(v))))
    if kind in ("baskets", "churn", "clv", "comparison"):
        frame = frame.sort_values(list(frame.columns)).reset_index(drop=True)
    encoded = frame.to_json(orient="split", date_format="iso", date_unit="ns", double_precision=15)
    return sha256(encoded.encode()).hexdigest()


class Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("data", ct.c_void_p)]


def protect(raw, decrypt=False):
    """Use DPAPI in the current Windows user's context with no interactive prompts."""
    buffer = ct.create_string_buffer(raw)
    source = Blob(len(raw), ct.addressof(buffer))
    output = Blob()
    api = ct.windll.crypt32
    operation = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not operation(ct.byref(source), None, None, None, None, 1, ct.byref(output)):
        raise ValueError("Windows could not verify the model file")
    try:
        return ct.string_at(output.data, output.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(output.data))


def atomic(path, raw):
    tmp = path.with_name(uuid4().hex + ".tmp")
    try:
        with tmp.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def save_json(path, data):
    atomic(path, json.dumps(data, indent=2, allow_nan=False).encode())


def manifest():
    path = ROOT / "active.json"
    return json.loads(path.read_bytes()) if path.exists() else {}


def save(kind, release, data_hash, code_hash, result, models):
    name = f"{release}-{kind}.bin"
    buf = BytesIO()
    joblib.dump((result, models), buf, compress=3)
    payload = buf.getvalue()
    binding = f"{name}|{data_hash}|{code_hash}".encode()
    encrypted = protect(sha256(binding + payload).digest() + payload)
    atomic(ROOT / name, encrypted)
    return dict(file=name, sha256=sha256(encrypted).hexdigest(), data=data_hash,
                code=code_hash, created=now(), version=release)


def read(entry):
    name = entry["file"]
    if not re.fullmatch(r"[0-9TZ]+-[a-f0-9]{8}-[a-z]+\.bin", name):
        raise ValueError("Invalid model name")
    raw = (ROOT / name).read_bytes()
    if sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("Model checksum mismatch")
    plain = protect(raw, decrypt=True)
    binding = f"{name}|{entry['data']}|{entry['code']}".encode()
    if sha256(binding + plain[32:]).digest() != plain[:32]:
        raise ValueError("Invalid model binding")
    return joblib.load(BytesIO(plain[32:]))
