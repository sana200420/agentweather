# Architecture

```mermaid
flowchart LR
    APIs["Weather & Pollution APIs<br/>Open-Meteo · OpenWeather · AQICN"] -->|raw data| FP["① Feature pipeline<br/>(hourly)"]
    FP -->|features + raw obs| FS[("Feature Store &<br/>Model Registry<br/>(Hopsworks)")]
    FS -->|features, targets| TP["② Training pipeline<br/>(daily / on drift)"]
    TP -->|models| FS

    subgraph AG["③ Agentic reasoning layer (LangGraph)"]
        FA[Forecast Agent] --> AA[Alert Agent] --> WR[Weather Report Agent]
        DA[Drift Agent]
    end

    FS -->|features, models| FA
    FA -->|forecasts| FS
    FS -->|features, forecast errors| DA
    DA -. retrain trigger .-> TP
    AG -->|forecasts, alerts, report| WEB["④ Streamlit dashboard"]
```

## Feature groups

| Name | Primary key | Contents |
|---|---|---|
| `weather_raw` | `ts` | fused hourly observations before imputation |
| `weather_features` | `ts` | imputed + engineered features (event time `timestamp`) |
| `forecast_ledger` *(wk 3)* | `run_ts, metric, target_ts` | every forecast made, plus shared agent state |
| `agent_call_log` *(wk 3)* | `call_id` | prompt, response, latency, status of each LLM call |
| `drift_log` *(wk 4)* | `event_id` | time, metric, drift type, score, threshold, action |

## Schedules (GitHub Actions)

| Workflow | Trigger |
|---|---|
| `feature_hourly.yml` | `5 * * * *` + manual |
| `training_daily.yml` *(wk 2)* | daily + `repository_dispatch: drift-retrain` |
| `agents_hourly.yml` *(wk 4)* | after the feature pipeline completes |
| `ci.yml` | every push / PR |
