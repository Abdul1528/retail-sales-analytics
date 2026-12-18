"""Fixed-horizon customer revenue estimates using point-in-time RFM."""
import numpy as np
import pandas as pd
from sklearn.linear_model import GammaRegressor, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from retail_churn import FEATURES, WINDOW, HORIZON
from retail_data import MONEY_SCALE
from retail_insights import customers


def cohort(data, cutoff, end):
    past = data.loc[data.Day.between(cutoff - WINDOW, cutoff, inclusive="right")].copy()
    if past.empty:
        raise ValueError("No purchases in the observation window")
    past["End"] = cutoff
    profile, _, _ = customers(past)
    frame = profile[FEATURES + ["Segment"]].copy()
    frame["Gross"] = frame.Gross / MONEY_SCALE
    if cutoff + HORIZON <= end:
        future = data.loc[data.Day.between(cutoff, cutoff + HORIZON, inclusive="right")]
        spend = future.groupby("Buyer").Spend.sum()
        frame["Actual"] = spend.reindex(frame.index, fill_value=0) / MONEY_SCALE
    return frame


def predict(train, target):
    x = np.log1p(train[FEATURES])
    z = np.log1p(target[FEATURES])
    positive = train.Actual > 0
    if positive.nunique() != 2:
        raise ValueError("Need both zero and positive spend")
    purchase = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    amount = make_pipeline(StandardScaler(), GammaRegressor(alpha=.1, max_iter=500))
    purchase.fit(x, positive)
    amount.fit(x[positive], train.loc[positive, "Actual"])
    result = target.copy()
    result["Probability"] = purchase.predict_proba(z)[:, 1]
    result["Conditional"] = amount.predict(z)
    result["Expected"] = result.Probability * result.Conditional
    result["Baseline"] = result.Gross * (HORIZON / WINDOW)
    return result


def analyze(orders):
    data = orders.copy()
    data["Day"] = pd.to_datetime(data.Day)
    end = pd.Timestamp(data.End.iloc[0])
    if data.Day.min() > end - WINDOW - 3 * HORIZON + pd.Timedelta(days=1):
        raise ValueError("Insufficient purchase history")
    a, b, test, current = [cohort(data, end - i * HORIZON, end) for i in (3, 2, 1, 0)]
    evaluated = predict(pd.concat([a, b]), test)
    forecast = predict(pd.concat([a, b, test]), current)
    forecast["Historical"] = data.groupby("Buyer").Spend.sum() / MONEY_SCALE
    forecast["Combined"] = forecast.Historical + forecast.Expected
    return forecast.sort_values("Expected", ascending=False), evaluated, end
