"""Chronological model comparison. Only the middle period fits calibration."""
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.frozen import FrozenEstimator
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from retail_churn import FEATURES, HORIZON, WINDOW, snapshot


def estimators():
    return {
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "Random Forest": RandomForestClassifier(n_estimators=150, min_samples_leaf=20,
                                                 random_state=42, n_jobs=1),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=100, learning_rate=.05,
                                                        max_depth=2, min_samples_leaf=20, random_state=42),
    }


def compare_churn(orders):
    data = orders.copy()
    data["Day"] = pd.to_datetime(data.Day)
    end = pd.Timestamp(data.End.iloc[0])
    if data.Day.min() > end - 3 * HORIZON - WINDOW + pd.Timedelta(days=1):
        raise ValueError("Insufficient history")
    train, calibration, test = [
        snapshot(data, end - n * HORIZON, end) for n in (3, 2, 1)
    ]
    periods = []
    for phase, frame in zip(["Training", "Calibration", "Test"], (train, calibration, test)):
        if frame.Inactive.nunique() != 2 or (frame[FEATURES] < 0).any().any():
            raise ValueError("Invalid features or missing outcome")
        cutoff = frame.Cutoff.iloc[0]
        periods.append([phase, cutoff.date(), (cutoff + HORIZON).date(),
                        len(frame), frame.Inactive.mean()])
    x_train, x_cal, x_test = (np.log1p(f[FEATURES]) for f in (train, calibration, test))
    y = test.Inactive
    rows, predictions, effects = [], {}, []
    for name, model in estimators().items():
        model.fit(x_train, train.Inactive)
        calibrated = CalibratedClassifierCV(FrozenEstimator(model), method="sigmoid", ensemble=False)
        calibrated.fit(x_cal, calibration.Inactive)
        predictions[name] = pd.DataFrame({
            "Actual": y, "Raw": model.predict_proba(x_test)[:, 1],
            "Calibrated": calibrated.predict_proba(x_test)[:, 1],
        })
        for variant in ("Raw", "Calibrated"):
            p = predictions[name][variant]
            rows.append([name, variant, roc_auc_score(y, p), brier_score_loss(y, p),
                         p.mean(), 100 * (p.mean() - y.mean())])
        perm = permutation_importance(calibrated, x_test, y, scoring="neg_brier_score",
                                      n_repeats=10, random_state=42, n_jobs=1)
        for col, mean, std in zip(["Recency", "Frequency", "Monetary"],
                                  perm.importances_mean, perm.importances_std):
            effects.append([name, col, mean, std])
    return (pd.DataFrame(rows, columns=["Model", "Version", "AUC", "Brier", "Mean risk", "Gap (pp)"]),
            predictions, pd.DataFrame(effects, columns=["Model", "Feature", "Increase", "SD"]),
            pd.DataFrame(periods, columns=["Stage", "RFM through", "Outcomes through", "Buyers", "Inactive"]))


def reliability(predictions):
    rows = []
    for version in ("Raw", "Calibrated"):
        groups = pd.cut(predictions[version], np.linspace(0, 1, 11), include_lowest=True)
        for _, part in predictions.groupby(groups, observed=True):
            rows.append([version, part[version].mean(), part.Actual.mean(), len(part)])
    return pd.DataFrame(rows, columns=["Version", "Predicted", "Observed", "Buyers"])
