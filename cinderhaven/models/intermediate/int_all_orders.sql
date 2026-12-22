-- total_value is ordered; invoiced_value is the order's gross, what shipped at its lines' prices (owner, 2026-12-21).
with retailer_orders as (
    select * from {{ ref('stg_retailer_orders') }}
),

distributor_orders as (
    select * from {{ ref('stg_distributor_orders') }}
),

invoiced as (
    select channel_type, order_id, sum(invoiced_value) as invoiced_value
    from {{ ref('int_invoiced_lines') }}
    group by channel_type, order_id
)

select
    o.order_id,
    o.retailer_id as partner_id,
    'retailer' as channel_type,
    o.po_number,
    o.po_date,
    o.requested_ship_date,
    o.total_units,
    o.total_value,
    coalesce(i.invoiced_value, 0) as invoiced_value
from retailer_orders o
left join invoiced i on i.channel_type = 'retailer' and o.order_id = i.order_id

union all

select
    o.order_id,
    o.distributor_id as partner_id,
    'distributor' as channel_type,
    o.po_number,
    o.po_date,
    o.requested_ship_date,
    o.total_units,
    o.total_value,
    coalesce(i.invoiced_value, 0) as invoiced_value
from distributor_orders o
left join invoiced i on i.channel_type = 'distributor' and o.order_id = i.order_id
