{{ config(tags=['costing']) }}

-- SKUs whose all-time margin at wholesale, after fully loaded cost from
-- mart_product_costs, falls outside the plausible band. A cost model needs a
-- band test (DECISIONS 2026-09-28); the band is
-- assert_sku_loaded_margin_in_band's, not a new one. Same formula as
-- canonical_gather.sql's margin.sku_loaded_min_pct / max_pct.

with by_sku as (
    select
        c.sku,
        1 - sum(c.units_basis * c.fully_loaded_cost_per_unit)
            / nullif(sum(c.units_basis) * max(d.wholesale_price), 0) as loaded_margin
    from {{ ref('mart_product_costs') }} c
    inner join {{ ref('dim_products') }} d on c.sku = d.sku
    group by c.sku
)

select sku, loaded_margin
from by_sku
where loaded_margin is not null
  and (loaded_margin < -0.50 or loaded_margin > 0.90)
