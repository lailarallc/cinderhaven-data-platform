-- Check 2 of the restated invoices-vs-COGS band (owner, 2026-11-14): what co-packers billed beyond goods (surcharges,
-- MOQ fees, less short-ship credits) against goods billed. Returns one row when outside the band, none when inside.
-- The band is the retired 2% until the 30-seed run measures this; its rule then replaces the number.
SELECT 'supplier fees vs goods outside band' AS check_name, 1 AS failures
FROM (SELECT SUM(invoice_amount) AS billed, SUM(goods_amount) AS goods FROM costing.fct_supplier_invoices) t
WHERE goods IS NULL OR ABS((billed - goods) / NULLIF(goods, 0)) > 0.02;
