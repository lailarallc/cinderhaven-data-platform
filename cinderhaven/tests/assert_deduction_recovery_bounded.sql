-- Disputed deductions where the recovered amount exceeds what was
-- disputed, or the dispute is for more than the deduction. You cannot
-- recover more than you disputed, nor dispute more than was taken.

with all_deductions as (
    select deduction_id, deduction_amount, disputed_amount, recovered_amount, deduction_status
    from {{ ref('fct_retailer_deductions') }}
    union all
    select deduction_id, deduction_amount, disputed_amount, recovered_amount, deduction_status
    from {{ ref('fct_distributor_deductions') }}
)

select
    deduction_id,
    deduction_amount,
    disputed_amount,
    recovered_amount
from all_deductions
where deduction_status = 'disputed'
  and (recovered_amount > disputed_amount or disputed_amount > deduction_amount)
