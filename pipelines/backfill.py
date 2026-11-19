"""Backfill historical data by running the feature pipeline over past dates.

Usage:
    python -m pipelines.backfill --start 2024-11-01 --end 2026-11-18

Open-Meteo air-quality history starts in mid-2022, so earlier start dates will have
no AQI. Targets (values 24h ahead) are created at training time with
``agentweather.features.make_targets``.
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta

from agentweather.config import LOG_FORMAT
from pipelines.feature_pipeline import build, store

log = logging.getLogger("backfill")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat,
                        default=date.today() - timedelta(days=730))
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    parser.add_argument("--require-store", action="store_true")
    args = parser.parse_args()

    raw, features = build(args.start, args.end)
    store(raw, features, require_remote=args.require_store)
    log.info("Backfill complete: %d feature rows from %s to %s", len(features),
             features["timestamp"].min(), features["timestamp"].max())


if __name__ == "__main__":
    main()
