"""Hourly feature pipeline: fetch, fuse, impute, engineer, store.

Usage:
    python -m pipelines.feature_pipeline                 # latest hours (hourly job)
    python -m pipelines.feature_pipeline --require-store # fail if Hopsworks is not configured
"""

from __future__ import annotations

import argparse
import logging
from datetime import UTC, date, datetime, timedelta

import pandas as pd

from agentweather.config import (
    CORE_COLUMNS,
    FEATURE_GROUP_FEATURES,
    FEATURE_GROUP_RAW,
    LOG_FORMAT,
)
from agentweather.features import engineer, fuse, impute
from agentweather.ingestion.fetch_aqicn import fetch_current_aqi
from agentweather.ingestion.fetch_openmeteo import fetch_air_quality, fetch_weather
from agentweather.ingestion.fetch_openweather import fetch_air_pollution
from agentweather.store.hopsworks_client import write_feature_group

log = logging.getLogger("feature_pipeline")

# The hourly run fetches a few days so that lags and 24h rolling windows can be computed.
LOOKBACK_DAYS = 3
# ...but only re-writes the most recent rows (upserted by primary key).
WRITE_LAST_H = 48


def build(start: date, end: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (raw fused observations, engineered features) for [start, end]."""
    log.info("Fetching %s -> %s", start, end)
    sources = [
        fetch_weather(start, end),
        fetch_air_quality(start, end),
        fetch_air_pollution(start, end),
    ]
    if end >= date.today():
        sources.append(fetch_current_aqi())

    raw = fuse(*sources)
    # The forecast/air-quality APIs also return model forecasts for future hours: drop them.
    now = pd.Timestamp(datetime.now(UTC)).floor("h")
    raw = raw[raw["timestamp"] <= now].reset_index(drop=True)

    missing = raw[CORE_COLUMNS].isna().mean().round(3)
    if missing.any():
        log.info("Missing share before imputation:\n%s", missing[missing > 0].to_string())

    features = engineer(impute(raw))
    log.info("Built %d raw rows, %d feature rows, %d columns", len(raw), len(features),
             features.shape[1])
    return raw, features


def store(raw: pd.DataFrame, features: pd.DataFrame, require_remote: bool) -> None:
    write_feature_group(
        raw,
        FEATURE_GROUP_RAW,
        "Fused hourly raw observations for Karachi (before imputation)",
        require_remote=require_remote,
    )
    write_feature_group(
        features,
        FEATURE_GROUP_FEATURES,
        "Imputed + engineered hourly weather/AQI features for Karachi",
        require_remote=require_remote,
    )


def run_hourly(require_remote: bool = False) -> None:
    end = datetime.now(UTC).date()
    raw, features = build(end - timedelta(days=LOOKBACK_DAYS), end)
    store(raw.tail(WRITE_LAST_H), features.tail(WRITE_LAST_H), require_remote)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-store", action="store_true",
                        help="Fail instead of writing local parquet when Hopsworks is not set")
    args = parser.parse_args()
    run_hourly(require_remote=args.require_store)


if __name__ == "__main__":
    main()
