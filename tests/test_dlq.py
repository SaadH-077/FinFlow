"""Unit tests for retry/DLQ routing decisions."""

import json

from ingestion.streaming.core import (
    MAX_DELIVERY_ATTEMPTS,
    MalformedMessageError,
    build_dlq_record,
    should_send_to_dlq,
)


def test_malformed_messages_go_straight_to_dlq():
    # Poison messages must never be retried.
    assert should_send_to_dlq(MalformedMessageError("bad json"), attempt=1) is True


def test_transient_errors_are_retried_within_bound():
    assert should_send_to_dlq(ConnectionError("db down"), attempt=1) is False
    assert should_send_to_dlq(ConnectionError("db down"), attempt=MAX_DELIVERY_ATTEMPTS - 1) is False


def test_transient_errors_hit_dlq_after_bounded_retries():
    assert should_send_to_dlq(ConnectionError("db down"), attempt=MAX_DELIVERY_ATTEMPTS) is True


def test_dlq_record_preserves_payload_and_context():
    record = build_dlq_record(b'{"e":"trade"}', ValueError("boom"), "market.trades.raw")
    assert record["raw_payload"] == '{"e":"trade"}'
    assert record["error_type"] == "ValueError"
    assert record["error"] == "boom"
    assert record["source_topic"] == "market.trades.raw"
    json.dumps(record)  # must stay JSON-serializable for the DLQ topic


def test_dlq_record_handles_undecodable_bytes():
    record = build_dlq_record(b"\xff\xfe", ValueError("boom"), "t")
    json.dumps(record)
