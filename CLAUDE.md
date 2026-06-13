# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project: FinFlow — Real-Time Financial Data Engineering Platform

End-to-end financial data platform demonstrating production-grade data engineering.
It ingests **real-time** market data (crypto WebSockets) and **batch** market data
(equities via yfinance), processes both through a streaming + warehouse architecture,
enforces data quality, exposes an analytics warehouse, and serves a polished trading-style
dashboard plus operational monitoring.

**Audience:** recruiters and hiring managers for Data Engineer roles in Germany.
The architecture deliberately maps to the German DE market's most-requested skills:
Python + SQL, Airflow orchestration, dbt + warehouse modeling, real-time Kafka streaming,
PySpark, Docker, CI/CD, cloud (GCP), IaC (Terraform), and GDPR-aware data governance.

**Hard constraints:**
- **Everything must be free.** No paid SaaS, no paid API tiers. If an LLM is needed, use Groq's free tier. Cloud is optional and limited to GCP's genuinely-free BigQuery sandbox.
- **Everything runs via Docker Compose** — `docker compose up` must bring the whole platform up with no local installs beyond Docker + Python for tooling.
- This is a **portfolio project**: the README, an architecture diagram, screenshots, and documented trade-offs matter as much as the code.

---

## Tech Stack

| Layer | Tool | Notes |
|---|---|---|
| Language | Python 3.11+ | Type hints required everywhere |
| Real-time ingestion | Binance/Coinbase public **WebSocket** | Free, no API key, genuine real-time ticks |
| Batch ingestion | **yfinance** | Free, no key; daily OHLCV for equities |
| Streaming bus | **Redpanda** (Kafka-API compatible) | Lighter than Kafka; same skills, less RAM |
| Stream processing | Python consumer (`confluent-kafka`) | Idempotent writes + dead-letter topic |
| Batch processing | **PySpark** | One Spark job (daily aggregations) to demonstrate Spark |
| Orchestration | **Apache Airflow** | Batch DAGs, scheduling, retries, backfills |
| Transformation | **dbt Core** (`dbt-postgres`) | Medallion layering, tests, docs, lineage |
| Warehouse | **PostgreSQL** | Primary. Optional: BigQuery sandbox branch; DuckDB for local dev |
| Data quality | **Great Expectations** + dbt tests | Quality gate runs BEFORE load/transform |
| Observability | **Prometheus + Grafana** | Consumer lag, throughput, data freshness, DAG health |
| Analytics UI | **Streamlit** (Plotly + TradingView lightweight-charts) | The hero dashboard — must look like a real trading terminal |
| LLM (optional) | **Groq** free tier | Anomaly explanation + natural-language → SQL. Verify current model IDs at console.groq.com before coding (e.g. `llama-3.3-70b-versatile`) |
| IaC | Docker Compose (local) + **Terraform** module (optional, GCP) | Terraform provisions BigQuery dataset + GCS bucket |
| CI/CD | **GitHub Actions** | lint, type-check, tests, dbt build, GE checkpoint, docker build |

---

## Architecture (data flow)

```
                 ┌─────────────────────────────────────────────┐
  Crypto WS ───► │ producer ──► Redpanda topic ──► consumer ──► │ ──► Postgres (bronze)
  (real-time)    │              (Kafka API)        │  DLQ ◄─────┘ │
                 └─────────────────────────────────┼─────────────┘
                                                   ▼
  yfinance ──► Airflow DAG ──► GE quality gate ──► Postgres (bronze) ──► PySpark agg
  (batch)                          │ (fail = stop)
                                   ▼
                          dbt: bronze ─► silver ─► gold
                                   │ (tests + lineage)
                                   ▼
              ┌────────────────────┴────────────────────┐
              ▼                                          ▼
       Streamlit dashboard                    Grafana (ops metrics
       (trading-style UI)                      via Prometheus)
              ▲
              └── Groq LLM: anomaly explain + NL→SQL (optional)
```

Keep `docs/architecture.md` with a Mermaid version of this diagram in sync with reality.

---

## Repository Structure (target)

