"""Forecast tomorrow's 24 hourly prices from the prices known today."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

TRAINING_DAYS = 730


def make_features(matrix):
    """One row per day and hour. Only prices from earlier days are used."""
    # The hour skipped when clocks go forward is filled from its neighbours.
    days = matrix.asfreq("D").interpolate(axis=1, limit=1, limit_area="inside")
    # One extra empty row, so that the day after the last known day can be forecast.
    days = days.reindex(days.index.union([days.index[-1] + pd.Timedelta(days=1)]))

    week_before = days.shift(1).rolling(7, min_periods=5)
    level = week_before.mean().mean(axis=1)
    yesterday = days.shift(1)

    def long(table):
        return table.stack(future_stack=True)

    def relative(table):
        return long(table.sub(level, axis=0))

    features = pd.DataFrame({
        "yesterday_same_hour": relative(yesterday),
        "two_days_ago_same_hour": relative(days.shift(2)),
        "last_week_same_hour": relative(days.shift(7)),
        "week_mean_same_hour": relative(week_before.mean()),
    })
    dates = features.index.get_level_values(0)
    for name, values in {
        "week_level": level,
        "yesterday_mean": yesterday.mean(axis=1) - level,
        "yesterday_min": yesterday.min(axis=1) - level,
        "yesterday_max": yesterday.max(axis=1) - level,
        "yesterday_last_hour": yesterday[23] - level,
    }.items():
        features[name] = values.reindex(dates).to_numpy()
    features["hour"] = features.index.get_level_values(1)
    features["weekday"] = dates.dayofweek
    features["day_of_year"] = dates.dayofyear

    # The model learns the difference from last week's average price, because
    # tree models cannot predict a price level they have never seen.
    target = relative(days)
    return features, target, long(days), level


def fit_model(features, target, before):
    dates = features.index.get_level_values(0)
    rows = (dates < before) & (dates >= before - pd.Timedelta(days=TRAINING_DAYS))
    rows &= target.notna().to_numpy() & features["week_level"].notna().to_numpy()
    model = HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=300, learning_rate=0.05,
        min_samples_leaf=40, random_state=0,
    )
    return model.fit(features[rows], target[rows])


def backtest(matrix, start, end):
    """Forecast every day in the period, retraining each month on earlier days only."""
    features, target, actual, level = make_features(matrix)
    dates = features.index.get_level_values(0)
    parts = []
    for month in pd.date_range(start, end, freq="MS", inclusive="left"):
        rows = (dates >= month) & (dates < min(month + pd.DateOffset(months=1), end))
        rows &= features["week_level"].notna().to_numpy()
        model = fit_model(features, target, month)
        base = level.reindex(dates[rows]).to_numpy()
        parts.append(pd.DataFrame({
            "actual": actual[rows],
            "model": model.predict(features[rows]) + base,
            "same_as_yesterday": features.loc[rows, "yesterday_same_hour"] + base,
            "same_as_last_week": features.loc[rows, "last_week_same_hour"] + base,
        }))
    result = pd.concat(parts).dropna()
    result.index.names = ["date", "hour"]
    return result


def forecast_next_day(matrix):
    """Forecast for the first day without published prices."""
    features, target, _, level = make_features(matrix)
    day = features.index.get_level_values(0).max()
    model = fit_model(features, target, day)
    rows = features.index.get_level_values(0) == day
    return day, model.predict(features[rows]) + level[day]


def mean_absolute_errors(result):
    return result.drop(columns="actual").sub(result["actual"], axis=0).abs().mean()
