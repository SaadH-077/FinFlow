"""Binance WebSocket → Redpanda producer.

Subscribes to public trade streams (free, no API key) and publishes raw
messages to the trades topic, keyed by symbol so per-symbol ordering is
preserved within a partition. Reconnects with exponential backoff.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from types import FrameType

import websockets
from confluent_kafka import Producer
from prometheus_client import Counter, start_http_server

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("finflow.producer")

MESSAGES_PRODUCED = Counter(
    "finflow_producer_messages_total", "Messages published to the trades topic", ["symbol"]
)
PRODUCER_ERRORS = Counter("finflow_producer_errors_total", "Producer delivery errors")
WS_RECONNECTS = Counter("finflow_producer_ws_reconnects_total", "WebSocket reconnect attempts")

_shutdown = asyncio.Event()


def _build_ws_url() -> str:
    base = os.environ.get("BINANCE_WS_URL", "wss://stream.binance.com:9443")
    symbols = os.environ.get("BINANCE_SYMBOLS", "btcusdt,ethusdt").split(",")
    streams = "/".join(f"{s.strip().lower()}@trade" for s in symbols if s.strip())
    return f"{base}/stream?streams={streams}"


def _delivery_callback(err: object, msg: object) -> None:
    if err is not None:
        PRODUCER_ERRORS.inc()
        log.error("delivery failed: %s", err)


def _extract_symbol(raw: str) -> str:
    # Combined-stream messages look like {"stream":"btcusdt@trade","data":{...}}.
    # Cheap extraction without full JSON parse keeps the hot path fast.
    marker = '"stream":"'
    start = raw.find(marker)
    if start == -1:
        return "unknown"
    start += len(marker)
    end = raw.find("@", start)
    return raw[start:end] if end != -1 else "unknown"


async def stream_to_kafka(producer: Producer, topic: str, url: str) -> None:
    backoff = 1.0
    while not _shutdown.is_set():
        try:
            async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                log.info("connected to %s", url)
                backoff = 1.0
                async for raw in ws:
                    if _shutdown.is_set():
                        break
                    text = raw if isinstance(raw, str) else raw.decode("utf-8", "replace")
                    symbol = _extract_symbol(text)
                    producer.produce(
                        topic, value=text.encode(), key=symbol.encode(),
                        callback=_delivery_callback,
                    )
                    producer.poll(0)
                    MESSAGES_PRODUCED.labels(symbol=symbol).inc()
        except Exception as exc:  # network errors: reconnect with backoff
            WS_RECONNECTS.inc()
            log.warning("websocket error (%s); reconnecting in %.0fs", exc, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)
    producer.flush(10)


def _handle_signal(signum: int, frame: FrameType | None) -> None:
    log.info("signal %s received, shutting down", signum)
    _shutdown.set()


def main() -> None:
    start_http_server(int(os.environ.get("METRICS_PORT", "8000")))
    producer = Producer(
        {
            "bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"),
            "enable.idempotence": True,   # exactly-once semantics on the produce side
            "acks": "all",
            "retries": 5,
            "linger.ms": 20,
        }
    )
    topic = os.environ.get("TRADES_TOPIC", "market.trades.raw")
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    asyncio.run(stream_to_kafka(producer, topic, _build_ws_url()))


if __name__ == "__main__":
    main()
