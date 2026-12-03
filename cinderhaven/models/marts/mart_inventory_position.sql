-- Grain: one row per SKU per snapshot date (weekly). is_stockout is the
-- manufacturer's: no units on hand at the brand, not an empty shelf.

select
    i.snapshot_date,
    i.sku,
    p.product_name,
    p.product_line,
    i.units_on_hand,
    i.units_in_transit,
    i.demand_rate_units_per_day,
    i.days_of_supply,
    i.standard_cost_at_snapshot,
    i.actual_cost_at_snapshot,
    i.value_at_standard,
    i.value_at_actual,
    i.is_stockout
from {{ ref('stg_costing_inventory_snapshot') }} i
left join {{ ref('stg_product_master') }} p on i.sku = p.sku
