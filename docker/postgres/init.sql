-- FinFlow warehouse bootstrap. Runs once on first container start.

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

-- Real-time crypto trades (written by the streaming consumer).
-- PK (symbol, trade_id) makes consumer upserts idempotent.
CREATE TABLE IF NOT EXISTS bronze.trades (
    symbol          TEXT        NOT NULL,
    trade_id        BIGINT      NOT NULL,
    price           NUMERIC     NOT NULL,
    quantity        NUMERIC     NOT NULL,
    trade_time      TIMESTAMPTZ NOT NULL,
    is_buyer_maker  BOOLEAN     NOT NULL,
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, trade_id)
);
CREATE INDEX IF NOT EXISTS idx_trades_time ON bronze.trades (trade_time);

-- Daily equity OHLCV (written by the Airflow batch pipeline).
-- PK (symbol, trade_date) makes batch loads idempotent / re-runnable.
CREATE TABLE IF NOT EXISTS bronze.equity_prices (
    symbol      TEXT        NOT NULL,
    trade_date  DATE        NOT NULL,
    open        NUMERIC,
    high        NUMERIC,
    low         NUMERIC,
    close       NUMERIC,
    volume      BIGINT,
    source      TEXT        NOT NULL DEFAULT 'yfinance',
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, trade_date)
);

-- Dead-letter audit table: the consumer also persists DLQ-routed messages
-- here so failures are queryable, not just parked on a topic.
CREATE TABLE IF NOT EXISTS bronze.dead_letters (
    id           BIGSERIAL PRIMARY KEY,
    topic        TEXT        NOT NULL,
    raw_payload  TEXT,
    error        TEXT,
    failed_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Separate role for Airflow's metadata DB.
CREATE USER airflow WITH PASSWORD 'airflow';
CREATE DATABASE airflow OWNER airflow;
