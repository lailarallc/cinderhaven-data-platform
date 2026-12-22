# What moves when gross means shipped and invoiced

Owner, 2026-12-21: one meaning of gross everywhere. Wholesale gross is what shipped and was invoiced: each shipped unit
at its order line's price, dated by its PO (A1.01). An order's `total_value` is what was ordered. It stays on the order
tables under that name and is read as revenue nowhere in this repo.

Consumers take this at U12, with the rebuilt warehouse. No published value in `reference/canonical_values.yml` changes
before then, and nothing is fanned out to a private repo before 1 January 2027. This page names keys and readers only.

Until U12, production holds the old world and the old marts. A run of `verify-production-figures.yml` before then compares
invoiced readings with published ordered ones and will fail on the keys below. `scripts/export_revenue_truth.py` stops on
a missing column (`invoiced_value`) rather than export the old meaning. Neither has been run.

## In this repo

| Reader | Was | Now |
|---|---|---|
| `int_invoiced_lines` | did not exist | the one definition: channel, order, partner, PO date, size, `units_invoiced`, `invoiced_value` |
| `mart_channel_contribution` | ordered gross and COGS on ordered units; small accounts' trade on ordered gross | invoiced gross, COGS on the same units, trade on invoiced gross; a size with no cost keeps its revenue and fails the build |
| `int_loaded_contribution_by_sku` | `gross_revenue`, COGS and deduction shares on ordered lines | on invoiced lines; adds `units_invoiced`; `total_cases_ordered` stays ordered |
| `int_all_orders` | `total_value` only | adds `invoiced_value` |
| `fct_retailer_orders`, `fct_distributor_orders` | `total_value` only | add `units_invoiced`, `invoiced_value` |
| `dim_retailers`, `dim_distributors` | `total_order_value` only | add `total_invoiced_value` |
| `mart_retailer_reconciliation`, `mart_distributor_reconciliation` | both gaps struck on ordered value | on invoiced value; add `total_invoiced_value` |
| `sql/canonical_gather.sql` | ordered value | invoiced value, in every key below |
| `scripts/gather_without.py` | stood in for three tables production lacks | for six: the small accounts' shipments, shipment lines and order lines too |
| `scripts/export_revenue_truth.py` | dollars and units ordered, by partner and by quarter | invoiced |
| `scripts/generate_distressed_scenario.py` | deductions sized on ordered value | on invoiced value; an order that shipped nothing takes none |

## Canon keys that move

Produced by `sql/canonical_gather.sql`:

