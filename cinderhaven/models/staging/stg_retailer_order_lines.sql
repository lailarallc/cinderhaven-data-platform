-- units_ordered is kept as another name for units_current (spec 05): what stands after every revision.
with source as (
    select * from {{ source('raw', 'retailer_order_lines') }}
)

select
    order_id,
    sku,
    units_originally_requested,
    units_current,
    units_ordered,
    units_acknowledged,
    revision_count,
    is_cancelled,
    unit_price,
    po_unit_price,
    line_total
from source
