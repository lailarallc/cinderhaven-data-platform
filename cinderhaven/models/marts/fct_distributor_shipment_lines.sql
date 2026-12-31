with lines as (
    select * from {{ ref('stg_distributor_shipment_lines') }}
),

shipments as (
    select shipment_id, order_id, ship_date
    from {{ ref('stg_distributor_shipments') }}
),

orders as (
    select order_id, distributor_id
    from {{ ref('stg_distributor_orders') }}
),

order_lines as (
    select order_id, sku, units_current
    from {{ ref('stg_distributor_order_lines') }}
)

select
    l.shipment_id,
    l.sku,
    o.distributor_id,
    s.order_id,
    s.ship_date,
    l.units_originally_requested,
    ol.units_current,
    l.units_ordered,
    l.units_shipped,
    greatest(l.units_ordered - l.units_shipped, 0) as units_short,  -- a line may ship over: that is no short
    l.units_shipped < l.units_ordered as is_short,
    l.shortfall_reason

from lines l
inner join shipments s on l.shipment_id = s.shipment_id
inner join orders o on s.order_id = o.order_id
inner join order_lines ol on s.order_id = ol.order_id and l.sku = ol.sku
