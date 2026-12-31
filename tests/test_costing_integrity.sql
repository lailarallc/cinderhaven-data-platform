-- Referential and rollup integrity for the costing schema.
--
-- These replace the cross-schema FOREIGN KEYs that were deliberately NOT
-- created: `DROP SCHEMA raw CASCADE` silently drops FK constraints living in
-- `costing` while leaving the tables and rows intact, after which orphan rows
-- are accepted. Constraints that CASCADE eats are not protection.
--
-- Returns one row per failing check. Zero rows = pass.

SELECT 'orphan sku' AS check_name, COUNT(*) AS failures FROM (
    SELECT sku FROM costing.fct_product_costs
    UNION SELECT sku FROM costing.dim_inventory_lots
    UNION SELECT sku FROM costing.fct_inventory_snapshot
    UNION SELECT sku FROM costing.fct_lot_shipments
    UNION SELECT sku FROM costing.fct_lot_balances
) x WHERE sku NOT IN (SELECT sku FROM raw.product_master)
HAVING COUNT(*) > 0

UNION ALL
SELECT 'orphan store_id', COUNT(*) FROM costing.fct_lot_shipments
WHERE store_id NOT IN (SELECT store_id FROM raw.stores)
HAVING COUNT(*) > 0

UNION ALL
SELECT 'orphan shipment_id', COUNT(*) FROM costing.fct_lot_shipments
WHERE shipment_id NOT IN (SELECT shipment_id FROM raw.retailer_shipments)
HAVING COUNT(*) > 0

UNION ALL
SELECT 'lot balance exceeds lot size', COUNT(*)
FROM costing.fct_lot_balances b JOIN costing.dim_inventory_lots l USING (lot_code)
WHERE b.units_remaining > l.units_produced
HAVING COUNT(*) > 0

UNION ALL
-- a lot gains only what a wholesale customer sent back: received in one week, on the shelf the next
SELECT 'lot balance increased over time', COUNT(*) FROM (
    SELECT lot_code, sku, snapshot_date, units_remaining,
           LAG(units_remaining) OVER (PARTITION BY lot_code ORDER BY snapshot_date) AS prev
    FROM costing.fct_lot_balances
) z WHERE prev IS NOT NULL AND units_remaining - prev > (
    SELECT COALESCE(SUM(r.units_returned), 0) FROM raw.wholesale_returns r
    WHERE r.sku = z.sku AND r.received_date > z.snapshot_date - 14 AND r.received_date <= z.snapshot_date - 7)
HAVING COUNT(*) > 0

UNION ALL
-- A2.12: no unit leaves a lot after its date, and none stays on the shelf past it (U10, 2026-12-24).
SELECT 'units sold after their lot expired', COUNT(*)
FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code)
WHERE s.sold_on > l.expiry_date
HAVING COUNT(*) > 0

UNION ALL
SELECT 'an expired lot is still on the shelf', COUNT(*)
FROM costing.fct_lot_balances b JOIN costing.dim_inventory_lots l USING (lot_code)
WHERE b.snapshot_date > l.expiry_date
HAVING COUNT(*) > 0

UNION ALL
SELECT 'units sold without a lot', COUNT(*) FROM (
    SELECT sku, SUM(units_basis) AS u FROM costing.fct_product_costs GROUP BY 1) c
FULL JOIN (SELECT sku, SUM(units) AS u FROM costing.fct_lot_shipments GROUP BY 1) s USING (sku)
WHERE COALESCE(c.u, 0) <> COALESCE(s.u, 0)
HAVING COUNT(*) > 0

UNION ALL
-- U9 (restated 2026-12-10): every run's lot cost is units sold, stock still held or written off, or a run delivered after the last
-- lot. A run's lot cost, not a supplier bill: co-packers bill finished goods, in-house runs only their materials.
SELECT 'lot cost is not sold + held + not yet delivered', 1
FROM (
    SELECT SUM(r.lot_cost) AS produced,
           SUM(r.lot_cost * COALESCE(s.u, 0) / r.units_produced) AS sold,
           SUM(r.lot_cost * (l.units_produced - COALESCE(s.u, 0)) / r.units_produced) AS held,
           SUM(r.lot_cost) FILTER (WHERE l.lot_code IS NULL) AS undelivered
    FROM costing.fct_production_runs r
    LEFT JOIN costing.dim_inventory_lots l USING (run_id)
    LEFT JOIN (SELECT lot_code, SUM(units) AS u FROM costing.fct_lot_shipments GROUP BY 1) s USING (lot_code)
) b
WHERE ABS(produced - COALESCE(sold, 0) - COALESCE(held, 0) - COALESCE(undelivered, 0)) > 1

UNION ALL
SELECT 'lot cost of units sold vs COGS outside 0.01pct', 1
FROM (
    SELECT SUM(r.lot_cost * s.units / r.units_produced) AS sold
    FROM costing.fct_lot_shipments s
    JOIN costing.dim_inventory_lots l USING (lot_code)
    JOIN costing.fct_production_runs r USING (run_id)
) b, (SELECT SUM(units_basis * manufactured_cost_per_unit) AS cogs FROM costing.fct_product_costs) c
WHERE ABS(b.sold - c.cogs) / NULLIF(c.cogs, 0) > 0.0001

UNION ALL
SELECT 'invoice charges and credits outside 2pct of goods', 1
FROM (SELECT SUM(invoice_amount) AS total, SUM(goods_amount) AS goods FROM costing.fct_supplier_invoices) f
WHERE ABS(total - goods) / NULLIF(goods, 0) > 0.02;
