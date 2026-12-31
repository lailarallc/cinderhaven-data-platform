-- Operational chargebacks with no triggering fulfillment event behind
-- them. Every one is generated FROM a shipment; a row
-- with no matching event means the causal chain broke.
--
-- Join rules mirror the generator (generation/seed_assessment.py):
--   late_delivery         -> its own shipment, delivered past the
--   late_fee                 retailer's window (requested ship + max
--                            transit + OTIF window), SKU on its shipped
--                            lines
--   short_case_fine       -> its own shipment, SKU on a shorted line
-- Each in the month its load was delivered.
--
-- The MABD values mirror TRANSIT (upper bound, A5.06) in
-- generation/seed_orders.py + RETAILER_OTIF_WINDOW_DAYS in
-- generation/seed_config.py; tests/test_po_revisions.py holds them.
-- label_fine and asn_fine are out of scope here: tests/test_item_setup_db.py
-- and tests/test_assessment_db.py read them against their shipments.

with operational as (
    select chargeback_id, chargeback_month, retailer_id, reason, sku, order_id, shipment_id
    from {{ ref('stg_retailer_chargebacks') }}
    where reason in ('late_delivery', 'late_fee', 'short_case_fine')
),

mabd as (
    select * from (values
        ('RET-WALMART', 3, 0),
        ('RET-KROGER', 3, 2),
        ('RET-COSTCO', 5, 2),
        ('RET-WHOLEFOODS', 3, 1),
        ('RET-SPROUTS', 4, 1),
        ('RET-REGIONAL', 2, 2)
    ) as t (retailer_id, max_transit_days, otif_window_days)
),

loads as (
    select
        s.shipment_id,
        s.order_id,
        o.retailer_id,
        sl.sku,
        sl.units_shipped,
        sl.shortfall_reason,
        date_trunc('month', s.delivery_date)::date as event_month,
        s.delivery_date
            > o.requested_ship_date + m.max_transit_days + m.otif_window_days as was_late
    from {{ ref('stg_retailer_shipments') }} s
    inner join {{ ref('stg_retailer_orders') }} o
        on o.order_id = s.order_id
    inner join mabd m
        on m.retailer_id = o.retailer_id
    inner join {{ ref('stg_retailer_shipment_lines') }} sl
        on sl.shipment_id = s.shipment_id
    where s.delivery_date is not null
)

select op.chargeback_id, op.chargeback_month, op.retailer_id, op.reason, op.sku
from operational op
where not exists (
        select 1 from loads l
        where l.shipment_id = op.shipment_id
          and l.order_id = op.order_id
          and l.retailer_id = op.retailer_id
          and l.sku = op.sku
          and l.event_month = op.chargeback_month
          and (
              (op.reason in ('late_delivery', 'late_fee') and l.was_late and l.units_shipped > 0)
              or (op.reason = 'short_case_fine' and l.shortfall_reason is not null)
          )
    )
