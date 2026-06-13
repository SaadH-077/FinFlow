"""Unit tests for yfinance batch normalization (no network needed)."""

import pandas as pd

from ingestion.batch.yfinance_extractor import EXPECTED_COLUMNS, normalize_prices


def make_yf_frame() -> pd.DataFrame:
    idx = pd.DatetimeIndex(["2026-06-10", "2026-06-11", "2026-06-12"], name="Date")
    return pd.DataFrame(
        {
            "Open": [210.0, 211.0, None],
            "High": [215.0, 214.0, 213.0],
            "Low": [208.0, 209.0, 207.0],
            "Close": [212.0, 213.5, None],  # last row: no close → dropped
            "Volume": [1_000_000, None, 800_000],
        },
        index=idx,
    )


def test_normalizes_to_expected_schema():
    out = normalize_prices(make_yf_frame(), "SAP.DE")
    assert list(out.columns) == EXPECTED_COLUMNS
    assert (out["symbol"] == "SAP.DE").all()


def test_drops_rows_without_close():
    out = normalize_prices(make_yf_frame(), "SAP.DE")
    assert len(out) == 2


def test_null_volume_becomes_zero_int():
    out = normalize_prices(make_yf_frame(), "SAP.DE")
    assert out["volume"].dtype == "int64"
    assert out.loc[out["trade_date"].astype(str) == "2026-06-11", "volume"].iloc[0] == 0


def test_empty_input_returns_empty_with_schema():
    out = normalize_prices(pd.DataFrame(), "SAP.DE")
    assert out.empty
    assert list(out.columns) == EXPECTED_COLUMNS
