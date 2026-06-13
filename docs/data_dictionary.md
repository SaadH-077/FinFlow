# FinFlow Data Dictionary

## bronze.trades — raw real-time crypto trades
| Column | Type | Description |
|---|---|---|
| symbol | text | Trading pair, uppercase (e.g. BTCUSDT) |
| trade_id | bigint | Exchange-assigned trade id; PK with symbol |
| price | numeric | Execution price |
| quantity | numeric | Base-asset quantity |
| trade_time | timestamptz | Exchange trade timestamp (ms precision) |
| is_buyer_maker | boolean | True if the buyer was the passive (maker) side |
| ingested_at | timestamptz | Warehouse landing time |

## bronze.equity_prices — daily equity OHLCV
| Column | Type | Description |
|---|---|---|
| symbol | text | Yahoo Finance ticker (e.g. SAP.DE); PK with trade_date |
| trade_date | date | Trading day |
| open/high/low/close | numeric | Daily bar (auto-adjusted) |
| volume | bigint | Shares traded |
| source | text | Always `yfinance` |
| ingested_at | timestamptz | Warehouse landing time |

## bronze.dead_letters — DLQ audit
| Column | Type | Description |
|---|---|---|
| id | bigserial | Surrogate key |
| topic | text | Source topic of the failed message |
| raw_payload | text | Original message (truncated to 10k chars) |
| error | text | `ErrorType: message` |
| failed_at | timestamptz | Routing time |

## silver.stg_trades — cleaned trades (view)
Adds `notional_value = price × quantity`; deduplicated; positive price/quantity only.

## silver.stg_equity_prices — cleaned equity bars (view)
Typed; rows without a positive close removed; `data_source` column.

## gold.fct_ohlcv_1m — 1-minute candles (incremental table)
| Column | Type | Description |
|---|---|---|
| symbol | text | Trading pair |
| minute | timestamptz | Bar start (minute truncation) |
| open/high/low/close | numeric | First/max/min/last trade price in the minute |
| volume | numeric | Total base-asset quantity |
| notional_volume | numeric | Total quote value traded |
| trade_count | bigint | Trades in the bar |

## gold.fct_daily_equity — daily equity mart
| Column | Type | Description |
|---|---|---|
| daily_return | numeric | close / previous close − 1 |
| sma_20 / sma_50 | numeric | 20/50-day simple moving averages |
| volatility_20d | numeric | Std-dev of daily returns over 20 days |
| (plus OHLCV columns) | | |

## gold.fct_anomalies — statistical anomalies
| Column | Type | Description |
|---|---|---|
| minute_return | numeric | 1-minute return |
| return_zscore | numeric | \|return − trailing 60m mean\| / trailing 60m σ |
| volume_zscore | numeric | Same for volume |
| anomaly_type | text | `price`, `volume`, or `price+volume` (z ≥ 3) |

## gold.spark_trade_daily — PySpark daily aggregates
| Column | Type | Description |
|---|---|---|
| trade_day | date | Aggregation day |
| trade_count | bigint | Trades |
| low / high | numeric | Daily price extremes |
| total_volume | numeric | Base-asset volume |
| notional_volume | numeric | Quote-value volume |
| vwap | numeric | Volume-weighted average price |
| sell_pressure_ratio | numeric | Share of trades where buyer was maker |
