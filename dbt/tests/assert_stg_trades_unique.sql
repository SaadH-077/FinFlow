-- Composite-key uniqueness for stg_trades (singular test; passes when 0 rows).
select symbol, trade_id, count(*) as n
from {{ ref('stg_trades') }}
group by symbol, trade_id
having count(*) > 1
