with source as (
    select * from {{ source('costing', 'dim_inventory_lots') }}
)

select
    lot_code,
    sku,
    run_id,
    produced_date,
    expiry_date,
    units_produced
from source
