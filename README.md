# AgentWeather 🌦️

**Agentic multi-metric weather & AQI forecasting for Karachi**: 24-hour-ahead forecasts of six metrics on a serverless stack, with a LangGraph agent layer that writes the forecasts, issues alerts, publishes a news-style weather report and watches for drift.

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![Feature pipeline](../../actions/workflows/feature_hourly.yml/badge.svg)](../../actions/workflows/feature_hourly.yml)

> Built for the 10Pearls SHINE Internship, Cohort 10 (2026).

## Forecast targets (t + 24 h)

| Metric | Column(s) | Unit |
|---|---|---|
| Air Quality Index | `aqi` | US AQI |
| Temperature | `temperature` | °C |
| Precipitation | `precipitation`, `rain_flag` → probability | mm, % |
| Humidity | `humidity` | % |
| UV Index | `uv_index` |  |
| Wind | `wind_speed`, `wind_u`/`wind_v` → direction | km/h, ° |

Evaluation: RMSE, MAE and R² for each metric, compared against a naive 24h-persistence baseline.

## Architecture

```mermaid
flowchart LR
    APIs["Weather & Pollution APIs"] -->|raw data| FP["① Feature pipeline (hourly)"]
    FP --> FS[("Hopsworks<br/>Feature Store + Model Registry")]
    FS --> TP["② Training (daily / on drift)"] --> FS
    subgraph AG["③ LangGraph agents"]
        FA[Forecast] --> AA[Alert] --> WR[Weather Report]
        DA[Drift]
    end
    FS --> FA --> FS
    FS --> DA -. retrain .-> TP
    AG --> WEB["④ Streamlit dashboard"]
```

More detail is in [docs/architecture.md](docs/architecture.md).

## Repository layout

```
agentweather/
  config.py         city, metrics, secrets
  ingestion/        Open-Meteo, OpenWeather, AQICN fetchers (+ retrying HTTP session)
  features/         fuse.py · impute.py · engineer.py
  store/            Hopsworks client (local parquet fallback)
  training/         models + evaluation             (week 2)
  agents/           LangGraph graph + 4 agents      (weeks 3–4)
  drift/            data & model drift detection    (week 4)
pipelines/          runnable entrypoints (feature, backfill, training, agents)
dashboard/          Streamlit app                   (week 5)
notebooks/          EDA + explainability
docs/               roadmap, architecture, imputation, final report
tests/              pytest suite
```

## Quick start

```bash
# Python 3.12 recommended
py -3.12 -m venv .venv            # Windows  (macOS/Linux: python3.12 -m venv .venv)
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt

cp .env.example .env              # add your keys (all optional for local runs)

python -m pipelines.backfill --start 2024-11-01   # ~2 years of hourly history
python -m pipelines.feature_pipeline              # latest hours (what the hourly job runs)
pytest && ruff check .
```

Without `HOPSWORKS_API_KEY`, the pipelines write to `data/*.parquet` so everything runs offline. With the key set, they write to Hopsworks feature groups.

## Configuration / secrets

| Variable | Needed for | Get it |
|---|---|---|
| `HOPSWORKS_API_KEY`, `HOPSWORKS_PROJECT` | Feature Store & Model Registry | [app.hopsworks.ai](https://app.hopsworks.ai) (free) |
| `OPENWEATHER_API_KEY` | secondary pollutant source | [openweathermap.org/api](https://openweathermap.org/api) (free) |
| `AQICN_TOKEN` | live station AQI | [aqicn.org/data-platform/token](https://aqicn.org/data-platform/token/) (free) |
| `GROQ_API_KEY` | Alert & Report agents (week 3) | [console.groq.com](https://console.groq.com) (free) |

Add the same names under **Settings → Secrets and variables → Actions** for the scheduled workflows.

## Data pipeline

1. **Fetch**: Open-Meteo weather + air quality (primary, no key), OpenWeather and AQICN (secondary).
2. **Fuse**: put everything on a complete UTC hourly grid, with source priority Open-Meteo > OpenWeather. Secondary values are kept as `*_ow` features.
3. **Impute**: interpolate gaps of 3 h or less, then use the same-hour 7-day mean, then fill the edges. Wind direction is imputed through u/v. See [docs/imputation.md](docs/imputation.md).
4. **Engineer**: time features with cyclical encodings, wind u/v, lags (1/3/24 h), rate of change (1/3 h), rolling mean/std (6/24 h).
5. **Store**: write `weather_raw` and `weather_features` feature groups. Targets are made at training time by shifting 24 h.

## Status

See [docs/ROADMAP.md](docs/ROADMAP.md) for the week-by-week plan.

- [x] Week 1: data & feature pipeline, backfill, hourly automation
- [ ] Week 2: EDA, training pipeline (SARIMAX · Ridge/RF/XGBoost · LSTM vs. naive), model registry
- [ ] Week 3: SHAP/LIME, Forecast & Alert agents, LLM call log
- [ ] Week 4: Drift & Weather Report agents, drift-triggered retraining
- [ ] Week 5: Streamlit dashboard, final report

## Author

**Sana**. Licensed under [MIT](LICENSE).
