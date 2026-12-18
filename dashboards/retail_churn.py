"""Time-ordered evaluation of 60-day purchase inactivity."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from retail_insights import customers
from retail_data import MONEY_SCALE

FEATURES = ["Days", "Orders", "Gross"]
WINDOW = pd.Timedelta(days=180)
HORIZON = pd.Timedelta(days=60)


def snapshot(orders, cutoff, observed_end):
    history = orders.loc[(orders.Day > cutoff - WINDOW) & (orders.Day <= cutoff)].copy()
    if history.empty:
        raise ValueError("No active buyers")
    history["End"] = cutoff
    profile, _, _ = customers(history)
    frame = profile[FEATURES].copy()
    frame["Gross"] = frame.Gross / MONEY_SCALE
    frame["Cutoff"] = cutoff
    if cutoff + HORIZON <= observed_end:
        future = orders.loc[(orders.Day > cutoff) & (orders.Day <= cutoff + HORIZON)]
        frame["Inactive"] = (~frame.index.isin(future.Buyer)).astype(int)
    return frame


def fit_score(train, target):
    if train.Inactive.nunique() != 2:
        raise ValueError("Both outcomes required")
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(np.log1p(train[FEATURES]), train.Inactive)
    return model.predict_proba(np.log1p(target[FEATURES]))[:, 1]


def evaluate(orders):
    orders = orders.copy()
    orders["Day"] = pd.to_datetime(orders.Day)
    end = pd.Timestamp(orders.End.iloc[0])
    if orders.Day.min() > end - 3 * HORIZON - WINDOW + pd.Timedelta(days=1):
        raise ValueError("Insufficient history")
    early, later, test, current = [
        snapshot(orders, end - n * HORIZON, end) for n in (3, 2, 1, 0)
    ]
    train = pd.concat([early, later])
    if test.Inactive.nunique() != 2:
        raise ValueError("Cannot evaluate a single outcome")
    test["Risk"] = fit_score(train, test)
    # Once evaluation is complete, use all fully observed labels for forecasting.
    current["Risk"] = fit_score(pd.concat([train, test.drop(columns="Risk")]), current)
    return train, test, current, end
