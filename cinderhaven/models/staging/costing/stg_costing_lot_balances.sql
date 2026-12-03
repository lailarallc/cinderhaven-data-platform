with source as (
    select * from {{ source('costing', 'fct_lot_balances') }}
)

select
    snapshot_date,
    lot_code,
    sku,
    units_remaining
from source
