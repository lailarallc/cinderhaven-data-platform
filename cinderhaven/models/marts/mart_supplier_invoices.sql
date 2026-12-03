-- Grain: one row per supplier invoice. days_vs_terms is null until paid;
-- negative means paid early. sku is null where no production run is billed.

select
    i.invoice_id,
    i.supplier_id,
    s.supplier_name,
    s.supplier_type,
    s.payment_terms_days,
    i.run_id,
    r.sku,
    i.invoice_type,
    i.invoice_date,
    i.due_date,
    i.paid_date,
    i.days_vs_terms,
    i.goods_amount,
    i.freight_surcharge,
    i.moq_fee,
    i.short_ship_credit,
    i.invoice_amount
from {{ ref('stg_costing_supplier_invoices') }} i
left join {{ ref('stg_costing_suppliers') }} s on i.supplier_id = s.supplier_id
left join {{ ref('stg_costing_production_runs') }} r on i.run_id = r.run_id
