# U11 slice 9: map, hold list and build plan

2026-12-23. Design only: no generator changed. Every figure is expected, from registry rates, offline. Nothing comes from a built world, a truth
table or an injected error. Sizes: `promo_response.py`, `promo_claims.py`, `promo_cash.py`, `over_settlement.py`. The five questions, ruled 2026-12-23 by the reviewer,
for owner review, and what each settled:

| | Ruling | What it settled |
|---|---|---|
| Q1 | `20261223-2020-U11-trade-sum-against-a414` | costs and claims sit inside the card; the owner then took A4.13's rates on wholesale |
| Q2 | `20261223-2021-U11-kehe-chargeback-cycle` | monthly, as A4.30, for every distributor |
| Q3 | `20261223-2022-U11-trade-claim-size-and-evidence` | one claim a wrong event, at its own event's cost, five factors |
| Q4 | `20261223-2023-U11-promo-lift-in-store-sales` | `dollars_sold` is what was paid; A1.04 stays at the everyday shelf |
| Q5 | `20261223-2024-U11-over-settlement-is-not-built` | U11 builds it, in slice 9, last. Its form is a new question, 20261223-2140 |

## 1. What is there and what is missing

| Thing | Written today by | What the rows ask | Missing |
|---|---|---|---|
| Events | `seed_promo_calendar.promotions` -> `raw.promotions` | A7.18, A3.10, A3.24 | nothing; `promo_cost` is empty |
| MCB windows | `mcb_windows` -> `raw.distributor_mcb_windows` | A7.18, A4.13, a calendar month | claims on them (A4.30) |
| Store sales | `seed_scan_data`, no promotion read | A7.17 lift and dip, A7.16 merchandising, A4.18 execution | all of it |
| Promo price | none: dollars are units x everyday shelf | everyday x (1 - depth), floored at wholesale; A3.11 | the price, the floor, a loss-leader record |
| `truth.promo_events` | an empty table | baseline, lift, dip, transfer, noise, `promo_id`, merchandising type | the last two columns; the writer |
| Trade on remittances | `seed_retailer`, `seed_distributor`, `seed_small_accounts` | A11.29's card, all of A4.14's 14% | the events named inside it |
| Billback deductions | the old random draw, kept as `promo_billback` (`seed_deductions.KEPT`) | A4.31's claims only | retires. Today it is charged on top of the card |
| Wrong claims | none | A4.18 phantom 4.5%, funded twice 3.0%; A4.33 2% at the wrong rate | all of it |
| Over-settlement | none | A4.15, in A9.02 already | Q5 |

**Who reads what**

| Table | dbt, canon and scripts | Tests | Consumer repos (CONSUMER-READ-MAP.md) |
|---|---|---|---|
| `raw.promotions` | `stg_promotions`, `fct_promotions`, `int_loaded_contribution_by_sku`, `int_shelf_space_cost_by_sku`, `mart_channel_contribution`; `canonical_gather.sql` `trade.promotional_spend` | `promo_calendar.py`, parity rows | the-question-engine, production-demand-forecast, product-data-health-audit, retail-velocity-decision-tool, trade-spend-data-diagnostic, trade-spend-leakage, where-the-money-comes-from |
| `raw.scan_data` | `stg_scan_data`, `fct_scan_data`, `fct_distribution`, `mart_sku_scan_totals`, `mart_quarterly_sppd`, `int_cannibalization_pairs` and more | `scan_revenue`, `scan_draws`, `shelf_expectation`, `price_invariants`, `season`, `week_bias`, `door_bias` | spinrate, voidfinder, sku-rationalization-framework, slotmath-fair-share and those above |
| `promo_billback` rows | `canonical_gather.sql`, `check_canonical.py` | `rate_queries`, `trade_share`, `trade_terms`, `structural_deductions`, `deduction_types`, `seed_disputes` | trade-spend-data-diagnostic, retailer-deduction-recovery |
| `trade_allowance` | both reconciliation marts, `int_all_remittances`, `trade.structural_allowance` | `trade_share`, `trade_terms` | through the marts |
| `raw.distributor_mcb_windows` | none | `promo_calendar.py` | none |

Three faults a reader would hit the day `promo_cost` fills, all fixed in this slice:
- `mart_channel_contribution` takes retailer trade from `promo_cost` alone and gives distributors zero. It must read the remittances' card.
- `trade.structural_allowance` and `trade.promotional_spend` overlap once events sit inside the card. They must never be added.
- `dollars_sold` stops being units x everyday shelf. Any reader that divides one by the other gets the price paid.

## 2. The hold list

Each cost gets its own hold test before its switch goes on. The registry's hold is 2024-11-28. $9K paid on day one leaves it there; $10K moves it to
2024-11-15. For money paid later the room ends between $10K and $15K. Return freight has already used it.

| Cost or cash effect | 2023 | 2024 | 2025 | Does a signed row carry it? |
|---|---|---|---|---|
| Retailer billbacks, middle rate | $979K | $1,251K | $1,270K | **Yes.** A4.14's 14%, already on every remittance |
| Off-invoice and scan-down, middle rates | $488K | $593K | $629K | **Yes.** A4.14 |
| MCBs | $401K | $536K | $658K | **Yes.** A4.14 |
| Walmart's EDLP allowance (3%) | $263K | $346K | $372K | **Yes.** A4.14, through A11.29 |
| Coop and MDF (1.5%) | $488K | $609K | $701K | **Yes.** A4.14 |
| Invalid trade claims | $231K | $289K | $332K | **Yes.** A4.31 sits inside A4.14's trade, only if they are taken out of the card |
| Settling above the card (A4.15) | $508K | $638K | $740K | **Yes.** Inside A9.02, adds nothing. Built, off (section 9) |
| Money won back on wrong claims | +$18-69K | +$18-93K | +$19-109K | A4.08 carries a rate; cash in, not a cost |
| Price cut on the shelf | $3.3M | $4.2M | $4.5M | Not Cinderhaven's cash: the retailer's till |
| KeHE claiming every two weeks (only if Q2 says so) | $3K sooner | $5K sooner | $5K sooner | **No.** Timing, once. The only item here outside a signed row |
| Orders moving between months | see below | | | **No.** Timing. The goods for them are a hold line of their own, below |

The money won back is the range of Q3's cases A to C, with every valid claim weak, less the same build with no trade claims. As ruled, one claim a
wrong event on its own kind of account, it is $24K / $39K / $44K.

**If the claims or event costs were added on top of the card, all of them would be new cost and the hold would move.** The build's first test is that
a remittance's net does not change by a cent when they are written.

**By month to 2024-11-30.** Seed 0, middle rates, expected, $. The first four columns are inside the card; the claims are at A4.31's dollars on
A7.19's months. The fifth is what the lift does to retailers' ordered dollars, running total, which restarts at zero each January.

| Month | Billback | Off-invoice | MCB | Wrong claims | Orders, to date |
|---|---|---|---|---|---|
| 2023-01 | 45,216 | 4,830 | 24,138 | 18,927 | -148,751 |
| 2023-02 | 71,776 | 16,558 | 27,138 | 17,657 | -96,497 |
| 2023-03 | 72,990 | 50,069 | 34,026 | 19,158 | -10,867 |
| 2023-04 | 135,149 | 40,973 | 32,800 | 18,658 | 183,693 |
| 2023-05 | 166,428 | 17,261 | 36,443 | 19,775 | 230,447 |
| 2023-06 | 66,614 | 7,598 | 33,949 | 19,062 | 268,689 |
| 2023-07 | 132,499 | 51,555 | 47,446 | 19,678 | 366,684 |
| 2023-08 | 110,617 | 33,997 | 33,880 | 19,698 | 398,785 |
| 2023-09 | 144,145 | 21,060 | 42,496 | 18,889 | 431,779 |
| 2023-10 | 45,238 | 17,355 | 32,233 | 19,524 | 323,760 |
| 2023-11 | 24,354 | 30,824 | 28,597 | 19,640 | 100,096 |
| 2023-12 | 51,518 | 14,499 | 27,581 | 20,410 | 0 |
| 2024-01 | 60,447 | 24,950 | 22,063 | 23,659 | -189,710 |
| 2024-02 | 57,062 | 7,781 | 36,192 | 22,071 | -358,972 |
| 2024-03 | 80,374 | 8,283 | 61,379 | 23,948 | -351,041 |
| 2024-04 | 154,911 | 21,264 | 47,359 | 23,322 | 15,560 |
| 2024-05 | 93,649 | 65,785 | 59,562 | 24,718 | -183,600 |
| 2024-06 | 151,612 | 46,799 | 70,463 | 23,828 | 48,033 |
| 2024-07 | 222,592 | 12,944 | 38,635 | 24,598 | 191,509 |
| 2024-08 | 174,820 | 8,651 | 55,133 | 24,622 | 130,668 |
| 2024-09 | 98,366 | 10,306 | 36,102 | 23,611 | 130,205 |
| 2024-10 | 98,776 | 32,514 | 39,272 | 24,405 | 127,906 |
| 2024-11 | 111,900 | 58,280 | 36,085 | 24,550 | 72,153 |
| **To date** | 2,371,054 | 604,136 | 902,973 | 494,406 | |

