-- Full-history scan totals at SKU grain (~50 rows).
-- Eliminates the runtime GROUP BY over 465K fct_scan_data rows
-- that was the last full-table-scan bottleneck in spinrate.

-- One row per store first, so doors are counted without sorting every scan row.
with store_totals as (
    select
        sku,
        store_id,
        sum(units_sold) as units,
        sum(dollars_sold) as dollars
    from {{ ref('fct_scan_data') }}
    group by sku, store_id
)

select
    sku,
    sum(units)::bigint as total_units,
    sum(dollars) as total_dollars,
    count(*) as door_count
from store_totals
group by sku
