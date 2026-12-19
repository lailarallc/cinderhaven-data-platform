-- N37 (plan U13): small-account remittances, for mart_channel_contribution's
-- small-account row. Faire pays net of its commission and processing (A3.20); trade is
-- A11.29's card on the order.
with source as (
    select * from {{ source('raw', 'small_account_remittances') }}
)

select
    remittance_id,
    small_account_id,
    ordering_channel,
    received_date,
    gross_amount,
    fees_amount,
    trade_allowance,
    net_amount
from source
