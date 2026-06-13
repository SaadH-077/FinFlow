-- Cleaned, typed, deduplicated crypto trades.
-- Bronze PK already prevents duplicates, but row_number() documents the
-- dedupe contract and protects against PK changes upstream.

with source as (
    select * from {{ source('bronze', 'trades') }}
),

deduped as (
    select
        *,
        row_number() over (
            partition by symbol, trade_id
            order by ingested_at desc
        ) as rn
    from source
)

select
    symbol,
    trade_id,
    price::numeric        as price,
    quantity::numeric     as quantity,
    price * quantity      as notional_value,
    trade_time,
    is_buyer_maker,
    ingested_at
from deduped
where rn = 1
  and price > 0
  and quantity > 0
