"""Generate a local SQLite demo database with realistic synthetic data.

This lets the dashboard run with zero external services (no Docker, no
Postgres, no live exchange connection) so the UI can be previewed instantly.
Mirrors the shape of the real bronze/gold tables, using flat table names
(SQLite has no schemas) — see dashboard/demo_db.py for the read side.

Usage:
    python demo/seed_demo.py
"""

from __future__ import annotations

import math
import random
import sqlite3
from datetime import datetime, timedelta, UTC
from pathlib import Path

DB_PATH = Path(__file__).parent / "finflow_demo.db"

SYMBOLS = {
    "BTCUSDT": 97_000.0,
    "ETHUSDT": 3_400.0,
    "SOLUSDT": 165.0,
}

EQUITY_SYMBOLS = {
    "SAP.DE": 210.0,
    "SIE.DE": 195.0,
    "AAPL": 230.0,
}


def schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS bronze_trades;
        DROP TABLE IF EXISTS bronze_equity_prices;
        DROP TABLE IF EXISTS bronze_dead_letters;
        DROP TABLE IF EXISTS gold_fct_ohlcv_1m;
        DROP TABLE IF EXISTS gold_fct_daily_equity;
        DROP TABLE IF EXISTS gold_fct_anomalies;

        CREATE TABLE bronze_trades (
            symbol TEXT NOT NULL,
            trade_id INTEGER NOT NULL,
            price REAL NOT NULL,
            quantity REAL NOT NULL,
            trade_time TEXT NOT NULL,
            is_buyer_maker INTEGER NOT NULL,
            ingested_at TEXT NOT NULL,
            PRIMARY KEY (symbol, trade_id)
        );

        CREATE TABLE bronze_equity_prices (
            symbol TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            open REAL, high REAL, low REAL, close REAL, volume INTEGER,
            PRIMARY KEY (symbol, trade_date)
        );

        CREATE TABLE bronze_dead_letters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT, raw_payload TEXT, error TEXT, failed_at TEXT
        );

        CREATE TABLE gold_fct_ohlcv_1m (
            symbol TEXT, minute TEXT, open REAL, high REAL, low REAL,
            close REAL, volume REAL, notional_volume REAL, trade_count INTEGER
        );

        CREATE TABLE gold_fct_daily_equity (
            symbol TEXT, trade_date TEXT, open REAL, high REAL, low REAL,
            close REAL, volume INTEGER, daily_return REAL, sma_20 REAL, sma_50 REAL
        );

        CREATE TABLE gold_fct_anomalies (
            symbol TEXT, minute TEXT, close REAL, volume REAL, trade_count INTEGER,
            minute_return REAL, return_zscore REAL, volume_zscore REAL, anomaly_type TEXT
        );
        """
    )


def gen_minute_bars(symbol: str, start_price: float, hours: int = 6) -> list[dict]:
    """Random-walk 1-minute bars with two injected anomalies."""
    now = datetime.now(tz=UTC).replace(second=0, microsecond=0)
    start = now - timedelta(hours=hours)
    minutes = hours * 60
    price = start_price
    bars = []
    anomaly_minutes = {minutes // 3, (2 * minutes) // 3}
    for i in range(minutes):
        minute = start + timedelta(minutes=i)
        spike = 0.0
        vol_mult = 1.0
        if i in anomaly_minutes:
            spike = price * random.choice([-1, 1]) * random.uniform(0.015, 0.03)
            vol_mult = random.uniform(6, 10)

        drift = price * random.gauss(0, 0.0008) + spike
        open_p = price
        close_p = max(0.01, price + drift)
        high_p = max(open_p, close_p) * (1 + abs(random.gauss(0, 0.0004)))
        low_p = min(open_p, close_p) * (1 - abs(random.gauss(0, 0.0004)))
        trade_count = max(1, int(random.gauss(40, 10) * vol_mult))
        volume = round(trade_count * random.uniform(0.01, 0.05), 6)

        bars.append(
            {
                "symbol": symbol,
                "minute": minute.isoformat(),
                "open": open_p,
                "high": high_p,
                "low": low_p,
                "close": close_p,
                "volume": volume,
                "notional_volume": volume * close_p,
                "trade_count": trade_count,
            }
        )
        price = close_p
    return bars


def bars_to_trades(symbol: str, bars: list[dict]) -> list[dict]:
    """Synthesize a handful of raw trades per minute bar for bronze.trades."""
    trades = []
    trade_id = 1
    for bar in bars:
        minute = datetime.fromisoformat(bar["minute"])
        n = min(bar["trade_count"], 8)  # cap per-minute raw trades for demo size
        for j in range(n):
            t = minute + timedelta(seconds=int(60 * j / n))
            frac = j / max(n - 1, 1)
            price = bar["open"] + (bar["close"] - bar["open"]) * frac
            trades.append(
                {
                    "symbol": symbol,
                    "trade_id": trade_id,
                    "price": round(price, 2),
                    "quantity": round(bar["volume"] / n, 6),
                    "trade_time": t.isoformat(),
                    "is_buyer_maker": random.choice([0, 1]),
                    "ingested_at": t.isoformat(),
                }
            )
            trade_id += 1
    return trades


def compute_anomalies(symbol: str, bars: list[dict]) -> list[dict]:
    returns = []
    for i in range(1, len(bars)):
        prev_close = bars[i - 1]["close"]
        ret = bars[i]["close"] / prev_close - 1 if prev_close else 0.0
        returns.append(ret)

    anomalies = []
    window = 60
    for i in range(window + 1, len(bars)):
        ret = returns[i - 1]
        prior_returns = returns[i - 1 - window : i - 1]
        prior_volumes = [b["volume"] for b in bars[i - window : i]]
        mean_r = sum(prior_returns) / len(prior_returns)
        var_r = sum((x - mean_r) ** 2 for x in prior_returns) / len(prior_returns)
        std_r = math.sqrt(var_r) or 1e-9
        mean_v = sum(prior_volumes) / len(prior_volumes)
        var_v = sum((x - mean_v) ** 2 for x in prior_volumes) / len(prior_volumes)
        std_v = math.sqrt(var_v) or 1e-9

        r_z = abs(ret - mean_r) / std_r
        v_z = abs(bars[i]["volume"] - mean_v) / std_v
        if r_z >= 3 or v_z >= 3:
            anomaly_type = "price+volume" if (r_z >= 3 and v_z >= 3) else ("price" if r_z >= 3 else "volume")
            anomalies.append(
                {
                    "symbol": symbol,
                    "minute": bars[i]["minute"],
                    "close": bars[i]["close"],
                    "volume": bars[i]["volume"],
                    "trade_count": bars[i]["trade_count"],
                    "minute_return": ret,
                    "return_zscore": r_z,
                    "volume_zscore": v_z,
                    "anomaly_type": anomaly_type,
                }
            )
    return anomalies


def gen_equity_daily(symbol: str, start_price: float, days: int = 120) -> list[dict]:
    today = datetime.now(tz=UTC).date()
    closes: list[float] = []
    rows = []
    price = start_price
    for i in range(days, 0, -1):
        d = today - timedelta(days=i)
        if d.weekday() >= 5:  # skip weekends
            continue
        drift = price * random.gauss(0.0003, 0.014)
        open_p = price
        close_p = max(0.5, price + drift)
        high_p = max(open_p, close_p) * (1 + abs(random.gauss(0, 0.004)))
        low_p = min(open_p, close_p) * (1 - abs(random.gauss(0, 0.004)))
        volume = int(abs(random.gauss(1_200_000, 300_000)))
        closes.append(close_p)
        sma_20 = sum(closes[-20:]) / len(closes[-20:])
        sma_50 = sum(closes[-50:]) / len(closes[-50:])
        daily_return = (close_p / closes[-2] - 1) if len(closes) > 1 else None
        rows.append(
            {
                "symbol": symbol,
                "trade_date": d.isoformat(),
                "open": open_p, "high": high_p, "low": low_p, "close": close_p,
                "volume": volume,
                "daily_return": daily_return,
                "sma_20": sma_20,
                "sma_50": sma_50,
            }
        )
        price = close_p
    return rows


def main() -> None:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    schema(conn)

    for symbol, start_price in SYMBOLS.items():
        bars = gen_minute_bars(symbol, start_price)
        trades = bars_to_trades(symbol, bars)
        anomalies = compute_anomalies(symbol, bars)

        conn.executemany(
            "INSERT INTO gold_fct_ohlcv_1m VALUES (:symbol,:minute,:open,:high,:low,:close,:volume,:notional_volume,:trade_count)",
            bars,
        )
        conn.executemany(
            "INSERT INTO bronze_trades VALUES (:symbol,:trade_id,:price,:quantity,:trade_time,:is_buyer_maker,:ingested_at)",
            trades,
        )
        conn.executemany(
            "INSERT INTO gold_fct_anomalies VALUES (:symbol,:minute,:close,:volume,:trade_count,:minute_return,:return_zscore,:volume_zscore,:anomaly_type)",
            anomalies,
        )
        print(f"{symbol}: {len(bars)} bars, {len(trades)} trades, {len(anomalies)} anomalies")

    for symbol, start_price in EQUITY_SYMBOLS.items():
        rows = gen_equity_daily(symbol, start_price)
        conn.executemany(
            "INSERT INTO bronze_equity_prices (symbol,trade_date,open,high,low,close,volume) "
            "VALUES (:symbol,:trade_date,:open,:high,:low,:close,:volume)",
            rows,
        )
        conn.executemany(
            "INSERT INTO gold_fct_daily_equity VALUES (:symbol,:trade_date,:open,:high,:low,:close,:volume,:daily_return,:sma_20,:sma_50)",
            rows,
        )
        print(f"{symbol}: {len(rows)} daily bars")

    # A couple of sample dead-letter rows so the DLQ KPI isn't always zero.
    conn.executemany(
        "INSERT INTO bronze_dead_letters (topic, raw_payload, error, failed_at) VALUES (?,?,?,?)",
        [
            ("market.trades.raw", '{"e":"trade","s":"BTCUSDT"', "MalformedMessageError: invalid JSON", datetime.now(tz=UTC).isoformat()),
        ],
    )

    conn.commit()
    conn.close()
    print(f"\nDemo database written to {DB_PATH}")


if __name__ == "__main__":
    main()
