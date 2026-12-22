-- total_value is the PO's own value, ordered and standing after its revisions. invoiced_value is the order's gross: what
-- shipped, at its lines' prices (A1.01, owner 2026-12-21). Read revenue from invoiced_value; none shipped is zero.
with orders as (
    select * from {{ ref('stg_retailer_orders') }}
),

line_counts as (
    select
        order_id,
        count(*) as line_count,
        count(distinct sku) as sku_count
    from {{ ref('stg_retailer_order_lines') }}
    group by order_id
),

invoiced as (
    select order_id, sum(units_invoiced) as units_invoiced, sum(invoiced_value) as invoiced_value
    from {{ ref('int_invoiced_lines') }}
    where channel_type = 'retailer'
    group by order_id
),

shipments as (
    select * from {{ ref('stg_retailer_shipments') }}
)

select
    o.order_id,
    o.retailer_id,
    o.po_number,
    o.po_date,
    o.requested_ship_date,
    o.total_units,
    o.total_value,
    coalesce(i.units_invoiced, 0) as units_invoiced,
    coalesce(i.invoiced_value, 0) as invoiced_value,
    o.order_status,
    o.cancelled_date,
    o.cancelled_by,
    coalesce(lc.line_count, 0) as line_count,
    coalesce(lc.sku_count, 0) as sku_count,

    s.shipment_id,
    s.ship_date,
    s.delivery_date,
    s.carrier,
    s.units_shipped,
    s.pallets_shipped,
    s.asn_sent,
    s.asn_sent_late,

    case
        when s.ship_date is not null and o.requested_ship_date is not null
        then s.ship_date <= o.requested_ship_date
    end as is_on_time,
    case
        when s.ship_date > o.requested_ship_date
        then s.ship_date - o.requested_ship_date
        else 0
    end as days_late

from orders o
left join line_counts lc on o.order_id = lc.order_id
left join invoiced i on o.order_id = i.order_id
left join shipments s on o.order_id = s.order_id
