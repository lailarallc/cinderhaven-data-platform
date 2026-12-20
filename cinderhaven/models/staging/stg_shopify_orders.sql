with source as (
    select * from {{ source('raw', 'shopify_orders') }}
)

select
    order_id,
    order_number,
    created_at,
    email,
    ship_to_state,
    financial_status,
    fulfillment_status,
    subtotal,
    shipping_cost,
    total_tax,
    total,
    discount_code,
    discount_amount,
    fulfillment_cost
from source
