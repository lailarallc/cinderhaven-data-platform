-- Wholesale gross is what shipped and was invoiced (int_invoiced_lines; A1.01, owner 2026-12-21), and its COGS is on
-- the same units. Small accounts' trade is on that gross too. A size with no cost keeps its revenue here and leaves its
-- channel's COGS null, which the not_null test on total_cogs fails: neither is dropped in silence.
-- Wholesale trade is the rate card as the orders accrued it on what they invoiced (A11.29; owner, 2027-01-01), the basis gross revenue
-- is on. A remittance's trade is the same card, less what is not paid yet. An event's cost and a trade claim are both parts of
-- the card, so neither is added to it, with the claims on or off. A promo billback written while they are off is no part of it: it stays a deduction.
with invoiced as (
    select
        i.channel_type,
        sum(i.invoiced_value) as gross_revenue,
        case when count(*) = count(c.cogs_per_unit)
            then sum(i.units_invoiced * c.cogs_per_unit) end as total_cogs
    from {{ ref('int_invoiced_lines') }} i
    left join {{ ref('stg_sku_costs') }} c on i.sku = c.sku
    group by i.channel_type
),

retailer as (
    select
        'Retailer' as channel,
        (select gross_revenue from invoiced where channel_type = 'retailer') as gross_revenue,
        (select total_cogs from invoiced where channel_type = 'retailer') as total_cogs,
        (select sum(deduction_amount) from {{ ref('int_retailer_payments') }}{% if var('trade_claims_on') %} where deduction_type <> 'promo_billback'{% endif %}) as total_deductions,
        (select sum(coalesce(recovered_amount, 0)) from {{ ref('int_retailer_payments') }}) as total_recovered,
        (select sum(chargeback_amount) from {{ ref('stg_retailer_chargebacks') }}) as total_chargebacks,
        (select sum(trade_allowance) from {{ ref('stg_retailer_orders') }}) as total_trade_spend,
        0::numeric as total_fulfillment,
        0::numeric as total_platform_fees
),

distributor as (
    select
        'Distributor' as channel,
        (select gross_revenue from invoiced where channel_type = 'distributor') as gross_revenue,
        (select total_cogs from invoiced where channel_type = 'distributor') as total_cogs,
        (select sum(deduction_amount) from {{ ref('stg_distributor_deductions') }}{% if var('trade_claims_on') %} where deduction_type <> 'promo_billback'{% endif %}) as total_deductions,
        (select sum(coalesce(recovered_amount, 0)) from {{ ref('stg_distributor_disputes') }}) as total_recovered,
        (select sum(chargeback_amount) from {{ ref('stg_distributor_chargebacks') }}) as total_chargebacks,
        (select sum(trade_allowance) from {{ ref('stg_distributor_orders') }}) as total_trade_spend,
        0::numeric as total_fulfillment,
        0::numeric as total_platform_fees
),

dtc as (
    select
        'DTC' as channel,
        (select sum(total) from {{ ref('stg_shopify_orders') }}) as gross_revenue,
        (select sum(ol.quantity * c.cogs_per_unit)
         from {{ ref('stg_shopify_order_lines') }} ol
         inner join {{ ref('stg_sku_costs') }} c on ol.sku = c.sku
        ) as total_cogs,
        (select sum(refund_amount) from {{ ref('stg_shopify_refunds') }}) as total_deductions,
        0::numeric as total_recovered,
        (select sum(chargeback_amount) from {{ ref('stg_shopify_chargebacks') }}) as total_chargebacks,
        0::numeric as total_trade_spend,
        (select sum(fulfillment_cost) from {{ ref('stg_shopify_orders') }}) as total_fulfillment,
        (select sum(processing_fee + platform_fee) from {{ ref('stg_shopify_transactions') }}) as total_platform_fees
),

