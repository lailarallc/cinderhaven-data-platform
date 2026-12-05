-- Check 2 of the restated invoices-vs-COGS band (owner, 2026-11-14): what co-packers billed beyond goods (surcharges,
-- MOQ fees, less short-ship credits) against goods billed. Returns one row when outside the band, none when inside.
-- A wide sanity bound with no registered centre, typed and disclosed (spec rulings 17(a), 18(a)): no registry row
-- prints a co-packer fee share, so the bound is the +/-2% the fee draws are modelled inside (seed_costing.py).
-- A test holds the numbers to tests/band_measures.py's SANITY_BOUNDS; never edit one by hand.
SELECT 'supplier fees vs goods outside band' AS check_name, 1 AS failures
FROM (SELECT SUM(invoice_amount) AS billed, SUM(goods_amount) AS goods FROM costing.fct_supplier_invoices) t
WHERE goods IS NULL OR (billed - goods) / NULLIF(goods, 0) NOT BETWEEN -0.02000 AND 0.02000;
