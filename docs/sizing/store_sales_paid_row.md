# Draft for the registry: store sales at the prices paid

U11 slice 9, 2026-12-23. For the coordinator to register in the spec. The owner signs it at U11's close. The spec is not edited here.
Why a row of its own: owner, 2026-12-23, spec DECISIONS#u10-a104-name; owner queue 20261223-2023, ruled by the reviewer, for owner review.

- **Name:** Store sales at the prices paid. Never "store sales" or "scan revenue" alone.
- **What it is:** what shoppers paid for every unit scanned, promotions included, before tax. The independents at their reporting share, and Costco out, as A1.04 has them.
- **Unit:** $M a year. **Denominator:** none; a dollar total.
- **Formula:** the sum over scanned units of the price paid. Off promotion that is A3.02 and A3.27's shelf price for the size, banner and year. On promotion it is that
  price less the event's depth, to the cent, and never under the account's wholesale (A3.11), but for its loss leaders.
- **Depends on:** A1.04, A7.18 (events and depth), A7.17 (lift and dip), A4.18 (stores that run it), A7.04 (doors), A3.02, A3.04, A3.11.
- **Tier:** derived, as A1.04. **Drives:** the canon's `revenue.retail_scan.*` and `price.retail_avg_unit`.
- **Two endpoints:** no. **First order:** A1.04 is not on the list, so neither is this. The owner may put it there.

## Figures, derived

Twelve run seeds, registry rates, offline (`docs/sizing/promo_response.py seeds`). No built world is behind them.

| $M | 2023 | 2024 | 2025 |
|---|---|---|---|
| Store sales at everyday shelf prices (A1.04) | 45.49 | 56.88 | 61.49 |
| Less the price cuts on promotion | 3.33 | 4.16 | 4.45 |
| **Store sales at the prices paid** | **42.16** | **52.72** | **57.04** |
| Paid under everyday, % | 7.34 | 7.31 | 7.25 |

A1.04's own printed centre is U10's ($45.40M / $56.84M / $61.38M, not merged here). Register the paid row after that merge, on its centre, and print the bridge again.

## The bridge to A1.04

Everyday dollars, less (everyday price less price paid) x units on promotion, is the dollars paid. It closes to the cent on every store, size and week
(`tests/scan_revenue.py`, `bridge_problems`). Units are the same in both rows. A7.17's lift moves units between weeks and sizes and is in neither difference.

## What it must not say

- That promotions raised a year's units. The chain's units a year are held to A7.03's.
- That Cinderhaven pays the whole cut. It pays A4.13's allowances on wholesale. The chain carries the rest (owner, 2026-12-23).

## The check that no page prints the two without both names

It belongs in two places, because no one repo sees every page.

1. **The spec's sweep**, for the spec's own pages. It reads both rows' figures from the registry. Design only.
2. **The consumer canon gate** (`check_canonical_drift`), for every consumer's pages. It reads the canon's `revenue.retail_scan` and A1.04 from the vendored bundle. Design only.
3. **This repo's pages: built.** `tests/scan_revenue_names.py`, run in the fast tier by `tests/test_scan_revenue_names.py`. Both others can take its `problem()` as it stands.

Proven able to fail: a page with both figures and neither name, with one name only, in whole dollars or in millions, and with the name split across lines or tags. A page with one figure alone passes.
**Its limit:** it knows a figure by the way it is printed, to the dollar or to $0.1M or $0.01M. A chart with no printed figure, or a rounding to $1M, gets past it.
