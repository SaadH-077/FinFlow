"""Unit tests for the Binance message parser."""

import json
from datetime import UTC, datetime

import pytest

from ingestion.streaming.core import MalformedMessageError, parse_trade

VALID_EVENT = {
    "e": "trade",
    "E": 1735689600000,
    "s": "BTCUSDT",
    "t": 123456789,
    "p": "97000.50",
    "q": "0.005",
    "T": 1735689600123,
    "m": True,
}


def test_parses_bare_trade_event():
    trade = parse_trade(json.dumps(VALID_EVENT))
    assert trade.symbol == "BTCUSDT"
    assert trade.trade_id == 123456789
    assert trade.price == pytest.approx(97000.50)
    assert trade.quantity == pytest.approx(0.005)
    assert trade.is_buyer_maker is True
    assert trade.trade_time == datetime.fromtimestamp(1735689600.123, tz=UTC)


def test_parses_combined_stream_envelope():
    envelope = {"stream": "btcusdt@trade", "data": VALID_EVENT}
    trade = parse_trade(json.dumps(envelope))
    assert trade.symbol == "BTCUSDT"


def test_parses_bytes_input():
    trade = parse_trade(json.dumps(VALID_EVENT).encode())
    assert trade.trade_id == 123456789


def test_rejects_invalid_json():
    with pytest.raises(MalformedMessageError):
        parse_trade("{not json")


def test_rejects_non_trade_event():
    with pytest.raises(MalformedMessageError):
        parse_trade(json.dumps({"e": "kline", "s": "BTCUSDT"}))


def test_rejects_missing_fields():
    broken = {k: v for k, v in VALID_EVENT.items() if k != "p"}
    with pytest.raises(MalformedMessageError):
        parse_trade(json.dumps(broken))


def test_rejects_non_numeric_price():
    bad = dict(VALID_EVENT, p="not-a-price")
    with pytest.raises(MalformedMessageError):
        parse_trade(json.dumps(bad))