- Scan-down, EDLP and coop have no month of their own. They follow gross.
- Over six run seeds the orders' running total at its lowest is between -$74K and -$467K, and at 2024-11-30 between +$46K and +$208K. The registry's ledger
  takes its months from A7.19, not from orders, so its hold does not read this. No generator builds a cash ledger that would (ruling 2024 and a search
  of `generation/` and `sql/`), so the lift's hold line is the goods, next. The lift's switch stays off until that line is ruled.
- **Corrected: goods bought move the hold.** This line said "under $4K a year". That is a whole year's net, and the hold falls inside a year. The lift
  has two hold lines. Neither is a pass mark, and both go in the close table. The registry's hold is 2024-11-28.

| Run seed | (a) More goods to 2024-11-28 | (a) First hold | (b) First hold | (b) Largest net shortfall, and its day |
|---|---|---|---|---|
| 0 | $45,133 | 2024-11-15 | 2024-11-29 | $306,062 on 2024-05-10 |
| 1 | $89,650 | 2024-11-14 | 2024-11-29 | $559,256 on 2024-08-27 |
| 2 | $35,216 | 2024-11-28 | 2024-11-28 | $338,888 on 2023-12-26 |
| 3 | $20,688 | 2024-11-28 | **2024-11-13** | $362,785 on 2024-09-13 |
| 4 | $96,113 | 2024-11-15 | 2024-11-30 | $372,937 on 2023-03-03 |
| 5 | $88,429 | 2024-11-15 | **2024-11-13** | $287,491 on 2024-10-22 |

  - **(a) Goods only, receipts left out:** the catalogue's cost with no A9.16 index or A9.17 tariff, paid on the order day. `promo_cash.py PATH goods`.
    It moves the hold on four seeds of six. The first print, five of six and $30K to $103K, left out UNFI's leg of Whole Foods.
  - **(b) The lift's line, net** (owner queue 20261223-2245, point 1): goods at the ledger's cost and terms, less what the same orders bring in after the
    card and A4.01. `promo_cash.py PATH net`. The method is in DECISIONS and was committed before its first run. It moves the hold 15 days earlier on two
    seeds, leaves one, and moves it one or two days later on three. No credit is taken for a larger borrowing base.
  - The note was not run on either. No signed row carries the lift's timing.

