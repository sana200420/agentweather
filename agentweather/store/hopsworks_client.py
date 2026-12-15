"""Feature Store access (Hopsworks), with a local-parquet fallback for offline dev.

When HOPSWORKS_API_KEY is set, frames are written to Hopsworks feature groups.
Otherwise they are upserted into ``data/<name>.parquet`` so the pipelines still run
locally. Pass ``require_remote=True`` (as CI does) to fail instead of falling back.
"""

from __future__ import annotations

import logging
import tempfile
from functools import lru_cache
from pathlib import Path

import pandas as pd

from agentweather.config import DATA_DIR, FEATURE_GROUP_VERSION, secret

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_feature_store():
    import hopsworks  # imported lazily: heavy, and not needed for local runs/tests

    project = hopsworks.login(
        api_key_value=secret("HOPSWORKS_API_KEY"),
        project=secret("HOPSWORKS_PROJECT"),
        # The default cert folder is "/tmp", which does not exist on Windows.
        cert_folder=str(Path(tempfile.gettempdir()) / "hopsworks-certs"),
    )
    return project.get_feature_store()


def remote_enabled() -> bool:
    return secret("HOPSWORKS_API_KEY") is not None


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [c.lower() for c in out.columns]  # Hopsworks requires lowercase names
    if "ts" not in out:
        out["ts"] = out["timestamp"].astype("int64") // 10**9
    bool_cols = out.select_dtypes(include="bool").columns
    out[bool_cols] = out[bool_cols].astype(int)
    return out


def write_feature_group(
    df: pd.DataFrame,
    name: str,
    description: str,
    primary_key: tuple[str, ...] = ("ts",),
    event_time: str = "timestamp",
    require_remote: bool = False,
) -> None:
    df = _prepare(df)
    if remote_enabled():
        fs = get_feature_store()
        fg = fs.get_or_create_feature_group(
            name=name,
            version=FEATURE_GROUP_VERSION,
            description=description,
            primary_key=list(primary_key),
            event_time=event_time,
            online_enabled=False,
            # HUDI uploads via Kafka + a server-side materialization job. The 5.x default
            # (DELTA) writes straight to HDFS, which serverless Hopsworks blocks for
            # external clients ("RPC listener disconnected").
            time_travel_format="HUDI",
        )
        fg.insert(df, write_options={"wait_for_job": False})
        log.info("Inserted %d rows into Hopsworks FG %s v%d", len(df), name, FEATURE_GROUP_VERSION)
        return
    if require_remote:
        raise RuntimeError("HOPSWORKS_API_KEY is not set but require_remote=True")
    _upsert_local(df, name, list(primary_key))


def read_feature_group(name: str) -> pd.DataFrame:
    if remote_enabled():
        fg = get_feature_store().get_feature_group(name=name, version=FEATURE_GROUP_VERSION)
        return fg.read()
    path = DATA_DIR / f"{name}.parquet"
    return pd.read_parquet(path) if path.exists() else pd.DataFrame()


def _upsert_local(df: pd.DataFrame, name: str, keys: list[str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / f"{name}.parquet"
    if path.exists():
        df = pd.concat([pd.read_parquet(path), df], ignore_index=True)
        df = df.drop_duplicates(keys, keep="last")
    df.sort_values(keys).reset_index(drop=True).to_parquet(path, index=False)
    log.info("Hopsworks not configured; wrote %d rows to %s", len(df), path)
