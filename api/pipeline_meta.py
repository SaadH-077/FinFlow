"""Static description of the FinFlow pipeline as a directed graph.

This is the single source of truth for *what the system is*: every node the 3D
flythrough renders, the edges between them, the technology each station uses,
the data-engineering skill it demonstrates, and its real failure modes. The
frontend reads this to build the world; the panels render this as recruiter-
facing copy. Live numbers are layered on top by `metrics.py`.
"""

from __future__ import annotations

from typing import Any

# Each node: id, label, the layer it belongs to, the concrete tech, a one-line
# "what it does", the DE skill it signals, and "what breaks / how handled".
NODES: list[dict[str, Any]] = [
    {
        "id": "source",
        "label": "Market Sources",
        "layer": "ingestion",
        "tech": ["Binance WebSocket", "yfinance"],
        "kind": "source",
        "summary": "Real-time crypto trades over a public WebSocket and daily "
        "equity OHLCV via yfinance — both free, no API keys.",
        "skill": "Streaming + batch ingestion from heterogeneous sources",
        "resilience": "WebSocket drops auto-reconnect with exponential backoff; "
        "reconnects are counted as a Prometheus metric.",
        "metric_key": "source",
    },
    {
        "id": "stream",
        "label": "Redpanda",
        "layer": "streaming",
        "tech": ["Redpanda (Kafka API)", "confluent-kafka"],
        "kind": "broker",
        "summary": "A Kafka-API-compatible streaming bus. The producer publishes "
        "every tick to the market.trades.raw topic.",
        "skill": "Event streaming, partitioning, at-least-once delivery",
        "resilience": "Lighter than Kafka for the same skills; topics are "
        "durable so a consumer restart replays from the last committed offset.",
        "metric_key": "stream",
    },
    {
        "id": "consumer",
        "label": "Stream Consumer",
        "layer": "streaming",
        "tech": ["confluent-kafka", "tenacity", "psycopg2"],
        "kind": "processor",
        "summary": "Parses each message against a strict schema and writes it to "
        "Postgres bronze with an idempotent upsert on a natural key.",
        "skill": "Idempotency, exactly-once semantics on at-least-once transport",
        "resilience": "Duplicate delivery is a no-op by design; transient DB "
        "errors get bounded exponential-backoff retries; offsets commit only "
        "after a successful write or DLQ routing.",
        "metric_key": "consumer",
    },
    {
        "id": "dlq",
        "label": "Dead-Letter Queue",
        "layer": "streaming",
        "tech": ["Redpanda DLQ topic", "bronze.dead_letters"],
        "kind": "sink",
        "summary": "Poison messages and retry-exhausted records are routed here "
        "immediately — to a DLQ topic and a queryable audit table.",
        "skill": "Failure isolation — the stream never blocks",
        "resilience": "Malformed JSON / wrong event types are never retried and "
        "never block processing; they land in an auditable table for inspection.",
        "metric_key": "dlq",
    },
    {
        "id": "quality",
        "label": "Quality Gate",
        "layer": "quality",
        "tech": ["Great Expectations", "Apache Airflow"],
        "kind": "gate",
        "summary": "Before any batch load, a Great Expectations checkpoint "
        "validates the data. A failed gate stops the Airflow DAG.",
        "skill": "Data quality as a hard gate, not a warning",
        "resilience": "Bad source batches raise and halt the run — they never "
        "reach the warehouse. Quality is enforced *before* transformation.",
        "metric_key": "quality",
    },
    {
        "id": "bronze",
        "label": "Bronze",
        "layer": "warehouse",
        "tech": ["PostgreSQL"],
        "kind": "table",
        "summary": "Raw, 1:1-with-source landing tables: bronze.trades and "
        "bronze.equity_prices. Append-only, natural-key deduped.",
        "skill": "Medallion architecture — the raw layer",
        "resilience": "Natural keys make re-ingestion safe; nothing is mutated "
        "destructively at this layer.",
        "metric_key": "bronze",
    },
    {
        "id": "silver",
        "label": "Silver",
        "layer": "warehouse",
        "tech": ["dbt Core"],
        "kind": "table",
        "summary": "Cleaned, typed, deduplicated staging models built by dbt, "
        "each with schema tests (unique, not_null, relationships).",
        "skill": "Analytics engineering — typed, tested transformations",
        "resilience": "dbt tests fail the build on contract violations; lineage "
        "is generated automatically.",
        "metric_key": "silver",
    },
    {
        "id": "spark",
        "label": "PySpark Aggregates",
        "layer": "warehouse",
        "tech": ["PySpark"],
        "kind": "processor",
        "summary": "A distributed Spark job computes daily VWAP and aggregates "
        "over the trade history via JDBC, writing back to gold.",
        "skill": "Distributed batch processing",
        "resilience": "Runs idempotently per partition; safe to re-submit.",
        "metric_key": "spark",
    },
    {
        "id": "gold",
        "label": "Gold Marts",
        "layer": "warehouse",
        "tech": ["dbt Core", "PostgreSQL"],
        "kind": "table",
        "summary": "Business-ready marts: 1-minute OHLCV candles, daily equity "
        "with SMAs, and a z-score anomaly table.",
        "skill": "Dimensional modeling, business marts",
        "resilience": "Fully rebuildable from bronze; every model is tested and "
        "documented in the dbt lineage graph.",
        "metric_key": "gold",
    },
    {
        "id": "serving",
        "label": "Serving Layer",
        "layer": "serving",
        "tech": ["FastAPI", "WebSocket", "this 3D app", "Streamlit"],
        "kind": "api",
        "summary": "This very API serves the gold marts over REST + WebSocket to "
        "the 3D frontend; a Streamlit terminal offers a classic view.",
        "skill": "Serving a warehouse through a real API",
        "resilience": "Read-only access; queries are parameterized; the API "
        "degrades gracefully to demo data when the warehouse is down.",
        "metric_key": "serving",
    },
    {
        "id": "llm",
        "label": "LLM Layer",
        "layer": "intelligence",
        "tech": ["Groq (free tier)"],
        "kind": "aux",
        "summary": "Explains detected anomalies in plain language and turns "
        "natural-language questions into SQL over the gold layer.",
        "skill": "Safe LLM integration over a warehouse",
        "resilience": "Generated SQL passes a unit-tested guard (single "
        "statement, SELECT-only, table allowlist) before it ever runs.",
        "metric_key": "llm",
    },
    {
        "id": "observability",
        "label": "Observability",
        "layer": "ops",
        "tech": ["Prometheus", "Grafana"],
        "kind": "aux",
        "summary": "Producer/consumer emit Prometheus metrics; Grafana boards "
        "track throughput, consumer lag, DLQ depth and data freshness.",
        "skill": "Operational observability of a data pipeline",
        "resilience": "Lag and freshness are first-class signals, not "
        "afterthoughts — you can see the pipeline's health at a glance.",
        "metric_key": "observability",
    },
    {
        "id": "governance",
        "label": "Governance",
        "layer": "ops",
        "tech": ["PII detection", "pseudonymization"],
        "kind": "aux",
        "summary": "A GDPR-aware layer detects PII and deterministically "
        "pseudonymizes it before data leaves bronze; logs are scrubbed.",
        "skill": "GDPR-aware data governance",
        "resilience": "No PII in plaintext in committed data or logs — a "
        "European-market signal kept deliberately visible.",
        "metric_key": "governance",
    },
]

