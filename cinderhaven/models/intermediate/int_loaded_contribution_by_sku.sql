-- Grain: one row per SKU (retailer channel only, 2024-2027 window)
-- Full loaded contribution = gross_revenue minus COGS, trade spend,
-- chargebacks, and prorated deductions.
-- gross_revenue is what shipped and was invoiced (int_invoiced_lines; A1.01, owner 2026-12-21), and COGS is
-- units_invoiced * cogs_per_unit, on the same units. total_cases_ordered stays what was ordered.

with order_lines as (
    select
        ol.order_id,
        ol.sku,
        ol.units_ordered,
        coalesce(i.units_invoiced, 0) as units_invoiced,
        coalesce(i.invoiced_value, 0) as invoiced_value
    from {{ ref('stg_retailer_order_lines') }} ol
    left join {{ ref('int_invoiced_lines') }} i
        on i.channel_type = 'retailer' and ol.order_id = i.order_id and ol.sku = i.sku
),

product_master as (
    select sku, product_line
    from {{ ref('stg_product_master') }}
),

sku_costs as (
    select sku, cogs_per_unit
    from {{ ref('stg_sku_costs') }}
),

-- Actual promo events are the authoritative trade spend source
trade_spend as (
    select
        sku,
        sum(promo_cost) as total_promo_cost
    from {{ ref('stg_promotions') }}
    group by sku
),

chargebacks as (
    select
        sku,
        sum(chargeback_amount) as total_chargebacks
    from {{ ref('stg_retailer_chargebacks') }}
    group by sku
),

-- Prorate order-level deductions to SKUs by each SKU's share of the order's invoiced value. A trade claim is a part of trade, so it is
-- left out once such claims are written (owner queue 20261223-2020, ruled by the reviewer)
order_revenue_shares as (
    select
        order_id,
        sku,
        invoiced_value,
        sum(invoiced_value) over (partition by order_id) as order_total
    from order_lines
),

allocated_deductions as (
    select
        r.sku,
        sum(
            d.deduction_amount
            * (r.invoiced_value / nullif(r.order_total, 0))
        ) as total_allocated_deductions
    from order_revenue_shares r
    inner join {{ ref('stg_retailer_deductions') }} d on r.order_id = d.order_id{% if var('trade_claims_on') %} and d.deduction_type <> 'promo_billback'{% endif %}
    group by r.sku
),

revenue_by_sku as (
    select
        sku,
        -- holds units, not cases (the column name is historical)
        sum(units_ordered)                               as total_cases_ordered,
        sum(units_invoiced)                              as units_invoiced,
        sum(invoiced_value)                              as gross_revenue
    from order_lines
    group by sku
)

select
    r.sku,
    pm.product_line,
    r.total_cases_ordered,
    r.units_invoiced,
    r.gross_revenue,

    -- COGS: units invoiced × cost per unit
    r.units_invoiced * sc.cogs_per_unit                            as total_cogs,

    -- null when no promotion has a cost: a cost that is missing is never shown as 0
    case when (select count(promo_cost) from {{ ref('stg_promotions') }}) > 0 then coalesce(ts.total_promo_cost, 0) end as trade_spend,
    coalesce(cb.total_chargebacks, 0)                                   as total_chargebacks,
    coalesce(ad.total_allocated_deductions, 0)                          as allocated_deductions,

    -- Loaded contribution
    r.gross_revenue
        - (r.units_invoiced * sc.cogs_per_unit)
        - coalesce(ts.total_promo_cost, 0)
        - coalesce(cb.total_chargebacks, 0)
        - coalesce(ad.total_allocated_deductions, 0)                    as loaded_contribution,

    -- Per-unit loaded contribution (per individual unit sold, not per case)
    case
        when r.units_invoiced > 0
        then round((
            r.gross_revenue
                - (r.units_invoiced * sc.cogs_per_unit)
                - coalesce(ts.total_promo_cost, 0)
                - coalesce(cb.total_chargebacks, 0)
                - coalesce(ad.total_allocated_deductions, 0)
        )::numeric / (r.units_invoiced), 4)
        else null
    end                                                                  as loaded_contribution_per_unit,

    -- Margin rate for scoring percentile calibration
    case
        when r.gross_revenue > 0
        then round((
            r.gross_revenue
                - (r.units_invoiced * sc.cogs_per_unit)
                - coalesce(ts.total_promo_cost, 0)
                - coalesce(cb.total_chargebacks, 0)
                - coalesce(ad.total_allocated_deductions, 0)
        )::numeric / r.gross_revenue, 4)
        else null
    end                                                                  as loaded_margin_pct

from revenue_by_sku r
-- left joins: a size with no line or no cost keeps its revenue, and the not_null tests on those columns fail
left join  product_master pm on r.sku = pm.sku
left join  sku_costs sc      on r.sku = sc.sku
left join  trade_spend ts    on r.sku = ts.sku
left join  chargebacks cb    on r.sku = cb.sku
left join  allocated_deductions ad on r.sku = ad.sku
