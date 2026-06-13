"""Idempotency contracts: SQL upsert statements and batch normalization."""

from datetime import UTC, datetime

from ingestion.batch.yfinance_extractor import UPSERT_EQUITY_SQL
from ingestion.streaming.core import UPSERT_TRADE_SQL, Trade


def test_trade_upsert_is_conflict_safe():
    # Replaying the same trade (at-least-once delivery) must be a no-op.
    sql = UPSERT_TRADE_SQL.lower()
    assert "on conflict (symbol, trade_id) do nothing" in sql


def test_equity_upsert_is_rerun_safe():
    # Re-running a batch/backfill must update in place, not duplicate.
    sql = UPSERT_EQUITY_SQL.lower()
    assert "on conflict (symbol, trade_date) do update" in sql


def test_trade_params_match_upsert_placeholders():
    trade = Trade(
        symbol="BTCUSDT",
        trade_id=1,
        price=100.0,
        quantity=0.5,
        trade_time=datetime.now(tz=UTC),
        is_buyer_maker=False,
    )
    params = trade.as_params()
    for placeholder in ("symbol", "trade_id", "price", "quantity", "trade_time", "is_buyer_maker"):
        assert f"%({placeholder})s" in UPSERT_TRADE_SQL
        assert placeholder in params
