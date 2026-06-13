"""Daily equity OHLCV extraction via yfinance (free, no API key).

Pure transformation logic (normalize_prices) is separated from I/O
(fetch_daily_prices, load_to_postgres) for unit testability.
"""

from __future__ import annotations

import logging
import os
from datetime import date, timedelta

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

log = logging.getLogger("finflow.batch.yfinance")

EXPECTED_COLUMNS = ["symbol", "trade_date", "open", "high", "low", "close", "volume"]

# Idempotent batch load: PK (symbol, trade_date) + DO UPDATE makes
# backfills and DAG re-runs safe (latest extraction wins).
UPSERT_EQUITY_SQL = """
INSERT INTO bronze.equity_prices (symbol, trade_date, open, high, low, close, volume)
VALUES (%(symbol)s, %(trade_date)s, %(open)s, %(high)s, %(low)s, %(close)s, %(volume)s)
ON CONFLICT (symbol, trade_date) DO UPDATE SET
    open = EXCLUDED.open,
    high = EXCLUDED.high,
    low = EXCLUDED.low,
    close = EXCLUDED.close,
    volume = EXCLUDED.volume,
    ingested_at = now()
"""


def get_tickers() -> list[str]:
    raw = os.environ.get("EQUITY_TICKERS", "SAP.DE,SIE.DE,AAPL")
    return [t.strip() for t in raw.split(",") if t.strip()]


def normalize_prices(df: pd.DataFrame, symbol: str) -> pd.DataFrame:
    """Normalize a yfinance history frame to the bronze.equity_prices shape."""
    if df.empty:
        return pd.DataFrame(columns=EXPECTED_COLUMNS)
    out = df.reset_index().rename(
        columns={
            "Date": "trade_date",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    out["symbol"] = symbol
    out["trade_date"] = pd.to_datetime(out["trade_date"]).dt.date
    out = out[EXPECTED_COLUMNS]
    # Drop rows with no close price (suspended trading days etc.)
    out = out.dropna(subset=["close"])
    out["volume"] = out["volume"].fillna(0).astype("int64")
    return out


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=1, max=30), reraise=True)
def fetch_daily_prices(symbol: str, lookback_days: int = 7) -> pd.DataFrame:
    """Fetch recent daily bars for one ticker. Retries with backoff on API flakiness."""
    import yfinance as yf  # imported lazily so unit tests don't need it

    start = date.today() - timedelta(days=lookback_days)
    log.info("fetching %s since %s", symbol, start)
    history = yf.Ticker(symbol).history(start=start.isoformat(), auto_adjust=True)
    return normalize_prices(history, symbol)


def extract_all(lookback_days: int = 7) -> pd.DataFrame:
    """Extract every configured ticker; one ticker failing does not kill the batch."""
    frames: list[pd.DataFrame] = []
    failures: list[str] = []
    for ticker in get_tickers():
        try:
            frames.append(fetch_daily_prices(ticker, lookback_days))
        except Exception:
            log.exception("extraction failed for %s", ticker)
            failures.append(ticker)
    if failures and not frames:
        raise RuntimeError(f"all tickers failed: {failures}")
    if failures:
        log.warning("partial extraction; failed tickers: %s", failures)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=EXPECTED_COLUMNS)


def load_to_postgres(df: pd.DataFrame) -> int:
    """Upsert the validated frame into bronze.equity_prices. Returns row count."""
    import psycopg2

    if df.empty:
        log.warning("nothing to load")
        return 0
    conn = psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "finflow"),
        user=os.environ.get("POSTGRES_USER", "finflow"),
        password=os.environ.get("POSTGRES_PASSWORD", "finflow_local_dev"),
    )
    try:
        with conn, conn.cursor() as cur:
            for record in df.to_dict(orient="records"):
                cur.execute(UPSERT_EQUITY_SQL, record)
    finally:
        conn.close()
    log.info("loaded %d rows into bronze.equity_prices", len(df))
    return len(df)
