-- R6 (spec 05, plan U10): every change to a purchase order after it was placed, one row a change, the three order
-- channels under one key: (channel, order_id). sku is null where the change is to the whole order.
with source as (
    select * from {{ source('raw', 'po_revisions') }}
)

select
    revision_id,
    case
        when order_id is not null then 'retailer'
        when distributor_order_id is not null then 'distributor'
        else 'small_account'
    end as channel,
    coalesce(order_id, distributor_order_id, n37_order_id) as order_id,
    sku,
    revision_number,
    revision_date,
    initiated_by,
    revision_type,
    units_before,
    units_after,
    requested_ship_before,
    requested_ship_after,
    reason_code,
    days_before_requested_ship
from source
