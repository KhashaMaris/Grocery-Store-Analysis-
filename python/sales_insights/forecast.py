"""Forecast backtest for the dashboard's Forecast tab."""
import numpy as np
import pandas as pd

MIN_DAYS = 45
KEYS = ['dates', 'actuals', 'ma_preds', 'trend_preds', 'ma_mae', 'trend_mae', 'naive_mae',
        'naive_90d_total', 'trend_90d_total', 'last30_mean']


def compute_forecast(daily: pd.Series) -> dict | None:
    """Backtest three simple baselines on daily net sales (a date-indexed series with every day present).

    From day 30 on, each day is predicted from the days before it by:
      naive          yesterday's value
      moving average the mean of the previous 30 days
      trend          a straight line fitted to all previous days
    and the mean absolute error of each is reported, with 90-day totals from the last 30 days and the trend.
    Needs at least 45 days; returns None otherwise."""
    if len(daily) < MIN_DAYS:
        return None
    vals = daily.values
    x = np.arange(len(vals))
    naive, ma, trend = [], [], []
    for i in range(30, len(vals)):
        naive.append(vals[i - 1])
        ma.append(vals[i - 30:i].mean())
        a, b = np.polyfit(x[:i], vals[:i], 1)
        trend.append(a * i + b)
    actual = vals[30:]

    def mae(pred):
        return float(np.mean(np.abs(actual - np.array(pred))))

    a, b = np.polyfit(x, vals, 1)
    last30 = float(vals[-30:].mean())
    return {
        'dates': [str(d.date()) for d in daily.index[30:]],
        'actuals': [float(v) for v in actual],
        'ma_preds': [float(v) for v in ma],
        'trend_preds': [float(v) for v in trend],
        'naive_mae': mae(naive), 'ma_mae': mae(ma), 'trend_mae': mae(trend),
        'naive_90d_total': last30 * 90,
        'last30_mean': last30,
        'trend_90d_total': float(sum(a * (len(vals) + k) + b for k in range(90))),
    }