| Key | Periods |
|---|---|
| `revenue.wholesale_retailer` | cy2023, cy2024, cy2025, trailing_12m, trailing_24m, trailing_36m |
| `revenue.wholesale_distributor` | the same six |
| `revenue.b2b_invoiced` | the same six |
| `revenue.combined_invoiced` | the same six, and q1_2025, q2_2025, q3_2025, q4_2025, fy2025_apr_mar |
| `margin.loaded_actual_pct` | the same six |
| `margin.loaded_standard_pct` | the same six |
| `margin.gross_at_standard_pct` | all_time |
| `margin.contribution_commercial_pct` | all_time |
| `margin.gross_at_landed_pct` | all_time |
| `workingcapital.dso_days` | the same six |
| `concentration.top_retailer_share_of_orders` | all_time (now a share of invoiced value; the key's name says orders) |
| `price.walmart_realized_wholesale` | all_time |
| `sku_scoring.loaded_margin_pct_p25` | all_time |

`revenue.wholesale_small` is gathered but not yet published. It enters the canon at U12 already invoiced.

Produced by a consumer's own export, so each moves when that consumer reads `invoiced_value` and re-runs:

| Key | Producer |
|---|---|
| `revenue.walmart_gross_annual_avg.fy2024_2026`, `revenue.kroger_gross_annual_avg.fy2024_2026`, `revenue.whole_foods_gross_annual_avg.fy2024_2026` | channel-profitability-analysis |
| `margin.contribution_retail_blended.fy2024_2026`, `margin.contribution_distributor_blended.fy2024_2026`, `margin.distributor_minus_retail_contribution_per_1m.fy2024_2026`, `margin.walmart_contribution_per_unit.fy2024_2026`, `volume.units_walmart_annual_avg.fy2024_2026` | where-the-money-comes-from |
| `sku_scoring.quadrant_kill_count.all_time`, `sku_scoring.quadrant_review_count.all_time` | sku-rationalization-framework (through the p25 threshold) |

Not moved by this: `revenue.shipped_b2b` (already shipped), `revenue.gross_payments_*`, `revenue.net_collected_retailer`
and `revenue_invoiced.gross_invoiced_retailer` (remittances, already what was invoiced), every `revenue.retail_scan` and
`revenue.dtc_*` key, and every trade and waste rate (their base is scan revenue).

## Consumers that move at U12

From the consumer read map, checked against each local clone on 2026-12-21. "Changes its query" means the consumer reads
`total_value` or `line_total` itself and must read `invoiced_value`. The others move when the mart does.

| Consumer | Where | What moves | To do |
|---|---|---|---|
| the-question-engine | `engine/questions/q01_biggest_customer.py`, `q02_retailer_launch_cost.py`, `q15_cash_conversion.py`; `scripts/check_canonical.py` | biggest customer, launch cost, cash conversion | changes its query |
| the-question-engine | `engine/questions/q09_channel_profitability.py` | channel profitability | none: live on the mart |
| channel-profitability-analysis | `scripts/refresh_data.py`, `scripts/generate_json.py` | every page fed by `layers.json`, `channels.json`, `trends.json` | changes its query; also asserts `revenue.combined_invoiced.cy2025` |
| where-the-money-comes-from | `scripts/00_export_snapshot.py`, `01_extract_channel_data.py` | every page fed by `channels.json` and `scenarios.json` | changes its query; also asserts `revenue.combined_invoiced.trailing_36m` |
| contract-to-cash | `scripts/export_json.py` (retailer gross invoiced), `explore_lifecycle.py`, `validate_cross_project.py` | the lifecycle's invoiced step | changes its query |
| retailer-scorecard-renegotiation-simulator | `scripts/export_data.py` | each partner's trailing revenue | changes its query |
| retailer-deduction-recovery | `scripts/20_export_json.py` (`int_all_orders`) | orders' dollars and the order detail | changes its query where the dollars are read as revenue |
| sku-rationalization-framework | `run_scoring.py`, `scripts/calibrate.py`, `sql/diagnostic_queries.sql` | loaded margin, its p25, the quadrants | none: re-runs on the new model |
| chargeback-prediction-model | `src/pipeline/05_score.py` (`line_total` as order value) | dollar exposure | its owner decides: exposure before shipping is an order figure |
| short-ship-cost | `scripts/rebuild_from_platform.py` | nothing in revenue, which is shipped already; it shares deductions out by `line_total` | its owner decides |
| edi-reconciliation-tool | `corpus/generator/base.py`, the partner generators | the 810 and 820 amounts are built on ordered units and value | changes its query for the invoice and the payment; the 850 stays ordered |
| otif-blind-spot | `scripts/00_query_cinderhaven.py` | none found: it pulls the column and no script reads it | none |

Pages that carry typed figures and read no warehouse table do not move by themselves. Those that quote a wholesale, combined
or blended-margin figure go stale with the canon at U12: `product-master-data-model` and `recall-blast-radius` ("$33.2M
TTM"), and the "$25M" pages (`edi-preflight`, `gtin-validator`, `monday-morning-report`, `the-ten-decisions`,
`lailara-website`).

Every repo that vendors `canonical_values.json` receives the new values with the U12 refresh. Only two of the ten that read
it assert a key on this page: channel-profitability-analysis and where-the-money-comes-from.

## Not settled here

- Own-site gross in the marts, the gather and the revenue export is the Shopify order's `total`, which includes shipping and
  sales tax. The tests read A8.01's dollars from `subtotal`. The owner's ruling was on wholesale, so this is reported, not
  changed.
- `volume.units_b2b` and `volume.cases_b2b` in `sql/canonical_gather.sql` still count what was ordered, while the revenue
  keys beside them are invoiced. They read higher than the units behind the revenue, by what the plant shorted, so a price
  worked out from the two reads low. An `_ordered` name or an invoiced count is U12's to choose.
- `scripts/export_revenue_truth.py` counts every order and line placed (`order_count`, `line_count`, and the `row_count` made
  from them) beside invoiced revenue and units. An order or a line that shipped nothing is counted with no dollars, so both
  counts read higher than the invoices, and revenue an order reads low.
- `mart_channel_contribution` still takes its own-site and Amazon COGS through an inner join to `stg_sku_costs`. Their revenue
  is summed apart, so none can drop; a size with no cost would leave their COGS low.
- **For the unit that owns A4.14 and A11.29:** the same mart types the small accounts' trade as 0.14 of gross, A4.14's
  brand-wide rate, while the world writes each small-account order's trade off A11.29's rate card
  (`raw.small_account_orders.trade_allowance`). The mart can disagree with the payments it sits beside. Not fixed here.
- `scripts/export_revenue_truth.py` lists no small account and no Amazon in its order revenue. It did not before.
- `scripts/generate_distressed_scenario.py` now needs `order_lines` and `shipment_lines` in its SQLite baseline. No baseline
  file is on this machine, so the script is tested on a made-up one only.