**The registered 30 seeds, 1720 to 1749** (platform DECISIONS, PR 86; run once on 2026-12-24 at 891c0af, whose line at seed 0 is byte for byte
4011da7's; `promo_hold_seeds.py`). Not a gate: nothing is resized, re-dated or dropped because of it. For the close table. Signed: 2024-11-28.

| | Earlier | The same | Later | Earliest | Latest |
|---|---|---|---|---|---|
| (b) The lift's line, net | 12 | 2 | 16 | 2024-10-31 | 2024-12-15 |
| (a) Goods only, receipts left out | 21 | 6 | 3 | 2024-11-13 | 2024-11-29 |

| (b) Net: first hold | Seeds | Which |
|---|---|---|
| 2024-10-31 | 1 | 1749 |
| 2024-11-11 | 1 | 1734 |
| 2024-11-12 | 1 | 1737 |
| 2024-11-13 | 2 | 1728, 1747 |
| 2024-11-14 | 1 | 1727 |
| 2024-11-15 | 5 | 1731, 1732, 1742, 1743, 1748 |
| 2024-11-27 | 1 | 1733 |
| 2024-11-28 | 2 | 1730, 1739 |
| 2024-11-29 | 4 | 1721, 1722, 1736, 1746 |
| 2024-11-30 | 4 | 1729, 1735, 1741, 1745 |
| 2024-12-12 | 1 | 1744 |
| 2024-12-13 | 4 | 1720, 1723, 1724, 1738 |
| 2024-12-14 | 2 | 1726, 1740 |
| 2024-12-15 | 1 | 1725 |

| (a) Goods only: first hold | Seeds | Which |
|---|---|---|
| 2024-11-13 | 1 | 1748 |
| 2024-11-14 | 10 | 1720, 1721, 1723, 1724, 1725, 1726, 1729, 1732, 1740, 1743 |
| 2024-11-15 | 10 | 1727, 1731, 1736, 1737, 1738, 1741, 1742, 1744, 1745, 1746 |
| 2024-11-28 | 6 | 1722, 1728, 1730, 1734, 1735, 1749 |
| 2024-11-29 | 3 | 1733, 1739, 1747 |

- If A4.31's 9% flow were replaced by the calendar's 4.26%, the hold would stay and the owners' note would print $6.12M, not $6.00M (Q1).

## 3. Build plan

Every step is behind a switch that is off, and with it off every table hashes as today. Streams are one per mechanism (principle 11). `PROMO_SEED` 1200 is
taken; 1201 to 1205 are used here (1205 is a distributor's claim lag).

| # | Commit | Module and stream | Switch | Tables that move when on |
|---|---|---|---|---|
| 1 | The two missing columns on `truth.promo_events`; a loss-leader record for A3.11 | `sql/truth_schema.sql`, `truth_writer` | none, empty | none |
| 2 | The response: which stores execute, merchandising type, lift, dip, own-size transfer, promo price with its floor | new `seed_promo_response.py`; 1201 execution (event, store), 1202 merchandising (event, store, week) | `RESPONSE_ON` | none by itself |
| 3 | The scan seeder reads it: `expected` before the solve, the price at the row | `seed_scan_data.py`. No draw is added to `SCAN_SEED`, so a week with no event keeps its uniform | same | `raw.scan_data`, `truth.promo_events`, then every order, shipment, deduction and run after it |
| 4 | Phantom and double-funded events marked, the mark in truth only, A4.18's midpoints. A phantom shows no price and no lift in raw | `seed_promo_calendar.py`; 1203 | `MARKS_ON` | `truth.promo_marks` |
| 5 | `promo_cost` = promoted units x wholesale x A4.13's rate, after orders exist | new `seed_trade_claims.py`, in the assessment step | `CLAIMS_ON` | `raw.promotions.promo_cost` |
| 6 | Claims: wrong events and A4.33's wrong rates as deductions, taken out of the card; the old random billbacks retire | same; 1204, wrong rate (claim) | `CLAIMS_ON` | both deduction tables, both remittance tables' split, disputes |
| 7 | Marts and canon: trade from the card, events as a named part, the bridge as named lines and a shortfall (owner, 2026-12-23) | dbt, `canonical_gather.sql`, `check_canonical.py` | none | trade columns only |
| 8 | Over-settlement, U11's, last in this slice; form in question 20261223-2140 | orders, remittance writers | `OVERSETTLE_ON` | remittances, net cash |
| 9 | Switches on, one at a time, each with its own hold test; hash baselines re-recorded | | | as above |

**Tests, each with a planted failure**
- Response: 20% off lifts 79%; the dip is 15%; a chain-year's sauce units equal A7.03's; a store that does not execute shows neither lift nor price.
- Price: `dollars_sold` = units x price paid, to the cent; no promo price under wholesale without a ledger row; clamp share at most 8%, loss leaders at most 2%.
- Share on promotion against A7.16 in 2023 and 2025.
- Cost: `promo_cost` = its units x its rate; the bridge from events to 14% closes to the cent.
- Claims: 4.5%, 3.0% and 2% of their bases, counted by distinct error; each claim is a partner's own error in truth, and no raw column says so.
- Net remittance is the same to the cent with `CLAIMS_ON` on and off, but for what disputes win back.

**What each expected red becomes**

| Today | After |
|---|---|
| `Trade promotions` parity | green at commit 7: A7.18's types and count band |
| `Promo response` parity | half green at commit 3. The mechanisms pass; **A7.16's share stays red**, about 36 / 37 / 36% against 25 and 32 (Q4), before the phantom events come out; section 11 |
| `price_invariants` OWED, promo retail | leaves the list. The promoted club wholesale stays owed: A7.18 gives Costco no events |
| `promo_calendar` "costs" check | follows `CLAIMS_ON`: off, every cost is empty; on, every event carries its own `event_cost`, to the cent |
| A9.18's "within 2%" | red until its wording changes (Q1). The bridge below says what is left |
| A4.31's dollars | new red, about half built, if Q3's case A is ruled |
| A4.07's blend gate | not re-centred. The owner signs one figure at close |

**What waits for U10's merge** (`origin/u10-one-table`)
- Commit 3's switch. A1.04's centre ($45.40M / $56.84M / $61.38M) and `tests/shelf_expectation.py`'s fixture change there, and slice 9 adds the promo price to both.
- `tests/scan_revenue.py`: U10 adds the even-shelves key. Slice 9 splits the check into the everyday value and the price paid. Same functions, so a real conflict.
- The vendored bundle, `COVERAGE_KEYS` in `seed_config.py` and the world hashes: re-made after the merge, never merged by hand.
- A trial merge today conflicts only in `DECISIONS.md` and `tests/fixtures/costing_world_u9.json`. U10 does not touch the scan, calendar, remittance, deduction or
  dispute seeders. Commits 1, 2, 4, 5 and 6 can start before it.

**After the lift is on, 30 seeds must be read again for:** A5.11 and A5.21 (the rate is not solved again), the season's expected month, `week_bias` and `door_bias`, A7.32,
and A10.16's spread.

**Not checked:** how many drawn plant weeks are refused with the lift on; anything in a built world; KeHE's and UNFI's own supplier documents.


## 4. The 14% as named lines, and the shortfall

**2026-12-24: the figures below are from before the calendar was accepted.** On the accepted one the shortfall is $1,893K / $2,285K / $2,781K, 5.82 / 5.62 / 5.95% of gross (GitHub run 51633770315; DECISIONS, 2026-12-24).

Owner, 2026-12-23: named lines, each on its own row, nothing typed to fill the gap, and what is left shown. `promo_response.py bridge`, the mean of 12 run
seeds, registry rates, offline. $000, 2023 / 2024 / 2025, against A11.29's card.

| Line | Row | $000 | Of gross |
|---|---|---|---|
| billback | A4.13 | 979 / 1,251 / 1,270 | 3.01 / 3.08 / 2.72% |
| off-invoice | A4.13 | 299 / 356 / 382 | 0.92 / 0.88 / 0.82% |
| scan-down | A4.13 | 190 / 238 / 246 | 0.59 / 0.59 / 0.53% |
| distributor chargeback on deals, MCB | A4.13 | 401 / 536 / 658 | 1.23 / 1.32 / 1.41% |
| everyday allowance | A4.13 | 263 / 346 / 372 | 0.81 / 0.85 / 0.80% |
| ad, display and other coop | A4.13 | 439 / 548 / 631 | 1.35 / 1.35 / 1.35% |
| swell in lieu of returns | A4.30, A11.13 | 102 / 150 / 184 | 0.32 / 0.37 / 0.39% |
| **shortfall** | none | **1,876 / 2,262 / 2,799** | **5.77 / 5.57 / 5.99%** |
| **the card** | A11.29 | **4,550 / 5,688 / 6,541** | **14.00 / 14.00 / 14.00%** |

- Coop is on each account's own wholesale dollars. On all of gross, its row's base, it is $49K / $61K / $70K more, for online sales no retailer advertises.
- **Swell is new here.** Section 2's sum left it out. A11.13 rules it an allowance on the trade side at UNFI and KeHE.

By account, $000. **Only Kroger's rate is signed (A11.29's band).** Every other account's card is the shared residual, no observation of that account, so its shortfall
is only as good as that residual.

| Account | Card | Named lines | Shortfall | Shortfall, % of its wholesale | Rests on |
|---|---|---|---|---|---|
| Kroger | 1,108 / 1,196 / 1,195 | 505 / 539 / 541 | 603 / 657 / 654 | 9.4 / 9.5 / 9.4 | a signed band |
| Walmart | 1,324 / 1,747 / 1,889 | 1,061 / 1,436 / 1,518 | 263 / 311 / 371 | 3.0 / 2.7 / 3.0 | the residual |
| WF | 618 / 665 / 640 | 242 / 264 / 248 | 376 / 401 / 392 | 9.2 / 9.1 / 9.3 | the residual |
| Regional | 441 / 499 / 512 | 257 / 286 / 292 | 184 / 213 / 220 | 6.3 / 6.5 / 6.6 | the residual |
| Sprouts | 0 / 194 / 256 | 0 / 76 / 100 | 0 / 118 / 156 | - / 9.2 / 9.3 | the residual |
| Costco | 0 / 0 / 352 | 0 / 0 / 35 | 0 / 0 / 317 | - / - / 13.7 | the residual |
| UNFI | 530 / 776 / 1,024 | 333 / 486 / 639 | 197 / 290 / 385 | 5.6 / 5.7 / 5.7 | the residual |
| KeHE | 353 / 527 / 576 | 221 / 329 / 360 | 132 / 198 / 216 | 5.6 / 5.7 / 5.7 | the residual |
| DPI | 88 / 0 / 0 | 45 / 0 / 0 | 43 / 0 / 0 | 7.3 / - / - | the residual |
| small | 88 / 83 / 96 | 9 / 8 / 9 | 79 / 75 / 87 | 13.6 / 13.7 / 13.7 | the residual |

**Beside the 14%, not in it.** A4.14 is signed "excluding slotting and free-fill", and A9.02 has both on lines of their own.

| $000 | 2023 | 2024 | 2025 |
|---|---|---|---|
| Slotting, Kroger (A4.16) | 180 | 180 | 180 |
| Slotting, Regional (A4.16) | 0 | 3.5 | 3.5 |
| Free-fill, Whole Foods (A4.17) | 75 | 79 | 84 |
| Free-fill, Sprouts (A4.17) | 0 | 145 | 0 |
| Free-fill, the distributors' stores (A4.17) | 32 | 48 | 58 |

They would not fill the shortfall if they were inside: $287K / $455K / $326K against $1.9M / $2.3M / $2.8M.

**Rows read for a trade line inside the 14%:** A4.13, A4.14, A4.15, A4.16, A4.17, A4.29, A4.30, A4.31, A4.33, A9.02, A9.09, A9.11, A9.15, A9.18, A11.13, A11.14, A11.29.
Only swell was missing. Not trade: UNFI's 2% quick-pay (A9.11, a payment term), broker commission (A9.09, opex), Amazon's advertising (A11.30, not wholesale), A4.15 (above
the 14%, not in it), A4.31 (part of the billbacks and MCBs, never added). No row gives an everyday allowance outside Walmart, a display fee, or a distributor
program other than MCB and swell.

**A4.31's 9%, for the close table.** No row derives it. It does two jobs: the share the claims are taken off (A4.31), and the billback and MCB flow the ledger
takes off remittances. The calendar makes 4.25 / 4.40 / 4.13%.

| Flow, % of gross | 4.26 | 6 | 9 (now) | 14 |
|---|---|---|---|---|
| The owners' note | $6.12M | $6.07M | $6.00M | $5.87M |

The hold is 2024-11-28 at each, and EBITDA does not move.

## 5. The claims as built

One claim a wrong event at its own event's cost; billback claims on retailers, MCB claims on distributors; five evidence factors. `promo_claims.py`, 12 made-up windows.

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| Claims a year | 86 | 64 | 64 |
| Claims, $000 (A4.31 prints 231 / 289 / 332) | 109 | 141 | 152 |
| Won back in all, weak evidence on every deserved deduction (the owner's answer), $000 | 96 | 128 | 151 |
| Won back in all, as built today, $000 | 111 | 145 | 172 |

- Recovered per disputed dollar: **17.6%** with weak evidence, 20.0% as built. On the partner's own errors, 35.4%. A4.07 prints 32.8% and 51%.
- Spec's ledger, both ways: hold 2024-11-28, note $6.00M, EBITDA as signed. The ledger already has $89K / $106K / $126K won back.

**A4.02's three buckets, dollars, by year.** A4.01's pool at its signed rate split by A4.32, plus the claims.

| | 2023 | 2024 | 2025 | A4.02 prints |
|---|---|---|---|---|
| Partner's own errors | 19.1% | 18.4% | 17.5% | 20 |
| Cinderhaven's | 35.0% | 35.3% | 35.7% | 35 |
| Structural | 45.9% | 46.3% | 46.8% | 45 |
| Partner's own errors, had A4.31's dollars been reached | 24.9% | 23.4% | 22.3% | 20 |

No check in this repo reads A4.02 on a world, and its row prints no tolerance. The partner's own share is under the row by 0.9, 1.6 and 2.5 points; at A4.31's own dollars it would be over by 4.9, 3.4 and 2.3. It takes
A4.01 as signed, and the built pool is still under it (DECISIONS, A4.01's expected red).

**Close table, A4.02:** at A4.31's own dollars the partner's share is 24.9 / 23.4 / 22.3%; as built, at the registry's rates, 19.1 / 18.4 / 17.5%; the
row prints 20 / 35 / 45 with no tolerance. `tests/a402_split.py` reads the built split on a world. It has no pass mark, and its figures stay in the
truth-side store on this PC.

**Close table, the old billbacks' retirement.** The old random billbacks sat on top of the card, and stop when the claims' switch goes on. Net cash in the
built world rises by about $88K / $111K / $129K. This is a correction to the world, not a saving. **Hold line: none, the spec's ledger never had them.** It is
never set against a cost (owner queue 20261223-2245, point 4).

### Every claim as a row, right and wrong alike

**2026-12-24: the tables below are on the old payment days.** Accounts now pay on A9.11's (PR 92). `all_claims.py`, run on GitHub on both: claims that go to a later payment, 7.4 a world where it was 19.0. A4.07's blend 17.7%, and it does not move.

Owner queue 20261223-2245, point 3, and 20261223-2316 (**ruled by the reviewer, for owner review**). `docs/sizing/all_claims.py`: six run seeds, 40 made-up
sets of payment days and wrong claims each. Expected, from rates; no world is read.

**The rule.** Claims are placed in the order of their days, never by whether they are right. Each goes on its account's first payment from its day on that has
room for it, else the next. One that finds none before the ledger or the account ends is not written. A wrong rate is one whole row. A double-funded event is two rows.

**How many wait for a payment with room, and how long** (2,306 to 2,320 claims a world):

| Run seed | Claims that wait, a world | Days, middle | Days, longest | Into another year |
|---|---|---|---|---|
| 0 | 16.5 | 29 | 333 | 1.6 |
| 1 | 12.5 | 26 | 52 | 3.9 |
| 2 | 8.4 | 24 | 111 | 0.6 |
| 3 | 25.1 | 24 | 216 | 0.4 |
| 4 | 16.2 | 25 | 57 | 0 |
| 5 | 8.8 | 25 | 58 | 0 |

**Not written, a world, by kind** (close table; nowhere in raw):

| | Right | Phantom | Double-funded | Wrong rate |
|---|---|---|---|---|
| No payment left before the ledger's or the account's end | 121 to 132 | 5.6 to 7.2 | 3.7 to 4.5 | 2.1 to 2.6 |
| Payments left, all full | 0 to 0.6 | 0 to 0.1 | 0 to 0.1 | 0 to 0.03 |
| Larger than any payment left could hold | 0 to 1.0 | 0 to 0.05 | 0 to 0.03 | 0 to 0.05 |

**To bring:** the last two rows are not "the ledger ended". The full ones are mostly Walmart's, on the ledger's last payments. The last row's 1.0 is one event on
run seed 1: one right Walmart claim of about $200K, larger than any Walmart payment's allowance, with 15 to 17 payments left. It never fits, on that seed, whatever the draws.

| Rows and dollars a year | 2023 | 2024 | 2025 |
|---|---|---|---|
| Retailers, every claim | 153 to 168, $0.83M to $1.05M | 204 to 229, $0.93M to $1.53M | 235 to 240, $1.18M to $1.37M |
| Distributors, every claim | 589 to 615, $0.31M to $0.34M | 485 to 505, $0.50M to $0.54M | 447 to 470, $0.61M to $0.67M |

**A4.07's blend with points 1 to 4 together: 17.6% before, 17.6% as ruled** (`promo_claims.py`, 48 windows). A second reading, each claim at its own event's size,
all six seeds: 17.5% before and after (down 0.06 points, standard error 0.02). It does not leave 17.6%, so it is built.

## 6. Canonical figures that move when the lift goes on

| Key | Move, 2023 / 2024 / 2025 |
|---|---|
| `revenue.retail_scan.*` | -7.3 / -7.3 / -7.3%, or -$3.3M / -$4.2M / -$4.5M |
| `revenue.retail_scan.ttm_through_2025_12_27` | about -7.3% |
| `price.retail_avg_unit.cy2025` | about -7%: the price cuts, and a little the other way as the lift moves the mix of sizes sold |

Every figure cited off `dollars_sold` moves with them. The figures in the canon today are from the old world, so the close table shows the new world's own two values, off and on.

The share on promotion, in three steps, against A7.16's 25% and 32%: no lift 27.7 / 28.6 / 27.9%; only the stores that run it 21.5 / 22 / 21.6%; with A7.17's lift 36.0 / 36.9 / 36.4%.
A store that does not run an event sells at the everyday price, which takes about 8 points off the last figure's every-store reading.

## 7. Canonical keys that change meaning when the claims go on

For the close table. A trade claim is a part of its payment's trade allowance, so a total that holds both counts it twice. The gather reads which rows are claims
from dbt (`int_all_deductions.inside_trade_allowance`), so there is no new switch. With the claims off every key means what it means today.

| Key | Today | With the claims on |
|---|---|---|
| `deductions.retailer_total.*`, `.retailer_rows.*` (years and all time) | every retailer deduction | claims left out |
| `deductions.distributor_total.*` | every distributor deduction | claims left out |
| `deductions.cross_channel_total`, `_rows`, `_uncontested_total`, `_uncontested_rows`, `_annualized` (all time) | both channels, every type | claims left out |
| `deductions.retailer_types.all_time` | distinct types | one fewer: `promo_billback` is out |
| `deductions.promo_billback.*` | the old random billbacks, on top of the card | **retired, not printed** |
| `trade.claims_inside_allowance_retailer.*`, `_distributor.*` | not printed | **new:** every claim, right and wrong. Inside the allowance, never added to it |
| `deductions_recovery.retailer_recovery_rate`, `.cross_channel_recovered_per_deduction_pct`, `.cross_channel_dispute_rate_pct` | over every deduction | claims out of both sides |
| `deductions_recovery.cross_channel_recovered_per_disputed_pct` | recovered over whole deductions disputed | recovered over `disputed_amount`, every dispute, claims' too |
| `recoveries.retailer_amount.*`, `disputes.cross_channel_filed`, `.cross_channel_recovered` | every dispute | the same: disputes over claims are in them |
| `deductions.operational_waste_ex_billback.*`, `trade.op_waste_*` | no billbacks | the same |

- The old key's documented values are production's. U12 takes them out of `canonical_values.yml` when it relocks.
- The gather now needs this branch's dbt models and `disputed_amount`. It fails on a database built before them, so U12 rebuilds first.
- `scripts/export_revenue_truth.py` still totals every type. It is not a canon source. U12 decides.
- With the claims on, deduction ids are renumbered, so which deductions were first typed wrong or late (`seed_deduction_types`) is drawn again. Off, no id and no draw moves.

## 8. For U12's Depends-on: consumers that count trade twice

A `promo_billback` row is a part of its payment's `trade_allowance`: never add the two. Six repos do, and each must change before the go-live, not before the claims' switch.
Read, not touched. `trade-spend-leakage`: `move5_accrual` adds billback rows to the remittances' `trade_allowance`; drop the rows. Its `move3` tests treat every billback as
suspect, and most will now be right ones. `trade-spend-data-diagnostic`: its billback and ghost-promotion tabs stand beside trade; show them as a part of it, and expect right claims
among them. `channel-profitability-analysis`: takes the 14% card and then deductions by type; leave `promo_billback` out of the second. `contract-to-cash`: its deduction count, total
and stages take every type; leave it out. `where-the-money-comes-from`: prints `promo_billback` as a deduction beside trade; show it inside trade or drop it. `the-question-engine`: its
first question sums every type over order value; leave it out. Its tenth divides recoveries by the whole deduction; divide by `disputed_amount`. A seventh,
`retailer-deduction-recovery`, is not in the ruling's six: its totals, flow chart and recovery rate read `int_all_deductions` whole. It needs `inside_trade_allowance` rows left out and
`disputed_amount` as the disputed dollars. `int_all_deductions` and `int_all_disputes` carry both columns.

**`trade.structural_allowance.*` changes its basis** (section 9): accrued, by PO date, where it was the day paid. Five repos vendor it in `reference/canonical_values.json`: `cost-of-saying-yes`,
`graded-answers-audit`, `MsShawnP`, `price-point-architecture`, `voidfinder-sales-penetration`. No other file in the five names it, page templates included (searched 2026-12-24). It moves with U12's rebuild,
through the drift gate, with the label "accrued, by PO date". Any page that prints it later carries the label.

**No page prints A7.19's index or its bands beside scanned units** without saying which is everyday sales and which is sales as scanned.

## 9. Canonical figures and mart columns the over-settlement changes

**2026-12-24: the excess's sizes here are on the old payment days, and the last-day rule is gone.** Accounts now pay on A9.11's (PR 92), and a payment due after the window is not written.
`over_settlement.py`, run on GitHub on A9.11's days, expected and not built:

| The excess, $ | 2023 | 2024 | 2025 |
|---|---|---|---|
| Signed (A9.02) | 508,363 | 637,935 | 740,076 |
| Expected in the built world | 383,636 | 612,572 | 720,004 |
| Under the signed | 124,727 | 25,363 | 20,072 |
| Of it, small shops | 1,625 | 2,322 | 2,741 |
| Small shops on the rule they had, any later payment | 5,015 | 9,291 | 10,083 |

- **2023 is the lowest because its first takings come late.** January 2023's orders are paid in February or March and their excess is taken at least 30 days after that, and there are no 2022 orders whose excess would fill the months before. The
  signed year carries the end of 2022. A9.11's days are longer than the old ones for the largest accounts, so the gap is wider than it was.
- **After the window's last calendar year,** on 1 and 2 January 2026: $8,100.
- **Never taken, retailers and distributors:** $96,293 whose own payment does not come inside the window, and $84,710 with no payment after their own.
- **Never taken, small shops:** $2,018 whose own payment does not come inside the window, $5,648 with no payment after their own, and $17,750 with none 30 to 60 days on. They take it inside those days or never (owner queue 20261224-0705), so their
  longest lag is 60 days.
- **Close table, in words:** small shops rarely pay inside the window, so they rarely take the excess.

For the close table, old against new. The first line moves with every switch off. The rest move when `OVERSETTLE_ON` goes on. Sizes: `over_settlement.py`, registry rates.

| Figure | Before | After |
|---|---|---|
| `trade.structural_allowance.*` | the card, off retailers' payments, by the day paid | accrued, by PO date: the card, off retailers' orders. The rate does not move. In dollars below |
| `trade.allowance_taken_retailer.*` | not printed | **new:** what retailers' payments took. With the switch off it equals the old key above; on, about 9% / 11% / 12% more |
| `revenue.net_collected_retailer.*` | net of the card | lower by the retailers' part of the excess |
| `total_trade_allowance`, both reconciliation marts | the card, off payments | the card, off orders: the same total, but for a floored payment |
| `total_trade_taken`, both reconciliation marts | not there | **new.** `net_reconciliation_gap` reads it and does not move |
| `mart_channel_contribution` | trade as the payments took it, once the claims are on | lower by the excess, small accounts' too |
| `fct_retailer_payments`, `fct_distributor_payments` | | `net_amount` down, `total_deductions` up by the same cents |

**`trade.structural_allowance.*` in dollars.** The one figure that moves with every switch off: a baseline change, explained. Its label is **"accrued, by PO date"**.
Expected from registry rates, a twelfth of the year a month:

| $ | cy2023 | cy2024 | cy2025, trailing 12m | trailing 24m | trailing 36m |
|---|---|---|---|---|---|
| Before: the card, by the day paid | 3,256,390 | 4,246,900 | 4,807,584 | 9,054,485 | 12,310,875 |
| Now: accrued, by PO date | 3,491,000 | 4,301,360 | 4,844,056 | 9,145,416 | 12,636,416 |
| Moves | +234,610 | +54,460 | +36,472 | +90,931 | +325,541 |

The bridge: the old basis is today's `trade.allowance_taken_retailer.*` while the switch is off, and the difference is each year-end's trade moving to the year it was accrued.

| The excess, $ | 2023 | 2024 | 2025 |
|---|---|---|---|
| Signed (A9.02) | 508,363 | 637,935 | 740,076 |
| Expected in the built world | 416,492 | 626,759 | 732,056 |
| Under the signed | 91,871 | 11,176 | 8,020 |
| Taken over gross, % (accrued: 14.00 every year) | 15.28 | 15.54 | 15.57 |

- **2023's gap, $92K, is named and not typed in.** The signed year carries the end of 2022, and the built world has no 2022 orders.
- **A payment dated the window's last day takes no excess.** Both seeders date there every payment that is due later. Before the fix those payments took about $34K.
- **Corrected:** this section said that money made 2025 $27K too high. The window's last day is **2026-01-02**, not 2025-12-31. The sizing had the wrong day. In a built world the $34K would have sat on
  2 January 2026, in no calendar year. 2025 would never have been over.
- **Never taken: about $153K.** The last months' excess falls after the ledger.
- **Taken late, retailers and distributors:** about 16% of the account-months, the longest 83 days after the month's own payment in a mean world (92 in any of 400). A4.30's line in words: an account that pays monthly takes about one
  month in six on its next payment.
- **Taken late, small shops, on the rule they had until 2026-12-24:** about 72% of theirs, the longest over 500 days. A shop orders a few times a year, so its next payment is far off. It is about $5K / $9K / $10K of the excess.
- **In words:** nobody at Cinderhaven questions the excess, $0.4M to $0.8M a year. Every account is over-taken every month and never under.
- The gather needs the new order column. It fails on a database built before it, so U12 rebuilds first, as section 7 says of the claims.

## 10. Seeds: what is spent and what is reserved

Read this and DECISIONS before proposing a block. A block is registered in DECISIONS before it is drawn, and used once.

| Seeds | For | State |
|---|---|---|
| 0 to 29 | the built worlds, and every sizing's run seeds | in use |
| 1000 to 1659 | offline sets | spent |
| 1660 to 1689 | the season fixture's honest set (`HONEST`, `tests/season_expectation.py`) | in use |
| **1690 to 1719** | **the season fixture's one confirmation block (`CONFIRM`, `tests/season_expectation.py`), if one of its gates is red** | **reserved: never propose it** |
| 1720 to 1749 | the lift's hold line, 30 seeds, the calendar before the fix (`docs/sizing/promo_hold_seeds.py`) | **spent** 2026-12-24 (section 2) |
| 1750 to 1869 | the calendar's own months, 120 seeds, the calendar before the fix (`docs/sizing/promo_months.py`) | **spent** 2026-12-24 (section 13) |
| **1870 to 1933** | **the spike gates' centres, 64 worlds (`tests/spike_expectation.py`, slice 6a)** | **reserved, not drawn** |
| 1934 to 1999 | | free |
| 2000 to 2029, 2100 to 2111 | drawn for a ruling; the season sizing | spent |
| 2200 to 2399, 2400 to 2599 | the season fixture's and the shelf expectation's 200 worlds each | in use |
| **2600 to 2719** | **the calendar's own months on the fixed calendar, 120 seeds (`docs/sizing/promo_months.py`)** | **spent** 2026-12-24 (section 14) |
| **2720 to 2749** | **the lift's hold line on the fixed calendar, 30 seeds (`docs/sizing/promo_hold_seeds.py`)** | **spent** 2026-12-24 (section 14) |
| **2750 to 2779** | **flat's January, 30 seeds of calendars (`docs/sizing/promo_months.py`)** | **held for it, not drawn** (DECISIONS) |
| 2780 to 2999 | the next offline set | free |
| 3000 to 3029 | the plant's calibration (`tests/plant_rate.py`) | spent |
| 3030 to 3059 | A8.20's confirmation | spent 2026-12-24 (main's DECISIONS) |
| **3060 to 3089** | **the next confirmation block** | held: drawn only if a close gate is red, and registered first |
| **3090, 3091** | **the check-first test's rehearsal, two built worlds (`docs/sizing/check_first.py`)** | held: it says pass or fail and no figure |
| 3092 to 3099 | | free |
| 3100 to 3163 | the spike gates' first centres, offline (slice 6a) | **spent** 2026-12-24 |
| 3164 to 3193 | A4.07's confirmation (`tests/draw_checks.py`); 3177 cannot be built | **spent** 2026-12-24 |
| 3194 upward, but for the two lines below | the confirmation blocks after it | free |
| 4000, 4100 to 4115 | slice 6a's model runs | spent |
| 5000 to 5005 | made-up orders for sizings that draw errors (`seed=5000` in by-hand.yml; `docs/sizing/remittance_residual.py`) | in use |

This is the one table. DECISIONS entries that name a next free seed were right on their day; read this for today's.

## 11. What each switch re-records when it goes on

Change none of these before its switch. The seed run's own "moved from the baseline" line is the list of tables that counts; this one is read off the code.

| Switch | Re-recorded with it | Why |
|---|---|---|
| All four | `tests/fixtures/world_hashes_u11.json`, once per switch or once for all | the tables below hash differently |
| `MARKS_ON` | nothing in raw. `truth.promo_marks` fills | the marks are truth's alone |
| `RESPONSE_ON`, **after the hold table at the close, every cost in order (owner, 2026-12-24)** | `raw.scan_data`, then the wholesale orders and all that follows them: revisions, shipments, receipts, returns, remittances, deductions, chargebacks, disputes, the plant's weeks, costing | store sales move between weeks, and orders follow sales |
| | **`tests/fixtures/costing_world_u9.json`** | it holds costing's rows on one raw input. Orders move, so lots, runs, lot shipments and supplier invoices follow. The test is right to be red until then; it is re-recorded with this switch only |
| | `DOOR_BIAS`, `WEEK_BIAS` (`tests/scan_draws.py`), and A10.16's spread is read again | measured on worlds with no promotion in them |
| | nothing of the season check: it reads everyday sales with the switch on, and today's figures with it off (section 12) | ruled 2026-12-24, `20261224-0145-U11-season-and-promotions` |
| | read again, re-recorded only if they moved: `shelf_expectation.json` (A7.32, A1.04), `band_values_30seeds.json`, A5.11 and A5.21. The plant's rate is not solved again | their centres or spreads were worked out with no promotion |
| `CLAIMS_ON` | `raw.promotions` (`promo_cost`), both deduction tables, `raw.deduction_type_changes`, the retailer and distributor disputes and their evidence, both remittance tables | claims are rows, the random billbacks go, ids are renumbered |
| | dbt's `trade_claims_on`, in the same commit | a test holds the two equal |
| `OVERSETTLE_ON` | the retailer, distributor and small-account remittances; the canon keys and mart columns of section 9 | payments take the excess |

Tests that say a switch is off, and change in the commit that turns it on: `tests/test_promo_calendar.py` (marks), `test_promo_response.py`, `test_trade_claims.py`,
`test_over_settlement.py`. On the expected-red list: `Trade promotions`, `Promo response`, A4.31's dollars and A7.16's share are owed to the close; `price_invariants`' line
for promo retail comes off with `RESPONSE_ON`.

**A7.16's share does not show as a red, and is one.** It is on the expected-red list, so pytest reports it as xfailed and `seed0_problems` leaves xfailed tests out.
`pytest -rx` prints it. The reader is right: on the scan seeder replayed offline it gives 0% with the response off, and
the expected size with it on. The row prints 25% for y1 and 32% for y3. By expectation y1 is 30 to 38% over 12 run seeds and y3 is 31 to 41%, so y3 can round to the row at
some seeds and y1 does not.
The 36 / 37 / 36% written before counts phantom events, which never sold: without them it is about 35 / 36 / 35% (12 run seeds).

**The month check** (`docs/sizing/promo_season.py`): a right world with the response on fails it at every seed. The calendar's own luck moves a category's month by 2 to 13%
(one standard deviation), against a width of 3%. The mean over seeds is near zero. No year moves.

## 12. The season check with the response on

**Measured on the calendar before events could cross the year's end.** `tests/fixtures/season_everyday.json` is made again on the new one (section 16).
The table's one-seed faults were read at seeds 0 and 8. They are now planted at **1000** and **2317**, never a built world: a job that draws a built world's marks prints nothing and sends no file. 2317 has the widest gifting of
`season_expectation.json`'s own 200 worlds, 5.5%, read off the file and not off how any fault does there.

Ruled 2026-12-24 (`20261224-0145-U11-season-and-promotions`): A7.19 is read on everyday sales, before Cinderhaven's own promotions move them. The owner confirmed it the same day. `tests/everyday_sales.py`
takes the promotions out. It uses raw and the rows' text, no seeder function and no draw.

**How close it comes.** The scan seeder replayed offline with the response on, 30 spent run seeds (1000 to 1029), none of them used to build the reading:

| Reading | Result |
|---|---|
| Honest seeds red on the month check | 0 of 30 (as scanned, with nothing taken out: 30 of 30) |
| The 48 cross-seed gates, honest | all pass, judged narrower than the close run judges them |
| A category-month's mean against today's centre | within 0.3%, typically 0.1% |
| A7.17's lift, over the row's | 1.009 on average, 1.006 to 1.014. The check allows 3% |
| A7.17's dip, over the row's | 0.998 on average, 0.994 to 1.003 |

**It was corrected once.** The first version floored a small size's average loss at nothing, beside a dominant size on promotion. The row asks for the average of the floored losses. One honest seed of 30 (1734) was red
on it by 5%. The 30 seeds above are a second set, read after the fix.

**The 48 gates' widths,** 30 seeds, at the family the close run uses:

| Half-width | Smallest | Median | Largest |
|---|---|---|---|
| Today, response off | 0.18% | 0.22% | 0.43% |
| Response on, everyday sales | 0.15% | 0.24% | 0.63% |
| Response on, as scanned | 2.5% | 3.8% | 6.6% |

**Which check fails each fault,** the response on:

| Planted | Fails at | Seen |
|---|---|---|
| A 2% month (sauces March), 30 seeds | its cross-seed gate | yes |
| **A 2% month at one seed** | **nothing. The ruling's table asks the season check for it; its width is 3% there, with promotions or without** | not red |
| A 5% month at one seed | the season check | seeds 0 and 8 |
| Gifting without its lift | the season check | seeds 0 and 8 |
| Another seed's calendar taken out | the season check | seeds 0 and 8 |
| Nothing taken out | the season check | every seed |
| A7.17's lift at 1.2 times the row | the response check (`test_promotions_lift_and_dip_sales_as_the_row_says`) | seeds 0 and 8: reads about 1.10 |
| The dip left out | the same | seeds 0 and 8: reads about 1.07 |
| A calendar that favours a month | `docs/sizing/promo_months.py` | March, all four categories |

- **What it does not test:** how an event was shown. No raw column says. It is taken at A7.16's incidence; `tests/test_promo_response.py` holds it.
- **With the response off** no price is cut, the scan rows are not read again, and every figure is today's.
- **Recorded, no pass mark:** each seed's months as scanned and gifting's Q4 over Q1 (`season_as_scanned` in the seed run). For the close table: "In the published world gifting sells about as much in the first quarter as in the
  last. Its promotions fell in spring."
- **Not checked:** the queries have not run on a database. The rows' arithmetic is tested on made-up worlds and the offline replays.
- The fixture is `tests/fixtures/season_everyday.json`, made again by `python tests/season_expectation.py --everyday`.

## 13. The calendar's own months

Seeds 1750 to 1869, once, at 755bbf8, registered first (platform DECISIONS, PR 88). **A season, in both readings: the year's end.**

Against the year's mean, standard errors in brackets. Bold is past its limit.

| | Sales, expected: sauces | gifting | condiments | flat | Promoted weeks: sauces | gifting | condiments | flat |
|---|---|---|---|---|---|---|---|---|
| Jan | -0.8% (-1.8) | -1.6% (-2.7) | **-4.0% (-7.3)** | -0.8% (-1.5) | **-9.0% (-4.7)** | **-16.5% (-4.7)** | **-21.5% (-9.8)** | **-13.7% (-5.8)** |
| Feb | +0.6% (1.4) | -0.6% (-1.0) | +1.4% (2.1) | +0.1% (0.3) | +4.5% (1.9) | +4.0% (1.1) | **+9.0% (3.6)** | +2.5% (1.0) |
| Mar | +1.1% (2.8) | +0.8% (1.7) | +1.3% (2.1) | +1.6% (3.0) | **+8.4% (4.8)** | +3.6% (1.0) | **+7.3% (3.5)** | **+10.1% (4.8)** |
| Apr | +0.9% (2.1) | +0.6% (0.8) | +0.7% (1.1) | +0.8% (1.4) | +5.4% (2.8) | -4.5% (-1.3) | +2.8% (1.2) | +1.9% (0.8) |
| May | +0.6% (1.6) | -0.0% (-0.0) | +0.6% (1.2) | +0.3% (0.6) | **+6.9% (4.0)** | -2.7% (-0.9) | +5.6% (2.6) | +4.3% (2.1) |
| Jun | +0.0% (0.0) | +0.9% (1.5) | +0.6% (1.1) | -0.2% (-0.5) | -1.2% (-0.7) | +3.5% (1.1) | +3.3% (1.4) | +3.1% (1.5) |
| Jul | +0.2% (0.5) | +0.3% (0.6) | +0.2% (0.3) | +0.7% (1.4) | -1.1% (-0.6) | +4.0% (1.3) | -1.7% (-0.8) | +5.3% (2.3) |
| Aug | -0.5% (-1.3) | -0.1% (-0.2) | -0.1% (-0.1) | -0.0% (-0.1) | -0.6% (-0.3) | +4.9% (1.5) | +2.8% (1.6) | +2.1% (1.0) |
| Sep | -0.8% (-2.1) | -0.1% (-0.2) | +1.0% (1.6) | -0.1% (-0.2) | -0.5% (-0.3) | +4.0% (1.2) | +5.0% (2.3) | -2.8% (-1.2) |
| Oct | +0.3% (0.6) | +0.6% (1.0) | +1.5% (2.4) | +0.1% (0.2) | +3.0% (1.6) | +3.5% (1.0) | +4.2% (2.0) | +4.9% (2.1) |
| Nov | +0.1% (0.3) | -0.9% (-2.2) | -0.1% (-0.2) | +0.1% (0.2) | -1.9% (-1.0) | +0.3% (0.1) | +1.9% (0.9) | -1.7% (-0.7) |
| Dec | **-1.7% (-5.1)** | +0.2% (0.4) | **-3.3% (-6.3)** | **-2.4% (-5.5)** | **-14.5% (-9.1)** | -5.4% (-1.6) | **-20.3% (-9.3)** | **-17.2% (-8.2)** |

December, the four together: sales **-1.81% (-8.0)**, promoted weeks **-14.34% (-11.2)**. Gifting's March, the other named test, is chance: 1.7 and 1.0 against 2.

## 14. The year's end, sized, then built

Asked and ruled in the owner queue, `20261224-0705-U11-calendar-year-end`: events may run over it. Built 2026-12-24; on seeds 0, 1 and 8 the built calendar is the sized one, event for event. `docs/sizing/promo_year_edge.py`, spent seeds 0 to 29.

**The cause.** `lay_out` keeps every event inside its calendar year and takes every layout as equally likely. An eight-week event can cover the year's first week in one position and a middle week in eight. Walmart has 9% of its
places on promotion in the year's first week, 43% in the middle and 11% in the last. Regional: 18, 37, 21. Sprouts: 6, 22, 10. Kroger and Whole Foods follow their cycle and month inside the year.

**If an event could run over the year's end,** belonging to the year it opens in, the next year's keeping off its tail:

| | As built | Over the year's end |
|---|---|---|
| December's promoted weeks, the four together | -13.2% (7.2) | -1.0% (0.5) |
| December's expected sales | -1.6% (3.3) | +0.2% (0.4) |
| Lines past the limits | 6, all December or January; December past in both readings | none. The nearest is sauces November, 3.1 against 3.5 |
| Events | 878 | 878, about 15 of them over a year's end |
| The calendar's own checks (A7.18's counts and lengths, A7.26's places) | pass, 30 seeds | pass, 30 seeds |
| Units at a promoted price, 12 seeds | 36.0 / 36.9 / 36.4% | 35.8 / 36.4 / 36.8% |
| The lift's first hold: earliest, middle, latest | 31 Oct, 28 Nov, 13 Dec 2024 | 31 Oct, 15 Nov, 14 Dec 2024 |

- The window's first January has no tail before it, and about 14 promoted size-weeks fall after the window.
- `raw.promotions` has no switch: the change would show in the published calendar before `RESPONSE_ON`.
- 30 seeds see less than 120. If it is built, the month script runs once more on a new registered block.

**The lift's first hold by seed, seeds 0 to 29,** net of what the orders bring in, all in 2024: 14 earlier, 3 the same, 13 later. The signed first hold is the registry's, 28 November. Nothing is resized for this.

| Seed | Before | After | | Seed | Before | After | | Seed | Before | After | |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 14 | 31 Oct | 12 Nov | later | 25 | 15 Nov | 15 Nov | the same | 22 | 29 Nov | 29 Nov | the same |
| 10 | 31 Oct | 13 Nov | later | 27 | 15 Nov | 15 Nov | the same | 0 | 29 Nov | 30 Nov | later |
| 11 | 12 Nov | 27 Nov | later | 29 | 15 Nov | 12 Dec | later | 19 | 29 Nov | 30 Nov | later |
| 3 | 13 Nov | 15 Nov | later | 16 | 15 Nov | 14 Dec | later | 23 | 29 Nov | 30 Nov | later |
| 28 | 13 Nov | 15 Nov | later | 2 | 28 Nov | 12 Nov | earlier | 13 | 29 Nov | 13 Dec | later |
| 5 | 13 Nov | 29 Nov | later | 7 | 28 Nov | 13 Nov | earlier | 4 | 30 Nov | 10 Nov | earlier |
| 6 | 14 Nov | 31 Oct | earlier | 20 | 28 Nov | 13 Dec | later | 21 | 30 Nov | 13 Nov | earlier |
| 18 | 14 Nov | 13 Nov | earlier | 12 | 29 Nov | 31 Oct | earlier | 15 | 12 Dec | 27 Nov | earlier |
| 24 | 15 Nov | 9 Nov | earlier | 1 | 29 Nov | 15 Nov | earlier | 17 | 13 Dec | 14 Nov | earlier |
| 26 | 15 Nov | 13 Nov | earlier | 8 | 29 Nov | 15 Nov | earlier | 9 | 13 Dec | 15 Nov | earlier |

- Earlier and later are about as many, so on these seeds the middle's 13 days read as a new draw. The registered block is the reading that counts.
- **Goods only, receipts left out, the same seeds:** 5 earlier, 3 the same, 22 later. All in 2024.

**The registered hold run, seeds 2720 to 2749, the fixed calendar.** Registered on main (PR 96), run once at d7442c2 (GitHub run 51622603424), spent. This is the table the owner sees. Against the signed 28 November 2024, and none leaves 2024, so no stop:

| Line | Earlier | The same | Later | Earliest | Latest |
|---|---|---|---|---|---|
| Net of what the orders bring in | 17 | 1 | 12 | 30 Oct 2024 | 15 Dec 2024 |
| Goods only | 20 | 3 | 7 | 14 Nov 2024 | 11 Dec 2024 |

By seed, net, earliest first: 30 Oct (2728); 31 Oct (2723, 2748); 12 Nov (2749); 13 Nov (2720, 2738); 14 Nov (2734, 2739); 15 Nov (2721, 2722, 2733, 2735, 2736, 2737, 2743, 2746); 27 Nov (2740); 28 Nov (2745);
29 Nov (2726, 2729, 2730, 2731, 2732, 2742, 2744, 2747); 30 Nov (2724, 2741); 12 Dec (2727); 15 Dec (2725). The table on 1720 to 1749 stays on record as the calendar before the fix.

**The registered month run, seeds 2600 to 2719.** Same commit, same GitHub run, once, spent. **It is red on promoted weeks.** Never a pass, and never merged with the 12 seeds or with 1750 to 1869 (section 13).
Expected sales are past no limit. Against the year's mean, standard errors in brackets. Bold is past its limit:

| | Sales, expected: sauces | gifting | condiments | flat | Promoted weeks: sauces | gifting | condiments | flat |
|---|---|---|---|---|---|---|---|---|
| Jan | -0.7% (-1.7) | -0.3% (-0.5) | -0.8% (-1.2) | -1.5% (-3.2) | **-8.2% (-3.9)** | -4.7% (-1.1) | **-11.1% (-4.8)** | **-13.1% (-5.3)** |
| Feb | -0.2% (-0.4) | +0.6% (1.0) | -0.6% (-0.9) | -0.2% (-0.4) | +1.1% (0.5) | +4.8% (1.0) | -4.5% (-2.0) | -0.6% (-0.2) |
| Mar | +0.1% (0.3) | +0.8% (1.4) | +1.6% (2.8) | +0.0% (0.1) | +1.9% (1.1) | **+9.4% (2.5)** | +6.6% (3.2) | +5.6% (2.5) |
| Apr | +0.6% (1.3) | +0.1% (0.2) | +1.5% (2.2) | -0.3% (-0.6) | +3.6% (2.0) | -2.5% (-0.7) | +4.8% (2.1) | -3.1% (-1.4) |
| May | +0.6% (1.5) | +0.1% (0.1) | +0.1% (0.1) | +0.7% (1.1) | +5.9% (3.0) | +1.1% (0.3) | +1.8% (0.7) | +0.9% (0.4) |
| Jun | -0.2% (-0.6) | -0.2% (-0.3) | -0.4% (-0.7) | +0.5% (1.0) | -0.8% (-0.4) | +1.0% (0.3) | +1.9% (0.9) | +0.0% (0.0) |
| Jul | +0.1% (0.2) | -0.2% (-0.3) | +0.5% (0.8) | +1.3% (2.3) | -0.9% (-0.5) | -2.0% (-0.6) | -0.2% (-0.1) | +2.7% (1.1) |
| Aug | +0.2% (0.5) | -1.1% (-1.9) | -0.6% (-0.9) | -0.4% (-0.6) | +0.7% (0.4) | -3.0% (-0.8) | -0.9% (-0.4) | +0.6% (0.3) |
| Sep | +0.1% (0.3) | -0.1% (-0.1) | -0.2% (-0.3) | -1.0% (-2.5) | +1.1% (0.7) | -1.6% (-0.4) | -1.2% (-0.5) | -0.3% (-0.1) |
| Oct | -0.5% (-1.0) | +0.1% (0.2) | -0.2% (-0.3) | +0.3% (0.5) | -1.6% (-0.8) | -4.1% (-1.2) | +0.7% (0.3) | +3.2% (1.4) |
| Nov | -0.3% (-0.7) | +0.3% (0.5) | -0.3% (-0.5) | -0.2% (-0.4) | -3.9% (-2.0) | +3.6% (1.1) | -1.8% (-0.8) | -1.1% (-0.5) |
| Dec | +0.0% (0.0) | +0.0% (0.0) | -0.9% (-1.5) | +0.7% (1.2) | +0.4% (0.2) | -3.5% (-0.8) | +2.5% (1.2) | +3.9% (1.5) |

December, the four together: sales -0.04% (-0.1), promoted weeks +0.82% (0.5). January's promoted weeks without 2023, recorded and not judged: sauces -5.3% (-2.2), gifting -5.9% (-1.2), condiments -4.1% (-1.5), flat -10.0% (-3.5).

Ruled 2026-12-24 (owner queue `20261224-1100-U11-calendar-months-second-run`): a small season with a known cause, the owner's to accept or fix. No third run, no new seeds, no change to the limits.
**The owner accepted it as built the same day.** The calendar may join the U11 line.

**Where January goes, by arithmetic.** `docs/sizing/promo_january.py`: the seeder's own rules, every layout counted, nothing drawn. `tests/test_promo_january.py` holds the counting to the seeder's code.

A place one size holds all year, % on promotion:

| | Week 1 | 2 | 3 | 4 | 5 | 6 | Weeks 9 to 48 |
|---|---|---|---|---|---|---|---|
| Walmart, no year behind it | 6.7 | 13.5 | 20.2 | 26.9 | 32.3 | 36.3 | 40.4 |
| Walmart, a year behind it | 40.3 | 38.2 | 36.5 | 35.2 | 35.0 | 35.6 | 40.9 |
| Regional, no year behind it | 17.3 | 29.4 | 34.4 | 36.1 | 36.1 | 36.1 | 36.1 |
| Regional, a year behind it | 33.6 | 33.2 | 34.6 | 35.7 | 36.2 | 36.3 | 36.2 |
| Sprouts, no year behind it (2024) | 0.0 | 10.4 | 17.2 | 20.1 | 21.0 | 20.9 | 20.9 |
| Sprouts, a year behind it (2025) | 20.5 | 19.8 | 20.0 | 20.3 | 20.5 | 20.6 | 20.6 |
| Kroger, any year: its 4-week cycle | 53.8 | 37.7 | 23.5 | 11.0 | 53.8 | 37.7 | 31.5 |
| Whole Foods, any year: its month | 41.7 | 29.1 | 13.2 | 5.0 | 41.7 | 29.1 | 20.0 |

With sizes coming and going, all places and years together, week 1 is 27.0 at Walmart, 25.2 at Regional, 10.0 at Sprouts, 49.1 at Kroger and 39.2 at Whole Foods. `promo_year_edge.py` read 26.5, 24.8, 9.7, 50.5 and 40.3 on 30 seeds.

By category, the month against its year, %. Each column adds one cause to the one before:

| | New doors open through the year | + Kroger's and Whole Foods' cycles | + the join of the years | + sizes coming and going | The run (its standard error) |
|---|---|---|---|---|---|
| **January without 2023:** sauces | -0.3 | +1.1 | -1.8 | -5.5 | -5.3 (2.4) |
| gifting | -0.1 | +1.2 | -2.3 | -6.6 | -5.9 (4.9) |
| condiments | -1.0 | +0.1 | -3.8 | -6.2 | -4.1 (2.7) |
| flat | -0.1 | +1.2 | -2.3 | -6.6 | -10.0 (2.8) |
| the four together | -0.3 | +0.9 | -2.6 | **-6.2** | **-6.3 (1.8)** |
| **January, three years,** the four together | -0.4 | +1.0 | -7.2 | **-9.3** | **-9.3 (1.6)** |
| **March, three years:** sauces | -0.4 | +3.4 | +4.1 | +5.0 | +1.9 (1.7) |
| gifting | -0.4 | +2.9 | +3.7 | +4.8 | +9.4 (3.8) |
| condiments | -0.5 | +2.7 | +3.7 | +4.3 | +6.6 (2.1) |
| flat | -0.4 | +2.9 | +3.7 | +4.8 | +5.6 (2.2) |
| the four together | -0.4 | +3.0 | +3.8 | **+4.7** | **+5.9 (1.2)** |

- **The ruling's cause is there, and it is not enough alone.** The join of the years takes about 3.5 points off January in the two later years: from +0.9 to -2.6.
- **A third cause, read in the code: sizes that change on 1 January.** They take off as much again, 3.7 points. A size listed on 1 January cannot open a promotion in the scan week already running, and has no year behind it.
  At Kroger and Whole Foods that loses the whole first cycle or month. A size that leaves on 31 December cannot run over. A chain's yearly growth and most of the catalogue's exits fall on that day, and some of the trial's launches.
- **March is a fourth thing: how weeks fall into months.** March has five Saturdays in 2024 and 2025, and two of them open a Kroger cycle, where a promotion always is. That is 3.4 of the 4.7 points. It is in every category, and it is not gifting's.
- **Flat's -10.0%: accounted for to about two thirds; the rest is 1.2 standard errors, compared after the run, not tested.** Never read it as explained:
  - Flat was picked because it was the worst of four. A gap of 1.2 in the worst of four is what chance gives about two times in three, so it is weak evidence either way.
  - The arithmetic has no figure of its own for flat. The -6.6 is gifting's too, at every step: neither category has a named size, so both read the blend. It cannot see anything that is flat's alone.
  - One stand-in could hide a flat effect: a launch displaces the slowest mature size in the seeder, and any alike here. Not shown, not ruled out.
  - It is watched on 2750 to 2779, one small offline run (DECISIONS).
- **All 48 months:** none is more than 1.8 standard errors from the arithmetic. Squared and added up, the distances come to 43 over 48 months, against 137 when the calendar is taken as level. Read after the run, on the run's kept files, so it is a comparison and not a registered test.
- **Sprouts' 2024 is a first January.** It is why Sprouts reads -22% there. It is in "the join of the years" above.
- **Three stand-ins, all stated in the script.** Which size sits where is an expectation from A7.35's weights. The size a launch displaces is any on the shelf alike, where the seeder takes the slowest. The order of features and TPRs in a place's year is
  weighed by the layouts it leaves, where the seeder deals it evenly: at most 0.1 point on January and 0.3 on any month.
- **The counting is held to the seeder's code** at Walmart and, for a size listed on 1 January inside the year's first scan week, at Kroger (`tests/test_promo_january.py`).

**Accepted as built (owner, 2026-12-24), and carried to the close table.** The run stays red on promoted weeks. It is not a pass.

| January's promoted weeks, 2024 and 2025, the four together | Points |
|---|---|
| 1. The years do not join: each year's promotions are laid out on their own | about -3.5 |
| 2. Lists change on 1 January: a size new that day has nothing running, and at Kroger and Whole Foods misses the ad cycle already open | about -3.7 |
| 3. Kroger's and Whole Foods' cycles | about +1 |
| Together, by arithmetic; the run read -6.3 (1.8) | -6.2 |

- **2023 is apart, and lower:** no year stands before the window, so nothing runs into its first January.
- **Cause 2 is a question to U10** (`20261224-1400-U10-list-change-dates`), not a U11 task. A7.08 and A7.10 date list changes to reset windows. A7.26 counts scan rows as doors x sizes x 52 weeks, which supports 1 January. The rows pull two ways.
- **The size of it:** expected sales move by under 2% in any month, and the first hold stays in 2024 on every seed of 2720 to 2749.

**A7.18's line for the close table,** provisional until then, ruling 20261224-1200's words:

> A promotion may run over the year's end. January still has about one promoted week in sixteen fewer than a level calendar in 2024 and 2025, and more in 2023, where no year stands before it. Half is the join: each year is laid out apart from the last. Half is dating: this world changes every chain's list on quarter firsts, most on 1 January, and a size new that day has nothing running and misses the Kroger and Whole Foods cycle already open. The registry dates list changes to reset windows (A7.08, A7.10); that is owed to U10. March reads about 5% over in every category, from how Kroger's cycle falls into the month. Expected sales move by under 2% in any month.

The line was written before A7.26's 52 weeks were weighed. If U10 keeps the dates, its "that is owed to U10" is worded again at the close.

## 15. When a category is promoted: an unregistered choice, to be priced

**No row and no sourcing note says.** Searched: every anchor, and the notes of groups 3, 4, 5, 7 and 9. A7.18 has counts, lengths, Kroger's cycle and Whole Foods' month. A3.10 has depths, A7.16 shares, A7.23 how far ahead a chain commits.
A9.12's finished-goods build follows A7.19's gifting band, and says nothing of promotions.

`docs/sizing/promo_timing.py`, spent seeds 0 to 29, on the calendar of section 14. Run 2026-12-24 at d7442c2 (GitHub run 51621134371). Nothing is in the generator.

| Option | What it does | A number no row carries |
|---|---|---|
| Chance | as built | none |
| Season | each category's events in proportion to its own A7.19 months | none, but no row says promotions follow the season: it is a rule to rule on |
| Ahead, one | every gifting place opens at least one event in the last quarter | how many events, and how far ahead |
| Ahead, most | as many of gifting's events as fit between 1 October and the year's end | the same two. This is the other end |

It prints, by option: gifting's Q4 over Q1 as scanned and on everyday sales, each by name, and stops if an option moves everyday sales; units at a promoted price; the allowances against 14%; orders and wholesale dollars by year; and the
first hold on both lines, by seed.

Mean of the 30 seeds (least to most). Expected, from registry rates:

| | Chance | Season | Ahead, one | Ahead, most |
|---|---|---|---|---|
| Gifting Q4 over Q1, as scanned (no pass mark) | 1.21 (1.00 to 1.48) | 1.24 (1.03 to 1.43) | 1.26 (1.15 to 1.48) | 1.53 (1.22 to 2.01) |
| Gifting Q4 over Q1, everyday sales (A7.19: 1.10 to 1.35) | 1.23 | 1.23 | 1.23 | 1.23 |
| Gifting's promoted weeks in the last quarter, % of its year's | 26 | 28 | 29 | 62 |
| Units at a promoted price, %, 2023 / 24 / 25 | 36.1 / 36.5 / 36.5 | 36.5 / 36.8 / 37.0 | 36.0 / 36.6 / 36.4 | 36.2 / 36.6 / 36.9 |
| All six allowances, % of gross, 2023 / 24 / 25 | 8.0 / 8.2 / 7.8 | 8.1 / 8.2 / 7.8 | 8.0 / 8.2 / 7.8 | 8.1 / 8.2 / 7.9 |
| Billback and MCB, % of gross, 2023 / 24 / 25 | 4.3 / 4.4 / 4.1 | 4.3 / 4.4 / 4.2 | 4.3 / 4.4 / 4.1 | 4.3 / 4.4 / 4.2 |
| First hold, net: earliest, latest | 31 Oct, 14 Dec | 31 Oct, 14 Dec | 31 Oct, 14 Dec | 30 Oct, 13 Dec |
| Net, against chance by seed: earlier / same / later | | 10 / 1 / 19 | 4 / 18 / 8 | 18 / 7 / 5 |
| Goods only, against chance by seed | | 15 / 7 / 8 | 5 / 22 / 3 | 1 / 13 / 16 |

Orders and wholesale dollars by year are the same under every option. Every first hold is in 2024. Under both "ahead" options up to 10 gifting place-years a seed, 3 on average, have no room and stay as built.

A4.16 is slotting, paid when a size is authorized, so no option moves it. Invoiced dollars are the ordered ones less what the plant leaves unshipped, which no row gives a month.

## 16. The runs, for GitHub

Nothing here runs on the owner's PC. None needs a database, or prints anything of truth or of a built world. `SPEC` is `vendor/realism`: the merged bundle (spec d607d7e) reads the signed hold, 2024-11-28,
so no private checkout is needed. Jobs 1 to 6 are done; 4 and 5 are spent and never run again. Each script keeps one file a seed, so blocks run side by side, and the same command over the whole block with the files in one folder prints the table.
A folder takes one commit's results. Four processes a job.

| | Job | Command |
|---|---|---|
| 1 | first, on spent seeds: does each script run | `python docs/sizing/promo_months.py out/try 0-3`; `python docs/sizing/promo_hold_seeds.py SPEC out/tryhold 0-1`; `python docs/sizing/promo_timing.py SPEC out/trytime 0-0` |
| 2 | the hold by seed, before (check out 456f15b) | `python docs/sizing/promo_hold_seeds.py SPEC out/before 0-29` |
| 3 | the hold by seed, after (the fix's commit), then both | `python docs/sizing/promo_hold_seeds.py SPEC out/after 0-29`; `python docs/sizing/promo_hold_seeds.py --compare out/before out/after` |
| 4 | **registered, once** | `python docs/sizing/promo_months.py out/months 2600-2719` |
| 5 | **registered, once** | `python docs/sizing/promo_hold_seeds.py SPEC out/hold 2720-2749` |
| 6 | the timing options | `python docs/sizing/promo_timing.py SPEC out/timing 0-29`, in blocks such as `0-9`; then `python docs/sizing/promo_timing.py --table out/timing` |
| 7 | the season check's fixture on the new calendar; the commit that brings the file takes the xfail mark off `test_the_file_is_on_the_planted_worlds` | `python tests/season_expectation.py --everyday` |
| 8 | the fast tier | `python scripts/fast_tier.py` |

Job 1 came before the registrations, so a crash was mended before a commit was named.
