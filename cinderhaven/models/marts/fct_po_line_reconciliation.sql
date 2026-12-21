-- R6's five terms on every order line, retailer, distributor and small account (spec 05, plan U10):
--
--   originally_requested - shipped = retailer_reduction + cinderhaven_reduction + fill_failure
--                                    - over_ship - retailer_increase,              each term >= 0
--
-- Built from the revisions and the shipments, never from the line's stored units_current, so the two can disagree and
-- tests/assert_po_lines_reconcile.sql sees it. shipped sums every shipment of the line. A whole-order cancel takes each
-- line still open that day to zero; a whole-order date change moves no units. A line not yet shipped at the window's end
-- shows its open units as fill_failure: is_shipped tells the two apart.
with lines as (
    select 'retailer' as channel, order_id, sku, units_originally_requested, units_current
    from {{ ref('stg_retailer_order_lines') }}
    union all
    select 'distributor', order_id, sku, units_originally_requested, units_current
    from {{ ref('stg_distributor_order_lines') }}
    union all
    select 'small_account', order_id, sku, units_originally_requested, units_current
    from {{ ref('stg_small_account_orders') }}
),

shipped_lines as (
    select 'retailer' as channel, s.order_id, l.sku, s.ship_date, l.units_shipped
    from {{ ref('stg_retailer_shipment_lines') }} l
    inner join {{ ref('stg_retailer_shipments') }} s on l.shipment_id = s.shipment_id
    union all
    select 'distributor', s.order_id, l.sku, s.ship_date, l.units_shipped
    from {{ ref('stg_distributor_shipment_lines') }} l
    inner join {{ ref('stg_distributor_shipments') }} s on l.shipment_id = s.shipment_id
    union all
    select 'small_account', s.order_id, l.sku, s.ship_date, l.units_shipped
    from {{ source('raw', 'small_account_shipment_lines') }} l
    inner join {{ source('raw', 'small_account_shipments') }} s on l.shipment_id = s.shipment_id
),

own as (
    select
        channel,
        order_id,
        sku,
        sum(case when initiated_by = 'retailer' then greatest(units_before - units_after, 0) else 0 end)
            as retailer_reduction,
        sum(case when initiated_by = 'cinderhaven' then units_before - units_after else 0 end) as cinderhaven_reduction,
        sum(case when initiated_by = 'retailer' then greatest(units_after - units_before, 0) else 0 end)
            as retailer_increase
    from {{ ref('stg_po_revisions') }}
    where sku is not null
    group by channel, order_id, sku
),

cancels as (
    select distinct on (channel, order_id) channel, order_id, revision_date, initiated_by
    from {{ ref('stg_po_revisions') }}
    where sku is null and revision_type = 'cancel_order'
    order by channel, order_id, revision_number
),

before_cancel as (
    select
        l.channel,
        l.order_id,
        l.sku,
        l.units_originally_requested,
        l.units_current,
        coalesce(o.retailer_reduction, 0) as retailer_reduction,
        coalesce(o.cinderhaven_reduction, 0) as cinderhaven_reduction,
        coalesce(o.retailer_increase, 0) as retailer_increase,
        l.units_originally_requested - coalesce(o.retailer_reduction, 0) - coalesce(o.cinderhaven_reduction, 0)
            + coalesce(o.retailer_increase, 0) as units_standing,
        c.initiated_by as cancelled_by,
        c.revision_date as cancelled_on
    from lines l
    left join own o on l.channel = o.channel and l.order_id = o.order_id and l.sku = o.sku
    left join cancels c on l.channel = c.channel and l.order_id = c.order_id
),

shipped as (
    select
        b.channel,
        b.order_id,
        b.sku,
        coalesce(sum(s.units_shipped), 0) as units_shipped,
        coalesce(sum(s.units_shipped) filter (where s.ship_date <= b.cancelled_on), 0) as units_shipped_by_cancel,
        count(s.units_shipped) > 0 as is_shipped
    from before_cancel b
    left join shipped_lines s on b.channel = s.channel and b.order_id = s.order_id and b.sku = s.sku
    group by b.channel, b.order_id, b.sku
),

rebuilt as (
    select
        b.*,
        s.units_shipped,
        s.is_shipped,
        case
            when b.cancelled_by is not null and b.units_standing > 0 and s.units_shipped_by_cancel < b.units_standing
            then b.units_standing
            else 0
        end as units_cancelled
    from before_cancel b
    inner join shipped s on b.channel = s.channel and b.order_id = s.order_id and b.sku = s.sku
)

select
    channel,
    order_id,
    sku,
    units_originally_requested,
    units_current,
    units_standing - units_cancelled as units_rebuilt,
    units_shipped,
    is_shipped,
    retailer_reduction + case when cancelled_by = 'retailer' then units_cancelled else 0 end as retailer_reduction,
    cinderhaven_reduction + case when cancelled_by = 'cinderhaven' then units_cancelled else 0 end
        as cinderhaven_reduction,
    greatest(units_standing - units_cancelled - units_shipped, 0) as fill_failure,
    greatest(units_shipped - (units_standing - units_cancelled), 0) as over_ship,
    retailer_increase
from rebuilt
