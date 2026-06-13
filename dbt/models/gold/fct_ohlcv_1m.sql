-- 1-minute OHLCV candles aggregated from raw trades.
-- Incremental: only (re)builds recent minutes, so it stays fast as
-- bronze.trades grows.

{{ config(
    materialized='incremental',
    unique_key=['symbol', 'minute'],
    incremental_strategy='delete+insert'
) }}

with trades as (
    select * from {{ ref('stg_trades') }}
    {% if is_incremental() %}
    where trade_time >= (select coalesce(max(minute), '1970-01-01'::timestamptz) - interval '5 minutes' from {{ this }})
    {% endif %}
),

bars as (
    select
        symbol,
        date_trunc('minute', trade_time) as minute,
        (array_agg(price order by trade_time asc))[1]  as open,
        max(price)                                      as high,
        min(price)                                      as low,
        (array_agg(price order by trade_time desc))[1] as close,
        sum(quantity)                                   as volume,
        sum(notional_value)                             as notional_volume,
        count(*)                                        as trade_count
    from trades
    group by 1, 2
)

select * from bars
