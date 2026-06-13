"""Live, per-node metrics layered on top of the static topology.

Turns whatever the active data source can tell us into a small set of headline
numbers for each station, so the 3D nodes can pulse with real activity and the
panels can show concrete figures instead of lorem ipsum.
"""

from __future__ import annotations

from typing import Any

from api.datasource import DataSource


def _stat(label: str, value: Any, unit: str = "") -> dict[str, Any]:
    return {"label": label, "value": value, "unit": unit}


def node_metrics(source: DataSource) -> dict[str, dict[str, Any]]:
    counts = source.table_counts()
    dlq = source.dlq_count()
    n_symbols = len(source.crypto_symbols())
    n_equities = len(source.equity_symbols())
    live = source.mode == "postgres"

    try:
        from llm import groq_client

        llm_ready = groq_client.is_configured()
    except Exception:
        llm_ready = False

    return {
        "source": {
            "status": "ok",
            "headline": f"{n_symbols} live symbols",
            "stats": [
                _stat("Crypto symbols", n_symbols),
                _stat("Equity tickers", n_equities),
                _stat("Trades / 5m", counts["trades_last_5m"] if live else "demo"),
            ],
        },
        "stream": {
            "status": "ok",
            "headline": "market.trades.raw",
            "stats": [
                _stat("Topic", "market.trades.raw"),
                _stat("Mode", "live" if live else "synthetic"),
                _stat("Partitions", 1),
            ],
        },
        "consumer": {
            "status": "warn" if dlq else "ok",
            "headline": f"{counts['bronze_trades']:,} rows written",
            "stats": [
                _stat("Rows upserted", counts["bronze_trades"]),
                _stat("DLQ depth", dlq),
                _stat("Delivery", "at-least-once → idempotent"),
            ],
        },
        "dlq": {
            "status": "warn" if dlq else "ok",
            "headline": f"{dlq} dead-lettered",
            "stats": [
                _stat("Audit rows", dlq),
                _stat("Retried", "never (poison)"),
                _stat("Blocks stream", "no"),
            ],
        },
        "quality": {
            "status": "ok",
            "headline": "gate enforced",
            "stats": [
                _stat("Engine", "Great Expectations"),
                _stat("Runs", "before load"),
                _stat("On failure", "stop DAG"),
            ],
        },
        "bronze": {
            "status": "ok",
            "headline": f"{counts['bronze_trades'] + counts['bronze_equity']:,} raw rows",
            "stats": [
                _stat("Trades", counts["bronze_trades"]),
                _stat("Equity rows", counts["bronze_equity"]),
                _stat("Dedup key", "natural (symbol, id)"),
            ],
        },
        "silver": {
            "status": "ok",
            "headline": "typed + tested",
            "stats": [
                _stat("Trades staged", counts["silver_trades"]),
                _stat("Equity staged", counts["silver_equity"]),
                _stat("Tests", "unique · not_null · rel"),
            ],
        },
        "spark": {
            "status": "ok",
            "headline": "daily VWAP",
            "stats": [
                _stat("Engine", "PySpark 3.5"),
                _stat("Output", "gold.spark_trade_daily"),
                _stat("Transport", "JDBC"),
            ],
        },
        "gold": {
            "status": "ok",
            "headline": f"{counts['gold_ohlcv']:,} candles",
            "stats": [
                _stat("OHLCV 1m", counts["gold_ohlcv"]),
                _stat("Equity daily", counts["gold_equity"]),
                _stat("Anomalies", counts["gold_anomalies"]),
            ],
        },
        "serving": {
            "status": "ok",
            "headline": "FastAPI + WebSocket",
            "stats": [
                _stat("Source", source.mode),
                _stat("Transport", "REST + WS"),
                _stat("Access", "read-only"),
            ],
        },
        "llm": {
            "status": "ok" if llm_ready else "idle",
            "headline": "anomaly explain + NL→SQL" if llm_ready else "set GROQ_API_KEY",
            "stats": [
                _stat("Provider", "Groq (free)"),
                _stat("Guard", "SELECT-only allowlist"),
                _stat("Configured", "yes" if llm_ready else "no"),
            ],
        },
        "observability": {
            "status": "ok",
            "headline": "Prometheus + Grafana",
            "stats": [
                _stat("Metrics", "throughput · lag · DLQ"),
                _stat("Freshness", "tracked"),
                _stat("Boards", "Grafana JSON"),
            ],
        },
        "governance": {
            "status": "ok",
            "headline": "GDPR-aware",
            "stats": [
                _stat("PII", "detect + pseudonymize"),
                _stat("Logs", "scrubbed"),
                _stat("Plaintext PII", "none"),
            ],
        },
    }