small_account as (
    select
        'Small account' as channel,
        (select gross_revenue from invoiced where channel_type = 'small_account') as gross_revenue,
        (select total_cogs from invoiced where channel_type = 'small_account') as total_cogs,
        -- the tier takes no deduction, chargeback or dispute (owner, 2026-12-17)
        0::numeric as total_deductions,
        0::numeric as total_recovered,
        0::numeric as total_chargebacks,
        -- A4.14's brand-wide accrual: no row gives the tier a rate of its own (plan U13), and what its payments took above
        -- their orders' accrual (A4.15; owner queue 20261223-2140, ruled by the reviewer)
        (select 0.14 * gross_revenue from invoiced where channel_type = 'small_account')
            + (select coalesce(sum(trade_allowance - order_trade_allowance), 0) from {{ ref('stg_small_account_remittances') }}) as total_trade_spend,
        0::numeric as total_fulfillment,
        (select sum(fees_amount) from {{ ref('stg_small_account_remittances') }}) as total_platform_fees
),

-- Amazon's seven fee types (A11.22, A11.30, A11.31): returnless refunds are money
-- handed back, advertising is trade, the warehouse's three are fulfillment.
amazon as (
    select
        'Amazon' as channel,
        (select sum(line_total) from {{ ref('stg_amazon_orders') }}) as gross_revenue,
        (select sum(ol.quantity * c.cogs_per_unit)
         from {{ ref('stg_amazon_orders') }} ol
         inner join {{ ref('stg_sku_costs') }} c on ol.sku = c.sku
        ) as total_cogs,
        (select sum(fee_amount) from {{ ref('stg_amazon_fees') }}
         where fee_type = 'returnless_refund') as total_deductions,
        0::numeric as total_recovered,
        0::numeric as total_chargebacks,
        (select sum(fee_amount) from {{ ref('stg_amazon_fees') }}
         where fee_type = 'advertising') as total_trade_spend,
        (select sum(fee_amount) from {{ ref('stg_amazon_fees') }}
         where fee_type in ('fba_fulfillment', 'storage', 'inbound_placement')) as total_fulfillment,
        (select sum(fee_amount) from {{ ref('stg_amazon_fees') }}
         where fee_type in ('referral', 'selling_plan')) as total_platform_fees
),

channels as (
    select * from retailer
    union all
    select * from distributor
    union all
    select * from dtc
    union all
    select * from small_account
    union all
    select * from amazon
),

totals as (
    select sum(gross_revenue) as total_gross_revenue from channels
)

select
    c.channel,
    c.gross_revenue,
    c.total_cogs,
    c.gross_revenue - c.total_cogs as gross_margin,
    c.total_deductions,
    c.total_recovered,
    c.total_chargebacks,
    c.total_trade_spend,
    c.total_fulfillment,
    c.total_platform_fees,
    c.gross_revenue
        - coalesce(c.total_deductions, 0)
        + coalesce(c.total_recovered, 0)
        - coalesce(c.total_chargebacks, 0) as net_revenue,
    c.gross_revenue
        - c.total_cogs
        - coalesce(c.total_deductions, 0)
        + coalesce(c.total_recovered, 0)
        - coalesce(c.total_chargebacks, 0)
        - coalesce(c.total_trade_spend, 0)
        - coalesce(c.total_fulfillment, 0)
        - coalesce(c.total_platform_fees, 0) as contribution_margin,
    -- The same margin before the retailers' and distributors' trade allowance, shown beside it. The small accounts' trade and
    -- Amazon's advertising are already off it, so it is not a margin before all trade.
    c.gross_revenue
        - c.total_cogs
        - coalesce(c.total_deductions, 0)
        + coalesce(c.total_recovered, 0)
        - coalesce(c.total_chargebacks, 0)
        - case when c.channel in ('Retailer', 'Distributor') then 0 else coalesce(c.total_trade_spend, 0) end
        - coalesce(c.total_fulfillment, 0)
        - coalesce(c.total_platform_fees, 0) as contribution_before_allowance,
    case
        when t.total_gross_revenue > 0
        then round(c.gross_revenue / t.total_gross_revenue, 4)
        else 0
    end as revenue_share

from channels c
cross join totals t
