import numpy as np
import pandas as pd
import pytest

from agentweather.config import CORE_COLUMNS, TARGET_METRICS
from agentweather.features import engineer, fuse, impute, make_targets


def _synthetic(hours: int = 24 * 5, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    ts = pd.date_range("2025-01-01", periods=hours, freq="h", tz="UTC")
    hour = ts.hour.to_numpy()
    df = pd.DataFrame({"timestamp": ts})
    for col in CORE_COLUMNS:
        df[col] = 50 + 10 * np.sin(2 * np.pi * hour / 24) + rng.normal(0, 1, hours)
    df["wind_direction"] = rng.uniform(0, 360, hours)
    df["precipitation"] = rng.choice([0.0, 0.0, 0.0, 1.2], hours)
    return df


def test_fuse_builds_full_hourly_grid_and_applies_priority():
    weather = pd.DataFrame({
        "timestamp": pd.to_datetime(["2025-01-01 00:10", "2025-01-01 03:00"], utc=True),
        "temperature": [20.0, 23.0],
    })
    air = pd.DataFrame({
        "timestamp": pd.to_datetime(["2025-01-01 00:00", "2025-01-01 01:00"], utc=True),
        "pm2_5": [np.nan, 40.0],
    })
    ow = pd.DataFrame({
        "timestamp": pd.to_datetime(["2025-01-01 00:00"], utc=True),
        "pm2_5_ow": [35.0],
    })
    out = fuse(weather, air, ow)

    assert len(out) == 4  # 00:00 .. 03:00, hour 02:00 created as a gap
    assert out["timestamp"].is_monotonic_increasing
    assert out.loc[0, "pm2_5"] == 35.0  # filled from secondary source
    assert bool(out.loc[0, "filled_from_secondary"])
    assert out.loc[0, "pm2_5_ow"] == 35.0  # secondary still kept as its own feature
    assert np.isnan(out.loc[2, "temperature"])
    assert set(CORE_COLUMNS) <= set(out.columns)


def test_fuse_raises_when_all_sources_empty():
    with pytest.raises(ValueError):
        fuse(pd.DataFrame(), pd.DataFrame(columns=["timestamp"]))


def test_impute_fills_all_gaps_and_flags_rows():
    df = _synthetic()
    df.loc[10:11, "temperature"] = np.nan  # short gap -> interpolation
    df.loc[30:40, "aqi"] = np.nan  # long gap -> seasonal mean
    df.loc[0, "humidity"] = np.nan  # leading edge -> back fill

    out = impute(df)

    assert out[CORE_COLUMNS].isna().sum().sum() == 0
    assert out.loc[10:11, "was_imputed"].all()
    assert not out.loc[5, "was_imputed"]
    assert out["humidity"].between(0, 100).all()


def test_impute_handles_wind_direction_wraparound():
    df = _synthetic(hours=48)
    df["wind_speed"] = 10.0
    df.loc[20, "wind_direction"] = 350.0
    df.loc[21, "wind_direction"] = np.nan
    df.loc[22, "wind_direction"] = 10.0

    out = impute(df)
    d = out.loc[21, "wind_direction"]
    assert d > 340 or d < 20  # near north, not the naive linear midpoint of 180


def test_engineer_creates_expected_features_without_leakage():
    df = impute(_synthetic())
    out = engineer(df)

    for col in ["hour_sin", "doy_cos", "wind_u", "wind_v", "rain_flag", "ts",
                "aqi_lag_24h", "temperature_roc_1h", "humidity_roll_mean_24h"]:
        assert col in out.columns
    assert len(out) == len(df) - 24  # warm-up rows dropped
    assert out.filter(like="_lag_").isna().sum().sum() == 0

    # lag features look backwards only
    full = engineer(df, drop_warmup=False)
    assert full.loc[30, "temperature_lag_24h"] == pytest.approx(full.loc[6, "temperature"])


def test_make_targets_shifts_24h_ahead():
    feats = engineer(impute(_synthetic()))
    out = make_targets(feats)
    for m in TARGET_METRICS:
        assert f"target_{m}" in out
    assert out.loc[0, "target_temperature"] == pytest.approx(out.loc[24, "temperature"])
    assert out["target_aqi"].tail(24).isna().all()
    assert out["target_aqi"].iloc[:-24].notna().all()
