# Roadmap: 5 weeks (19 Nov – 23 Dec 2026)

## Week 1 · 19–25 Nov: Data & feature pipeline
- [x] Repo structure, CI (ruff + pytest), `.env.example`
- [x] Open-Meteo weather (archive + forecast) and air-quality fetchers
- [x] OpenWeather + AQICN fetchers (optional, skipped without keys)
- [x] Fusion onto an hourly grid with source priority
- [x] Documented imputation strategy ([imputation.md](imputation.md))
- [x] Time, wind-component, lag, rate-of-change and rolling features
- [x] Feature store client (Hopsworks, with a local parquet fallback)
- [x] 2-year backfill (17.9k hourly rows)
- [x] Hourly GitHub Action
- [x] Create Hopsworks project + API key, re-run backfill into Hopsworks (18.5k rows, HUDI)
- [ ] Add repo secrets, then trigger `feature_hourly.yml` manually and confirm it succeeds

## Week 2 · 26 Nov – 2 Dec: EDA + training pipeline
- [ ] `notebooks/01_eda.ipynb`: distributions, daily/seasonal cycles, ACF/PACF, correlations, missingness, AQI vs. weather drivers. Covers each of the 6 metrics.
- [ ] Targets via `make_targets` (24h shift) and a time-based train/val/test split
- [ ] Naive baseline (value 24h ago)
- [ ] Statistical: SARIMAX (with exogenous features)
- [ ] Classical ML: Ridge, Random Forest / XGBoost (classifier for rain probability)
- [ ] Deep learning: LSTM (PyTorch)
- [ ] RMSE / MAE / R² per metric per model, saved as a comparison table
- [ ] Model Registry: register a model only if it beats the current one on validation
- [ ] `training_daily.yml` (daily cron + `repository_dispatch: drift-retrain`)

## Week 3 · 3–9 Dec: Explainability + agents (part 1)
- [ ] `notebooks/02_explainability.ipynb`: SHAP for tree models, LIME for single forecasts
- [ ] LangGraph graph + shared state, persisted in the Forecast Ledger
- [ ] Forecast Agent: latest features + best model, then 24h forecast saved to the ledger FG
- [ ] Alert Agent: fixed hazard rules for all 6 metrics, plus LLM-written alerts for the general public, sensitive groups and outdoor workers
- [ ] LLM client: Groq with retry, then a fallback model, then a template fallback
- [ ] Agent call log FG (prompt, response, latency, status). Failed calls make up the failure log.

## Week 4 · 10–16 Dec: Drift + report agent + automation
- [ ] Data drift: PSI / KS test, comparing the live 7-day window with training features
- [ ] Model drift: rolling 72h MAE compared with validation MAE × threshold
- [ ] Drift log FG (time, metric, type, score, threshold, action)
- [ ] Drift Agent: when drift crosses the threshold, it opens a GitHub issue to alert the team and sends a `repository_dispatch` to retrain
- [ ] Weather Report Agent: daily, plus after every new alert
- [ ] `agents_hourly.yml` (runs after ingestion)

## Week 5 · 17–23 Dec: Dashboard + report + polish
- [ ] Streamlit dashboard: forecast cards and 24h charts, the news-style report, an Agent Activity panel (alerts), EDA + SHAP tab, drift events and failed calls tab
- [ ] Deploy to Streamlit Community Cloud
- [ ] `docs/REPORT.md`: sources, imputation, model choices, issues and fixes, agent performance (alert quality, drift detection, LLM failures)
- [ ] README screenshots, final cleanup, demo run-through
