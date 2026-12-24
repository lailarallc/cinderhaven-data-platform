-- Distributor chargebacks with no triggering fulfillment event behind
-- them. Every one is generated FROM a shipment; a row with no matching
-- event means the causal chain broke.
--
-- Join rule mirrors the generator (generation/seed_assessment.py):
--   short_case_fine -> its own shipment at UNFI or KeHE, SKU on a shorted
--                      line, chargeback month = delivery month
-- No registered schedule fines a late load here, and there is no
-- receiving_discrepancy category on this channel (design §1.6: no
-- receipt lines — distributor discrepancies arrive via deductions), so
-- any other reason fails. label_fine is out of scope: it names its own
-- order and shipment, and tests/test_item_setup_db.py reads it against
-- them.

select op.chargeback_id, op.chargeback_month, op.distributor_id, op.reason, op.sku
from {{ ref('stg_distributor_chargebacks') }} op
where op.reason <> 'label_fine'
  and not exists (
        select 1
        from {{ ref('stg_distributor_shipment_lines') }} sl
        inner join {{ ref('stg_distributor_shipments') }} s
            on s.shipment_id = sl.shipment_id
        inner join {{ ref('stg_distributor_orders') }} o
            on o.order_id = s.order_id
        where op.reason = 'short_case_fine'
          and op.distributor_id in ('DIST-UNFI', 'DIST-KEHE')
          and s.shipment_id = op.shipment_id
          and s.order_id = op.order_id
          and o.distributor_id = op.distributor_id
          and sl.sku = op.sku
          and sl.shortfall_reason is not null
          and date_trunc('month', s.delivery_date)::date = op.chargeback_month
    )