# Directed edges. `main` edges form the narrative spine the auto-tour follows;
# the rest are branches / side systems rendered as secondary flows.
EDGES: list[dict[str, Any]] = [
    {"source": "source", "target": "stream", "main": True},
    {"source": "stream", "target": "consumer", "main": True},
    {"source": "consumer", "target": "dlq", "main": False, "kind": "failure"},
    {"source": "consumer", "target": "bronze", "main": True},
    {"source": "quality", "target": "bronze", "main": False},
    {"source": "bronze", "target": "silver", "main": True},
    {"source": "silver", "target": "gold", "main": True},
    {"source": "spark", "target": "gold", "main": False},
    {"source": "gold", "target": "serving", "main": True},
    {"source": "gold", "target": "llm", "main": False},
    {"source": "consumer", "target": "observability", "main": False, "kind": "metrics"},
    {"source": "bronze", "target": "governance", "main": False},
]

# The ordered stations the cinematic auto-tour stops at (the spine + the most
# recruiter-relevant branches).
TOUR: list[str] = [
    "source",
    "stream",
    "consumer",
    "dlq",
    "quality",
    "bronze",
    "silver",
    "gold",
    "serving",
    "llm",
]

_NODE_INDEX = {n["id"]: n for n in NODES}


def get_node(node_id: str) -> dict[str, Any] | None:
    return _NODE_INDEX.get(node_id)


def topology() -> dict[str, Any]:
    return {"nodes": NODES, "edges": EDGES, "tour": TOUR}
