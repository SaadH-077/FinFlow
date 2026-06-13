"""Pure streaming logic: parsing, idempotent upserts, retry/DLQ decisions.

Deliberately free of Kafka/Postgres imports so it is unit-testable in isolation.
The producer/consumer modules wire this logic to real I/O.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime

# Bounded retries: after this many attempts a message is routed to the DLQ
# instead of blocking the stream. Never retry forever.
MAX_DELIVERY_ATTEMPTS = 3

# Idempotent write: the PK (symbol, trade_id) plus ON CONFLICT DO NOTHING
# makes re-processing (consumer restarts, at-least-once delivery) safe.
UPSERT_TRADE_SQL = """
INSERT INTO bronze.trades (symbol, trade_id, price, quantity, trade_time, is_buyer_maker)
VALUES (%(symbol)s, %(trade_id)s, %(price)s, %(quantity)s, %(trade_time)s, %(is_buyer_maker)s)
ON CONFLICT (symbol, trade_id) DO NOTHING
"""

INSERT_DEAD_LETTER_SQL = """
INSERT INTO bronze.dead_letters (topic, raw_payload, error)
VALUES (%(topic)s, %(raw_payload)s, %(error)s)
"""


class MalformedMessageError(ValueError):
    """Raised when a message cannot be parsed into a Trade. Not retryable."""


@dataclass(frozen=True, slots=True)
class Trade:
    symbol: str
    trade_id: int
    price: float
    quantity: float
    trade_time: datetime
    is_buyer_maker: bool

    def as_params(self) -> dict[str, object]:
        return {
            "symbol": self.symbol,
            "trade_id": self.trade_id,
            "price": self.price,
            "quantity": self.quantity,
            "trade_time": self.trade_time,
            "is_buyer_maker": self.is_buyer_maker,
        }


def parse_trade(raw: str | bytes) -> Trade:
    """Parse a Binance trade-stream message into a Trade.

    Accepts both the combined-stream envelope ({"stream": ..., "data": {...}})
    and the bare event payload. Raises MalformedMessageError on anything that
    does not look like a trade event — callers must route those to the DLQ,
    never retry them.
    """
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MalformedMessageError(f"invalid JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise MalformedMessageError(f"expected object, got {type(payload).__name__}")

    event = payload.get("data", payload)
    if not isinstance(event, dict) or event.get("e") != "trade":
        raise MalformedMessageError(f"not a trade event: {str(payload)[:200]}")

    try:
        return Trade(
            symbol=str(event["s"]).upper(),
            trade_id=int(event["t"]),
            price=float(event["p"]),
            quantity=float(event["q"]),
            trade_time=datetime.fromtimestamp(int(event["T"]) / 1000, tz=UTC),
            is_buyer_maker=bool(event["m"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise MalformedMessageError(f"missing/invalid field: {exc}") from exc


def should_send_to_dlq(error: Exception, attempt: int) -> bool:
    """Decide whether a failed message goes to the dead-letter queue.

    - Malformed messages are poison: DLQ immediately, retrying cannot fix them.
    - Transient errors (DB hiccups, etc.) get bounded retries, then DLQ.
    """
    if isinstance(error, MalformedMessageError):
        return True
    return attempt >= MAX_DELIVERY_ATTEMPTS


def build_dlq_record(raw: str | bytes, error: Exception, source_topic: str) -> dict[str, str]:
    """Build the DLQ message: original payload + failure context, JSON-serializable."""
    raw_text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    return {
        "source_topic": source_topic,
        "raw_payload": raw_text,
        "error_type": type(error).__name__,
        "error": str(error),
        "failed_at": datetime.now(tz=UTC).isoformat(),
    }
