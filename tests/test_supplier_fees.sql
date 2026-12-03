-- Check 2 of the restated invoices-vs-COGS band (owner, 2026-11-14): what co-packers billed beyond goods (surcharges,
-- MOQ fees, less short-ship credits) against goods billed. Returns one row when outside the band, none when inside.
-- The band is the spread across the 30-seed run, by rule (band_measures.seed_band, plan U7); it replaced the retired 2%.
-- A test holds the numbers to the rule; never edit one by hand.
SELECT 'supplier fees vs goods outside band' AS check_name, 1 AS failures
FROM (SELECT SUM(invoice_amount) AS billed, SUM(goods_amount) AS goods FROM costing.fct_supplier_invoices) t
WHERE goods IS NULL OR (billed - goods) / NULLIF(goods, 0) NOT BETWEEN 0.00018 AND 0.00293;
