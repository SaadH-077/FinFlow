"""Great Expectations quality gate (GX 1.x fluent API).

Wraps the equity-price expectations in an ephemeral GX context so the gate
needs no on-disk GE project. Falls back to the pure-pandas rules in
quality/checks.py if great_expectations is not installed (e.g. slim CI),
so the gate itself is never silently skipped.
"""

from __future__ import annotations

import logging

import pandas as pd

from quality.checks import QualityResult, run_checks

log = logging.getLogger("finflow.quality")


def _run_ge_suite(df: pd.DataFrame) -> QualityResult:
    import great_expectations as gx

    context = gx.get_context(mode="ephemeral")
    datasource = context.data_sources.add_pandas("finflow_batch")
    asset = datasource.add_dataframe_asset("equity_prices")
    batch_def = asset.add_batch_definition_whole_dataframe("equity_prices_batch")
    batch = batch_def.get_batch(batch_parameters={"dataframe": df})

    suite = gx.ExpectationSuite(name="equity_prices_suite")
    for column in ("symbol", "trade_date", "close"):
        suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column=column))
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(column="close", min_value=0, strict_min=True)
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(column="volume", min_value=0)
    )
    suite.add_expectation(
        gx.expectations.ExpectCompoundColumnsToBeUnique(column_list=["symbol", "trade_date"])
    )

    validation = batch.validate(suite)
    result = QualityResult(passed=bool(validation.success))
    if not validation.success:
        for res in validation.results:
            if not res.success:
                result.failures.append(str(res.expectation_config))
    return result


def run_quality_gate(df: pd.DataFrame) -> QualityResult:
    """Validate a batch. Raises nothing; callers decide how to fail the pipeline."""
    try:
        ge_result = _run_ge_suite(df)
    except ImportError:
        log.warning("great_expectations not installed; using pure-pandas checks")
        return run_checks(df)
    except Exception:
        # GE API churn must never let bad data through: fall back to strict checks.
        log.exception("GE gate errored; falling back to pure-pandas checks")
        return run_checks(df)

    # GE covers nulls/ranges/uniqueness; the pandas rules add OHLC bar sanity.
    pandas_result = run_checks(df)
    return QualityResult(
        passed=ge_result.passed and pandas_result.passed,
        failures=ge_result.failures + pandas_result.failures,
    )
