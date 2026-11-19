"""Fuse and time-align all sources into one record per UTC hour.

Strategy (see docs/imputation.md):
* Every source is floored to the hour and averaged if it has several readings per hour.
* All sources are outer-joined onto a complete hourly grid, so gaps show up as NaN.
* Source priority for pollutants: Open-Meteo (primary) > OpenWeather (secondary).
  If the primary value is missing and the secondary value exists, the secondary value
  fills the gap. The secondary columns (``*_ow``) are also kept as separate features.
"""

from __future__ import annotations

import pandas as pd

from agentweather.config import CORE_COLUMNS, SECONDARY_COLUMNS

PRIORITY_FILL = {
    "pm2_5": "pm2_5_ow",
    "pm10": "pm10_ow",
    "no2": "no2_ow",
    "o3": "o3_ow",
    "so2": "so2_ow",
    "co": "co_ow",
}


def _to_hourly(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "timestamp" not in df:
        return pd.DataFrame()
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True).dt.floor("h")
    return out.groupby("timestamp").mean(numeric_only=True)


def fuse(*sources: pd.DataFrame) -> pd.DataFrame:
    """Merge source frames (each with a ``timestamp`` column) onto a full hourly grid."""
    hourly = [h for h in (_to_hourly(s) for s in sources) if not h.empty]
    if not hourly:
        raise ValueError("No data returned by any source")

    merged = pd.concat(hourly, axis=1)
    merged = merged.loc[:, ~merged.columns.duplicated()]

    grid = pd.date_range(merged.index.min(), merged.index.max(), freq="h", tz="UTC")
    merged = merged.reindex(grid)
    merged.index.name = "timestamp"

    for col in CORE_COLUMNS + SECONDARY_COLUMNS:
        if col not in merged:
            merged[col] = float("nan")

    filled = pd.Series(False, index=merged.index)
    for primary, secondary in PRIORITY_FILL.items():
        mask = merged[primary].isna() & merged[secondary].notna()
        merged.loc[mask, primary] = merged.loc[mask, secondary]
        filled |= mask
    merged["filled_from_secondary"] = filled

    return merged[CORE_COLUMNS + SECONDARY_COLUMNS + ["filled_from_secondary"]].reset_index()
