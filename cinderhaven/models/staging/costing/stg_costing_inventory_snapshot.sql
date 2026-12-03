with source as (
    select * from {{ source('costing', 'fct_inventory_snapshot') }}
)

select
    snapshot_date,
    sku,
    units_on_hand,
    units_in_transit,
    standard_cost_at_snapshot,
    actual_cost_at_snapshot,
    demand_rate_units_per_day,
    value_at_standard,
    value_at_actual,
    days_of_supply,
    is_stockout
from source
