with source as (
    select * from {{ source('costing', 'fct_lot_shipments') }}
)

select
    lot_code,
    shipment_id,
    store_id,
    sku,
    units,
    ship_date
from source
