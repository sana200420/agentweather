"""OpenWeather Air Pollution API: secondary pollutant source (free API key needed).

Concentrations are in ug/m3, the same units as Open-Meteo, so they can be fused
directly. History goes back to Nov 2020. Returns an empty frame when no key is set.
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, time

import pandas as pd
import requests

from agentweather.config import CITY, secret
from agentweather.ingestion.http import session

log = logging.getLogger(__name__)

HISTORY_URL = "https://api.openweathermap.org/data/2.5/air_pollution/history"
COMPONENTS = {
    "pm2_5": "pm2_5_ow",
    "pm10": "pm10_ow",
    "no2": "no2_ow",
    "o3": "o3_ow",
    "so2": "so2_ow",
    "co": "co_ow",
}


def fetch_air_pollution(start: date, end: date) -> pd.DataFrame:
    key = secret("OPENWEATHER_API_KEY")
    if not key:
        log.info("OPENWEATHER_API_KEY not set; skipping OpenWeather source")
        return pd.DataFrame(columns=["timestamp"])
    t0 = int(datetime.combine(start, time.min, tzinfo=UTC).timestamp())
    t1 = int(datetime.combine(end, time.max, tzinfo=UTC).timestamp())
    params = {"lat": CITY.latitude, "lon": CITY.longitude, "start": t0, "end": t1, "appid": key}
    try:
        resp = session().get(HISTORY_URL, params=params, timeout=60)
        resp.raise_for_status()
    except requests.RequestException as exc:
        log.warning("OpenWeather request failed: %s", exc)
        return pd.DataFrame(columns=["timestamp"])
    rows = []
    for item in resp.json().get("list", []):
        comps = item.get("components", {})
        values = {new: comps.get(old) for old, new in COMPONENTS.items()}
        rows.append({"timestamp": item["dt"], **values})
    if not rows:
        return pd.DataFrame(columns=["timestamp"])
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
    return df
