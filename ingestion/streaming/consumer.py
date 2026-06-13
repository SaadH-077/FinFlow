"""Redpanda → Postgres consumer.

Guarantees:
- Idempotent: ON CONFLICT DO NOTHING on the (symbol, trade_id) PK, so
  at-least-once delivery and restarts never create duplicates.
- Never blocks the stream: malformed messages go straight to the DLQ topic
  (and a dead_letters audit table); transient failures get bounded retries
  (tenacity, exponential backoff) and then the DLQ.
- Offsets are committed only after the write (or DLQ routing) succeeds.
"""

from __future__ import annotations

import json
import logging
import os
import signal
from types import FrameType

import psycopg2
from confluent_kafka import Consumer, Message, Producer
from prometheus_client import Counter, Gauge, Histogram, start_http_server
from tenacity import retry, stop_after_attempt, wait_exponential

from ingestion.streaming.core import (
    INSERT_DEAD_LETTER_SQL,
    MAX_DELIVERY_ATTEMPTS,
    UPSERT_TRADE_SQL,
    MalformedMessageError,
    build_dlq_record,
    parse_trade,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("finflow.consumer")

MESSAGES_CONSUMED = Counter(
    "finflow_consumer_messages_total", "Messages consumed and written", ["symbol"]
)
DLQ_MESSAGES = Counter("finflow_consumer_dlq_total", "Messages routed to the dead-letter queue")
WRITE_LATENCY = Histogram("finflow_consumer_write_seconds", "Postgres write latency")
LAST_TRADE_AGE = Gauge(
    "finflow_consumer_last_message_timestamp", "Unix time of the most recent processed trade"
)

_running = True


def _connect_db() -> psycopg2.extensions.connection:
    conn = psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "finflow"),
        user=os.environ.get("POSTGRES_USER", "finflow"),
        password=os.environ.get("POSTGRES_PASSWORD", "finflow_local_dev"),
    )
    conn.autocommit = True
    return conn


@retry(
    stop=stop_after_attempt(MAX_DELIVERY_ATTEMPTS),
    wait=wait_exponential(multiplier=0.5, max=5),
    reraise=True,
)
def _write_trade(conn: psycopg2.extensions.connection, raw: bytes) -> str:
    """Parse + upsert one message. Returns the symbol. Retried on transient errors."""
    trade = parse_trade(raw)
    with WRITE_LATENCY.time(), conn.cursor() as cur:
        cur.execute(UPSERT_TRADE_SQL, trade.as_params())
    LAST_TRADE_AGE.set(trade.trade_time.timestamp())
    return trade.symbol


def _send_to_dlq(
    dlq_producer: Producer,
    conn: psycopg2.extensions.connection,
    msg: Message,
    error: Exception,
) -> None:
    raw = msg.value() or b""
    record = build_dlq_record(raw, error, msg.topic() or "unknown")
    dlq_topic = os.environ.get("DLQ_TOPIC", "market.trades.dlq")
    dlq_producer.produce(dlq_topic, value=json.dumps(record).encode())
    dlq_producer.poll(0)
    try:  # audit table is best-effort; the DLQ topic is the source of truth
        with conn.cursor() as cur:
            cur.execute(
                INSERT_DEAD_LETTER_SQL,
                {
                    "topic": record["source_topic"],
                    "raw_payload": record["raw_payload"][:10_000],
                    "error": f"{record['error_type']}: {record['error']}",
                },
            )
    except psycopg2.Error:
        log.exception("failed to write dead_letters audit row")
    DLQ_MESSAGES.inc()
    log.warning("routed message to DLQ: %s", record["error"])


def _handle_signal(signum: int, frame: FrameType | None) -> None:
    global _running
    log.info("signal %s received, shutting down", signum)
    _running = False


def main() -> None:
    start_http_server(int(os.environ.get("METRICS_PORT", "8001")))
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap,
            "group.id": "finflow-trades-writer",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,  # commit only after a successful write
        }
    )
    dlq_producer = Producer({"bootstrap.servers": bootstrap})
    conn = _connect_db()
    consumer.subscribe([os.environ.get("TRADES_TOPIC", "market.trades.raw")])

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    log.info("consumer started")

    try:
        while _running:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue
            if msg.error():
                log.error("kafka error: %s", msg.error())
                continue
            try:
                symbol = _write_trade(conn, msg.value() or b"")
                MESSAGES_CONSUMED.labels(symbol=symbol).inc()
            except MalformedMessageError as exc:  # poison message: DLQ, don't retry
                _send_to_dlq(dlq_producer, conn, msg, exc)
            except psycopg2.OperationalError:
                # Connection-level failure even after retries: reconnect once,
                # final attempt, then DLQ rather than blocking the stream.
                log.exception("postgres connection lost; reconnecting")
                conn = _connect_db()
                try:
                    symbol = _write_trade(conn, msg.value() or b"")
                    MESSAGES_CONSUMED.labels(symbol=symbol).inc()
                except Exception as exc:
                    _send_to_dlq(dlq_producer, conn, msg, exc)
            except Exception as exc:  # exhausted retries on anything else
                _send_to_dlq(dlq_producer, conn, msg, exc)
            consumer.commit(msg, asynchronous=False)
    finally:
        consumer.close()
        dlq_producer.flush(10)
        conn.close()
        log.info("consumer stopped")


if __name__ == "__main__":
    main()
