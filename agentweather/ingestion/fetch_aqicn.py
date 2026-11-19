"""AQICN (World Air Quality Index) live station reading (free token needed).

Only the current reading is available, so this is a live-only secondary feature and
a sanity check against the modelled Open-Meteo AQI. It is not used for backfill.
"""

from __future__ import annotations

import logging

import pandas as pd
import requests

from agentweather.config import CITY, secret
from agentweather.ingestion.http import session

log = logging.getLogger(__name__)

FEED_URL = "https://api.waqi.info/feed/geo:{lat};{lon}/"


def fetch_current_aqi() -> pd.DataFrame:
    token = secret("AQICN_TOKEN")
    if not token:
        log.info("AQICN_TOKEN not set; skipping AQICN source")
        return pd.DataFrame(columns=["timestamp"])
    url = FEED_URL.format(lat=CITY.latitude, lon=CITY.longitude)
    try:
        resp = session().get(url, params={"token": token}, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
    except (requests.RequestException, ValueError) as exc:
        log.warning("AQICN request failed: %s", exc)
        return pd.DataFrame(columns=["timestamp"])
    if payload.get("status") != "ok":
        log.warning("AQICN returned status %s", payload.get("status"))
        return pd.DataFrame(columns=["timestamp"])
    data = payload["data"]
    try:
        aqi = float(data["aqi"])
    except (TypeError, ValueError):  # the station reports a dash when it has no reading
        return pd.DataFrame(columns=["timestamp"])
    ts = pd.Timestamp(data["time"]["iso"]).tz_convert("UTC").floor("h")
    return pd.DataFrame([{"timestamp": ts, "aqi_aqicn": aqi}])
