-- Order lines that break R6 (spec 05): the five terms do not sum to originally requested less shipped, a term is
-- negative, the line's stored units_current is not what its revisions leave, or a line cancelled to zero shipped.
select *
from {{ ref('fct_po_line_reconciliation') }}
where units_originally_requested - units_shipped
        <> retailer_reduction + cinderhaven_reduction + fill_failure - over_ship - retailer_increase
   or least(retailer_reduction, cinderhaven_reduction, fill_failure, over_ship, retailer_increase) < 0
   or units_current <> units_rebuilt
   or units_originally_requested < 1
   or (units_current = 0 and units_shipped > 0)
