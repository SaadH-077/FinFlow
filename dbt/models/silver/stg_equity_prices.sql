-- Cleaned, typed daily equity bars.

with source as (
    select * from {{ source('bronze', 'equity_prices') }}
)

select
    symbol,
    trade_date,
    open::numeric   as open,
    high::numeric   as high,
    low::numeric    as low,
    close::numeric  as close,
    volume,
    source          as data_source,
    ingested_at
from source
where close is not null
  and close > 0
