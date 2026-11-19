"""Feature engineering on the fused, imputed hourly frame.

* Time features: hour, day of week, month, day of year, weekend flag, plus sin/cos
  encodings of the hour and day-of-year cycles.
* Wind: u/v components (so direction can be modelled without the 0/360 wrap).
* Rain flag: target for the rain-probability model.
* Derived features per base signal: lags (1h, 3h, 24h), rate of change (1h, 3h)
  and rolling mean/std over 6h and 24h. All of them use only current and past values.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from agentweather.config import FORECAST_HORIZON_H, RAIN_THRESHOLD_MM, TARGET_METRICS

BASE_SIGNALS = [
    "aqi",
    "pm2_5",
    "pm10",
    "temperature",
    "humidity",
    "precipitation",
    "uv_index",
    "wind_speed",
    "pressure",
]
LAGS = [1, 3, 24]
DIFFS = [1, 3]
WINDOWS = [6, 24]


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    ts = df["timestamp"].dt
    df["hour"] = ts.hour
    df["day_of_week"] = ts.day_of_week
    df["month"] = ts.month
    df["day_of_year"] = ts.day_of_year
    df["is_weekend"] = (ts.day_of_week >= 5).astype(int)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    df["doy_sin"] = np.sin(2 * np.pi * df["day_of_year"] / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * df["day_of_year"] / 365.25)
    return df


def add_wind_components(df: pd.DataFrame) -> pd.DataFrame:
    # Meteorological convention: direction is where the wind blows FROM.
    rad = np.deg2rad(df["wind_direction"])
    df["wind_u"] = -df["wind_speed"] * np.sin(rad)
    df["wind_v"] = -df["wind_speed"] * np.cos(rad)
    return df


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    new = {}
    for col in BASE_SIGNALS:
        if col not in df:
            continue
        s = df[col]
        for lag in LAGS:
            new[f"{col}_lag_{lag}h"] = s.shift(lag)
        for d in DIFFS:
            new[f"{col}_roc_{d}h"] = s.diff(d)
        for w in WINDOWS:
            roll = s.rolling(w, min_periods=w)
            new[f"{col}_roll_mean_{w}h"] = roll.mean()
            new[f"{col}_roll_std_{w}h"] = roll.std()
    return pd.concat([df, pd.DataFrame(new, index=df.index)], axis=1)


def engineer(df: pd.DataFrame, drop_warmup: bool = True) -> pd.DataFrame:
    """Return the feature frame. Expects a contiguous hourly ``timestamp`` column."""
    out = df.sort_values("timestamp").reset_index(drop=True).copy()
    out = add_time_features(out)
    out = add_wind_components(out)
    out["rain_flag"] = (out["precipitation"] > RAIN_THRESHOLD_MM).astype(int)
    out = add_derived_features(out)
    out["ts"] = out["timestamp"].astype("int64") // 10**9  # epoch seconds, primary key
    if drop_warmup:
        out = out.iloc[max(WINDOWS + LAGS):].reset_index(drop=True)
    return out


def make_targets(df: pd.DataFrame, horizon: int = FORECAST_HORIZON_H) -> pd.DataFrame:
    """Add ``target_<metric>`` = value ``horizon`` hours ahead.

    The newest ``horizon`` rows have no target yet. They are kept (with NaN targets)
    because they are the rows the forecast is made from.
    """
    out = df.sort_values("timestamp").reset_index(drop=True).copy()
    for m in TARGET_METRICS:
        out[f"target_{m}"] = out[m].shift(-horizon)
    return out
