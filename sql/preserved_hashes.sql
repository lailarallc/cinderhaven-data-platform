-- What the rebuild must leave alone (plan U12): one row per relation in the consumers' own schemas, its row count and
-- an order-independent content hash, in world_hashes.sql's form. Read-only; runs as cinderhaven_preserve_hash, before
-- the rebuild and after it. The two results must be identical, a missing or added relation included.
--
--   psql -tA -F '|' -f sql/preserved_hashes.sql
SELECT n.nspname || '.' || c.relname AS relation,
       (xpath('/row/n/text()', x))[1]::text::bigint AS row_count,
       (xpath('/row/h/text()', x))[1]::text AS content_hash
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN LATERAL query_to_xml(
    format('SELECT count(*) AS n, md5(coalesce(string_agg(t::text, %L ORDER BY t::text COLLATE "C"), %L)) AS h FROM %I.%I t',
           '|', '', n.nspname, c.relname),
    false, true, '') AS x
WHERE n.nspname IN ('edi_raw', 'edi_staging', 'edi_marts', 'production_demand_forecast')
  AND c.relkind IN ('r', 'p', 'v', 'm') AND NOT c.relispartition
ORDER BY 1;
