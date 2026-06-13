"""Warehouse access for the dashboard. Read-only queries with graceful
fallbacks: live views work straight off bronze before dbt has ever run."""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


@st.cache_resource
def get_engine() -> Engine:
    user = os.environ.get("POSTGRES_USER", "finflow")
    password = os.environ.get("POSTGRES_PASSWORD", "finflow_local_dev")
    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = os.environ.get("POSTGRES_PORT", "5432")
    db = os.environ.get("POSTGRES_DB", "finflow")
    return create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}")


def query(sql: str, params: dict | None = None) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def table_exists(qualified_name: str) -> bool:
    schema, _, table = qualified_name.partition(".")
    df = query(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = :s AND table_name = :t",
        {"s": schema, "t": table},
    )
    return not df.empty


@st.cache_data(ttl=5)
def get_symbols() -> list[str]:
    df = query("SELECT DISTINCT symbol FROM bronze.trades ORDER BY symbol")
    return df["symbol"].tolist()


@st.cache_data(ttl=5)
def get_minute_bars(symbol: str, hours: int = 6) -> pd.DataFrame:
    """1-minute candles. Prefers the dbt gold mart; falls back to aggregating
    bronze directly so the dashboard works before the first dbt run."""
    if table_exists("gold.fct_ohlcv_1m"):
        return query(
            """
            SELECT minute, open, high, low, close, volume, trade_count
            FROM gold.fct_ohlcv_1m
            WHERE symbol = :symbol AND minute >= now() - (:hours || ' hours')::interval
            ORDER BY minute
            """,
            {"symbol": symbol, "hours": hours},
        )
    return query(
        """
        SELECT
            date_trunc('minute', trade_time)              AS minute,
            (array_agg(price ORDER BY trade_time ASC))[1] AS open,
            max(price)                                    AS high,
            min(price)                                    AS low,
            (array_agg(price ORDER BY trade_time DESC))[1] AS close,
            sum(quantity)                                 AS volume,
            count(*)                                      AS trade_count
        FROM bronze.trades
        WHERE symbol = :symbol AND trade_time >= now() - (:hours || ' hours')::interval
        GROUP BY 1 ORDER BY 1
        """,
        {"symbol": symbol, "hours": hours},
    )


@st.cache_data(ttl=5)
def get_kpis(symbol: str) -> dict:
    df = query(
        """
        SELECT
            count(*)                                             AS trades_1h,
            coalesce(sum(price * quantity), 0)                   AS notional_1h,
            max(trade_time)                                      AS last_trade
        FROM bronze.trades
        WHERE symbol = :symbol AND trade_time >= now() - interval '1 hour'
        """,
        {"symbol": symbol},
    )
    last_price = query(
        "SELECT price FROM bronze.trades WHERE symbol = :symbol ORDER BY trade_time DESC LIMIT 1",
        {"symbol": symbol},
    )
    hour_ago = query(
        """
        SELECT price FROM bronze.trades
        WHERE symbol = :symbol AND trade_time <= now() - interval '1 hour'
        ORDER BY trade_time DESC LIMIT 1
        """,
        {"symbol": symbol},
    )
    price_now = float(last_price["price"].iloc[0]) if not last_price.empty else None
    price_then = float(hour_ago["price"].iloc[0]) if not hour_ago.empty else None
    change_1h = (
        (price_now / price_then - 1) * 100 if price_now and price_then else None
    )
    return {
        "last_price": price_now,
        "change_1h_pct": change_1h,
        "trades_1h": int(df["trades_1h"].iloc[0]),
        "notional_1h": float(df["notional_1h"].iloc[0]),
        "last_trade": df["last_trade"].iloc[0],
    }


@st.cache_data(ttl=30)
def get_equity_daily(symbol: str) -> pd.DataFrame:
    if table_exists("gold.fct_daily_equity"):
        return query(
            """
            SELECT trade_date, open, high, low, close, volume, daily_return, sma_20, sma_50
            FROM gold.fct_daily_equity WHERE symbol = :symbol ORDER BY trade_date
            """,
            {"symbol": symbol},
        )
    return query(
        """
        SELECT trade_date, open, high, low, close, volume,
               NULL::numeric AS daily_return, NULL::numeric AS sma_20, NULL::numeric AS sma_50
        FROM bronze.equity_prices WHERE symbol = :symbol ORDER BY trade_date
        """,
        {"symbol": symbol},
    )


@st.cache_data(ttl=30)
def get_equity_symbols() -> list[str]:
    df = query("SELECT DISTINCT symbol FROM bronze.equity_prices ORDER BY symbol")
    return df["symbol"].tolist()


@st.cache_data(ttl=15)
def get_anomalies(limit: int = 50) -> pd.DataFrame:
    if not table_exists("gold.fct_anomalies"):
        return pd.DataFrame()
    return query(
        """
        SELECT symbol, minute, close, volume, trade_count,
               minute_return, return_zscore, volume_zscore, anomaly_type
        FROM gold.fct_anomalies ORDER BY minute DESC LIMIT :limit
        """,
        {"limit": limit},
    )


@st.cache_data(ttl=10)
def get_dlq_count() -> int:
    df = query("SELECT count(*) AS n FROM bronze.dead_letters")
    return int(df["n"].iloc[0])
