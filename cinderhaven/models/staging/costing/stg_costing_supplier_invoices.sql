with source as (
    select * from {{ source('costing', 'fct_supplier_invoices') }}
)

select
    invoice_id,
    supplier_id,
    run_id,
    invoice_date,
    due_date,
    paid_date,
    invoice_type,
    goods_amount,
    freight_surcharge,
    moq_fee,
    short_ship_credit,
    invoice_amount,
    days_vs_terms
from source
