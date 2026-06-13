-- Statistical anomaly detection over 1-minute crypto bars.
-- Flags minutes where price return or volume deviates > 3 sigma from the
-- trailing 60-minute window. Feeds the dashboard anomaly feed and the
-- optional LLM explainer.

with bars as (
    select * from {{ ref('fct_ohlcv_1m') }}
),

stats as (
    select
        symbol,
        minute,
        close,
        volume,
        trade_count,
        close / nullif(lag(close) over w, 0) - 1 as minute_return,
        avg(volume)         over (w rows between 60 preceding and 1 preceding) as avg_volume_60m,
        stddev_samp(volume) over (w rows between 60 preceding and 1 preceding) as std_volume_60m,
        avg(close / nullif(lag(close) over w, 0) - 1)
            over (w rows between 60 preceding and 1 preceding)                 as avg_return_60m,
        stddev_samp(close / nullif(lag(close) over w, 0) - 1)
            over (w rows between 60 preceding and 1 preceding)                 as std_return_60m
    from bars
    window w as (partition by symbol order by minute)
),

scored as (
    select
        *,
        abs(minute_return - avg_return_60m) / nullif(std_return_60m, 0) as return_zscore,
        abs(volume - avg_volume_60m) / nullif(std_volume_60m, 0)        as volume_zscore
    from stats
)

select
    symbol,
    minute,
    close,
    volume,
    trade_count,
    minute_return,
    return_zscore,
    volume_zscore,
    case
        when return_zscore >= 3 and volume_zscore >= 3 then 'price+volume'
        when return_zscore >= 3 then 'price'
        else 'volume'
    end as anomaly_type
from scored
where return_zscore >= 3 or volume_zscore >= 3
