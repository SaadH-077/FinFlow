"""Unified, Streamlit-free data access with automatic source selection.

Two interchangeable backends implement the same interface:

* ``PostgresSource`` — the live warehouse populated by the Docker pipeline.
* ``DemoSource``     — the bundled SQLite demo DB (``demo/finflow_demo.db``),
  so the whole experience runs with zero external services.

``get_source()`` picks Postgres when it's reachable, otherwise the demo DB
(unless ``FINFLOW_DATA_SOURCE`` forces one). The choice is cached but can be
re-evaluated, letting the API light up automatically once Docker comes online.
"""

from __future__ import annotations

import sqlite3
import threading
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any

from api.config import DEMO_DB_PATH, settings

Row = dict[str, Any]


def _epoch(value: Any) -> int | None:
    """Coerce a timestamp (datetime or ISO string) to UNIX seconds."""
    if value is None:
        return None
    if isinstance(value, int | float):
        return int(value)
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return int(value.timestamp())
    return None


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


class DataSource(ABC):
    """Read-only interface over the FinFlow warehouse."""

    mode: str = "abstract"

    @abstractmethod
    def crypto_symbols(self) -> list[str]: ...

    @abstractmethod
    def equity_symbols(self) -> list[str]: ...

    @abstractmethod
    def candles(self, symbol: str, hours: int = 6) -> list[Row]: ...

    @abstractmethod
    def kpis(self, symbol: str) -> Row: ...

    @abstractmethod
    def equity_daily(self, symbol: str) -> list[Row]: ...

    @abstractmethod
    def anomalies(self, limit: int = 50) -> list[Row]: ...

    @abstractmethod
    def dlq_count(self) -> int: ...

    @abstractmethod
    def table_counts(self) -> dict[str, int]: ...

    def run_select(self, sql: str) -> list[Row]:  # pragma: no cover - pg only
        raise NotImplementedError("ad-hoc SQL is only supported against Postgres")

    @staticmethod
    def _candle_payload(rows: list[Row]) -> list[Row]:
        out: list[Row] = []
        for r in rows:
            ts = _epoch(r["minute"])
            if ts is None:
                continue
            out.append(
                {
                    "time": ts,
                    "minute": _iso(r["minute"]),
                    "open": float(r["open"]),
                    "high": float(r["high"]),
                    "low": float(r["low"]),
                    "close": float(r["close"]),
                    "volume": float(r["volume"]) if r.get("volume") is not None else 0.0,
                    "trade_count": int(r["trade_count"]) if r.get("trade_count") is not None else 0,
                }
            )
        return out


