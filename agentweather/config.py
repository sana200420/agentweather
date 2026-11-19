"""Central configuration: city, metrics, data sources and secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


@dataclass(frozen=True)
class City:
    name: str
    latitude: float
    longitude: float
    timezone: str


CITY = City(name="Karachi", latitude=24.8607, longitude=67.0011, timezone="Asia/Karachi")

FORECAST_HORIZON_H = 24

# The six metrics as model targets. Wind direction is modelled through its u/v
# components (see features.engineer) and recombined at forecast time.
# rain_flag (precipitation > RAIN_THRESHOLD_MM) is the target of the rain-probability model.
RAIN_THRESHOLD_MM = 0.1
TARGET_METRICS = [
    "aqi",
    "temperature",
    "precipitation",
    "rain_flag",
    "humidity",
    "uv_index",
    "wind_speed",
    "wind_u",
    "wind_v",
]

# Raw observation columns that must be gap-free after imputation.
CORE_COLUMNS = [
    "aqi",
    "pm2_5",
    "pm10",
    "no2",
    "o3",
    "so2",
    "co",
    "temperature",
    "humidity",
    "precipitation",
    "uv_index",
    "wind_speed",
    "wind_direction",
    "wind_gusts",
    "pressure",
    "cloud_cover",
]

# Secondary-source columns: kept as separate features, not required to be complete.
SECONDARY_COLUMNS = [
    "pm2_5_ow",
    "pm10_ow",
    "no2_ow",
    "o3_ow",
    "so2_ow",
    "co_ow",
    "aqi_aqicn",
]

FEATURE_GROUP_FEATURES = "weather_features"
FEATURE_GROUP_RAW = "weather_raw"
FEATURE_GROUP_VERSION = 1


def secret(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    return value or None


LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
