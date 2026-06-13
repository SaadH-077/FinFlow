"""Data-quality rules for equity price batches.

Pure pandas implementations (unit-testable anywhere) of the same rules the
Great Expectations gate (ge_gate.py) enforces inside Airflow. The pipeline
contract: the gate runs BEFORE load — a failed check stops the pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

REQUIRED_COLUMNS = ["symbol", "trade_date", "open", "high", "low", "close", "volume"]


@dataclass
class QualityResult:
    passed: bool
    failures: list[str] = field(default_factory=list)

    def add_failure(self, message: str) -> None:
        self.passed = False
        self.failures.append(message)


def run_checks(df: pd.DataFrame) -> QualityResult:
    """Run every rule; collect all failures rather than stopping at the first."""
    result = QualityResult(passed=True)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        result.add_failure(f"missing columns: {missing}")
        return result  # remaining checks are meaningless without the schema

    if df.empty:
        result.add_failure("batch is empty")
        return result

    if df["close"].isna().any():
        result.add_failure(f"{int(df['close'].isna().sum())} null close prices")

    if (df["close"] <= 0).any():
        result.add_failure(f"{int((df['close'] <= 0).sum())} non-positive close prices")

    if (df["volume"] < 0).any():
        result.add_failure(f"{int((df['volume'] < 0).sum())} negative volumes")

    # OHLC sanity: high must bound the bar, low must floor it.
    bad_high = (df["high"] < df[["open", "close", "low"]].max(axis=1)).sum()
    if bad_high:
        result.add_failure(f"{int(bad_high)} rows where high < max(open, close, low)")
    bad_low = (df["low"] > df[["open", "close", "high"]].min(axis=1)).sum()
    if bad_low:
        result.add_failure(f"{int(bad_low)} rows where low > min(open, close, high)")

    dupes = df.duplicated(subset=["symbol", "trade_date"]).sum()
    if dupes:
        result.add_failure(f"{int(dupes)} duplicate (symbol, trade_date) rows")

    return result