# ─────────────────────────────── Postgres ────────────────────────────────
class PostgresSource(DataSource):
    mode = "postgres"

    def __init__(self) -> None:
        import psycopg2  # local import keeps psycopg2 optional for demo-only runs

        self._psycopg2 = psycopg2
        # Validate connectivity eagerly so the factory can fall back.
        self._dsn = settings.pg_dsn
        with self._connect():
            pass

    def _connect(self):  # type: ignore[no-untyped-def]
        return self._psycopg2.connect(self._dsn)

    def _query(self, sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> list[Row]:
        from psycopg2.extras import RealDictCursor

        with self._connect() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            if cur.description is None:
                return []
            return [dict(r) for r in cur.fetchall()]

    def _table_exists(self, schema: str, table: str) -> bool:
        rows = self._query(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = %s AND table_name = %s",
            (schema, table),
        )
        return bool(rows)

    def crypto_symbols(self) -> list[str]:
        rows = self._query("SELECT DISTINCT symbol FROM bronze.trades ORDER BY symbol")
        return [r["symbol"] for r in rows]

    def equity_symbols(self) -> list[str]:
        if not self._table_exists("bronze", "equity_prices"):
            return []
        rows = self._query("SELECT DISTINCT symbol FROM bronze.equity_prices ORDER BY symbol")
        return [r["symbol"] for r in rows]

    def candles(self, symbol: str, hours: int = 6) -> list[Row]:
        if self._table_exists("gold", "fct_ohlcv_1m"):
            rows = self._query(
                """
                SELECT minute, open, high, low, close, volume, trade_count
                FROM gold.fct_ohlcv_1m
                WHERE symbol = %(symbol)s
                  AND minute >= now() - (%(hours)s || ' hours')::interval
                ORDER BY minute
                """,
                {"symbol": symbol, "hours": hours},
            )
        else:
            rows = self._query(
                """
                SELECT
                    date_trunc('minute', trade_time)               AS minute,
                    (array_agg(price ORDER BY trade_time ASC))[1]  AS open,
                    max(price)                                      AS high,
                    min(price)                                      AS low,
                    (array_agg(price ORDER BY trade_time DESC))[1] AS close,
                    sum(quantity)                                  AS volume,
                    count(*)                                       AS trade_count
                FROM bronze.trades
                WHERE symbol = %(symbol)s
                  AND trade_time >= now() - (%(hours)s || ' hours')::interval
                GROUP BY 1 ORDER BY 1
                """,
                {"symbol": symbol, "hours": hours},
            )
        return self._candle_payload(rows)

    def kpis(self, symbol: str) -> Row:
        agg = self._query(
            """
            SELECT count(*)                           AS trades_1h,
                   coalesce(sum(price * quantity), 0) AS notional_1h,
                   max(trade_time)                    AS last_trade
            FROM bronze.trades
            WHERE symbol = %(symbol)s AND trade_time >= now() - interval '1 hour'
            """,
            {"symbol": symbol},
        )[0]
        last = self._query(
            "SELECT price FROM bronze.trades WHERE symbol = %(symbol)s "
            "ORDER BY trade_time DESC LIMIT 1",
            {"symbol": symbol},
        )
        then = self._query(
            "SELECT price FROM bronze.trades WHERE symbol = %(symbol)s "
            "AND trade_time <= now() - interval '1 hour' ORDER BY trade_time DESC LIMIT 1",
            {"symbol": symbol},
        )
        price_now = float(last[0]["price"]) if last else None
        price_then = float(then[0]["price"]) if then else None
        change = (price_now / price_then - 1) * 100 if price_now and price_then else None
        return {
            "symbol": symbol,
            "last_price": price_now,
            "change_1h_pct": change,
            "trades_1h": int(agg["trades_1h"]),
            "notional_1h": float(agg["notional_1h"]),
            "last_trade": _iso(agg["last_trade"]),
        }

    def equity_daily(self, symbol: str) -> list[Row]:
        if self._table_exists("gold", "fct_daily_equity"):
            rows = self._query(
                """
                SELECT trade_date, open, high, low, close, volume,
                       daily_return, sma_20, sma_50
                FROM gold.fct_daily_equity WHERE symbol = %(symbol)s ORDER BY trade_date
                """,
                {"symbol": symbol},
            )
        else:
            rows = self._query(
                """
                SELECT trade_date, open, high, low, close, volume,
                       NULL::numeric AS daily_return, NULL::numeric AS sma_20,
                       NULL::numeric AS sma_50
                FROM bronze.equity_prices WHERE symbol = %(symbol)s ORDER BY trade_date
                """,
                {"symbol": symbol},
            )
        return [_equity_row(r) for r in rows]

    def anomalies(self, limit: int = 50) -> list[Row]:
        if not self._table_exists("gold", "fct_anomalies"):
            return []
        rows = self._query(
            """
            SELECT symbol, minute, close, volume, trade_count,
                   minute_return, return_zscore, volume_zscore, anomaly_type
            FROM gold.fct_anomalies ORDER BY minute DESC LIMIT %(limit)s
            """,
            {"limit": limit},
        )
        return [_anomaly_row(r) for r in rows]

    def dlq_count(self) -> int:
        if not self._table_exists("bronze", "dead_letters"):
            return 0
        return int(self._query("SELECT count(*) AS n FROM bronze.dead_letters")[0]["n"])

    def table_counts(self) -> dict[str, int]:
        def count(schema: str, table: str) -> int:
            if not self._table_exists(schema, table):
                return 0
            return int(self._query(f"SELECT count(*) AS n FROM {schema}.{table}")[0]["n"])

        recent = 0
        if self._table_exists("bronze", "trades"):
            recent = int(
                self._query(
                    "SELECT count(*) AS n FROM bronze.trades "
                    "WHERE trade_time >= now() - interval '5 minutes'"
                )[0]["n"]
            )
        return {
            "bronze_trades": count("bronze", "trades"),
            "bronze_equity": count("bronze", "equity_prices"),
            "silver_trades": count("silver", "stg_trades"),
            "silver_equity": count("silver", "stg_equity_prices"),
            "gold_ohlcv": count("gold", "fct_ohlcv_1m"),
            "gold_equity": count("gold", "fct_daily_equity"),
            "gold_anomalies": count("gold", "fct_anomalies"),
            "dead_letters": count("bronze", "dead_letters"),
            "trades_last_5m": recent,
        }

    def latest_trades(self, after_id: int = 0, limit: int = 200) -> list[Row]:
        """New raw trades for the live WebSocket tail (Postgres mode)."""
        rows = self._query(
            """
            SELECT symbol, trade_id, price, quantity, trade_time
            FROM bronze.trades WHERE trade_id > %(after)s
            ORDER BY trade_id ASC LIMIT %(limit)s
            """,
            {"after": after_id, "limit": limit},
        )
        return [
            {
                "symbol": r["symbol"],
                "trade_id": int(r["trade_id"]),
                "price": float(r["price"]),
                "quantity": float(r["quantity"]),
                "ts": _epoch(r["trade_time"]),
            }
            for r in rows
        ]

    def run_select(self, sql: str) -> list[Row]:
        rows = self._query(sql)
        # JSON-safe: stringify anything exotic (Decimal, datetime).
        out: list[Row] = []
        for r in rows:
            out.append({k: _jsonable(v) for k, v in r.items()})
        return out


# ──────────────────────────────── Demo ───────────────────────────────────
class DemoSource(DataSource):
    mode = "demo"

    def __init__(self) -> None:
        if not DEMO_DB_PATH.exists():
            raise FileNotFoundError(
                f"Demo database missing at {DEMO_DB_PATH}. Run `python demo/seed_demo.py`."
            )

    def _query(self, sql: str, params: dict[str, Any] | None = None) -> list[Row]:
        conn = sqlite3.connect(DEMO_DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(sql, params or {})
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def crypto_symbols(self) -> list[str]:
        return [r["symbol"] for r in self._query(
            "SELECT DISTINCT symbol FROM bronze_trades ORDER BY symbol")]

    def equity_symbols(self) -> list[str]:
        return [r["symbol"] for r in self._query(
            "SELECT DISTINCT symbol FROM bronze_equity_prices ORDER BY symbol")]

    def candles(self, symbol: str, hours: int = 6) -> list[Row]:
        rows = self._query(
            "SELECT minute, open, high, low, close, volume, trade_count "
            "FROM gold_fct_ohlcv_1m WHERE symbol = :symbol ORDER BY minute",
            {"symbol": symbol},
        )
        payload = self._candle_payload(rows)
        if not payload:
            return payload
        cutoff = payload[-1]["time"] - hours * 3600
        return [c for c in payload if c["time"] >= cutoff]

    def kpis(self, symbol: str) -> Row:
        bars = self.candles(symbol, hours=24)
        if not bars:
            return {
                "symbol": symbol, "last_price": None, "change_1h_pct": None,
                "trades_1h": 0, "notional_1h": 0.0, "last_trade": None,
            }
        last_price = bars[-1]["close"]
        hour_cutoff = bars[-1]["time"] - 3600
        last_hour = [b for b in bars if b["time"] >= hour_cutoff]
        price_then = last_hour[0]["close"] if last_hour else last_price
        change = (last_price / price_then - 1) * 100 if price_then else None
        trades_1h = sum(b["trade_count"] for b in last_hour)
        notional_1h = sum(b["close"] * b["volume"] for b in last_hour)
        return {
            "symbol": symbol,
            "last_price": last_price,
            "change_1h_pct": change,
            "trades_1h": int(trades_1h),
            "notional_1h": float(notional_1h),
            "last_trade": bars[-1]["minute"],
        }

    def equity_daily(self, symbol: str) -> list[Row]:
        rows = self._query(
            "SELECT trade_date, open, high, low, close, volume, daily_return, "
            "sma_20, sma_50 FROM gold_fct_daily_equity WHERE symbol = :symbol "
            "ORDER BY trade_date",
            {"symbol": symbol},
        )
        return [_equity_row(r) for r in rows]

    def anomalies(self, limit: int = 50) -> list[Row]:
        rows = self._query(
            "SELECT symbol, minute, close, volume, trade_count, minute_return, "
            "return_zscore, volume_zscore, anomaly_type FROM gold_fct_anomalies "
            "ORDER BY minute DESC LIMIT :limit",
            {"limit": limit},
        )
        return [_anomaly_row(r) for r in rows]

    def dlq_count(self) -> int:
        return int(self._query("SELECT count(*) AS n FROM bronze_dead_letters")[0]["n"])

    def table_counts(self) -> dict[str, int]:
        def count(table: str) -> int:
            return int(self._query(f"SELECT count(*) AS n FROM {table}")[0]["n"])

        return {
            "bronze_trades": count("bronze_trades"),
            "bronze_equity": count("bronze_equity_prices"),
            "silver_trades": count("bronze_trades"),  # demo: silver mirrors bronze
            "silver_equity": count("bronze_equity_prices"),
            "gold_ohlcv": count("gold_fct_ohlcv_1m"),
            "gold_equity": count("gold_fct_daily_equity"),
            "gold_anomalies": count("gold_fct_anomalies"),
            "dead_letters": count("bronze_dead_letters"),
            "trades_last_5m": 0,
        }


def _equity_row(r: Row) -> Row:
    return {
        "trade_date": _iso(r["trade_date"]),
        "time": _epoch(r["trade_date"]),
        "open": _f(r["open"]), "high": _f(r["high"]),
        "low": _f(r["low"]), "close": _f(r["close"]),
        "volume": int(r["volume"]) if r.get("volume") is not None else 0,
        "daily_return": _f(r.get("daily_return")),
        "sma_20": _f(r.get("sma_20")), "sma_50": _f(r.get("sma_50")),
    }


def _anomaly_row(r: Row) -> Row:
    return {
        "symbol": r["symbol"],
        "minute": _iso(r["minute"]),
        "time": _epoch(r["minute"]),
        "close": _f(r["close"]),
        "volume": _f(r["volume"]),
        "trade_count": int(r["trade_count"]) if r.get("trade_count") is not None else 0,
        "minute_return": _f(r.get("minute_return")),
        "return_zscore": _f(r.get("return_zscore")),
        "volume_zscore": _f(r.get("volume_zscore")),
        "anomaly_type": r.get("anomaly_type"),
    }


def _f(value: Any) -> float | None:
    return float(value) if value is not None else None


def _jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    try:
        import decimal

        if isinstance(value, decimal.Decimal):
            return float(value)
    except Exception:  # pragma: no cover
        pass
    return value


# ───────────────────────────── Factory ───────────────────────────────────
_lock = threading.Lock()
_cached: DataSource | None = None


def _build() -> DataSource:
    forced = settings.data_source
    if forced == "demo":
        return DemoSource()
    if forced == "postgres":
        return PostgresSource()
    # auto: prefer the live warehouse, fall back to the demo DB.
    try:
        return PostgresSource()
    except Exception:
        return DemoSource()


def get_source(refresh: bool = False) -> DataSource:
    global _cached
    with _lock:
        if _cached is None or refresh:
            _cached = _build()
        return _cached
