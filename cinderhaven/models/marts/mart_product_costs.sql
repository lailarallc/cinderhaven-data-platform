-- Grain: one row per SKU per month. Every cost is per unit; purchase_price_variance
-- is the month's total, as costing stores it.

select
    c.sku,
    p.product_name,
    p.product_line,
    c.cost_period,
    c.units_basis,
    c.standard_cost_per_unit,
    c.ingredient_cost_per_unit,
    c.packaging_cost_per_unit,
    c.conversion_cost_per_unit,
    c.manufactured_cost_per_unit,
    c.freight_in_cost_per_unit,
    c.overhead_per_unit,
    c.loaded_cost_at_standard,
    c.fully_loaded_cost_per_unit,
    c.purchase_price_variance
from {{ ref('stg_costing_product_costs') }} c
left join {{ ref('stg_product_master') }} p on c.sku = p.sku
