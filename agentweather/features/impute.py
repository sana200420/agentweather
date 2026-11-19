"""Missing-value imputation (strategy documented in docs/imputation.md).

Applied in order to every core column:
1. Short gaps (<= 3 hours): time-based linear interpolation.
2. Longer gaps: the trailing 7-day mean of the same hour of day (keeps the daily
   cycle and only uses past values, so nothing leaks from the future).
3. Anything still missing at the edges: forward fill, then back fill.

Wind direction is circular (350 deg and 10 deg are close), so it is imputed through
its u/v components and converted back to degrees. Physical bounds are then enforced.
Rows that had any imputed core value get ``was_imputed = True``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from agentweather.config import CORE_COLUMNS

SHORT_GAP_H = 3
SEASONAL_WINDOW_DAYS = 7

BOUNDS = {
    "humidity": (0, 100),
    "cloud_cover": (0, 100),
    "precipitation": (0, None),
    "uv_index": (0, None),
    "aqi": (0, 500),
    "wind_speed": (0, None),
    "wind_gusts": (0, None),
    "pm2_5": (0, None),
    "pm10": (0, None),
    "no2": (0, None),
    "o3": (0, None),
    "so2": (0, None),
    "co": (0, None),
}


def _impute_series(s: pd.Series) -> pd.Series:
    s = s.interpolate(method="time", limit=SHORT_GAP_H, limit_area="inside")
    if s.isna().any():
        seasonal = s.groupby(s.index.hour).transform(
            lambda x: x.rolling(SEASONAL_WINDOW_DAYS, min_periods=1).mean()
        )
        s = s.fillna(seasonal)
    return s.ffill().bfill()


def impute(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    columns = [c for c in (columns or CORE_COLUMNS) if c in df]
    out = df.set_index("timestamp").sort_index().copy()
    out["was_imputed"] = out[columns].isna().any(axis=1)

    has_wind = {"wind_speed", "wind_direction"} <= set(columns)
    if has_wind:
        rad = np.deg2rad(out["wind_direction"])
        out["_u"] = out["wind_speed"] * np.sin(rad)
        out["_v"] = out["wind_speed"] * np.cos(rad)
        columns = [c for c in columns if c != "wind_direction"] + ["_u", "_v"]

    for col in columns:
        out[col] = _impute_series(out[col].astype(float))

    if has_wind:
        out["wind_direction"] = (np.rad2deg(np.arctan2(out["_u"], out["_v"])) + 360) % 360
        out = out.drop(columns=["_u", "_v"])

    for col, (lo, hi) in BOUNDS.items():
        if col in out:
            out[col] = out[col].clip(lower=lo, upper=hi)

    return out.reset_index()
