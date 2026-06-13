"""PySpark daily aggregation: bronze.trades → gold.spark_trade_daily.

Demonstrates Spark batch processing against the warehouse via JDBC.
Run inside the spark service:

    docker compose exec spark spark-submit \
        --packages org.postgresql:postgresql:42.7.4 \
        /opt/spark-jobs/daily_agg.py
"""

from __future__ import annotations

import os

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F


def jdbc_options() -> dict[str, str]:
    host = os.environ.get("POSTGRES_HOST", "postgres")
    port = os.environ.get("POSTGRES_PORT", "5432")
    db = os.environ.get("POSTGRES_DB", "finflow")
    return {
        "url": f"jdbc:postgresql://{host}:{port}/{db}",
        "user": os.environ.get("POSTGRES_USER", "finflow"),
        "password": os.environ.get("POSTGRES_PASSWORD", "finflow_local_dev"),
        "driver": "org.postgresql.Driver",
    }


def aggregate_daily(trades: DataFrame) -> DataFrame:
    """Per-symbol, per-day trade statistics with VWAP."""
    return (
        trades
        .withColumn("trade_day", F.to_date("trade_time"))
        .groupBy("symbol", "trade_day")
        .agg(
            F.count("*").alias("trade_count"),
            F.min("price").alias("low"),
            F.max("price").alias("high"),
            F.sum("quantity").alias("total_volume"),
            F.sum(F.col("price") * F.col("quantity")).alias("notional_volume"),
            (
                F.sum(F.col("price") * F.col("quantity")) / F.sum("quantity")
            ).alias("vwap"),
            F.avg(F.when(F.col("is_buyer_maker"), 1).otherwise(0)).alias("sell_pressure_ratio"),
        )
    )


def main() -> None:
    spark = SparkSession.builder.appName("finflow-daily-agg").getOrCreate()
    opts = jdbc_options()

    trades = spark.read.format("jdbc").options(**opts, dbtable="bronze.trades").load()
    daily = aggregate_daily(trades)

    # Overwrite is idempotent here: the aggregate is fully derivable from bronze.
    (
        daily.write.format("jdbc")
        .options(**opts, dbtable="gold.spark_trade_daily")
        .mode("overwrite")
        .save()
    )
    print(f"wrote {daily.count()} rows to gold.spark_trade_daily")
    spark.stop()


if __name__ == "__main__":
    main()