```
finflow/
├── ingestion/
│   ├── streaming/        # WebSocket producer + Kafka consumer (idempotent, DLQ)
│   └── batch/            # yfinance extractors
├── airflow/dags/         # batch orchestration DAGs
├── spark/                # PySpark batch jobs
├── dbt/                  # models: bronze/ silver/ gold + schema .yml tests
├── quality/              # Great Expectations suites + checkpoints
├── llm/                  # Groq anomaly detection + NL→SQL
├── dashboard/            # Streamlit app
├── observability/        # Prometheus config, Grafana dashboards (as JSON)
├── governance/           # PII detection / anonymization utilities
├── terraform/            # optional GCP (BigQuery + GCS) module
├── tests/                # pytest unit + integration
├── docs/                 # architecture.md, ADRs, data dictionary, screenshots
├── .github/workflows/    # CI/CD
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Coding Standards

- All Python has **type hints**; format with **ruff**, type-check with **mypy**.
- Every pipeline step is **idempotent** — re-running must not create duplicates (use natural keys + upsert / `ON CONFLICT`).
- **Retry with backoff on every external call** (use `tenacity`); streaming consumers use **bounded** retries then route to a **dead-letter topic** — never block the stream.
- dbt layering: `bronze` (raw, 1:1 with source) → `silver` (cleaned, typed, deduped) → `gold` (business marts). Every model has a `.yml` with tests (`unique`, `not_null`, `relationships`, `accepted_values`).
- **Data quality gate runs BEFORE transformation/load.** A failed Great Expectations checkpoint must stop the pipeline, not warn-and-continue.
- No hardcoded credentials — everything via `.env` (committed as `.env.example` only).
- **No PII in plaintext** in any committed data or logs. Run data through the `governance/` anonymization layer before it leaves bronze. (German/GDPR signal — keep this visible.)

---

## Common Commands

```bash
docker compose up -d                 # start the whole platform
docker compose logs -f <service>     # tail a service

# Streaming
python -m ingestion.streaming.producer    # start WebSocket → Redpanda producer
python -m ingestion.streaming.consumer    # start idempotent consumer

# Airflow
docker compose exec airflow airflow dags trigger finflow_batch

# dbt (from dbt/)
dbt deps && dbt build                 # run + test all models
dbt build --select silver.stg_prices  # single model
dbt docs generate && dbt docs serve   # lineage docs

# Data quality
great_expectations checkpoint run prices_suite

# Spark
docker compose exec spark spark-submit /opt/spark/jobs/daily_agg.py

# Dashboard
streamlit run dashboard/app.py

# Quality tooling
ruff check . && mypy . && pytest tests/
pytest tests/test_consumer.py::test_idempotent_upsert   # single test
```

---

## Build Roadmap (build in this order — one layer per prompt)

**Do not build everything at once.** Get a thin vertical slice working end-to-end first,
then thicken it. A complete, polished, documented pipeline beats a sprawling broken one.
Confirm each milestone works before starting the next.

1. **Infra skeleton** — directory structure + `docker-compose.yml` (Redpanda, Postgres, Airflow, Grafana/Prometheus). No pipeline code. *Verify all services come up healthy.*
2. **Vertical slice** — WebSocket producer → Redpanda → consumer → Postgres bronze → one Streamlit candlestick chart. Prove data flows end-to-end.
3. **Resilience** — make the consumer idempotent, add the dead-letter topic + bounded retries. Add unit tests for both.
4. **Batch + orchestration** — yfinance extractor + Airflow DAG, with the Great Expectations quality gate before load.
5. **Transformation** — dbt bronze→silver→gold with tests and `dbt docs` lineage.
6. **Spark** — one PySpark daily aggregation job.
7. **Observability** — Prometheus metrics from producer/consumer/DAGs + Grafana dashboards (lag, throughput, freshness).
8. **LLM (optional)** — Groq anomaly explanation + NL→SQL over the gold layer.
9. **Governance + cloud** — PII anonymization layer; optional Terraform + BigQuery sandbox branch.
10. **Polish** — README with screenshots, architecture diagram, ADRs, data dictionary, GitHub Actions green.

---

## Portfolio / "Impress the Recruiter" Rules

These are first-class deliverables, not afterthoughts:
- **Architecture diagram** in the README (a reviewer who can't see the system assumes it doesn't exist).
- **README** must show: the diagram, screenshots of the Streamlit + Grafana UIs, the problem solved, and a "what breaks and how I handle it" section (DLQ, retries, idempotency, quality gates).
- **ADRs** in `docs/adr/` — short records of real trade-offs (e.g. "Redpanda over Kafka", "Postgres over BigQuery for default"). This is the seniority signal.
- **The Streamlit dashboard must look genuinely good** — dark theme, live candlestick (TradingView lightweight-charts), KPI tiles, and an anomaly feed. This is the screenshot recruiters see first.
- Keep a `docs/data_dictionary.md` describing every gold-layer table/column.

---

## Critical Rules

- **Free only** — yfinance, public crypto WebSockets, Groq free tier, GCP BigQuery sandbox. Never introduce a paid dependency.
- **Everything via Docker Compose** — no "install X locally" steps in the happy path.
- **Quality gate before transformation** — failed checks stop the pipeline.
- **Streaming must never block** — failures go to the DLQ, processing continues.
- **CI must be green before merge** — feature branches pass GitHub Actions (lint, types, tests, dbt build, GE) first.
- Treat this file as living — use the `#` key in Claude Code to append recurring instructions automatically.
