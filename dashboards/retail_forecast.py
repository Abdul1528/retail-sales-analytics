"""Weekly retail forecasts with a one-week reporting gap and a final holdout."""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from retail_data import MONEY_SCALE

HORIZON = 4
GAP = 1
FOLDS = 5


def weekly(events):
    daily = events.groupby("day")[["gross", "cancellations"]].sum().sort_index()
    start, end = daily.index.min(), daily.index.max()
    first = start + pd.Timedelta(days=(-start.weekday()) % 7)
    # Always leave the latest reporting week out, even on a partial Sunday.
    stop = end - pd.Timedelta(days=end.weekday())
    days = pd.date_range(first, stop, inclusive="left")
    complete = daily.reindex(days, fill_value=0)
    complete["Recorded days"] = days.isin(daily.index).astype(int)
    result = complete.resample("W-MON", closed="left", label="left").sum()
    result["net"] = result.gross - result.cancellations
    return result, end


def forecasts(y):
    """Return leads 2–5. Only values available at the origin enter the models."""
    steps = GAP + HORIZON
    # Fit smoothing weights by one-step squared error within this training fold.
    alpha = np.arange(1, 20) / 20
    level = np.full(len(alpha), y[0], dtype=float)
    errors = np.zeros_like(level)
    for value in y[1:]:
        errors += (value - level) ** 2
        level += alpha * (value - level)
    smooth = level[errors.argmin()]
    # Regularized four-lag autoregression, iterated through the reporting gap.
    windows = np.lib.stride_tricks.sliding_window_view(y, 5)
    reg = make_pipeline(StandardScaler(), Ridge(alpha=5.0))
    reg.fit(windows[:, :4], windows[:, 4])
    values = list(y)
    for _ in range(steps):
        values.append(reg.predict([values[-4:]])[0])
    return {
        "Last week": np.repeat(y[-1], HORIZON),
        "Four-week average": np.repeat(y[-4:].mean(), HORIZON),
        "Exponential smoothing": np.repeat(smooth, HORIZON),
        "Ridge autoregression": np.array(values[-HORIZON:]),
    }


def metrics(frame):
    rows = []
    for name, group in frame.groupby("Model", sort=False):
        error = group.Forecast - group.Actual
        total = group.Actual.abs().sum()
        rows.append([name, error.abs().mean(), np.sqrt((error**2).mean()),
                     error.abs().sum()/total if total else np.nan, error.mean()])
    return pd.DataFrame(rows, columns=["Model", "MAE", "RMSE", "WAPE", "Bias"]).sort_values("MAE")


def compare(series):
    y = series.to_numpy(dtype=float) / MONEY_SCALE
    if len(y) < 20 + GAP + HORIZON * (FOLDS + 1) or not np.isfinite(y).all():
        raise ValueError("Need at least 45 valid weekly totals")
    rows = []
    for n in range(FOLDS, -1, -1):
        start = len(y) - (n + 1) * HORIZON
        models = forecasts(y[:start-GAP])
        for name, predicted in models.items():
            for step, value in enumerate(predicted):
                i = start + step
                rows.append([series.index[i], name, y[i], value, step+GAP+1, n == 0])
    history = pd.DataFrame(rows, columns=["Monday", "Model", "Actual", "Forecast", "Lead", "Holdout"])
    validation = history[~history.Holdout]
    test = history[history.Holdout]
    future = pd.DataFrame(forecasts(y), index=pd.date_range(
        series.index[-1] + pd.Timedelta(weeks=GAP+1), periods=HORIZON, freq="W-MON"))
    return metrics(validation), metrics(test), history, future
