"""Independent read-only training job. Run from the project virtual environment."""
import argparse
from datetime import datetime, timezone
import msvcrt
from uuid import uuid4

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.cluster import KMeans
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import GammaRegressor, LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import model_store as store
from retail_data import read_mysql, MONEY_SCALE
from retail_insights import customers, extract, QUERIES
from retail_churn import FEATURES, HORIZON, snapshot, evaluate
from retail_clusters import compare
from retail_forecast import weekly, compare as forecast
from retail_clv import analyze, cohort
from churn_comparison import compare_churn, estimators
from retail_recommend import load_orders, Recommender
from retail_baskets import mine, BASKET_SQL, COLUMNS


def inputs():
    orders = extract(*QUERIES["customers"])
    frame = customers(orders)[0][FEATURES].copy()
    frame["Gross"] = frame.Gross / MONEY_SCALE
    yield "clusters", frame
    for name in ("churn", "comparison", "clv"):
        yield name, orders
    weeks, _ = weekly(read_mysql())
    for name in ("net", "gross"):
        yield name, weeks[name]
    yield "baskets", extract(BASKET_SQL, COLUMNS)
    yield "recommendations", load_orders()[0]


def fit(kind, frame):
    if kind == "clusters":
        result = compare(frame)
        scaler = StandardScaler().fit(np.log1p(frame))
        x = scaler.transform(np.log1p(frame))
        models = {"scaler": scaler}
        for k, labels in result[1].items():
            model = KMeans(n_clusters=k, random_state=42, n_init=20).fit(x)
            mapping = dict(zip(model.labels_, labels))
            if len(mapping) != k or any(mapping[i] != label for i, label in zip(model.labels_, labels)):
                raise ValueError("Inconsistent groups")
            models[k] = (model, mapping)
        return result, models
    if kind in ("net", "gross"):
        result = forecast(frame)
        y = frame.to_numpy(dtype=float) / MONEY_SCALE
        windows = np.lib.stride_tricks.sliding_window_view(y, 5)
        ridge = make_pipeline(StandardScaler(), Ridge(alpha=5.0)).fit(windows[:, :4], windows[:, 4])
        alpha = np.arange(1, 20) / 20
        levels = np.full(len(alpha), y[0])
        loss = np.zeros_like(levels)
        for value in y[1:]:
            loss += (value - levels)**2
            levels += alpha * (value - levels)
        return result, dict(ridge=ridge, last_four=y[-4:], alpha=alpha[loss.argmin()],
                            level=levels[loss.argmin()])
    if kind == "baskets":
        result = mine(frame)
        return result, {"rules": result[-1]}
    if kind == "recommendations":
        model = Recommender(frame.Items.tolist())
        return None, {"index": model}
    data = frame.copy()
    data["Day"] = pd.to_datetime(data.Day)
    end = pd.Timestamp(data.End.iloc[0])
    builder = cohort if kind == "clv" else snapshot
    a, b, test = [builder(data, end - i * HORIZON, end) for i in (3, 2, 1)]
    full = pd.concat([a, b, test])
    x = np.log1p(full[FEATURES])
    if kind == "clv":
        positive = full.Actual > 0
        purchase = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(x, positive)
        amount = make_pipeline(StandardScaler(), GammaRegressor(alpha=.1, max_iter=500))
        amount.fit(x[positive], full.loc[positive, "Actual"])
        return analyze(frame), dict(purchase=purchase, amount=amount)
    if kind == "churn":
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(x, full.Inactive)
        return evaluate(frame), {"current":model}
    if kind != "comparison":
        raise ValueError("Unknown model family")
    models = {}
    for name, base in estimators().items():
        base.fit(np.log1p(a[FEATURES]), a.Inactive)
        calibrated = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid", ensemble=False)
        calibrated.fit(np.log1p(b[FEATURES]), b.Inactive)
        models[name] = (base, calibrated)
    return compare_churn(frame), models


def verify(kind, frame, result, models):
    def same(actual, expected):
        np.testing.assert_allclose(actual, expected, rtol=1e-7, atol=1e-8)
        if not np.isfinite(actual).all():
            raise ValueError("Invalid predictions")
    if kind == "clusters":
        x = models["scaler"].transform(np.log1p(frame))
        for k, labels in result[1].items():
            model, mapping = models[k]
            np.testing.assert_array_equal([mapping[i] for i in model.predict(x)], labels)
    elif kind == "churn":
        same(models["current"].predict_proba(np.log1p(result[2][FEATURES]))[:,1], result[2].Risk)
    elif kind == "comparison":
        data = frame.assign(Day=pd.to_datetime(frame.Day))
        end = pd.Timestamp(data.End.iloc[0])
        x = np.log1p(snapshot(data, end - HORIZON, end)[FEATURES])
        for name, pair in models.items():
            for model, key in zip(pair, ("Raw", "Calibrated")):
                same(model.predict_proba(x)[:,1], result[1][name][key])
    elif kind == "clv":
        x = np.log1p(result[0][FEATURES])
        same(models["purchase"].predict_proba(x)[:,1], result[0].Probability)
        same(models["amount"].predict(x), result[0].Conditional)
    elif kind in ("net", "gross"):
        y = list(models["last_four"])
        same(np.repeat(np.mean(y), 4), result[-1]["Four-week average"])
        same(np.repeat(y[-1], 4), result[-1]["Last week"])
        same(np.repeat(models["level"], 4), result[-1]["Exponential smoothing"])
        for _ in range(5):
            y.append(models["ridge"].predict([y[-4:]])[0])
        same(np.array(y[-4:]), result[-1]["Ridge autoregression"])
    elif kind == "recommendations":
        model = models["index"]
        if model.n != len(frame) or not model.rank([model.codes[0]], 1):
            raise ValueError("Invalid index")
    elif kind == "baskets":
        if result[0] <= 0 or not models["rules"].equals(result[-1]):
            raise ValueError("Invalid basket rules")


def run(force=False):
    release = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8]
    code = store.signature()
    previous = store.manifest()
    entries = {}
    changed = []
    for kind, frame in inputs():
        digest = store.fingerprint(kind, frame)
        entry = previous.get("entries", {}).get(kind, {})
        if not force and entry.get("code") == code and entry.get("data") == digest:
            try:
                verify(kind, frame, *store.read(entry))
                entries[kind] = entry
                print(kind, "verified", flush=True)
                continue
            except (OSError, ValueError, AssertionError, EOFError):
                pass
        print(kind, "training", flush=True)
        entry = store.save(kind, release, digest, code, *fit(kind, frame))
        verify(kind, frame, *store.read(entry))
        entries[kind] = entry
        changed.append(kind)
    if set(entries) != set(store.FAMILIES) or store.signature() != code:
        raise ValueError("Incomplete or changed training inputs")
    if changed:
        manifest = dict(release=release, created=store.now(), runtime=store.RUNTIME, entries=entries)
        store.save_json(store.ROOT / (release + ".json"), manifest)
        store.save_json(store.ROOT / "active.json", manifest)
    return dict(status="Published" if changed else "Unchanged", changed=changed,
                release=release if changed else previous["release"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    store.ROOT.mkdir(parents=True, exist_ok=True)
    with (store.ROOT / "training.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print("A training check is already running.")
            return 2
        try:
            with threadpool_limits(limits=1):
                status = run(args.force)
        except Exception as error:
            status = dict(status="Failed", reason=type(error).__name__)
        status["checked"] = store.now()
        store.save_json(store.ROOT / "last_check.json", status)
        print(status, flush=True)
        return int(status["status"] == "Failed")


if __name__ == "__main__":
    raise SystemExit(main())
