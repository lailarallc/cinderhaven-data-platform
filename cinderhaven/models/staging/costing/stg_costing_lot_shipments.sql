with source as (
    select * from {{ source('costing', 'fct_lot_shipments') }}
)

select
    lot_code,
    channel,
    order_id,
    shipment_id,
    store_id,
    sku,
    units,
    sold_on,
    ship_date
from source
