with source as (
    select * from {{ source('raw', 'distributor_orders') }}
)

select
    order_id,
    distributor_id,
    po_number,
    po_date,
    requested_ship_date,
    total_units,
    total_value,
    order_status,
    cancelled_date,
    cancelled_by
from source
