-- What each wholesale order line shipped and was invoiced: its shipped units at the line's own price, dated by its PO, and
-- never more than the PO's current quantity: nobody is billed for units shipped over (owner, 2026-12-23).
-- This is the one meaning of gross on wholesale (A1.01; owner, 2026-12-21). An order's total_value is what stands on
-- the PO after its revisions, shipped or not: it is an order figure, never revenue. A line with no shipment is absent.
with shipped as (
    select 'retailer' as channel_type, s.order_id, l.sku, l.units_shipped
    from {{ ref('stg_retailer_shipment_lines') }} l
    inner join {{ ref('stg_retailer_shipments') }} s on l.shipment_id = s.shipment_id
    union all
    select 'distributor', s.order_id, l.sku, l.units_shipped
    from {{ ref('stg_distributor_shipment_lines') }} l
    inner join {{ ref('stg_distributor_shipments') }} s on l.shipment_id = s.shipment_id
    union all
    select 'small_account', s.order_id, l.sku, l.units_shipped
    from {{ source('raw', 'small_account_shipment_lines') }} l
    inner join {{ source('raw', 'small_account_shipments') }} s on l.shipment_id = s.shipment_id
),

order_lines as (
    select 'retailer' as channel_type, l.order_id, o.retailer_id as partner_id, o.po_date, l.sku, l.unit_price, l.units_current
    from {{ ref('stg_retailer_order_lines') }} l
    inner join {{ ref('stg_retailer_orders') }} o on l.order_id = o.order_id
    union all
    select 'distributor', l.order_id, o.distributor_id, o.po_date, l.sku, l.unit_price, l.units_current
    from {{ ref('stg_distributor_order_lines') }} l
    inner join {{ ref('stg_distributor_orders') }} o on l.order_id = o.order_id
    union all
    select 'small_account', order_id, small_account_id, po_date, sku, unit_price, units_current
    from {{ ref('stg_small_account_orders') }}
)

select
    ol.channel_type,
    ol.order_id,
    ol.partner_id,
    ol.po_date,
    ol.sku,
    least(sum(s.units_shipped), ol.units_current) as units_invoiced,
    least(sum(s.units_shipped), ol.units_current) * ol.unit_price as invoiced_value
from order_lines ol
inner join shipped s on ol.channel_type = s.channel_type and ol.order_id = s.order_id and ol.sku = s.sku
group by ol.channel_type, ol.order_id, ol.partner_id, ol.po_date, ol.sku, ol.units_current, ol.unit_price
