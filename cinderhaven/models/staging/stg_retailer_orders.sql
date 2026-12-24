with source as (
    select * from {{ source('raw', 'retailer_orders') }}
)

select
    order_id,
    retailer_id,
    po_number,
    po_date,
    requested_ship_date,
    total_units,
    total_value,
    order_status,
    cancelled_date,
    cancelled_by,
    trade_allowance  -- accrued on what it invoiced; the payment holds what was taken
from source
