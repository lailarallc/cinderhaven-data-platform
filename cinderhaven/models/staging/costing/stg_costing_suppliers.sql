with source as (
    select * from {{ source('costing', 'dim_suppliers') }}
)

select
    supplier_id,
    supplier_name,
    supplier_type,
    product_line,
    payment_terms_days,
    terms_code,
    discount_pct,
    discount_days,
    onboarded_date
from source
