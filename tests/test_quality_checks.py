"""Unit tests for the data-quality rules (pure-pandas implementation)."""

import pandas as pd

from quality.checks import run_checks


def make_valid_batch() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": ["SAP.DE", "SAP.DE"],
            "trade_date": ["2026-06-11", "2026-06-12"],
            "open": [210.0, 212.0],
            "high": [215.0, 214.0],
            "low": [208.0, 210.5],
            "close": [212.0, 211.0],
            "volume": [1_000_000, 900_000],
        }
    )


def test_valid_batch_passes():
    result = run_checks(make_valid_batch())
    assert result.passed
    assert result.failures == []


def test_empty_batch_fails():
    assert not run_checks(make_valid_batch().iloc[0:0]).passed


def test_missing_column_fails():
    df = make_valid_batch().drop(columns=["close"])
    result = run_checks(df)
    assert not result.passed
    assert "missing columns" in result.failures[0]


def test_negative_price_fails():
    df = make_valid_batch()
    df.loc[0, "close"] = -5.0
    assert not run_checks(df).passed


def test_high_lower_than_close_fails():
    df = make_valid_batch()
    df.loc[0, "high"] = 100.0  # below open/close
    result = run_checks(df)
    assert not result.passed
    assert any("high" in f for f in result.failures)


def test_duplicate_key_fails():
    df = pd.concat([make_valid_batch()] * 2, ignore_index=True)
    result = run_checks(df)
    assert not result.passed
    assert any("duplicate" in f for f in result.failures)


def test_all_failures_collected_not_just_first():
    df = make_valid_batch()
    df.loc[0, "close"] = -5.0
    df.loc[1, "volume"] = -10
    result = run_checks(df)
    assert len(result.failures) >= 2
