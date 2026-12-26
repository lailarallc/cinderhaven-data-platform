-- Trading partners whose unit fill rate (units filled / units ordered; a line fills no more than it ordered)
-- falls outside the plausible band, or who ship more than was ordered.
--
-- Band: 85% to 100% per retailer / distributor. The platform currently
-- ships 100.00% of ordered units; the causal fulfillment model (Phase 3
-- of the causal-fulfillment arc) targets 90-94% per retailer. Both
-- worlds pass. What cannot pass: a regen that reintroduces the 69% fill
-- universe, zeroes shipments, or ships more units than were ordered.
-- Tighten the lower bound toward 88% at the Phase 4 relock.
--
-- Changed 2026-12-26 (ruling 20261227-0010, reviewer, for owner review): "ships more units than were ordered" was written
-- before any line shipped over. A5.13 now ships some over, and what a partner sends back was never its own, so the upper
-- limit reads what the partner KEPT: shipped less raw.wholesale_returns. It is still 100%. What that could hide, a big load
-- that never comes back or a line over by no slip A5.13 has, is held by
-- test_every_line_shipped_over_is_a_slip_the_registry_has_and_a_big_one_comes_back in tests/acceptance/test_production_runs.py.

with retailer_fill as (
    select
        o.retailer_id as partner_id,
        'retailer' as channel,
        sum(o.total_units) as units_ordered,
        sum(s.units_shipped) as units_shipped,
        sum(f.units_filled) as units_filled,
        sum(f.units_back) as units_back
    from {{ ref('stg_retailer_orders') }} o
    join {{ ref('stg_retailer_shipments') }} s on o.order_id = s.order_id
    left join (
        select x.shipment_id, sum(least(l.units_shipped, ol.units_current)) as units_filled,
               sum(coalesce(r.units_returned, 0)) as units_back
        from {{ ref('stg_retailer_shipment_lines') }} l
        join {{ ref('stg_retailer_shipments') }} x on x.shipment_id = l.shipment_id
        join {{ ref('stg_retailer_order_lines') }} ol on ol.order_id = x.order_id and ol.sku = l.sku
        left join (select retailer_shipment_id, sku, sum(units_returned) as units_returned
                   from {{ source('raw', 'wholesale_returns') }} group by 1, 2) r on r.retailer_shipment_id = l.shipment_id and r.sku = l.sku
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
        sum(f.units_filled) as units_filled,
        sum(f.units_back) as units_back
    from {{ ref('stg_distributor_orders') }} o
    join {{ ref('stg_distributor_shipments') }} s on o.order_id = s.order_id
    left join (
        select x.shipment_id, sum(least(l.units_shipped, ol.units_current)) as units_filled,
               sum(coalesce(r.units_returned, 0)) as units_back
        from {{ ref('stg_distributor_shipment_lines') }} l
        join {{ ref('stg_distributor_shipments') }} x on x.shipment_id = l.shipment_id
        join {{ ref('stg_distributor_order_lines') }} ol on ol.order_id = x.order_id and ol.sku = l.sku
        left join (select distributor_shipment_id, sku, sum(units_returned) as units_returned
                   from {{ source('raw', 'wholesale_returns') }} group by 1, 2) r on r.distributor_shipment_id = l.shipment_id and r.sku = l.sku
        group by x.shipment_id
    ) f on f.shipment_id = s.shipment_id
    group by o.distributor_id
),

all_fill as (
    select * from retailer_fill
    union all
    select * from distributor_fill
)

select
    partner_id,
    channel,
    units_ordered,
    units_shipped,
    units_back,
    round(units_filled::numeric / nullif(units_ordered, 0), 4) as fill_rate
from all_fill
where units_ordered > 0
  and (
      units_filled::numeric / units_ordered < 0.85
      or (units_shipped - units_back)::numeric / units_ordered > 1.0
  )
