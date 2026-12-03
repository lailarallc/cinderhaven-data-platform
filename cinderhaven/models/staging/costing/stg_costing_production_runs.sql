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
    run_reason
from source
