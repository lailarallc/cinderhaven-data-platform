with source as (
    select * from {{ source('costing', 'fct_product_costs') }}
)

select
    sku,
    cost_period,
    units_basis,
    standard_cost_per_unit,
    ingredient_cost_per_unit,
    packaging_cost_per_unit,
    conversion_cost_per_unit,
    freight_in_cost_per_unit,
    overhead_per_unit,
    manufactured_cost_per_unit,
    loaded_cost_at_standard,
    fully_loaded_cost_per_unit,
    purchase_price_variance,
    freight_class,
    density_lb_per_cuft,
    dims_complete,
    freight_penalty_per_unit
from source
