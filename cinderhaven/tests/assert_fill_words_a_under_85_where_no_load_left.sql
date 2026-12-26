-- One word of ruling 20261227-0010's reading: failed or not. A branch never merged.
with lines as (
    select 'retailer' as channel, o.retailer_id as partner_id, l.units_shipped, ol.units_current, coalesce(r.units_returned, 0) as came_back
    from {{ ref('stg_retailer_shipment_lines') }} l
    join {{ ref('stg_retailer_shipments') }} x on x.shipment_id = l.shipment_id
    join {{ ref('stg_retailer_orders') }} o on o.order_id = x.order_id
    join {{ ref('stg_retailer_order_lines') }} ol on ol.order_id = x.order_id and ol.sku = l.sku
    left join raw.wholesale_returns r on r.retailer_shipment_id = l.shipment_id and r.sku = l.sku
    union all
    select 'distributor', o.distributor_id, l.units_shipped, ol.units_current, coalesce(r.units_returned, 0)
    from {{ ref('stg_distributor_shipment_lines') }} l
    join {{ ref('stg_distributor_shipments') }} x on x.shipment_id = l.shipment_id
    join {{ ref('stg_distributor_orders') }} o on o.order_id = x.order_id
    join {{ ref('stg_distributor_order_lines') }} ol on ol.order_id = x.order_id and ol.sku = l.sku
    left join raw.wholesale_returns r on r.distributor_shipment_id = l.shipment_id and r.sku = l.sku
),
back as (
    select channel, partner_id, sum(came_back) as came_back, bool_or(units_shipped > units_current) as a_load_left
    from lines group by 1, 2
),
retailer_fill as (
    select
        o.retailer_id as partner_id,
        'retailer' as channel,
        sum(o.total_units) as units_ordered,
        sum(s.units_shipped) as units_shipped,
        sum(f.units_filled) as units_filled
    from {{ ref('stg_retailer_orders') }} o
    join {{ ref('stg_retailer_shipments') }} s on o.order_id = s.order_id
    left join (
        select x.shipment_id, sum(least(l.units_shipped, ol.units_current)) as units_filled
        from {{ ref('stg_retailer_shipment_lines') }} l
        join {{ ref('stg_retailer_shipments') }} x on x.shipment_id = l.shipment_id
        join {{ ref('stg_retailer_order_lines') }} ol on ol.order_id = x.order_id and ol.sku = l.sku
        group by x.shipment_id
    ) f on f.shipment_id = s.shipment_id
    group by o.retailer_id
),

distributor_fill as (
    select
        o.distributor_id as partner_id,
        'distributor' as channel,
        sum(o.total_units) as units_ordered,
        sum(s.units_shipped) as units_shipped,
        sum(f.units_filled) as units_filled
    from {{ ref('stg_distributor_orders') }} o
    join {{ ref('stg_distributor_shipments') }} s on o.order_id = s.order_id
    left join (
        select x.shipment_id, sum(least(l.units_shipped, ol.units_current)) as units_filled
        from {{ ref('stg_distributor_shipment_lines') }} l
        join {{ ref('stg_distributor_shipments') }} x on x.shipment_id = l.shipment_id
        join {{ ref('stg_distributor_order_lines') }} ol on ol.order_id = x.order_id and ol.sku = l.sku
        group by x.shipment_id
    ) f on f.shipment_id = s.shipment_id
    group by o.distributor_id
),

all_fill as (
    select * from retailer_fill
    union all
    select * from distributor_fill
)

select f.partner_id, f.channel
from all_fill f join back b using (channel, partner_id)
where f.units_ordered > 0 and f.units_filled::numeric / f.units_ordered < 0.85 and not b.a_load_left
