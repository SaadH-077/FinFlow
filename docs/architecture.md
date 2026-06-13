# FinFlow Architecture

## Data flow

```mermaid
flowchart LR
    WS[Binance WebSocket] --> P[Producer]
    P --> RP[(Redpanda)]
    RP --> C[Consumer]
    C --> DLQ[(DLQ topic + audit table)]
    C --> BRONZE[(bronze.trades)]
    YF[yfinance] --> AF[Airflow] --> GE{GE quality gate} --> BRONZE2[(bronze.equity_prices)]
    BRONZE --> DBT[dbt] --> GOLD[(gold marts)]
    BRONZE2 --> DBT
    BRONZE --> SPARK[PySpark] --> GOLD
    GOLD --> UI[Streamlit terminal]
    GOLD --> API[FastAPI api/ REST + WS]
    API --> WEB[React + Three.js 3D platform]
    GOLD --> LLM[Groq: explain + NL→SQL] --> UI
    LLM --> API
    P & C -.-> PROM[Prometheus] --> GRAF[Grafana]
```

The **serving layer** has two faces over the same gold marts: the Streamlit terminal and a
full-stack 3D platform (FastAPI `api/` + React/Three.js `web/`). The API auto-detects the
Postgres warehouse and falls back to a bundled SQLite demo DB — see
[3d_experience.md](3d_experience.md).

## Layering (medallion)

| Layer | Schema | Contents | Materialization |
|---|---|---|---|
| Bronze | `bronze` | Raw landed data, 1:1 with source; idempotent natural-key upserts | Physical tables (DDL in `docker/postgres/init.sql`) |
| Silver | `silver` | Cleaned, typed, deduplicated | dbt views |
| Gold | `gold` | Business marts: 1m OHLCV (incremental), daily equity metrics, anomalies, Spark aggregates | dbt tables / incremental |

## Delivery semantics

- **Producer → Redpanda**: idempotent producer (`enable.idempotence`), `acks=all`,
  keyed by symbol so per-symbol order is preserved within a partition.
- **Redpanda → Postgres**: at-least-once (manual commits *after* write), made
  effectively exactly-once by upserting on the `(symbol, trade_id)` natural key.
- **Batch**: fully idempotent upserts on `(symbol, trade_date)`; DAG re-runs and
  backfills are safe.

## Quality enforcement points

1. **GE gate** (Airflow, before load) — schema, nulls, ranges, uniqueness; failure stops the run.
2. **dbt tests** (after transform) — not_null/accepted_values/composite uniqueness on every model.
3. **dbt source freshness** — bronze.trades warns at 10 min, errors at 1 h.
4. **Pure-pandas rules** (`quality/checks.py`) — OHLC bar sanity; also the GE fallback so the gate can never be silently skipped.

## Observability model

| Signal | Metric | Alert intuition |
|---|---|---|
| Throughput | `finflow_producer_messages_total`, `finflow_consumer_messages_total` (rates) | consumed ≪ produced ⇒ consumer lagging |
| Failures | `finflow_consumer_dlq_total` | any growth ⇒ investigate `bronze.dead_letters` |
| Freshness | `time() - finflow_consumer_last_message_timestamp` | > 60 s ⇒ stream stalled |
| Latency | `finflow_consumer_write_seconds` histogram (p95) | rising ⇒ Postgres pressure |
| Stability | `finflow_producer_ws_reconnects_total` | flapping upstream connection |

## Security / governance

- No credentials in code; everything via `.env` (only `.env.example` committed).
- LLM-generated SQL is executed only after a unit-tested read-only guard
  (single SELECT, allowlisted tables — see `llm/nl2sql.py`).
- PII chokepoint in `governance/anonymize.py`: detection, deterministic keyed
  pseudonymization (joins survive, raw values don't), and log scrubbing.
- Terraform defaults to `europe-west3` (Frankfurt) — EU data residency.
