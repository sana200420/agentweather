"""Open-Meteo fetchers (free, no API key).

* Weather history comes from the archive API (ERA5). It runs about 5 days behind
  real time, so the most recent days come from the forecast API, which also serves
  recent past hours.
* Air quality (including US AQI and UV index) comes from the air-quality API (CAMS),
  with history since 2022.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from agentweather.config import CITY
from agentweather.ingestion.http import session

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

ARCHIVE_LAG_DAYS = 6
CHUNK_DAYS = 180
TIMEOUT = 60

WEATHER_VARS = {
    "temperature_2m": "temperature",
    "relative_humidity_2m": "humidity",
    "precipitation": "precipitation",
    "wind_speed_10m": "wind_speed",
    "wind_direction_10m": "wind_direction",
    "wind_gusts_10m": "wind_gusts",
    "surface_pressure": "pressure",
    "cloud_cover": "cloud_cover",
}

AIR_VARS = {
    "us_aqi": "aqi",
    "pm2_5": "pm2_5",
    "pm10": "pm10",
    "nitrogen_dioxide": "no2",
    "ozone": "o3",
    "sulphur_dioxide": "so2",
    "carbon_monoxide": "co",
    "uv_index": "uv_index",
}


def _get_hourly(url: str, variables: dict[str, str], start: date, end: date) -> pd.DataFrame:
    params = {
        "latitude": CITY.latitude,
        "longitude": CITY.longitude,
        "hourly": ",".join(variables),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "timezone": "UTC",
        "wind_speed_unit": "kmh",
    }
    resp = session().get(url, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    hourly = resp.json().get("hourly", {})
    if not hourly:
        return pd.DataFrame(columns=["timestamp", *variables.values()])
    df = pd.DataFrame(hourly).rename(columns={"time": "timestamp", **variables})
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def _date_chunks(start: date, end: date, size: int = CHUNK_DAYS):
    cur = start
    while cur <= end:
        stop = min(cur + timedelta(days=size - 1), end)
        yield cur, stop
        cur = stop + timedelta(days=1)


def fetch_weather(start: date, end: date) -> pd.DataFrame:
    """Hourly weather for [start, end] (UTC dates), stitching archive + forecast APIs."""
    cutoff = date.today() - timedelta(days=ARCHIVE_LAG_DAYS)
    frames = []
    if start <= cutoff:
        for a, b in _date_chunks(start, min(end, cutoff)):
            frames.append(_get_hourly(ARCHIVE_URL, WEATHER_VARS, a, b))
    if end > cutoff:
        recent_start = max(start, cutoff + timedelta(days=1))
        frames.append(_get_hourly(FORECAST_URL, WEATHER_VARS, recent_start, end))
    return _concat(frames)


def fetch_air_quality(start: date, end: date) -> pd.DataFrame:
    """Hourly pollutants, US AQI and UV index for [start, end] (UTC dates)."""
    frames = [_get_hourly(AIR_QUALITY_URL, AIR_VARS, a, b) for a, b in _date_chunks(start, end)]
    return _concat(frames)


def _concat(frames: list[pd.DataFrame]) -> pd.DataFrame:
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame(columns=["timestamp"])
    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates("timestamp", keep="last").sort_values("timestamp")
    return df.reset_index(drop=True)
