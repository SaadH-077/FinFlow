"""Natural language → SQL over the gold layer, with a strict safety guard.

The LLM only ever generates SQL; execution is gated by validate_sql(), which
enforces read-only single-statement SELECTs against an allowlist of gold/silver
tables. The guard is pure and unit-tested — never bypass it.
"""

from __future__ import annotations

import re

from llm import groq_client

ALLOWED_TABLES = {
    "gold.fct_ohlcv_1m",
    "gold.fct_daily_equity",
    "gold.fct_anomalies",
    "gold.spark_trade_daily",
    "silver.stg_trades",
    "silver.stg_equity_prices",
}

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|call|do|vacuum|merge)\b",
    re.IGNORECASE,
)

SCHEMA_CONTEXT = """
Available tables (PostgreSQL):
- gold.fct_ohlcv_1m(symbol, minute, open, high, low, close, volume, notional_volume, trade_count)
- gold.fct_daily_equity(symbol, trade_date, open, high, low, close, volume, daily_return, sma_20, sma_50, volatility_20d)
- gold.fct_anomalies(symbol, minute, close, volume, trade_count, minute_return, return_zscore, volume_zscore, anomaly_type)
- gold.spark_trade_daily(symbol, trade_day, trade_count, low, high, total_volume, notional_volume, vwap, sell_pressure_ratio)
- silver.stg_trades(symbol, trade_id, price, quantity, notional_value, trade_time, is_buyer_maker)
- silver.stg_equity_prices(symbol, trade_date, open, high, low, close, volume)
"""

SYSTEM_PROMPT = (
    "You translate analyst questions into a single PostgreSQL SELECT statement. "
    "Rules: output ONLY the SQL, no markdown fences, no commentary. Use only the "
    "tables provided. Always include a LIMIT of at most 100."
    + SCHEMA_CONTEXT
)


class UnsafeSQLError(ValueError):
    """Raised when generated SQL fails the read-only guard."""


def validate_sql(sql: str) -> str:
    """Return cleaned SQL or raise UnsafeSQLError. SELECT-only, one statement,
    allowlisted tables only."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeSQLError("empty statement")
    if ";" in cleaned:
        raise UnsafeSQLError("multiple statements are not allowed")
    first_word = cleaned.split(None, 1)[0].lower()
    if first_word not in ("select", "with"):
        raise UnsafeSQLError(f"only SELECT queries are allowed, got '{first_word}'")
    if FORBIDDEN_KEYWORDS.search(cleaned):
        raise UnsafeSQLError("statement contains a forbidden keyword")
    referenced = {
        m.group(1).lower()
        for m in re.finditer(r"\b(?:from|join)\s+([a-z_][\w.]*)", cleaned, re.IGNORECASE)
    }
    # CTE names are fine; anything schema-qualified must be allowlisted.
    qualified = {t for t in referenced if "." in t}
    illegal = qualified - ALLOWED_TABLES
    if illegal:
        raise UnsafeSQLError(f"tables not allowed: {sorted(illegal)}")
    if not qualified:
        raise UnsafeSQLError("query must reference at least one allowlisted table")
    return cleaned


def question_to_sql(question: str) -> str:
    """Generate and validate SQL for a natural-language question."""
    raw = groq_client.chat(SYSTEM_PROMPT, question, temperature=0.0)
    # Strip accidental markdown fences despite the prompt.
    raw = re.sub(r"^```(?:sql)?\s*|\s*```$", "", raw.strip())
    return validate_sql(raw)
