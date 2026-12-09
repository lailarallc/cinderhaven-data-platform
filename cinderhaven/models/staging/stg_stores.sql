with source as (
    select * from {{ source('raw', 'stores') }}
)

select
    store_id,
    retailer_id,
    distributor_id,
    chain_name,
    region,
    state,
    volume_tier,
    retail_format,
    acv_musd
from source
