"""FinFlow daily batch pipeline.

extract (yfinance) → quality gate (Great Expectations, BEFORE load)
→ load (idempotent upsert) → dbt build (transform + test)

A failed quality gate raises and stops the run — bad data never reaches
the warehouse or dbt. All tasks are idempotent and safe to re-run/backfill.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd

from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator

DEFAULT_ARGS = {
    "owner": "finflow",
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

XCOM_PARQUET = "/tmp/finflow_equity_batch.parquet"


@dag(
    dag_id="finflow_batch",
    description="Daily equity OHLCV: extract → quality gate → load → dbt build",
    schedule="0 6 * * 1-5",  # 06:00 UTC on trading days
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["finflow", "batch"],
)
def finflow_batch() -> None:
    @task
    def extract() -> str:
        from ingestion.batch.yfinance_extractor import extract_all

        df = extract_all(lookback_days=7)
        df.to_parquet(XCOM_PARQUET, index=False)
        return XCOM_PARQUET

    @task
    def quality_gate(parquet_path: str) -> str:
        from quality.ge_gate import run_quality_gate

        df = pd.read_parquet(parquet_path)
        result = run_quality_gate(df)
        if not result.passed:
            # Hard stop: bad data must not reach the warehouse.
            raise ValueError(f"quality gate FAILED: {result.failures}")
        return parquet_path

    @task
    def load(parquet_path: str) -> int:
        from ingestion.batch.yfinance_extractor import load_to_postgres

        return load_to_postgres(pd.read_parquet(parquet_path))

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            "cd /opt/finflow/dbt && dbt build --profiles-dir /opt/finflow/dbt"
        ),
    )

    dbt_build << load(quality_gate(extract()))


finflow_batch()
