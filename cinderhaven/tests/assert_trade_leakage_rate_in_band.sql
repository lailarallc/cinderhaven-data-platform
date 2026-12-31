-- Fails when wholesale trade leakage (itemized deductions plus
-- compliance chargebacks) falls outside 1% to 9% of invoiced wholesale
-- revenue. CPG norm for the deduction problem runs 3-10% of revenue;
-- Cinderhaven is built to sit at the bad end of normal, not outside it.
--
-- Invoiced revenue is A1.01's wholesale gross: what shipped and was
-- invoiced, each shipped unit the line ordered at its price (owner,
-- 2026-12-21), not what was ordered. A regen that 10x-es deduction generation, zeroes it, or breaks the
-- order-value linkage moves this ratio out of band. Structural trade
-- (rate x scan revenue) is intentionally excluded: it is validated
-- against seed_config rates by check_canonical.py, while this test
-- guards the generated dollar flows. Trade claims, once written, are part
-- of that trade, so they are left out with it.
--
-- DTC is excluded: deductions and chargebacks are wholesale phenomena.

with leakage as (
    select
        (select sum(deduction_amount) from {{ ref('int_all_deductions') }} where not inside_trade_allowance)
      + (select sum(chargeback_amount) from {{ ref('stg_retailer_chargebacks') }})
      + (select sum(chargeback_amount) from {{ ref('stg_distributor_chargebacks') }})
        as total_leakage,
        (select sum(least(l.units_shipped, ol.units_current) * ol.unit_price)
         from {{ ref('stg_retailer_shipment_lines') }} l
         join {{ ref('stg_retailer_shipments') }} s using (shipment_id)
         join {{ ref('stg_retailer_order_lines') }} ol on ol.order_id = s.order_id and ol.sku = l.sku)
      + (select sum(least(l.units_shipped, ol.units_current) * ol.unit_price)
         from {{ ref('stg_distributor_shipment_lines') }} l
         join {{ ref('stg_distributor_shipments') }} s using (shipment_id)
         join {{ ref('stg_distributor_order_lines') }} ol on ol.order_id = s.order_id and ol.sku = l.sku)
        as invoiced_revenue
)

select
    total_leakage,
    invoiced_revenue,
    round(total_leakage / nullif(invoiced_revenue, 0), 4) as leakage_rate
from leakage
where invoiced_revenue > 0
  and (
      total_leakage / invoiced_revenue < 0.01
      or total_leakage / invoiced_revenue > 0.09
  )
