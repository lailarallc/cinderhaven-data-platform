with source as (
    select * from {{ source('costing', 'fct_production_runs') }}
)

select
    run_id,
    sku,
    supplier_id,
    scheduled_date,
    completed_date,
    units_produced,
    lot_cost,
    run_reason
from source
