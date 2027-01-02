-- The retailers' and distributors' trade allowance is in the margin (owner, 2027-01-01): each channel's trade is what its
-- orders accrued, never blank and never 0, and the margin before it is higher by exactly that.
with accrued as (
    select 'Retailer' as channel, sum(trade_allowance) as allowance from {{ ref('stg_retailer_orders') }}
    union all
    select 'Distributor', sum(trade_allowance) from {{ ref('stg_distributor_orders') }}
)

select a.channel, a.allowance, m.total_trade_spend, m.contribution_before_allowance - m.contribution_margin as taken_off
from accrued a
left join {{ ref('mart_channel_contribution') }} m on m.channel = a.channel
where coalesce(a.allowance, 0) <= 0
   or coalesce(m.total_trade_spend, 0) <> a.allowance
   or coalesce(m.contribution_before_allowance - m.contribution_margin, 0) <> a.allowance
