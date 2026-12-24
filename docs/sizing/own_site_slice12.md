# Slice 12, sized: disaster 2's promo, its floor and the own site's card disputes

`docs/sizing/own_site_slice12.py`, GitHub run 51627878697, 2026-12-24, at run seed 5000. Registry rates only: no built world, no drawn order. The owner answered both questions on 2026-12-24
(owner queue `20261224-1500`); disaster 2 is since built, switch off (DECISIONS).

## 1. A 12 oz jar in 2025, $ left after its costs

| Parcel, $ a case | On the 25% promo, $6.74 | At tier 3, $5.00, after the tier's trade |
|---|---|---|
| 20 | 1.67 | 1.58 |
| 22 | 1.50 | 1.58 |
| 24 | 1.33 | 1.58 |

Across the parcel band a jar sold on the code earns about what a wholesale jar earns: from 9 cents more to 25 cents less. The disaster is not money lost on
the jars. It is the shops' wholesale orders that stop, and the Faire shop that leaves.
$20 to $24 is A3.26's registered band; $22 is its middle, not a centre.

**Corrected 2026-12-24 (ruling 20261224-1930).** The run printed 2.34 at tier 3, without the small tier's trade (A11.29), and this note then said which jar earned
less. That claim is withdrawn: its sign crosses inside the parcel band. The last column is worked out from the same rows, not from that run.
A first wholesale order of three cases lands at $6.83 / $7.00 / $7.17 a jar.

## 2. A site-wide promo at 25% off, jars held level

No row says what a promo adds in sales, so "level" is an assumption.

| | Revenue lost, one week | Jar as printed, then with one week | EBITDA, $M, as printed, then with one week |
|---|---|---|---|
| 2023 | $6,670 | 8.62, 8.58 | -0.592, -0.598 |
| 2024 | $7,249 | 8.64, 8.60 | -0.988, -0.996 |
| 2025 | $7,181 | 8.66, 8.63 | -1.181, -1.187 |

One day already moves EBITDA by $0.001M in each year.

## 3. The three shops' resale orders alone, on top of 2025

One order is 96 jars. As printed: own site $2.803M, a jar 8.6636, EBITDA -$1.181M.

| Orders a shop | Revenue | Discount | Own site | A jar | EBITDA | Left after costs |
|---|---|---|---|---|---|---|
| 1 | $1,941 | $648 | $2.805M | 8.6607 | -$1.180M | $432 |
| 2 | $3,882 | $1,296 | $2.807M | 8.6579 | -$1.180M | $864 |
| 4 | $7,764 | $2,592 | $2.811M | 8.6522 | -$1.179M | $1,727 |
| 8 | $15,529 | $5,184 | $2.819M | 8.6410 | -$1.177M | $3,455 |

**Corrected:** the question said this moves no print up to nine orders in all. That is true of A8.02's jar only. Even one order a shop moves the own site's total and 2025's EBITDA print, -$1.181M to -$1.180M.

## 4. The floor

$7.17 is 20.2% off, which is A8.16's cap. The $7.49 policy price is 16.7% off, so from 2025 it already stops every ordinary promo the floor would.

## 5. The own site's card disputes

| | Lost | Won | $ a lost one costs, order and fee |
|---|---|---|---|
| 2023 | 513 | 70 | 54.91 |
| 2024 | 596 | 81 | 53.82 |
| 2025 | 669 | 91 | 52.78 |

Beside 2,339 other errors, expected. How often the others must stay hidden for A6.07's 30% by count and 20% by dollars to hold:

| The lost disputes | The others hidden, by count | Of their dollars |
|---|---|---|
| Not in the ledger, or outside A6.07's shares | 29% | 19% |
| In it, always found, counted | 52% | 21% |
| In it, drawn like the rest | 25%, a dispute 33% | not recorded here |
| Fraud and cancelled only, always found | 41% | not recorded here |

- The ledger here is made up, at the registry's sizes. The dollar column was added after that run (commit 00e54f4).
- **A6.07 is pinned, not signed.** It is the owner's question because the ruling of 2026-12-23 is that the 30% covers the whole ledger with no stream exempt.
- **A9.01 carries the disputes' cost.** Its own-site line of opex has three parts: refunds; disputes lost, $20,491 / $23,146 / $25,277; and the $15 fees, $7,702 / $8,943 / $10,035. A9.02 has no line for them: they reach EBITDA through A9.01.
- **The $15 fee is in no raw row.** $26,680 over the window on the lost disputes. A won one's fee comes back. It is on the owed list (`tests/r7_ledger_check.py`), for U10 or Phase 4.

## 6. The first supplier hold, signed 2024-11-28

- Nothing added, or disaster 2 with $10,000 out on 2025-03-31: 2024-11-28.
- A site-wide promo in 2023 and 2024: 2024-11-15 at one, two or four weeks a year, 2024-11-14 at eight.

## 7. The Faire shop that churns, by hand

Ruling 20261224-1215 approved the rule (the first Faire account by id with an order before the complaint) and asked for its size first.

- Four orders a year at about $450 (A11.04), from 2025-05-26 to the year's end, is about 2.4 orders, **$1,085**. The tier's 2025 is $630,703.
- **A5.38's print holds:** the tier's share goes from 1.500% to 1.497%, still 1.5.
- **Its check does not, if the orders are simply taken out.** A5.38 holds every account's built year to the cent. The dollars have to be placed at the tier's other shops when the year is drawn (`seed_small_accounts.standing_pos` closes each channel's year), not removed after.
- The same holds for the three converted shops' first orders: they come out of the tier's year, or A5.38 says why not. Whichever is built, it is in the small-account seeder.
