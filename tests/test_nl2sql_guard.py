"""Unit tests for the NL→SQL safety guard. The guard is the only thing
standing between LLM output and the warehouse — it must be strict."""

import pytest

from llm.nl2sql import UnsafeSQLError, validate_sql


def test_allows_simple_select():
    sql = "SELECT symbol, count(*) FROM gold.fct_anomalies GROUP BY symbol LIMIT 10"
    assert validate_sql(sql) == sql


def test_allows_cte():
    sql = (
        "WITH recent AS (SELECT * FROM gold.fct_ohlcv_1m LIMIT 100) "
        "SELECT symbol, max(close) FROM recent GROUP BY symbol"
    )
    assert validate_sql(sql)


def test_strips_trailing_semicolon():
    assert validate_sql("SELECT * FROM gold.fct_anomalies LIMIT 5;").endswith("LIMIT 5")


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM gold.fct_anomalies",
        "DROP TABLE bronze.trades",
        "INSERT INTO gold.fct_anomalies VALUES (1)",
        "UPDATE gold.fct_anomalies SET close = 0",
        "SELECT * FROM gold.fct_anomalies; DROP TABLE bronze.trades",
        "TRUNCATE bronze.trades",
    ],
)
def test_blocks_writes_and_ddl(sql):
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


def test_blocks_non_allowlisted_tables():
    with pytest.raises(UnsafeSQLError):
        validate_sql("SELECT * FROM pg_catalog.pg_tables LIMIT 5")
    with pytest.raises(UnsafeSQLError):
        validate_sql("SELECT * FROM bronze.dead_letters LIMIT 5")


def test_blocks_empty_and_garbage():
    with pytest.raises(UnsafeSQLError):
        validate_sql("")
    with pytest.raises(UnsafeSQLError):
        validate_sql("EXPLAIN ANALYZE SELECT 1")


def test_requires_allowlisted_table_reference():
    with pytest.raises(UnsafeSQLError):
        validate_sql("SELECT 1")
