# Data fusion & imputation strategy

## Sources

| Source | Variables | History | Key | Role |
|---|---|---|---|---|
| Open-Meteo Archive (ERA5) | temperature, humidity, precipitation, wind speed/direction/gusts, pressure, cloud cover | years | none | primary weather (history) |
| Open-Meteo Forecast | same as above | last ~92 days | none | primary weather (most recent ~6 days, before the archive catches up) |
| Open-Meteo Air Quality (CAMS) | US AQI, PM2.5, PM10, NO₂, O₃, SO₂, CO, UV index | since 2022 | none | primary AQI / pollutants / UV |
| OpenWeather Air Pollution | PM2.5, PM10, NO₂, O₃, SO₂, CO | since Nov 2020 | free | secondary pollutants |
| AQICN | station AQI | live only | free | live sanity check (`aqi_aqicn`) |

## Fusion (`agentweather/features/fuse.py`)

1. Every source is converted to UTC and floored to the hour. Several readings in one hour are averaged.
2. All sources are outer-joined onto a **complete hourly grid**, so missing hours show up as explicit NaN rows instead of disappearing.
3. **Source priority** for pollutants: Open-Meteo > OpenWeather. If the primary value is missing and OpenWeather has a value, the gap is filled from OpenWeather and the row gets `filled_from_secondary = 1`.
4. The OpenWeather values are **also kept as separate features** (`*_ow`). That way the model can learn how the two sources differ.
5. Hours in the future (forecast APIs also return model forecasts) are dropped. Only observed hours are stored.

## Imputation (`agentweather/features/impute.py`)

Applied to every core column, in this order:

| Step | Applies to | Method | Why |
|---|---|---|---|
| 1 | gaps ≤ 3 h | time-based linear interpolation | weather changes smoothly over a few hours |
| 2 | longer gaps (e.g. API downtime) | trailing 7-day mean **of the same hour of day** | keeps the daily cycle (temperature, UV, AQI peaks), and uses only past data, so nothing leaks from the future |
| 3 | leading/trailing edges | forward fill, then back fill | nothing to interpolate from |

Special cases:
- **Wind direction** is circular (350° and 10° are 20° apart, not 340°). It is converted to u/v components, imputed, then converted back.
- **Physical bounds** are enforced afterwards: humidity and cloud cover in [0, 100], AQI in [0, 500], and no negative precipitation, UV, wind or concentrations.
- Every row where any core value was imputed gets `was_imputed = 1`. This lets EDA and the report measure how much imputed data there is, and lets training down-weight or exclude those rows.

Secondary columns (`*_ow`, `aqi_aqicn`) are **not** imputed. They stay NaN when the source isn't configured or isn't available.

## Observed data quality

Backfill of 2024-11-01 → 2026-11-19 (Karachi, 17,964 hourly rows): Open-Meteo returned **no missing values** in any core column. Imputation still runs on every pass because the live hourly job does hit gaps (API timeouts, the archive lag at the boundary). Transient connection errors are retried with exponential backoff (`agentweather/ingestion/http.py`).
