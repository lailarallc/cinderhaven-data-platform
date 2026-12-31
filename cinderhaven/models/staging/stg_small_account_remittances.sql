-- N37 (plan U13): small-account remittances, for mart_channel_contribution's
-- small-account row. Faire pays net of its commission and processing (A3.20); trade is
-- what was taken, beside what its order accrued (A11.29's card): SAR-000123 pays SAO-000123.
with source as (
    select * from {{ source('raw', 'small_account_remittances') }}
),

orders as (
    select order_id, trade_allowance as order_trade_allowance
    from {{ source('raw', 'small_account_orders') }}
)

select
    remittance_id,
    small_account_id,
    ordering_channel,
    received_date,
    gross_amount,
    fees_amount,
    trade_allowance,
    order_trade_allowance,
    net_amount
from source
left join orders on orders.order_id = 'SAO-' || substr(remittance_id, 5)
