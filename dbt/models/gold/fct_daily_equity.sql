-- Daily equity mart: returns, moving averages, volatility.

with prices as (
    select * from {{ ref('stg_equity_prices') }}
),

enriched as (
    select
        symbol,
        trade_date,
        open,
        high,
        low,
        close,
        volume,
        close / nullif(lag(close) over w, 0) - 1                       as daily_return,
        avg(close) over (w rows between 19 preceding and current row)  as sma_20,
        avg(close) over (w rows between 49 preceding and current row)  as sma_50,
        stddev_samp(close / nullif(lag(close) over w, 0) - 1)
            over (w rows between 19 preceding and current row)         as volatility_20d
    from prices
    window w as (partition by symbol order by trade_date)
)

select * from enriched
