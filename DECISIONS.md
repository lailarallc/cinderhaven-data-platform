# Cinderhaven Data Platform — Decisions Log

Permanent record of choices that should survive session turnover.
If a decision is reversed, strike it through and add the replacement
below — don't delete.

---

## Format

Each entry:
- **Date** — when decided
- **Decision** — one sentence, imperative voice
- **Why** — the reasoning, including what was tried and rejected
- **Scope** — what this applies to (file, chunk, deliverable, or "global")
- **Do not** — explicit anti-instructions, if any

---

## Infrastructure & Ops

### 2026-12-26 — The build is frozen for the close (owner), and the rulings behind it that had no entry here

Owner: "The build is frozen. The 30-world runs going now are the close runs. Make no further change to the build or any check unless a run shows a real fault, and bring that to me before rerunning."

- **The close runs:** 52034195055 (both units' builds, 2a05244) and 52034200807 (U11 without the hold, 18c6217). This branch's own two are 52029819383 (hold only) and 52018770661 (neither).
- **Left as built, and disclosed in the close table:** new products at other chains that sell some units before their first delivery; one shared draw sequence for the stores and one for the small accounts;
  Walmart's reduced orders; Costco's two unit counts.

Ruled by the reviewer, each for owner review:

| Ruling | What it settled |
|---|---|
| 20261226-1100, -1200 | The stream fix's and Costco's before-and-after tables are right. A5.38's test holds the table as ordered, at the registered fill, not as shipped |
| 20261226-1500 | The close table's layout: which rows are signed where, and every figure blank until its run is in |
| 20261226-1800 | The plant's stock is at loaded cost, so what sold must be too. Two rehearsal passes on the wrong basis are void, and none of their figures were used |
| 20261226-2200, -2330, -2355 | How stockouts from a cause were sized, and what the options table had to say. The owner chose option 4: stockouts stay as built |
| 20261227-0010 | Safety days worked out from the signed fill would be a derivation only on tests fixed first. No number of days reached the fill (run 51991898626), so none was adopted |
| 20261227-0100 | Option 4's wording: a short line's reason code is drawn from a fixed mix and names no mechanism |
| 20261226-2358, 20261227-0200, -0300 | Costco's clubs that run out, and Costco at 130 clubs: both tables are right. 2023 and 2024 move only because the stores share one draw sequence |

- **Do not** read a branch's later commit as the frozen build: the frozen commits are the ones named here.

### 2026-12-26 — Costco's non-renewal is recorded (owner; design: ruling 20261227-1100, ruled by the reviewer, for owner review)

Owner: "record the non-renewal, as A10.05 says. Change nothing else. ... A first or second rotation under 60% must still fail. ... Neither row changes." On the joint build
the published world's third rotation is under A10.05's 60% (private run 52023757764, words only; 1 of the 28 worlds read, worlds 20 and 24 not built).

- **In every world:** `truth.consequence_chains` holds one "not renewed" for Costco, December 31, 2025, for A10.05's reason: dollars a club-week under $500. A world at or over
  it stops the build. No line of A10.02 carries that metric, so the record answers no check.
- **Where the third rotation alone is under 60:** a second chain, A10.02's own words "no re-order", the same day and event. It is what answers the check.
- **A first or second rotation under 60 gets no chain and fails,** and so do a second and third together: the check reads those as one breach from June. A test plants the third's chain and still fails.
- **A Costco PO dated after December 6 stops the build,** so "no re-order" is true in raw.
- **The writer works out sell-through in its own code,** and a test holds it equal to the check's in every built world.
- **Truth alone.** No order, sale, dollar or raw row moves, and a reader of raw cannot see the event. The close table says so.
- **This check is not changed again.** It was changed once after a red, and this answers a second one. A first or second rotation under 60 goes to the owner and never gets a chain.
- **Disclosed, not changed:** A5.38's dollar share takes more units than A10.05's clubs buy, so some weak sell-through is built in.
- **Run on 30 worlds of the hold build** (52029819383, cea75ec against 9909af3): every world builds, no public table moves, and the built-world test passes in all 30.
- **The count, one measure on three builds:** under 60, main 0 of 30, hold only 0 of 30, both in 1 of 30 (the published world, third rotation). Under 75, the same 8 worlds on all three. No first or second
  rotation is under 60 (private runs 52027761163, 52024140146, 52034264451, words only).

### 2026-12-26 — The clubs' sell-through is read over what was shipped to the rotation (ruling 20261227-0600, ruled by the reviewer, for owner review)

Written before the line is read again. The survivability check went red on it once Costco's clubs could run out (U11's private reading, words only). The old measure counted every
delivery that had arrived by week 10, goods for later weeks among them, so it was never A10.05's: "cases sold / cases shipped to the rotation", 100% by week 12.

- **The rule:** units sold in a rotation's weeks 1 to 10 over the units shipped to it. A delivery serves the days from its arrival to the next at its depot, the last to
  December 31, and a rotation takes its units by how many of those days are its own. Those are the days `seed_orders.schedule` sizes a PO to.
- **The depot is worked out from the order of Costco's POs,** every fourth one the same, because raw names none. A PO that never arrives keeps its place and leaves its days to
  the delivery before it. Two arrivals on one day are one.
- **A rotation is twelve scan weeks,** the first the week ending April 5, 2025. Days before that are the first rotation's. The window's three whole rotations are always judged, sold in or not. The check fails a rotation under the row's lower line, 60 (no re-order); nothing
  checks its 75.
- **By design, nothing late** (`docs/sizing/club_sell_through.py`, run 52014463128): 79.2 to 80.3% / 83.5 to 85.8% / 82.7 to 82.9% in the three rotations, on A7.19's months and A7.08's
  ramp from April 1. None is within 3 points of 75.
- **What reads low is a late delivery,** whose sales are lost while its goods still come. A short one lowers both sides.
- **No second rule.** A breach on this one is real, changes nothing, and goes to the owner with its cause and whether any rotation is under the row's 60.
- **If it passes,** the close table says that the measure changed after a red, why, and both results.
- **Not changed:** the row says "per region"; the check reads the whole chain.
- **Read once, privately, on 30 worlds of 68c3d10 (hold in, 130 clubs), words only:** no rotation of any world is under 60 on the new measure, and none over 100; all 90 rotations were judged.
  **Corrected the same day:** this line first said "none under 75". The reading compared with 60 both times. World 0's third rotation is under 75 (private run 52022834142); at 75, 8 of 30 worlds have a rotation under it: the first in 1, the second in 5, the third in 3 (private run 52024140146, on 9909af3). On the old
  one a single rotation is, the published world's third. The measure changed after that red; the old one had counted goods meant for later weeks.
- **Both calibrations read the same** with the hold in (bias run 52014081037), so only their key is re-recorded.

### 2026-12-26 — The hold-only arm runs in public (ruling 20261226-2130, ruled by the reviewer, for owner review)

- **The check before the start:** run 51841191108 (`u10-copacker-hold`, 1bcfdb6), a hold-alone run, still has lanes 1 to 11 public, not expired, until 2027-01-08. Read on GitHub 2026-12-26.
- **The "neither" arm's names** (run 51971401227, lane 1, against main's last close): main's own, and one more, `test_no_payment_nets_a_deduction_dated_after_it_arrived`, a pass or fail word from U11's late-claim fix.
- **Label:** this arm, like "neither", is **on the present stockout calendar**. The owner asked on 2026-12-26 for stockouts from a cause, so it may be rebuilt.
- **Do not** print a difference between this arm and U11's for a cell ruling 20261226-1700 withholds.

### 2026-12-26 — A Costco club that runs out of a size stops selling it until stock arrives (owner)

Owner: "Costco clubs that run out: yes, they stop selling that product until stock arrives. Build it on its own branch, run 30 worlds on GitHub, and
bring me the before and after. No merge without a line from me naming it."

- **Built:** `generation/seed_club_stock.py`, after the retailers' shipments. It walks each size's weeks and holds sales to what has arrived by the
  week's end. What a week could not sell is lost, not carried on. A short week is shared over its clubs in proportion, in whole packs; nothing is drawn.
- **One pool for all 130 clubs,** because deliveries go to depots and no row says which club a depot serves. Depot by depot a little more would be lost.
- **Orders stay as planned** on what the clubs would have sold. Nobody re-orders a delivery the plant could not fill.
- **Costco alone.** Every other account's store sales still do not read its deliveries. Launches elsewhere that sell early are slice 9c.
- **Answer key:** `truth.sales_lost`, one row for each scan row the step shortens, with what the club wanted and what it sold. Raw shows that a club
  was empty and not what it would have sold (ruling 20261226-1600, for owner review; the first build left this out). The step prints no count.
- **Held by** `tests/acceptance/test_r7_ledger.py`: no size sells more than has arrived, and a week is cut only when the last pack has sold, each club
  in proportion. Planted: sold early, cut with stock left, truth and raw apart, one club taking it all.
- **A shipment with no delivery date** has not arrived.
- For the close: `raw.store_week_oos` is U11's to fill, and Costco's empty weeks must agree with it.
- A1.04 leaves Costco out and does not move. A10.05's $456 a club-week is worked out from the registry and stays; the built figure sits under it.

### 2026-12-26 — Costco on the keyed streams is no rule 11 breach (ruling 20261226-0930, ruled by the reviewer, for owner review)

Measured by account on 30 worlds (`tests/probes/by_account.py`). The owner saw both tables and approved both merges (2026-12-25): PR 127, then PR 128.

- **Billbacks move at Costco only; no distributor's deduction or chargeback moves; no account's 2023 or 2024 ones do.**
- **Other chains' 2025 figures move through what is shared on purpose:** the channel's yearly pool (`bucket3`), plant shorts held to a share of invoiced dollars (`in_pool`), and the clerk's one queue.
- **Other chains' 2023 and 2024 residuals move too:** a 2025 post-audit claim is netted on the payment of the order it sits on. Confirmed on 30 worlds with and without Costco (51899614082, 51899616541): all post-audit, same orders, different dollars.
- **For the close, owner U11:** a payment can net a deduction dated up to about 17 months after it arrived. It is on main already.

### 2026-12-26 — Costco's merge stops (settled the same day by PRs 127 and 128): the retailer seeder shares one stream across nine jobs (ruling 20261226-0500, ruled by the reviewer, for owner review)

The owner approved the merge on two conditions: that the shift in deduction, chargeback and dispute draws is no principle 11 breach, and that no signed first-order figure moves. Neither holds.

- **Breach, on main before Costco; Costco shows it.** `seed_retailer.main` opens `init_rng(100)` once and hands it to orders, shipments, remittances, old deductions, disputes, evidence, chargebacks, audit claims and pack records. Written from it: carriers, remittance format and clarity, promo billbacks, data-defect chargebacks' count and amounts, claim details, pack records. `seed_distributor.py` does the same on 200.
- **Which orders are placed, and when, is drawn apart** (seeds 1010 up). Written disputes are on their own seeds, but in one sequence over both channels' deductions, so one added row moves every later draw.
- **Why 2023 moves:** `generate_remittances` draws four times a retailer-month with a PO, before any deduction. World 0's written remittances go 167 to 170; the retailer-months themselves are not counted yet.
- **`tests/test_u9_streams.py` cannot see it:** it compares seeds, not who is handed a generator.
- **Built figures of first-order rows move in world 0, 2025:** gross invoiced $47,211,542 to $47,169,189, B2B $42,315,278 to $42,272,925 (A1.01), internal fill 95.47 to 95.38 (A5.11). The signed values do not change. 192 of 442 keys move.
- **Recommended, not built:** each writing job its own stream, keyed by the account and the account's own order number (`RO-` and `RD-` ids are places in a dated list, so they leak); both seeders; measured alone on main, then Costco on top. Merging Costco first is refused by the reviewer. The owner chooses.

### 2026-12-26 — Costco's clubs are stocked before they open (ruling 20261226-0015, option 1, ruled by the reviewer, for owner review)

Written before any world is built with it. On main, Costco's clubs sell from April 1, 2025 and the four depots' first deliveries land on April 23, April 30, May 8 and May 15; the last orders cover January and February 2026, though A10.05 says the rotation is not renewed after December.

- **Orders start earlier.** The clubs' first day, less the last depot's turn in the monthly cycle, less the longest of A5.06's lead and transit (`seed_orders.reach`, 26 days; the registered figure that leaves room for a late truck). That is February 11, 2025, derived and not typed. Still 36 orders, nine a depot, a month apart, the same dollars.
- **The last order of each depot covers sales to December 31 and none after** (A10.05).
- **How an opening order passes the planner's rule** that a size goes on no order arriving before its first selling day: the day compared is never earlier than the account's own first selling day. An account with no shelf yet is ordering its opening stock. The rule names no account. An account already open is untouched by it, so launches elsewhere order as they did.
- **Launches at the other chains are not covered.** They sell 0.05% (Walmart) to 2.1% (Kroger) of a launch's units before its first delivery. They need another rule (an order carries a size that goes on the shelf before the next order lands), it moves every chain's orders, and it is listed as its own slice, 9c, after the hold.
- **It does not make sales stay under arrivals in every world.** Costco's sales are its registered dollars at the $11.30 list and its orders the same dollars at the realized price, so orders are 1.062 of sales in every world, and what ships of them is the fill. Moving the built deliveries 45 days ahead left 12 of 30 worlds over at the year's end (run 51850619610). Clubs that run out would have to stop selling; that moves A1.04 and A10.05 and is the owner's.
- **Checks:** the planner's own test holds every size's stock above zero every week, before any shipment falls short. `carried_problems` lets an account that opens inside the window order its opening sizes one A5.02 cycle further ahead, and nothing else.
- **Measured, 30 worlds, before (51853139447) and after (51853142527):** the most sold ahead of arrivals falls from 23,390 units to 1,947 with both sizes together, and the weeks ahead from 77 to 4 of 78. **It is not finished:** size by size, 28 of 30 worlds still sell some ahead, world 0 the most (16,392 units). The 45-day estimate above added the two sizes together. Every other account's orders and every scan row are identical in all 30 worlds.
- **Close run 51853145841 against main's code (51814763638), $0 billed:** no gate that passed fails. Fill 2025 94.166 to 94.183, wholesale 2025 42.015 to 42.034, finished goods 2025 2.602 to 2.615, the season slope 0.864 to 0.848 (floor 0.832). The exact checks on A5.38, A9.11 and A9.12's receivables pass in all 30 worlds. A10.05's figure and A10.07's peak and hold day come from the registry's ledger, which reads no built order; they were not read again. Red besides the list: Kentucky at seed 25 in the owner's covered words; world 0's costing pin, which is re-recorded with the merge; and seven list entries whose printed figures moved. The merge and those seven wait for the owner's word.
- **Why a size still sells ahead (ruling 20261226-0015's addendum; runs 51858369979 with the change, 51858375661 without):** 2.2 lines a world ship nothing because the plant is out, 8,835 units, and no later PO makes them up. Had they come, 4,858 units a world ahead would be 1,690, and with drawn cancels delivered too, 946. World 0's size 1 loses 6,552 and 4,230 units. The opening weeks are covered there, so neither the plant's first run nor the new dates is the cause. A re-order rule for ordinary stockouts is not built: no account has one, and it would lift Costco's ordered dollars over A5.38's share.
- **World 0, main's code (51858378632) against this branch (51858372942):** invoiced 2025 $47,211,541.55 to $47,169,189.15, fill 95.47 to 95.38, retailer recovery 0.1285 to 0.1440. Chargebacks, deductions and disputes move in 2023 too: Costco's orders shift their draws. Every key that moved goes in the merge note.
- **Correction to ruling 20261226-0015:** A1.04 leaves Costco out, in the row's identity (`scan_identity`) and in its gate (`scan_draws.revenue_by_year`), so clubs that stop selling when they run out cannot move it.
- **For the close table, wording only:** A5.02's and A10.05's "y3's three quarters", with orders dated from February 11.

### 2026-12-26 — Costco has 130 clubs, one count for A7.04 and A10.05 (owner; ruling 20261226-1830, reviewer, for owner review)

- **Owner:** "Costco: 130 clubs. Build it on its own branch ... run 30 worlds on GitHub and bring me the before and after." "A7.04 gets signed again at the close, not now."
- **Why:** A7.04 authorized 60 clubs and A10.05 read the sell-through on 130, so the reason Costco leaves was worked out on clubs the store file did not hold.
- **What changes here:** the vendored bundle only. The stores, the shelves and the scans read A7.04's count. Costco's dollars are its registered dollars, on more clubs.
- **Source:** none published. 130 is the practitioner count signed with A10.05 on 2026-09-23; 60 was the door plan of 2026-09-05, marked not measured.
- **30 worlds (run 51999192873 against main's 51982689399):** averages hold. Wholesale 2025 $42.03M both ways, fill 96.1 / 95.3 / 94.2%, A1.04 $45.37M / $56.83M / $61.39M. A7.15 is 380K gap-weeks and A7.32 7.50% in 2025. Kentucky passes at seed 25.
- **Store draws share one sequence. Owed.** `seed_shared` draws each store's state and size in turn on one stream, Costco ahead of the independents, so 70 more clubs redraw all 2,285 independent doors and 2023 and 2024 move too. Owner: "Store redraw: accepted once. Record that store draws share one sequence." Each store should have a stream of its own (principle 11). The fix redraws every store once more.
- **Expected-red list, 13 to 14.** 2023's holiday build is new: $0.6071M against a floor of $0.6073M. World by world it fell $0.011M with a standard error of $0.008M, 15 up and 15 down. It is the held-back runs of option 4, 16% under plan in 2023 where 2024 and 2025 are 40 and 50% under. The 13 already there carry this build's figures. Owner: "The list grows by that one entry only. All three holiday-build entries come off at the close when A9.12 is restated; say so in each text."
- **Merge:** named by the owner, the spec's main and then this one, after one full spec check with U11's signed rows in and the reviewer's written confirmation of the table. "If anything else is red, stop and bring it to me."
- **Do not:** print A7.04 or A7.32 as signed; both are provisional until the owner signs them at the close.

### 2026-12-25 — Each wholesale draw is on a stream of its own, keyed by the order (owner: "fix first"; rulings 20261226-0500 and -0600, reviewer, for owner review)

- **Owner:** "Fix first. Give each job its own stream on its own branch, so one account can't move another's draws, and fix the stream test so it catches this. Costco goes on top afterwards. Bring me both tables before either merge."
- **The fault:** seed 100 went, in turn, to orders, shipments, payments, billbacks, chargebacks, claims and pack records; seed 200 the same for distributors. One account ordering in another month moved every account's rows. Costco's earlier orders showed it.
- **The fix:** 14 seeds, one a mechanism, listed with their keys in `tests/test_keyed_draws.py` (`MECHANISMS`). Each draw is keyed by the order's name (its account, its day, its number that day), the account's month, or the deduction. Never by a row's id: ids shift when a row joins. The names, the deduction keys, the numbered amounts and the race for an order are U11's, copied, so the two units draw alike.
- **The order's name, not its number:** the reviewer asked for the account's own order number. The day and the number that day is used: an added order renames only that account's later orders of the day.
- **Gone:** draws that wrote nothing, and the old dispute and evidence generators.
- **Shared on purpose:** a type's dollars and number of rows in a year (a share of what the channel invoiced); the plant short-ships' scale; the filing queue; a year's mean labor hours; and two rare knock-ons in the structural deductions, named in `seed_deductions.py`.
- **Red first:** the stream test fails 10 of 10 on main's code (run 51884744520) and passes on the fix (51886080561). No seed or key was chosen on a figure: nothing was built when they were set, and none was changed when world 28 went red.
- **What moved, streams alone (run 51885702233 against 51814763638):** eight 30-world readings, dispute recovery and the early-year spikes, all inside their bands. No gate changes sides and no expected-red text moves. World 0: 18 of 80 tables, 123 of 442 published keys. Orders, invoices, scans and fill do not move.
- **World 28:** a payment to DPI is smaller than what is taken off it, so its trade line went to nothing. That is the next entry's fault, already on main; its fix comes with this branch. Written before the run: it moves world 28 and no other, and no raw table in world 0.
- **Not in this change:** `seed_small_accounts.py` draws one shop after another in one sequence. Nothing outside that channel can move it and it moves nothing outside. A line for U10's close, keyed or accepted there.
- **Do not:** pass one generator to a second mechanism, or key a draw on a row's id.

### 2026-12-25 — A payment never goes below zero, and never pays for it with its trade line (U11; ruling 20261225-2345, reviewer, for owner review; written before the build)

- **The rule:** a payment nets its trade, A11.29's rate on its own gross, always; its residual, as it is given; and its deductions and chargebacks, oldest first, each one that leaves the net at or above zero. One that does not fit is taken whole on the account's next payment, by the same rule. With no next payment and a successor, it is taken on the successor's next. With neither, it stays open and names no payment.
- **One that does not fit does not stop a smaller, newer one that does.** Ties go by the row's own cells: order and type, or reason and size, then dollars. No draw is made, and the residual's draw is untouched: one a payment, keyed on the account's month since the entry above (corrected, ruling 20261226-0600).
- **The successor is read:** `seed_config.DOOR_DISTRIBUTOR` sends DPI's doors to KeHE (A5.38). DPI's are the only ones that move. This is the reviewer's reading of the row, not a sentence in it.
- **Why:** both seeders took a month's deductions off that month's payment whatever its size, and cut the trade line to nothing first. No payment on main shows it in 30 worlds. One does with the co-packer hold in, and U11's deductions can make more.
- **Truth holds every carry** (`truth.payment_carries`): the item, the payment it was raised against, the one that took it. Raw shows only where a deduction was taken. A chargeback names no payment in raw, so a payment that took a carried one does not add up from raw alone. That is how it looks in life.
- **The check gets stricter:** the trade test's allowance for a line cut to a floor is gone, and a payment below zero is red by name. A new check adds each payment up with its carries.
- **May move:** nothing on main, in any of 30 worlds, to the byte; one empty truth table is new. A world where something moves goes back to the reviewer.
- **A chargeback whose month has no payment** was never netted and still is not. This does not change it.
- **Scope:** `seed_payment_carry.py`, both seeders. It stands on main by itself. It goes there with U10's keyed streams, whose world 28 needs it (ruling 20261226-0600); "not merged before U10 closes" was the session's own addition and is lifted.

### 2026-12-25 — The co-packer hold waits, and is measured with U11's cuts (owner)

- **Owner:** "The co-packer hold: wait. Measure the hold and U11's cuts together, then bring me one restatement of A10.07 and 2025 wholesale to sign. 2025 wholesale stays red as a finding. No width, band or input changes to clear it, and the hold stays unmerged. Tell U11 which branch carries the hold so it can build its cuts on top without a merge to main. Every run stays on GitHub, in the public repo."
- **The branch:** `u10-copacker-hold`, 1bcfdb6. U11 builds its cuts on a branch cut from it, behind a switch.
- **The measure:** one 30-world run, four arms on the same seeds: neither, the hold only, U11's cuts only, both. The two store-sales constants (`WEEK_BIAS`, `DOOR_BIAS`) are measured again once, on the build with both.
- **Still open, for that table:** whether online orders with nothing left to ship stay left out at the built figures.
- **Session's call, for review:** the retailer cuts and delistings (U10's slice 9) are built now, on a branch of their own on top of the hold. They merge after it.
- **Do not:** merge the hold, or list, widen or tune anything to clear 2025 wholesale.

### 2026-12-25 — The built purchase orders beside A5.01, A5.02, A5.07 and A5.37 (session, for owner review; runs 51853980606 with the hold, 51853983270 on main's code, 30 worlds each, $0 billed)

Means of 30 worlds, `tests/probes/po_shapes.py`. Nothing is judged and no row or width changes.

- **A5.07, lines Cinderhaven cancels: on main as registered, with the hold far over.** On main they sit near the row at the accounts checked (Kroger 0.11 / 0.10 / 0.12% against 0.12, Walmart 0.21 / 0.16 / 0.18% against 0.15). With the hold, 2025 reads 1.4 to 2.4% at the chains, UNFI and KeHE, Costco apart. All of the rise has one reason, allocation_shortage: 9 rows to 133 in 2024, 11 to 395 in 2025. It is the hold's rule for a line the plant cuts to nothing (`seed_plant_hold._cut`). Such a line is cancelled, so the rule stays, and **A5.07's Cinderhaven line rate is a finding for the joint table.** No gate reads that rate.
- **The other rows that count the same revisions move with it:** A5.03's initiator share, A5.08's type mix, A5.10's reasons. They are measured on the four arms, not restated here.
- **A5.01, POs changed at least once:** 2023 is near the row. On main 2025 reads Walmart 20.4 (row 18), Kroger 24.0 (22), Whole Foods 22.7 (20), UNFI 16.9 (15), small accounts 9.4 (8), from A5.03's growth in Cinderhaven's share. With the hold: 24.9, 30.2, 30.0, 24.2 and 14.3. The row needs a figure a year. Restated once, after U11's cuts.
- **A5.07, whole orders cancelled:** about 1.0% by the retailer and 0.3 to 0.6% by Cinderhaven, with or without the hold.
- **A5.37:** lines a PO are under the row at most accounts (Walmart 5.3 to 6.1 against 8, Kroger 8.0 to 8.3 against 10) and cases a line far over (Kroger 122 to 127 against 24, UNFI 25 to 45 against 10). The hold hardly moves either. Known, and on the close table.

### 2026-12-25 — The hold's full run, and missed targets with and without the hold (for owner review; not merged)

- **Run 51841191108, `u10-copacker-hold` at 1bcfdb6, tier close, $0 billed.** All 30 worlds built. The judge step refused, by design: the hold moves store sales, and WEEK_BIAS and DOOR_BIAS were measured on the old ones. So the verdicts below are a reading, not a registered verdict: the lanes' published files were put through `seed_runs._judged` on the PC, and the week and door sigma gates were left unread. Each version of the joint table needs its own bias run; "once, on the build with both" (this log, 2026-12-25) was too few.
- **New red gates:** `a101_wholesale_invoiced[y3]` 42.233, limit 42.200; `order_season_slope[all]` 0.770, floor 0.832, was 0.864. The second was missed in the owner's first table, which came from a probe that does not read it. Both are findings: no width, band or input moves (owner). Whether the season gate reads the orders with the hold's moves undone is the owner's, at the joint table (ruling 20261225-2300).
- **`a512_short_ship_owed_u11[y3]` reads 9.93, inside its row, and stays listed** (same ruling): the run's "passes: take it off the list" is reported as it stands. No `shows` text is reworded before the joint run.
- **Online orders left out reach Amazon** in 5 of 30 worlds (5, 7, 13, 16, 26): seven Amazon fee checks. It goes in the same line of the owner's table as the own site's.
- **A payment below zero.** Seed 18, `test_every_remittance_carries_a11_29s_card_on_its_months_orders`: DPI's December 2023 payment. `finalize_remittances`, in both seeders, takes trade down to zero and no further. The code is on main. U11 builds the fix; U10 sizes it (`tests/probes/payment_floor.py`).
- **The pinned trial drew no Walmart breach in any year,** delists past the window counted (`tests/test_consequence_chains.py`, run 51844196655). Ruling 20261225-2130, condition 1, is met.
- **Breaches of A10.02's lines long enough to count, worlds of 30** (runs 51844202546 without the hold, 51844199500 with it):

| Account | Without the hold | With it |
|---|---|---|
| Walmart, on time | 2 (seeds 15, 16) | 2 (the same) |
| Whole Foods, fill | 2 (8, 14) | 6 (7, 8, 11, 13, 16, 23) |
| Sprouts, fill | 2 (8, 10) | 8 (1, 8, 10, 11, 17, 19, 26, 28) |
| Walmart in full, Kroger, UNFI, KeHE | 0 | 0 |

- **World 0 has none.** Most of Whole Foods' and Sprouts' are the hold's doing, so a chain's `cause` is worked out breach by breach (condition 9).
- **Stores sell before their first delivery.** Costco's four sizes a world sell 6.3% of all their units before any arrives. Launches sell 0.05% (Walmart) to 2.1% (Kroger) early. Sizes on the shelf when the window opens sell from stock the data does not show, so those are not counted as a fault. The fix is a slice of its own from main.

### 2026-12-25 — The payment below zero, traced (ruling 20261225-2300, condition 6)

- **Which figure moved: gross, not the deductions.** At seed 18, DPI's December 2023 payment is two orders. They are $9,197.88 with no hold (run 51847598969) and $6,602.04 with it (run 51847596018). The one chargeback, a pricing error of $5,821.90, is the same in both.
- **It is not a cut.** Units first asked, ordered and shipped are equal in each build, so the hold took nothing off these orders. DPI's 2023 dollars ordered are $607,077.85 in both. The plan dealt the same year out differently: 163,410 units against 164,432.
- **How a hold of November 2024 reaches December 2023, read from the code and not measured apart:** 2023's store sales cannot move (`seed_scan_data` solves each year's level on its own and keeps the draws of a size kept off the shelf). `seed_orders.plan_account` looks ahead: it ranks the sizes an order takes by their average week over the whole window, and December's orders cover January's sales. Launches the hold makes late change both.
- **The fault underneath is on main:** `finalize_remittances`, in both seeders, takes a month's deductions off that month's payment whatever its size, and when they pass it, wipes the trade line to $0 first. No payment on main goes below zero in 30 worlds (5,001 retailer, 2,460 distributor); with the hold one does.
- **The design (ruling 20261225-2345, ruled by the reviewer, for owner review; U11 builds it):** a payment nets its trade at A11.29's rate, its residual, and as many deductions as keep it at or above zero, oldest first with a fixed tie key. The rest go whole to the account's next payment, else to its registered successor's, else stay open. DPI's follow to KeHE (A5.38). Every carry is a row in truth; raw carries no marker. It is one commit that could stand on main by itself, carried on U11's branch for the joint run.
- **Two earlier rulings are corrected:** 20261225-2300 (item 12) and 20261225-1700 ("got wrong", first bullet) said store sales are solved over all three years at once. They are solved a year at a time. Neither ruling changes.
- **For U10's close notes:** the planner ranks 2023's orders with an average that includes 2025's sales, so any late change re-deals early orders. The year's dollars hold.

### 2026-12-25 — The hold's two spread gates, read (by hand, not a registered verdict)

- **Bias run 51845650002 on `u10-copacker-hold` at 1bcfdb6, $0 billed:** week 0.29949 (se 0.00010), door 0.54595 (se 0.00110). They round to the registered WEEK_BIAS -0.0005 and DOOR_BIAS -0.0040. All four door plants fail; the ACV spread reads 0.3499 against 0.35.
- **So the constants in close run 51841191108 were the right ones,** and its two gates left unread can be read: the store-week and store spreads both pass. The run's list of reds does not grow.
- **CALIBRATED_ON is not moved on the hold's branch.** World 0's key there is ce2aabc4... The hold does not merge alone and U11 builds on that commit, so each joint arm registers its own key from its own bias run. The refusal stays in force until then.

### 2026-12-25 — What a missed target leads to, written to truth (ruled by the reviewer, for owner review; not merged)

Ruling 20261225-2130, questions 2 to 4. Written before any world is judged with it. `generation/seed_consequences.py` runs last and writes `truth.consequence_chains` alone; `tests/survivability_series.py` gives the survivability check its series, with arithmetic of its own.

- **Whole Foods and Sprouts:** one delist review a breach. The date is drawn from the half year after the breach is complete (A7.10: two reviews a year), on a stream of its own (1050) keyed by the account and the breach. It may fall after the window. No order moves. **Sprouts' chains are provisional:** A10.02 and A10.04 say Sprouts reaches none, and the owner reads that at the close.
- **Suppliers:** A10.07's priority loss and late fee, each on the day the supplier's own oldest bill reaches the line (15, 30), then the hold and the release on the ledger's days (November 28 and December 1, 2024), which production stops on. The first run dated the hold from each supplier's own bills and its test failed: costing bills by the run, so the two co-packers' oldest bill reaches 45 days on November 29, the materials supplier's on the 28th, in all 30 worlds. A10.07 says the hold falls on every supplier the same day. A bill that reaches the line outside the ledger's hold stops the build. Cash in advance is a stage only where the next bill was paid the day it was raised.
- **Walmart, Kroger, UNFI, KeHE:** a breach stops the build. That is also the stop ruling 2130 asks for on a Walmart pair, on time or in full.
- **`cause` is worked out:** the hold, where the quarters clear the line with `truth.hold_moves` undone; else the scored misses. Undoing a move leaves the plant's own misses on the re-ordered units where they fell, so it can only understate the hold.
- **Packaging and freight suppliers read 0 days every day:** no world raises a bill from either, so nothing is late.
- **Costco's sell-through is units sold by week 10 of a twelve-week rotation over the units that arrived for it,** A10.05's "cases shipped to the rotation". The other reading, all sold over all arrived to date, stays in the `drop_lines` probe. Both read over 100% until Costco's arrivals are fixed, so this line cannot fail today. No Costco chain is written. **A10.05's "not renewed" has no writer anywhere;** it is listed for the owner's close table.
- **A10.09's cap, one retailer in a consequence state a quarter:** two of 30 worlds, 8 and 11, have both Whole Foods and Sprouts below the line in 2025 with the hold in. A finding for the close table. Review dates are not spaced to avoid it.
- **The expected-red entry for `test_the_pre_corruption_world_survives` comes off with this commit.** Run 51849757470 at 5457362, $0 billed: it passes in all 30 worlds, and so does the test that takes each chain away and wants the check red. The entry stays off.
- **The gates across the 30 worlds, read by hand.** Run 51849757470's judge refused, as expected: WEEK_BIAS and DOOR_BIAS are not registered for the hold's store sales, and are not until the joint table is settled. Its truth job passed as a job. Read from the run's own files with the judge's own code (`seed_runs._judged`), the same 14 gates miss as on the hold alone (51841191108), and no other: wholesale 2025, the reduction gate in all three years, short-ship in 2023 and 2024, scored in-full in all three years, finished goods and the Q4 build in 2024 and 2025, and the season slope. World 0's store-sales key is the hold's own.
- **Nothing else moved.** Set beside the hold's own run (51841191108), the same tests fail in the same worlds with the same words. Published tables are equal in 28 worlds; in 15 and 16 only the Walmart rule's own shipments and what hangs off them move.
- **A bug found on the way:** the first version read to January 2, 2026, so two days of orders counted as a Kroger year, and worlds 7 and 9 stopped. It now stops at December 31, 2025.
- **A10.03's reduced orders at Walmart, sized and not built (run 51850622313, 30 worlds):** 25% off two sizes for one quarter of 2025 takes $7,000 to $40,000 off wholesale for the slowest sellers, $85,000 to $135,000 for the middle ones and $316,000 to $426,000 for the best. No row says which sizes. With the owner.

### 2026-12-25 — Walmart's second bad quarter is drawn again: sized before it is built (ruled by the reviewer, for owner review; not merged)

- **The rule** (ruling 20261225-2130, question 1; the registered design, spec DECISIONS U18 Q4). Where two quarters running read below A10.02's on-time drop, the later quarter's months are drawn again, on the same key with an attempt number, until no pair is left. The account and the line are read from A10.02's row. Attempt 0 is today's draw. No seed, quarter or month is named.
- **Sized on 30 worlds, $0 billed:** 51845912444 before, 51846326080 after (branch `u10-walmart-sizing`, throwaway). Both carry the hold.
- **Two worlds move, 15 and 16; the other 28 read the same on every figure of three probes.** Both had a Walmart pair in 2025 and neither has one after. No world has one after.

| 2025, on time | Before | After |
|---|---|---|
| Walmart, seed 15 | 81.27% | 82.01% |
| Walmart, seed 16 | 79.90% | 80.39% |
| Walmart, 30-world mean | 81.85% | 81.89% |
| Every account, 30-world mean (A5.11: 82) | 81.93% | 81.95% |
| Spread by account and month, points (A5.17) | 7.529 | 7.528 |

- **Nothing else moves:** Walmart's late cancels, every account's order lines and units (compared by fingerprint in each world), and wholesale in all three years. No gate goes from red to green. 2025 wholesale stays a red finding.
- **The spread row is a comparison, not a reading of A5.17:** it holds the scatter of small months as well as the drawn rate's.
- The first try at this run, 51845915304, built nothing: the coverage gate refused two typed calendar numbers.

### 2026-12-25 — A supplier's breach starts on day 45, not day 46 (ruled by the reviewer, for owner review)

- **`survivability_check.Line.below` reads a day count as at or past the drop.** A10.07 (signed) holds "at 45 days past due"; the check read strictly more than 45. A definitional correction, written before any run judges a supplier's series (ruling 20261225-2130, question 3). A percentage on its line is still not below it.
- **What it changes:** the breach starts on November 28, 2024, the ledger's date and the row's, and not on November 29. No verdict moves: nothing reads a supplier's series yet.
- Two planted cases: 45 is a breach, 44 is not. `tests/probes/drop_lines.py` counts the same way from here, so its supplier days over 45 rise by one a supplier against the runs above.

### 2026-12-25 — Ruling 20261225-1700 as built: what the runs show (for owner review; not merged)

- **Runs, $0 billed:** 30-world table before the rule 51820912029, after it 51823163926, every world built. World 0: 51823932378. Fast and database: 51823929666.
- **Question 1 holds in all 30 worlds.** Accounts that sold the held launch before their first PO of it arrived: 5 of 5 before, 0 after. Units sold early: 75,212 a world before, 0 after.
- **Question 2 holds.** The six listed tests are green on world 0, and so is the proof under them. The proof has run on world 0 only; it is marked to run on every world of a close run. Empty size-weeks no run explains: 11.4 a world before, 0 after, held sizes and any other.
- **2025, the 30-world means, before to after:** plant fill 94.596 to 94.560; fill failure 5.122 to 5.181; wholesale invoiced $42.277M to $42.233M; Cinderhaven's own cuts 3.533 to 3.051; short-ship 10.34 to 9.93; retailers' in-full score 91.59 to 91.95.
- **Two of those cross their row's band.** Own cuts had come inside 3.387 to 3.613 and are now below it. The in-full score had come inside 90.907 to 91.798 and is now above it. Both are on the expected-red list as U11's. Nothing was tuned.
- **Other sizes' units moved by the level solve, 2025 only:** Walmart +0.71%, Whole Foods +0.62%, Kroger +0.57%, UNFI and KeHE +0.14%. Every other account and year is unchanged to the unit.
- **2023 and 2024 orders move a little, though no scan does** (2023 fill 96.146 to 96.156). The planner ranks sizes by their average week over the whole window, so a changed 2025 average can reorder an earlier line. It is read from the code, not measured apart. No draw moved, and that code is older than this change.
- **As built, off the rows at the precision they print, for the owner:** DSO 42.20 days in 2024 and 41.48 in 2025 against 42.19 and 41.49; receivables $4.681M and $5.323M against $4.696M and $5.311M; A5.38's shares off by up to 0.22 points. Wholesale moved from 2024 into 2025, at most $146K at one account in one world.
- **Red on world 0, eleven tests:** nine are the own site's, from orders not placed in the hold, and go to the owner. `test_the_days_payments_land_on_blend_to_a9_11s` is off by up to 0.017 days, as built, and is a finding by the ruling's condition 4. `test_seed_costing_moves_nothing_but_due_and_paid_dates` is pinned to the world before the hold, and is recorded again when the hold is accepted.
- **Judged against the gates' own bands** (centre as signed, spread from this run): 2025 wholesale, $42.233M against a limit of $42.200M, is the one new red. 2025 fill and fill failure are inside. The own-cuts and in-full gates stay red as listed.
- **Where 2025's +$218K comes from** (run 51826189427 against 51817853997): $117K more asked for, $54K of stockouts inside the hold that ship later, $63K fewer after it in held sizes, $17K more in the others. **The cash ledger** (run 51826186336): first hold 2024-11-28 still, November peak $3.694M / $6.950M / $10.394M, the note $6.02M, EBITDA's sign unchanged.
- **Not done:** `WEEK_BIAS` and `DOOR_BIAS` are not measured again. The owner's split of online units swapped or not placed (condition 11) is not printed: it lives in `truth`, and this repository's logs are public.

### 2026-12-25 — Six checks of the order plan read the world with the hold's moves undone (ruling 20261225-1700, question 2, for owner review; written before the run)

- **Why:** these checks hold each order to the plan it was made on, and that plan has no hold in sight. The hold then moves units to later orders, or loses them. Undoing exactly those moves keeps what the check means. It is a definition put right, not a tolerance: `TABLE_ROOM`, `MONTH_TOLERANCE` and Costco's half pack stand.
- **`truth.hold_moves`** holds each wholesale cut: the channel, the order cut, the size, the units, and the order they were asked for on again, NULL when lost. One column more than the ruling names, `price_cents`: raw puts the list price on a line cut to nothing, so the price it was invoiced at is kept here. Raw carries no marker.
- **Proven first** (`tests/test_hold_undone.py`): by account, size and year, cut = ordered again + lost; and every line of every order, with the moves undone, is the no-hold build's in units and dollars. Planted: eight wrong moves, and one real move left out on the built world.
- **The tests that take the undone read, the whole list:**
  1. `test_small_account_gross_equals_the_ladder`
  2. `test_wholesale_gross_by_account_equals_the_ladder`
  3. `test_the_account_table_and_the_accounts_that_decline_are_a5_38s`
  4. `test_dso_on_the_built_account_mix_is_a9_11s`
  5. `test_the_receivables_and_the_builds_months_are_a9_12s`
  6. `test_order_months_follow_the_sales_they_cover`
- **Every other test reads the world as built,** `test_the_days_payments_land_on_blend_to_a9_11s` among them. The list is `hold_undone.READ_UNDONE`, and a test fails if any other test reads it.
- **Where it is applied:** `_wholesale` and `order_plan.units_by_month`, nowhere else, and only when a test hands them the moves. The first two tests had their own SQL for the dollars, which the ruling did not say; they now go through `_wholesale`. The season's cross-seed gates call `units_by_month` too and stay as built.
- **Their failure messages no longer reach the log,** because they are now truth's. `tests/probes/hold_table.py` prints the as-built reading beside each from raw: dollars off the ladder by account and year (over 2024 and 2025 together, what was lost), A5.38's shares, the months, DSO and receivables.
- **`unrefilled` excuses a held size narrowly:** an empty week inside that size's own window from the ledger, every later week to the window's last also empty with no wholesale unit shipped, and the slipped run completing in that last week. Planted: an empty week inside the hold then stock with no run; an in-house size; a held size empty the week after its run lands; and four more. The register's "Out of stocks -- manufacturer" row reads the same rule.
- **The own site's checks are untouched.** They stay red where an order was not placed, and go to the owner.

### 2026-12-25 — No store sells a held launch before its opening order arrives (ruling 20261225-1700, question 1, for owner review; written before the run)

- **The rule** (`seed_plant_hold.shelf_waits`): a size that goes on sale while its co-packer is held is on no shelf of an account until that account's opening PO arrives. The opening PO is its first one dated after the hold's last week, since every earlier one is cut to nothing. Its day is the PO date plus A5.06's lead and transit. The dates come from the ledger's hold, A5.29's lead, A5.02's PO dates and A5.06. No size, account or date is typed.
- **One pass:** an account's PO dates take no draw, so the scans know the day before any order is planned.
- **Decided here, for review: the opening PO carries the size, first of its lines.** A PO holds A5.37's few lines, picked by what is most owed, and a new size ranks low. Left to that, its first line can fall weeks after the shelf date, and the rule would need a second pass to find it. So the planner puts it on the opening PO, at the usual minimum. Neither that line nor its PO is cancelled: a drawn cancel there becomes a cut, or the PO ships, as already happens to one nobody can take over. The year's dollars and PO counts are solved as before.
- **What stands:** the listing, the product history, A7.03's grid and the planted episodes. The waiting weeks are rows at zero. A7.08's ramp starts in the first week on shelf. Every draw of every door and size is still made, so no other draw moves. The level solve does move other sizes' units.
- **One rule, two readers:** the build stops if the sizes the scans hold back are not the ones whose launch build costing finishes late.
- **The launch-build check is restated before the run** (`trial_and_stock.trial_problems`): one launch build, done by the day the size goes on sale; or, where that day falls in its co-packer's hold by the ledger, done at the slip's end with no unit shipped or scanned before it. No size is named. Planted failures: a late build with no hold, a held build with a scan before it, and a held build later than the slip.
- **`WEEK_BIAS` and `DOOR_BIAS` will be measured again** by their registered method, since the scan world changes. Not on this branch yet. If either turns a gate from red to green, that is reported, not taken.

### 2026-12-25 — The co-packers' hold is built on its branch, not merged (rulings 20261225-0130 and 20261225-0530, for owner review)

- **Built:** `generation/seed_plant_hold.py`. The plant's calendar works the hold out once, the three wholesale writers apply it to the same orders, and costing walks the same slip and runs. `SLIP_HELD_RUNS` is on, on this branch only.
- **Order of service:** online first, then the week's wholesale lines by A5.38's year, the largest first, the small shops last. A cut is Cinderhaven's own `allocation_shortage` revision and is ordered again on the account's next PO after the held runs land. What no later PO can take is lost.
- **Online:** a line whose size is gone takes another flavour of the same size. The size asked for is in `truth.online_swaps` only. An order with no flavour to take is not placed.
- **Orders not placed (owner, 2026-12-25: "Yes to items 2 to 5"; `seed_plant_calendar.leave_out`):** the whole order is left out, not the one line, so it takes no stock. Its fees, card payment, refund and dispute go with it, and the payouts are worked out again. A subscription that would have begun with it begins with its next box, or not at all. The order is in `truth.online_swaps` alone, with nothing sent. Its number is not used again.
- **A8.01's own-site check is exact to the cent,** so a world with one order left out reads red. The owner's word: that check judges it on 30 worlds, a red is a finding, no width changes.
- **Drawn stockout weeks inside the hold's weeks are refused** for the held sizes, with their own reason. The draws and rates are unchanged.
- **Runs ordered before the hold** are the no-hold plant's own.
- **The built step read on 30 worlds with no hold in them (run 51743056609):** wholesale cut $168K in 2024 (64 to 448) and $720K in 2025 (442 to 1,147), beside the sizing's $165K and $719K. About $20K a world is never ordered again (9 to 41), $16K of it small shops.
- **Online orders with no size to take:** 27 of 30 worlds, median $0.4K, mean $4.4K, highest $73K. So the hold's own 30 worlds (run 51740527045) stopped, as built to. The sizing found fewer for one reason, in all 30 worlds (run 51762919025, one rule changed at a time): it sent customers a flavour that had already left the catalogue, from stock left over. Taking those flavours out moves world 5 from 189 units to 1,118, world 7 from 45 to 739 and world 13 from 54 to 1,938. The build then serves online from the first week's Sunday, not from the hold's first day, which brings them to 1,022, 662 and 1,450, the built step's own figures. **The earlier guess, that the sizing counted expired stock, was wrong:** using the built step's stock moves no world by a unit. These are the unplaced lines' units; the build now leaves the whole order out, which is somewhat more.
- **Found and fixed (runs 51763384489 and 51764860023):** no world built with the hold in. Both causes broke ruling 20261225-0530's own rule, that a run ordered before the hold is the no-hold plant's. (1) In all 30 worlds, chains order one size ahead of its catalogue date of 2025-01-01. The hold cut those orders, so the walk opened the size at its catalogue date, with a launch build sized for the earlier start. It now opens on the day the orders were placed. (2) In worlds 20 and 25, a restocking run ordered before a size opened was sized again without the stockout weeks the hold refuses. It is now kept as it was ordered. This replaces the first reading, that cuts all coming back at once outran the launch build. No figure, rate or draw changed.
- **A third cause, found on 30 worlds (run 51809953348) and fixed:** in worlds 4, 6, 9, 13 and 22 a stockout week drawn inside the hold had cut the launch build short, and the hold refuses that week, so nobody ordered the rest until the size opened. The rest is ordered as the hold begins. A cut is also ordered again in whole cases only. All 30 worlds build (run 51812697175).
- **Ruled by the reviewer, for owner review (20261225-1700):** no store scans a held launch before the first uncut order of it arrives at its account, sized first on the 200 worlds; the checks that hold orders to a plan read the world with the hold's moves undone through `truth`, listed by name before the run, with the as-built reading beside each; `unrefilled` excuses a held size only inside its own window; every own-site check moved by an unplaced order stays as it is and goes to the owner. Both are built; the entries above say how. Nothing merges.
- **Where the 2025 move comes from** (runs 51817845983 with the hold, 51817853997 without, 30 worlds): wholesale +$262K is $151K of 2024 orders ordered again in 2025, $54K of stockouts inside the hold that are cuts now and ship later, and $57K of fewer stockouts after it, because the plant's calendar is worked out again on its new stock. 2024's -$128K is $168K less asked for and $40K less shorted. No size outside the hold moves.
- **The cash ledger with those sales in it** (run 51814998207, `docs/sizing/ledger_hold_sales.py`): the first hold stays 2024-11-28, EBITDA keeps its sign every year, the November peak reads $3.694M / $6.947M / $10.400M and the owners' note $6.03M. Nothing restates.
- **The launch rule, sized on the 200 worlds before any code** (run 51817949180, ruling 20261225-1700, condition 1): a held launch that sells nothing for 0, 5 or 9 weeks leaves A1.04's 2025 at $61.38M and takes A7.32's 2025 from 7.488% to 7.489% or 7.519%. A11.21 reads no weeks and does not move.
- **Accepted by the owner, 2026-12-25:** the cut at the size it comes out, with A10.07 restated in the before-and-after table, which the owner sees before any merge. Worlds 5, 7 and 13 are explained before it too. No row, band or expected-red entry changed.

### 2026-12-25 — The co-packer hold's cut, sized before it is built (ruling 20261225-0130, ruled by the reviewer, for owner review)

- **Ruled:** on the branch only, orders are cut line by line from what the plant holds, the largest account served first (A5.26), with online's own sales kept back. A cut is a Cinderhaven `allocation_shortage` revision and its units are ordered again. No draw, rate or band changes. The merge and every row figure are the owner's.
- **Sized on 30 worlds (run 51725776310), nothing written.** Mean, low to high:

  | | 2024 | 2025 |
  |---|---|---|
  | Wholesale cut, $K | 161 (52 to 487) | 717 (451 to 1,078) |
  | % of wholesale units first asked for | 0.71 (0.11 to 2.09) | 2.61 (1.42 to 4.14) |
  | % of wholesale invoiced | 0.42 (0.14 to 1.27) | 1.61 (1.01 to 2.42) |
  | `allocation_shortage` already drawn, % of units first asked for | 0.19 | 0.24 |

- **Against the rows:** A10.07 says 0 to 1.26% of a year's units, in January. A5.10's budget is 1.05%. The build is over both, and part of it falls in December.
- **Who is cut:** 8 accounts on average. The three largest take 64% of it, though they are served first: they order the most, and once a size is gone nobody is served.
- **Not counted twice:** a drawn stockout already shorts 43,516 co-packed units in the window. The figures above read those weeks as refused.
- **Online:** it takes 60% of a size's stock on average, and more than A5.27's 10% on 9 sizes. On some sizes it takes more than there is, 5,335 units a world with nothing to ship.
- **The online swap (ruling 20261225-0530, ruled by the reviewer, for owner review), sized in run 51734922202.** An online line whose size is gone takes another flavour of the same size. 5,121 units and $24.9K a world move that way, and the wholesale cut rises $7K. 377 units and $2.5K a world find nothing to move to: none in many worlds, at most $25K on the own site and $22K on Amazon. An order not placed moves A8.01 and A1.01, so it is the owner's; the code does not drop one.
- **What the plant knew (the same ruling):** a run ordered before the hold is planned on the world with no hold, a later one on the orders as they stand.
- **In-house sizes,** held 2 or 3 weeks, would be cut $246K or $377K more. The row says none. Measured only.

### 2026-12-25 — Calibration on the registry's trends: WEEK_BIAS -0.0005, DOOR_BIAS -0.0040 (registered before the close run)

- **Decision:** bias run 51723658053 registers WEEK_BIAS = -0.0005 (0.29949, se 0.00010) and DOOR_BIAS = -0.0040 (0.54595, se 0.00110). They were -0.0004 and -0.0039. CALIBRATED_ON is world 0's new key, b1200d78...
- **Conditions:** the week bias is inside -0.0008..-0.0002. The planted week draws read 0.2981 and 0.3016 corrected, each on its own side of 0.30. All four door plants fail. The ACV spread is 0.3499 against 0.35. Dropped weeks move the reading by -0.0003 (disclosed).
- **The shelf fixture (run 51724498529, 200 worlds)** moves three signed rows a little: A7.32 7.41 / 7.11 / 7.48% to 7.38 / 7.10 / 7.49%; A1.04 $45.40M / $56.84M / $61.38M to $45.39M / $56.83M / $61.38M; A11.21 0.80 / 0.75 / 0.82 to 0.80 / 0.76 / 0.82. The owner restates and signs them before this merges.

### 2026-12-24 — Five sizes fall at A2.09's rates, and A11.26's median counts the window's launches (owner's ruling 5; the median ruled by the reviewer, for owner review)

- **Built:** the five typed at-risk and fading sizes ran from 130% to 40% of their pace in a straight line. They now lose A2.09's 20% or 35% a year, as the two the trial paces already did.
- **"Peaks and valleys"** has its check and is off the expected-red list: A2.09's counts, each decliner's yearly fall over its chain's steady sizes, and the falling pace of each delist-risk and borderline size. A size sold for under two full years is held by its path alone.
- **An error in our own test, corrected before it is run again:** A11.26's median covers every live non-club size (`group11_compliance.py`, the loop at lines 539 to 554). `test_every_pruned_size_is_under_a1126s_bar_in_both_quarters_before_it_leaves` left out the sizes launched in the window. On the new paths that put CHP-SB-001-S over the 25% bar in 45 of 300 made-up catalogues and CHP-SC-006-L in 7. It now counts the launches at `shelf_plan.velocity`'s pace. The bar, the 300 draws, the paths and the rank order are untouched, and a second test shows the old median still goes over.
- **What remains, in full:** the reviewer's sizing over 3,000 made-up catalogues still puts a pruned size over the bar in about 1 in 80, at up to 26.7%. The trial decides what is dropped and when, so there the size still leaves on the trial's date. Nothing is tuned for it. A built world that shows it is a finding to bring.
- Ruling: owner queue, 20261224-2245-U10-pruned-size-over-its-bar.

### 2026-12-25 — A5.45 and A2.24 vendored, both estimates (session, on the owner's signature)

- **Owner:** "Signed: A5.45 and A2.24, dated 2026-12-24, as built and worded in owner\20261224-2300-U10-two-rows-to-sign.md, both marked estimate, not sourced."
- **Vendored:** spec e5e3b1f. The late windows are split by the row that governs them: Kroger's reads A5.15, and Whole Foods, Sprouts, Costco and Regional read A5.45. `story_trend`'s two pair paths leave the inline list and read A2.24.
- **No value changes,** so no world does. A pair's old floor of 0.2 went: a path that ends at 0.5 never reached it.
- **Also in the spec's batch:** A8.06 and A8.09 now say the cycle rates alone give 6.4% churn a month, not the printed 9%. Nothing here reads the 9%.

### 2026-12-24 — Kroger's on-time window is A5.15's two days (session, for owner review)

- **Was** one typed day. A5.15 and A10.11 both print a 2-day late window, and A5.06 a 2-day delivery window.
- **What it does:** a Kroger PO's due date, and so every late delivery, falls one day later. The on-time share is drawn from A5.11 and the days past due from A10.11, so neither changes by design.
- **The other four** (Whole Foods, Sprouts, Costco, Regional) have no registered window. Their typed days stay owed until the owner signs a row.
- **Seed 0 re-recorded** from GitHub run 51715856683: 11 of 80 tables and 30 of 442 published figures moved. No fill or gross figure moved. The hold's date comes from the ledger, which reads no world. EBITDA is not a published figure and nothing here reads it; the nearest is retailer recoveries, $424,779 to $397,150 over the three years, because the disputes are redrawn. `costing.fct_lot_shipments` moved because it copies each order's ship date; production, the lots and the balances never read that date and are unchanged.

### 2026-12-24 — A9.12's last six keys and the plant's out-of-stocks row are checked; three keys go to U11 (session, for owner review)

- **Read off the built world, exact:** receivables, the mean DSO Q4 collects at, and the months the Q4 build sits on the line. All three follow from the built dollars and account mix.
- **Judged by checks that already exist:** the cash cycle (both printings), and inventory with AP. The finished-goods part is the `a912_finished_goods` gates, red for 2024 and 2025 under U10 until the close. A green arm on planned days would have hidden that.
- **Not checkable:** the 20 days of raw and packaging stock. No table holds it, so it is the ledger's alone.
- **"Out of stocks -- manufacturer"** is off the expected-red list: every line shorted at the plant falls in a week the shelf ends empty, and every empty week has its run or its outage. The rule is `test_production_runs`'s own.
- **To U11:** `RECEIVING_DISCREPANCY_RATE`, `RECEIVING_DISCREPANCY_MIX`, `REMITTANCE_RESIDUAL_TARGET`. Receiving errors and the residual are injected, which is U11's work. No value moves.
- **U10's owed arms 32 -> 26,** all A10.07 and A10.19: they wait on the co-packer hold.
- **Slices have no start dates (owner):** every date is a latest-by. A ready slice starts at once; a line that waits names the ruling, signature, run or slice it waits on.

### 2026-12-24 — A lot past its date is written off, never sold (A2.12; session, for owner review)

- **Was:** costing gave each lot an expiry date and nothing read it. Since the stock policy, 5 of 30 worlds sold an expired unit, 1,391 at most.
- **Built** (`seed_costing.simulate`): a lot sells through the last week that ends on or before its date, then leaves the shelf. A run is planned net of what will date out before the weeks it is for, so every sale is still made.
- **No new table:** what a dated lot made less what it sold is what was written off. The schema says so, and the unit and dollar checks count it.
- **Checked in every world:** no unit sold after its lot's date, and none on the shelf past it (`tests/test_costing_integrity.sql`).
- **Found, for the close table:** A5.21's inventory write-off (that row's second figure, not its stockout share; A11.12 reads it) is 1.5 / 2.0 / 2.5% of average stock a year, for short-dated and damaged goods. The built worlds write off 0 / 0.9 / 2.8% (30-world means, run 51718797071: $0K / $17K / $58K; 2025 runs from 0.3 to 7.2% by world). All of it is stock left over when a size was dropped. No size still on sale dates out, and damage is not built. Not tuned.

### 2026-12-24 — The own site's fix moves to stream 976; A4.07's confirmation goes in the close table (owner)

- **Owner, 2026-12-24:** "Stream 979: tell U10 to give its own-site fix a number of its own; yours stays." U11's `seed_price_inversion.INVERSION_SEED` is 979. PR 117 took the same number because only main was searched.
- **Now 976**, used by no generator, test or note on any branch. Only a world whose year is over draws on it, and of the drawn seeds that is 3177 alone.
- **Checked again** (runs 51704513017, 51704516193, 51704530488): 0 of 80 tables and 0 of 442 keys moved on seed 0; 120 drawn seeds, none refused, only 3177 changed; world 3177 builds whole. On 976 it moves two subscriptions off CHP-PS-004-L, to CHP-PS-007-S and CHP-SC-001-L, where 979 moved one.
- **Picking a stream number:** search `generation/` on every branch, not main alone, as for a row number.
- **A4.07's result stands and goes to main with U11** (owner). The final close table shows its three confirmation readings beside the first run's 63.2 / 31.9 / 12.6, each with its band, and the note that strong passed at the low edge and the reviewer ruled chance.
- **On the final 30-world run:** "If strong sits at the low edge again in the final 30-world run, it goes to the reviewer as a question before the close."

### 2026-12-24 — Seed 3177 and the own site's subscriber limit: sized and fixed (session, on the owner's instruction)

- **The fault:** a subscriber's box holds two of its own size. In seed 3177, 2023, the 546 boxes of CHP-PS-004-L hold 1,092 and the year sells 1,087 to subscribers: 5 short. `seed_own_site.plan` refuses.
- **Sized** (`docs/sizing/subscriber_room.py`, GitHub run 51691209414, the step unchanged, no world built): the 105 seeds already drawn, 0-29, 3000-3059 and 3164-3178. One is over. Each seed's fullest size runs from 69% to 100.5% of the limit; six are over 90%.
- **The tail of something common, not a freak:** in 2023 the large sizes' boxes hold 61 to 69% of what they sell to subscribers, with a spread of 7 to 11 points. CHP-PS-004-L sells least and is nearest: 68.7% on average, over 90% in 4 of 105. Seeds 0 to 29 reach 89.2% (seed 15); seed 0 reaches 85.9%.
- **The fix:** only where a year is over, a subscription to that size which first ships in that year moves to another size, drawn at the sizes' own weights from those on sale all its life with room for its boxes, one at a time until the year fits. It draws on a stream of its own, as the step's redraw for a size not on sale does.
- **What it moves:** nothing that builds today. The new code is reached only where the step now refuses, and it takes no draw from the step's own stream.
- **Built** after U11's confirmation finished (run 51697369478): `make_room` in `generation/seed_own_site.py`, stream 976 (979 as first merged; see the entry above). A year with no subscription able to move still refuses.
- **Read again with the fix** (run 51700483511): 3179 to 3193 joined, 120 seeds, none refused. Seven are over 90%, 3188 the new one. Only 3177 moves anything: one subscription, from CHP-PS-004-L to CHP-SB-002-S (on stream 979; the entry above has 976's).
- **Seed 0 rebuilt** (run 51700480570): 0 of 80 tables and 0 of 442 keys moved. No signed figure moves.
- **World 3177 built whole** on a throwaway branch (run 51701095733).
- **Planted** in `tests/test_own_site.py`: a year sold two units short of a size's boxes, through the whole step. It fails with the fix switched off.
- **Not drawn:** 3060-3089.
- **Owner:** Shawn.

### 2026-12-24 — Amended before it restarts: A4.07's confirmation on seeds 3164 to 3193 less 3177 (owner)

It amends "Registered before it runs: A4.07's evidence tiers" of the same day, which stays as written.

- **What happened:** run 51689064657 stopped at seed 3177. The own site's step refused that world: its subscribers hold more of a size than the year sells. That step is the same before and after the redeal and runs before any dispute exists. The run printed no reading and kept none, so nobody has seen one. Seeds 3164 to 3178 were drawn; 3179 to 3193 were not.
- **Owner, 2026-12-24:** finish on its 29 worlds, and do not change the own site's step until it has, "so that run reads the same code". The fix to that step is a change of its own.
- **The run:** seeds 3164 to 3193 less 3177, at commit c46352a0ab4a87ddbbcdb6573dfae8f91abd74ef (`u11-key2`): `seed-runs.yml`, tier `a407`, `probes=confirm`. No file of the generator has changed since f63165e. It finishes the one confirmation and is not a second: each seed gives the world it gave before.
- **Left out:** 3177, and any other world that step refuses for the same reason, each named in the log. More than three in all, or any other failure, is no verdict and goes to the owner.
- **Judged as registered:** the three evidence tiers, same gate code, centres, k and z, the band at the number of worlds read.
- **Added by the owner before any reading was seen:** "if moderate-evidence recovery passes but reads above 30.0% again, it is flagged as a question for the reviewer before the redeal is recorded, pass or not. Print the confirmation's three readings beside the first run's."
- **`dispute_recovery_blended` is shown and not judged.** The owner expects it red: the validity ruling lowers blended recovery, and A4.07 restates at the close. It stays open under that reason.

### 2026-12-24 — Registered before it runs: A4.07's evidence tiers, one confirmation on seeds 3164 to 3193 (owner, under the standing rule of 2026-12-21)

- **Owner, 2026-12-24:** "Confirm once, under the standing rule: 30 fresh seeds registered on main before the run, the fix unchanged, one run. If no evidence level fails, record the redeal with the three small figure changes. If any fails, nothing is recorded and it comes to me with which level and by how much."
- **What is confirmed:** branch `u11-key2`'s redeal of the dispute draws. No rate changed; every dispute got a new draw.

| Gate, seeds 0 to 29 (first red in run 51670158560, read again at full size in run 51684584316) | Mean | Band | Centre | k | z | |
|---|---|---|---|---|---|---|
| `dispute_recovery_rate[moderate]` | 0.31912 | 0.23341 to 0.31659 | 0.275 | 13 | 2.8905 | **red, outside by 0.00253** |
| `dispute_recovery_rate[strong]` | 0.63156 | 0.58238 to 0.66762 | 0.625 | 13 | 2.8905 | pass |
| `dispute_recovery_rate[weak]` | 0.12576 | 0.11868 to 0.13132 | 0.125 | 13 | 2.8905 | pass |

- **The run:** seeds 3164 to 3193, never drawn, at commit f63165ecd9b68205c1fc967c2def80829629ece8 (`u11-key2`): `seed-runs.yml`, tier `a407`, `probes=confirm`. Once, never again on these or other seeds. It refuses to start unless this entry is on main.
- **How it is read:** all three evidence tiers are judged, wider than the rule, which judges the red one alone: the owner's words are "if no evidence level fails". Same gate code, centres, k and z. None red: the first red is recorded as chance and the redeal is recorded. Any red: nothing is recorded, and the tier and the size of its miss go to the owner.
- **`dispute_recovery_blended` is printed and not judged.** It was red before the redeal and stays an open red of its own.
- **A world that cannot be built** stops the run without a verdict, and that goes to the owner. No seed replaces it.
- **The block (session's reading, for owner review):** the ledger's next block is 3060 to 3089. It is held for a red gate on a close run, and this was not one. The owner's note named 3164 to 3193.
- **Known before the run:** a correct generator turns one of the three red in about 1.2% of such runs. A green does not prove there is no fault: one as large as the first reading, 4.4 points on the moderate tier, would be missed about four times in ten.
- **Since the first run, no file of the generator changed.** What changed is this check, its tests and workflow job, and the before-and-after comparison (`docs/sizing/headlines.py` and its two files).

### 2026-12-24 — Steps 3 and 8 wake a sleeping app before reading its login (owner-ordered; the limits are the session's, for owner review)

- **Why:** Fly runs no command in an app that is asleep, so step 8 would have failed every sleeping one.
- **Only an app that goes back to sleep by itself is woken.** One switched off by hand stays off, and a scheduled job is never started, because starting it runs it. Both are a FAIL that says why.
- **`flyctl postgres connect` with no user is now a FAIL,** in code and in workflows. flyctl passes user `postgres`, and the database app's `connect` command supplies the administrator password (read in both projects' source, not run). It would keep working after the password changes, so nothing else would show it.
- **Blocks step 8 until fixed:** channel-profitability-analysis `scripts/refresh_data.py`, where-the-money-comes-from `scripts/00_export_snapshot.py`.

### 2026-12-24 — Step 8's code check sees a connection URL that names the administrator (owner-ordered; the reach is the session's, for owner review)

- **Why:** four scripts connected as `postgres` when `DATABASE_URL` was missing. The check looked for a user name on one line, not a URL, so it passed them.
- **Now caught:** a URL naming `postgres`, and a user-name fallback in any of the fleet's languages, on one line or several, dbt profiles included. On GitHub, only edi-reconciliation-tool still has one; its PR 37 is held.
- **Test files stay out.** Workflows are the check's own third arm.
- **`flyctl postgres connect`** was left out here, and is caught since the entry above.
- **It reads this PC's copies,** so pull each project before step 8.

### 2026-12-24 — Step 2 moves a stale `.env` onto the live app's login, and rehearses on stand-in folders (session, for owner review)

- **Built:** `create_consumer_logins.py` also moves the `.env` of four projects whose login exists and whose live app uses it. It reads that login from inside the app and logs in with it once before the plan. The password is not changed, so the live app is not touched. One plan, one typed `CREATE`.
- **Why not a new password:** a new one would have to go into the live app too, and a mistake there takes a public page down.
- **A missing `DATABASE_URL` is added,** at `localhost:5432`, where the tunnel listens. One that points at another database still leaves the project out.
- **A kept copy git does not ignore** goes into that checkout's `.git/info/exclude`. A `.env` git does not ignore still leaves the project out.
- **Step 3 reads each project's own setting names,** from the script that writes them.
- **Rehearsal:** both scripts run whole in the dry run. See FAILURES, same date.
- **Two CodeQL alerts, left open for the owner:** the rehearsal writes the throwaway test server's password into its stand-in folders (`tests/project_folders.py`, `tests/rehearse_u12.py`). No real password. CodeQL is not in the merge gate.
- **Owed before go-live step 8:** `check_no_postgres_login.py` cannot read an app that is asleep, and reports it as a failure. Same cause as here, not fixed here.

### 2026-12-24 — The dry run proves the projects' logins outlive the rebuild (session, for owner review)

- **Built:** the stand-in makes every login in `create_consumer_logins.py` with that script's own code, before the platform's logins. The dry run logs in as each one before the rebuild, after it, and after `-Retire`'s changes and a daily build. It fails if one is refused a relation it read or one the rebuild made, or if a relation it read is gone.
- **Why:** the owner asked whether step 2 can run early. The access comes from the group role `cinderhaven_reader`, which no rebuild drops, but no rehearsal step had tested it.
- **A check that sees nothing cannot pass:** last, one login loses its read right, and the step fails unless that shows.
- **Also:** `tests/test_consumer_claims_filter.py` runs on Postgres the filter the projects use for billbacks inside the trade allowance (ruling 20261223-2316).

### 2026-12-24 — The plant's stock: cover reads A9.12, lead time reads A5.29, and the Q4 build is made (owner's ruling 1)

- **Rule (owner):** cover reads A9.12 and lead time reads A5.29. Any move in fill, gross, EBITDA or the hold goes to the owner before a merge.
- **Built** (`seed_costing.StockPolicy`): the finished goods held are A9.12's days less its raw and packaging. A run is drawn down evenly, so half of one is held on average: a run covers twice what the goods are over the 18 safety days. Lead time is A5.29's by where a size is made. The launch build lasts until the first run ordered after it. It replaces one 35-day lead, 28 weeks of cover and a 22-week launch build, which no row held.
- **Q4 build:** A9.12's 40% of finished goods, made over August and September and gone by 31 December, on the daily ledger's own ramp. No row says which sizes carry it, so every size does, in proportion.
- **Derived, not fitted:** the cover comes from the row by arithmetic. Where the built days differ from the row's, the difference is reported and the cover is not moved to close it.
- **Owed:** the 18 safety days have no row. One is brought to the owner to sign.

### 2026-12-24 — The cash ledger on the built stock moves the peak, the note and the hold (measured; direction given, nothing signed)

- **Run 51683574539, docs/sizing/ledger_built_stock.py,** A9.12's finished goods at the built 30-world means, EBITDA and raw materials held: November peak 3.694 / 6.962 / 10.368 -> 3.631 / 6.705 / 9.776; first hold 2024-11-28 -> 2024-11-30; owners' note $6.00M -> $5.54M, dated 2024-12-01 in both.
- **By month,** the built shelf and its smaller Q4 build in the ledger: hold 2024-12-30, note $5.01M on 2025-01-01.
- **The row is a year-end level,** not an average. Against the ledger's own daily average (1.875 / 2.498 / 3.135) the built goods are 2 / 5 / 15% short. An earlier figure set an average beside a level.
- **Direction (owner, 2026-12-24; nothing signed):** at the final close the ledger reads built stock, measured on the last 30-world run with the co-packer hold and U11's cuts in. A9.12 restates to what the plant holds, and the peak, the hold and the owners' note follow, once, in the close table. Until then the signed rows stand and print as signed.
- **For that table:** both readings side by side, average stock and month by month, like for like against the ledger's own yearly average, and which one the ledger's method supports, with the reason.
- **Listed by the owner's word, under U10 until the close** (`tests/stock_terms.py`, 30 worlds, run 51687834904, like for like): finished goods 2024 -$0.134M (-5.4%), 2025 -$0.480M (-15.3%); Q4 build 2024 -$0.376M (-38.6%), 2025 -$0.552M (-49.5%). 2023 passes and is not listed: goods -1.7%, and the build -16.3%, inside its band by $0.001M. U10's owed arms 36 -> 32.
- **What a restatement feeds back into:** `seed_costing.StockPolicy` sizes the plant's cover from A9.12's DIO, and supplier bills, AP runs and the hold's slipped runs come from the ledger. Restating A9.12 in place lowers the plant's target and the next world holds less again. The planned days need a row of their own, which the plant reads, before A9.12 becomes what is held. For the owner to sign with the table; not sized.
- **Owner:** Shawn.

### 2026-12-24 — The retailers' score and the short-ship are 30-seed gates, red until U11 (listed by the owner)

- **Built, 30 worlds (run 51675880679), against the row:** scored in-full 95.15 / 94.33 / 92.96% against 94.58 / 92.97 / 91.35; aggregate short-ship 6.31 / 7.01 / 8.42% against 6.96 / 8.56 / 10.15.
- **Why:** Cinderhaven's own cuts are light (0.87 / 0.93 / 1.07% against 2.00 / 2.75 / 3.50) and over-ship is not built; both are U11's. Adding the missing cuts and netting A5.12's over-ship (0.3 / 0.4 / 0.5) gives a short-ship of 7.1 / 8.4 / 10.3. That is arithmetic, not a build; the scored in-full was not sized the same way.
- **Listed by the owner's word, 2026-12-24,** under U11 in expected_red_gates.json, with the exact gaps: scored in-full +0.57 / +1.37 / +1.61 points, short-ship -0.65 / -1.55 / -1.73. They come off only when U11's cuts and over-shipping are built and they pass. U10's owed arms 39 -> 36.
- **Owner:** Shawn.

### 2026-12-24 — Why the plant holds less than A9.12: its stockouts (session; the disposition is the owner's)

- **The Q4 build was built with the stock policy** (d19abb5). The merge note to the owner did not name it.
- **30 worlds (runs 51668024487, 51669837218):** finished goods $1.84M / 2.36 / 2.66 against the ledger's own yearly average of 1.87 / 2.50 / 3.14, 2 / 5 / 15% short; October's mean less July's $0.61M / 0.60 / 0.56 against the ledger's 0.72 / 0.97 / 1.12, 16 / 39 / 49% short.
- **Cause (docs/sizing/stock_gap.py, run 51671928437):** on made-up demand the policy holds the row's days until stockout weeks are added at the built rate; they take about 3 / 6 / 8 days. A run before one is cut so the shelf ends that week empty.
- **The build is not read from two single weeks:** the end of September less the end of July depends on when runs land, and reads negative in 2025 with no stockouts at all. Month means were chosen after the figures were seen; the build is short on both.
- **Ruled by the owner, 2026-12-24:** leave the stock as built and disclose the gap. Later the same day: the checks go on the expected-red list under U10 until the close, and the wording waits for the close (see the entry on the cash ledger).
- **Correction, the build:** the plan itself reads 84% of A9.12's build on October's mean less July's, since the build is drawn down through October. The figures above are like for like, so that is already out of them. The sizing shows stockouts explain the goods' gap; it does not show they explain the rest of the build's.
- **Published data (world 0):** goods $1.95M / 2.48 / 2.74 against the ledger's 1.87 / 2.50 / 3.14, 4% over, 1% and 13% short; build 0.66 / 0.38 / 0.37.
- **Reader:** the live S&OP post leads with production's old stock ($3.47M to $6.30M, up 82%). In the new data 2024 rises 27% and days stay at 38.3, so the post needs a rewrite (U22).
- **Do not** raise the cover to close the gap (owner, 2026-12-24: no tuning).
- **Owner:** Shawn.

### 2026-12-24 — A5.42 and A5.43 vendored; the list dates are disclosed (session, on the owner's signatures)

- **`SAFETY_DAYS` reads A5.42** (18 days, an estimate with no source, signed by the owner 2026-12-24).
- **The co-pack demo's stock and booked runs read A5.43.** The row was A5.40 for a few hours; U11 holds that number.
- **The README's data notes** say shelf lists change on the first day of a quarter (A7.08, signed). The sentence on January promotions goes in with U11, whose data it describes.
- **The booked runs' typed quantities are gone.** Nothing read them: each size runs its minimum (A5.29). The schedule built is the same, 11 runs.
- **No figure in the data moves.**
- **Owner:** Shawn.

### 2026-12-24 — Co-packer invoices are built from each world's own lots (option A, built; session, on the owner's ruling)

- **Built:** `bill_shares()` in `seed_costing.py`. Each co-packer's year of bills is what its own lots completed that year cost, on the ledger's purchase days. The materials supplier bills the rest of the year's ledger spend.
- **The rule it is held to (owner):** "supplier invoices match the ledger within $1K a year in total". It replaces the 2026-12-10 rule that held co-packers and materials apart.
- **Check 3 leaves the expected-red list.** Co-packer bills equal the co-packed lots' cost within $1K a year, in every world.
- **A5.22's share is a cross-seed gate:** the 30-world mean by year against 24.4 / 26.5 / 28.4%, at 17(a)'s width, a family of its own (`tests/copack_terms.py`). Its worlds had been read before the gate was written; the rule and the centre were not chosen from them.
- **Disclosed:** a bill's date is a ledger purchase day, in the README's data notes and the mart's description. A5.22's row says it in the spec's next batch.
- **Owner:** Shawn.

### 2026-12-24 — Three rulings: the stock policy merges, co-packer invoices take option A, list dates stay (owner)

- **Stock policy:** "Merge the stock policy, once the two recorded copies are redone and nothing else is red. Bring the safety-days row to sign. A9.12's days read 1 / 3 / 6 under the row: bring that as a line at the
  close, no tuning."
- **Its run (51629443489, 30 worlds):** red on the two recorded copies and on Kentucky at seed 25, in the words the owner accepted on 2026-12-23. Both copies are re-recorded from GitHub's seed 0 at 15c9885: 21 tables
  move, all of them costing's, or orders, disputes and payments that read the plant's stock.
- **Moved, shown to the owner before the merge:** world 0's 2024 gross margin 42.99 to 42.80%; product cost $23.58M to $23.66M. Fill and wholesale invoiced move in the third decimal over 30 worlds; EBITDA and the hold do not move.
- **Corrected the same day (found by U11):** the line above first said fill and wholesale invoiced "do not move". In world 0 wholesale invoiced rises $1,289 over three years, $108,858,006 to $108,859,295, all of it
  distributors ($400) and small shops ($889). **Also moved in world 0 and not shown to the owner before the merge:** dollars recovered from retailers, $407,583 to $424,779; the retailer recovery rate, 13.6 to 14.2%;
  distributor deductions, $875,698 to $882,630. Every 30-world gate still passes.
- **World 0's recovery move is a redraw, not an effect of the stock policy** (owner's test, 2026-12-24; no new build). Runs 51572569300 (before) and 51639668420 (after), 30 worlds: recovered dollars over disputed
  dollars 33.35% (SE 0.64) to 33.36% (SE 0.65), paired move +0.01 points (SE 0.26). Weak, moderate and strong evidence each agree within 0.8 of an SE. World 0 moved +1.5 points; 11 of the 30 moved at least that far, 15 up and 14 down.
- **Why it moves:** disputes are drawn in sequence, in filing order, from one stream both channels share. The stock policy changed distributor deductions (2,522 to 2,526 rows), so every outcome after the first changed
  filing is redrawn. World 0's retailer deductions are identical, 6,787 rows and $2,997,841, yet their recoveries moved.
- **Not measured:** the runs record the rate for retailers and distributors together. They hold no retailer-only rate and no recovered dollars, so those have no 30-world mean. U10's last 30-world run records both.
- **Merge notes list every published world 0 figure that moves** (owner, 2026-12-24).
- **Co-packer invoices:** "A, and supplier invoices match the ledger within $1K a year in total. Say in the row and the dataset notes that a co-packer bill's date is a ledger purchase day, not the day a run finished."
  The total replaces the separate rule of 2026-12-10. Built after this merge.
- **List dates:** "decided. Leave the dates and disclose. Do not weigh it again". A7.08 restates to what the data does (lists change on the first day of a quarter), its wording reconciled with A7.10's two reviews
  a year, and the dataset notes say so. The owner signs the wording. A1.04, A7.32 and A11.21 stay signed as they are, and U11's accepted promotion calendar stays as built.
- **On record, nothing built from it:** growth on April 1, over 200 worlds (runs 51640678884 and 51631566496), would print A1.04 at 45.39 / 56.83 / 61.38, A7.32 unchanged, and A11.21 at 0.80 / 0.74 / 0.79.
- **Do not** move the list dates, weigh them again, or tune the cover to close A9.12's 1 / 3 / 6 days.

### 2026-12-24 — Heavy work runs on GitHub for every unit, and the scripts refuse to start here (owner)

- **Rule (owner; owner rulebook, principle 17):** 'Make "heavy work runs on GitHub" permanent for every unit.' "world builds (seed 0 included), database tests, fixtures, sizings, calibrations and multi-seed runs go to
  GitHub, by hand, side by side. The PC is for editing, git and unit tests with no database."
- **Guard (owner):** "the local world-build and local-database scripts refuse to start unless given an explicit flag with a written reason, and they log that reason." Built as `generation/pc_guard.py`: off GitHub
  every such script, and any pytest run holding a `db` test, stops before it does anything. `--on-this-pc "the reason"` lets one through and logs it to `~/.cinderhaven/on-this-pc.log`, outside the worktrees.
- **Decided while building, for owner review:** fixtures, sizings and calibrations refuse too, not only world and database scripts, because the rule names them. `seed_runs.py` still refuses more than one seed, reason or
  not, as before ("Multi-seed runs on GitHub only", 2026-12-23). `tests/outage_world.py` may start here: the fast tier's own test runs it, with no database.
- **What stays on the PC** is one table in CLAUDE.md, "What stays on this PC". A step not in it runs on GitHub.
- **Do not** add a script to `LIGHT` in `tests/test_pc_guard.py` to get past a refusal.

### 2026-12-24 — Nothing heavy runs on this PC; seed 0 and sizing questions run on GitHub (owner)

- **Rule (owner):** "From now on, nothing heavy runs on this PC. Owner's instruction. Every world build (seed 0 included), database test, fixture and calibration runs on GitHub runners, started by hand, side by
  side where they are independent. This PC is for editing, git and unit tests that need no database. Spec checks run through an on-demand workflow in the private spec repo; billed minutes approved inside the $10
  budget. If a step can only run locally, say which and why first."
- **Built:** `seed-runs.yml` gains `seed0` (seed 0 against the baseline, the hard gates, every acceptance test; it sends the hashes and the canon's keys, so a baseline can be re-recorded) and `probe` (a sizing
  question from `tests/probes/`, put to 30 worlds). Both read as a role that cannot read truth, and what they send is searched for the seed's own truth-side values first. `seed_runs.py` refuses to build here.
- **Only runnable on this PC, and why:** the three `pc_only` tests. Two run price-point-architecture's code, a private repository a public runner cannot read; one searches this PC's own run files. None is run until
  the owner is told first.
- **Supersedes** "This PC builds seed 0 only" (2026-12-19).

### 2026-12-24 — U10's seven rulings, two wordings, and A10.07 signed (owner)

- **Accepted as recommended: 1 (stock policy), 3 (A7.15's step), 4 (17(a)'s width), 5 (sales trends), 6 (consequence chains), 7 (the Seasonality row).** "Nothing is pre-approved: any move in fill, gross, EBITDA
  or the hold comes to me before a merge."
- **2, co-pack invoices, not as recommended:** "In each world, co-packer invoices are built from that world's own co-packed lots and must match them within $1K. The 30-world mean of the share is judged against A5.22 as
  a cross-seed gate. If the ledger cannot follow a world's lots, say why and size it before building anything."
- **3:** "the disclosure goes in the row and in the dataset's own notes, since a reader of the data will see the step."
- **3, done:** the README's "Notes on the data" says when the rate steps up, by how much, and that no event caused it. The row says the same.
- **7, done:** the Seasonality row runs A7.19's own check on the finished world and leaves the expected reds. 30 worlds hold the same months as mean gates.
- **6:** "split shipments dropped, recorded as not modelled." They are not modelled.
- **Wordings:** A8.14 "approved once the 30-world figure is in"; the co-pack demo row "approved, marked as written for the demo and not measured".
- **A10.07 signed (owner), 2026-12-24:** 0 to 1.26% of a year's units, over the 1.05% budget. The spec's record is `DECISIONS#u10-a1007-signed`.
- **Do not** judge a world's invoices by the 30-world mean, or widen the $1K so that a world passes.

### 2026-12-24 — Accounts pay at A9.11's days, and what is due after the window is unpaid (ruled by the reviewer, for owner review)

Owner queue 20261224-0545. The typed 25-to-55 and 28-to-60-day draws were a second value for A9.11 and retire. They are still drawn and thrown away, so nothing after them moves.

- **The day:** an account's PO month is paid its A9.11 days after the month's mean ship day, weighted by what each shipment invoiced, to the nearest whole day (a half goes up), and never before the
  month's last shipment (`generation/seed_payment_days.py`).
- **Unpaid:** a payment due after 2026-01-02 is not written. On seed 0 that is 12 of 261 account-months: 233 orders, $4,907,247 of open receivables ($4,091,844 retailer, $815,403 distributor). A month that
  invoiced nothing has no payment. An unwritten payment keeps its number and its residual draw.
- **Trade is on the order.** `raw.retailer_orders` and `raw.distributor_orders` carry `trade_allowance`: A11.29's card on what the order invoiced, paid or not. A4.14's check and A11.29's read it there. Column,
  names and formulas are U11's own, copied by hand. What was taken stays on the payment: never add the two.
- **Deductions:** slotting is dated the day its payment lands, so its 56 rows move with it; none changed year and none was lost. No other deduction changes its day. 111 deductions ($37,209) belong to unpaid months and
  name no payment. Deductions dated before their payment go from 926 to 4,812 (retailers) and 566 to 914 (distributors): U11 decides, as its own question, whether any should move.
- **Checked** (`tests/payment_days.py`, shown red on the old world first): every payment on its exact day for its own orders, and every unpaid month due after the window. Built days: Walmart 61.97 of 62, Kroger 38.06 of
  38, Whole Foods 34.98 of 35, Regional 44.99 of 45, Sprouts 35.01 of 35, Costco 30.09 of 30, UNFI 24.95 of 25 (one payment held to its last shipment, set aside), KeHE 33.00 of 33, DPI 32.07 of 32.
- **Figures that moved on seed 0** (no first-order one): retailer payments received $20.57M / $27.51M / $31.36M -> $18.87M / $27.03M / $31.14M; `trade.structural_allowance`, now by PO date, $3.23M / $4.31M / $4.91M ->
  $3.52M / $4.37M / $4.88M; cents per dollar 79.43 -> 79.35 wholesale, over paid months only.
- **`workingcapital.dso_days`** found each order's payment by the old draw's 25-to-55-day window. It now reads the payment that covers the order's own month: 24.69 / 26.76 / 24.97 -> 57.30 / 57.63 / 57.03. It is retailers only, from
  the PO date, so it is not A9.11's DSO. It is printed as "retailer days from order to payment, paid orders", and U12 renames it at the relock (owner queue 20261224-0720, ruled by the reviewer, for owner
  review; the steps are in `docs/runbook-regen.md`). Left out as unpaid: 189 retailer orders, $4,091,844, all from 2025; none from 2023 or 2024.
- **`revenue_invoiced.gross_invoiced_retailer`** summed payments. It now sums invoices and stays $81,461,115.31 (session, for owner review).
- **Tables that moved:** both order tables (the new column); both payment tables; both deduction tables (slotting's day, no payment named, and ids numbered by date); and disputes, post-audit claims and placement costs, which hold those ids.
- **Two owed parity checks paid** (A9.11's blend and its DSO on net sales): U10 52 -> 50.
- **Merged on run 51572569300,** 30 worlds, red on one line only, the one the owner ruled chance: "KY: 783 of 64,574 is 1.21%, want 1.05% within 0.16%", seed 25. PR 91 merged the same way on run 51560048338.
- **Do not:** write a payment dated after the window, or move one back to the window's end. Do not read accrued trade off the payments.

### 2026-12-24 — A5.07's retailer cancels are read across seeds; the rule is set before any world is read (session, for owner review)

- **Two gates** (`tests/cancel_terms.py`), each a count at one seed, recorded and never failed. `a507_retailer_floors_missed` counts the retailer-cancel floors a seed leaves empty: 32 floors,
  and A5.07's own odds give 3.38 missed in a correct world. `a507_late_cancels` counts the POs cancelled for lateness: the registry gives 7.84 over the window.
- **The rule:** the mean of a run's seeds sits within 1.96 standard errors of those figures, two-sided. The width comes from the registry's odds, not from the seeds: at 30 seeds 2.94 to 3.81
  floors, and 6.84 to 8.84 late cancels (U18's `poisson_band`). A red is brought as a finding. It is not a reason to widen the rule.
- **Paid without a gate:** Test A, launches and exits come from the pinned trial and are the same at every seed, which existing tests prove.
- **Moved to U11, not paid:** A5.07's floors on Cinderhaven's cancels and 05:154's revision presence. Both count rows with A5.10's data_defect reason, which U11 writes. So the red
  `test_what_the_gates_read_is_named_until_it_lands` stays red, and its owner is now U11.

### 2026-12-24 — Fifteen of U10's 67 owed parity checks are paid; 52 are left (session, for owner review)

- **New on the built world:** own-site orders by month and type sit within one order of group 8's in all 36 months. It covers four figures: the monthly series, A8.17's month shape, A8.03's
  orders a month, and, with the by-year check that was already there, A8.02's orders.
- **Already proven, now said so:** six are fixed by the dispute check, month by month and network by network; three, A5.11's and A5.12's internal fill and A5.12's retailer increase, are what
  the 30-seed gates are centred on.
- **Two are no fact about the world:** A8.03's worst corner of the network band and its VAMP maximum are what-ifs, so they are marked unread.
- **Still owed, though the seeder's plan has it right:** A8.02's new customers. Nothing in `raw.shopify_orders` marks a first order, and a customer from before the window looks new. The lift
  in a new retailer's states (A8.17) is likewise checked on the plan only.
- **Do not** count a check on the seeder's own plan as a check of the built world.

### 2026-12-24 — Eleven of U10's 22 typed settings are settled, and the new-products check is written (session, for owner review)

- **Three read a row:** the retailers' and distributors' shortfall reasons are one split, A5.10's allocation_shortage 30 to production_shortfall 20, at every account; the dispute win rate
  is A8.04's 12%, as group 9's signed ledger takes it. The typed carrier and data-defect weights went: a plant stockout never carried them.
- **Eight are exempt, each with its reason in the key table:** five shape an own-site basket or box that the year's registered orders, units and dollars close; the rest are a month in days,
  a quarter in weeks and a card label no figure reads apart.
- **New products is checked, not expected red:** launches from accepted submissions at A1.10's floor, catalogue exits at A11.21's, and a production run for each. The pre-registered gates
  read launches and exits the same way, no longer from authorizations. Two of the three things those gates were waiting for are paid; the per-seed records are left.
- **What moved at seed 0:** three tables, the retailer, distributor and small-account shipment lines, in the reason column. Row counts, receipts, deductions, costing and every other table are
  identical. The baseline is re-recorded.
- **No 30-world run for this:** the reasons take one draw a line as before, and the launches and exits are the pinned trial's, the same at every seed. The next close run reads the new check on all 30.
- **Left out on purpose:** Kroger's delivery window is typed 1 day against A5.06's and A5.15's 2. It can change which late orders are cancelled, so it goes with the stock-policy run.

### 2026-12-24 — U10's one table is vendored, signed: spec d607d7e

- **The owner signed 15 rows, dated 2026-12-23** (spec DECISIONS#u10-one-table-signed). A10.07 is not signed: it is vendored restated on units, 0 to 1.26%, and awaits the owner.
- **No built figure moved.** Seed 0 rebuilds as its baseline, with every gate and acceptance test as expected. The generator's only edits are one renamed output and a comment: A11.21's
  factor is read as "the factor on the window, row", the same 0.57. So runs 51498747770 and 51499880847, both at b8883dd, stand for this commit.
- **A11.21's spread, 0.80 / 0.75 / 0.82, is tied to its measurement** in `tests/test_shelf_expectation.py`. A world that moves it makes the signed row owed.
- **Kentucky at seed 25 is the one red this merges with,** recorded as chance under the owner's rule (below): "KY: 783 of 64,574 is 1.21%, want 1.05% within 0.16%".
- **This does not close U10.** The rest is one list, with owners and sizes, in the owner queue (20261223-2320).

### 2026-12-23 — Kentucky at seed 25 is chance, and it stays red; the state check now counts A8.17's lift (ruled by the reviewer, for owner review)

- **The red:** run 51442821926, `test_own_site_customers_live_where_a8_20_puts_them`, seed 25 only: "KY: 783 of 64,574 is 1.21%, want 1.05% within 0.16%".
- **Ruled (20261223-1745, Fable): chance.** The width, the stream, the seeds and the 51 places do not change. No expected-red entry is added.
- **The tolerance:** `CHANCE`, four binomial standard errors, typed on 2026-12-19 before any 30-seed run. It is not set from the number of looks: 51 places in
  30 worlds is 1,530. It is right for Kentucky, which expects 677 customers and ranks 23rd of 51 from the smallest: exact tail 6.7e-5 against 6.3e-5 assumed.
- **All 30 seeds, Kentucky's customers (standard errors from its share):** 0: 668 (-0.32), 1: 737 (2.28), 2: 713 (1.38), 3: 678 (0.04), 4: 654 (-0.9), 5: 677 (0.03), 6: 727 (1.92), 7: 633 (-1.69), 8: 715 (1.46), 9: 687 (0.38), 10: 712 (1.34), 11: 611 (-2.55), 12: 641 (-1.38), 13: 654 (-0.88), 14: 685 (0.32), 15: 682 (0.17), 16: 647 (-1.14), 17: 640 (-1.4), 18: 685 (0.32), 19: 635 (-1.62), 20: 662 (-0.58), 21: 685 (0.32), 22: 618 (-2.26), 23: 653 (-0.98), 24: 656 (-0.8), 25: 783 (4.09), 26: 681 (0.17), 27: 694 (0.66), 28: 671 (-0.21), 29: 638 (-1.51). Pooled 1.044% against 1.049%.
- **A chance red somewhere in a 30-seed run: 10.0%.** On Kentucky: 0.20%. Seed 25 is not thin: 64,574 customers, 22nd of 30, range 64,489 to 64,702.
- **Against chance, in full:** these 30 draws are wide. Chi-square averages 57.1 a world against 50, about 1 in 10,000, and 56.0 without seed 25. 98 of 1,530
  checks are past two standard errors (69.6 expected) and 6 past three (4.1). The width is in the random numbers: the same stream with no project code gives
  56.6 at these run seeds and about 50 at others, 40 other streams give 50.1, and the same numbers in 51 equal bins give 50.5.
- **Corrected:** the owner was first told "chance" on seed 0's stores for every seed, with four checks past three standard errors. On each seed's own stores it is six.
- **A real defect, fixed here:** `state_problems` expected A8.20's plain shares and left out A8.17's extra new customers in a new retailer's states. Over 30 seeds Florida
  averaged 0.64 standard errors high and Texas 0.49. `homes` now adds the lift, from the rows and the doors. One world's lift is under one standard error, so the
  planted no-lift case is judged on 400 worlds' customers at the same width (Georgia, the smallest launch state there, needs 337). In one world `halo_problems` is what catches a missing lift.
- **Written before the corrected check has read any seed:** Kentucky at seed 25 stays red under it. Kentucky is in no lifted state, so its due share falls slightly and its
  reading rises. If it turns green, something other than the lift moved, and that is a question, not a pass.
- **Read after that commit (b0f222f), all 30 seeds:** as predicted. Kentucky at seed 25 is the only red, now 4.18 standard errors (was 4.09). Checks past two, three and
  four are 98, 6 and 1, as before.
- **The lift explains Texas, not Florida:** the 30-seed mean falls from 0.49 to 0.17 in Texas and only from 0.64 to 0.52 in Florida, which is still 2.9 standard errors of a mean
  (0.18). Among 51 places a mean that far out turns up by chance about one time in five. It is left as read; no gate judges it.
- **The merge (owner, 2026-12-23):** one registered confirmation run on 30 fresh seeds, beside the A5.22 run (`tests/home_states.py`). No state red there: chance, and U10 may
  merge with this red named. Any state red: a finding, to the owner.
- **Kentucky does not lean:** -0.03 standard errors on average, 15 of 30 seeds above. No row names it, it has no door at any seed, and its due share is plain population.
- **Florida, set before any fresh seed is drawn (owner, 2026-12-23):** the run prints its average beside the first run's +0.52. Above +0.4 again, it goes to the reviewer as a
  question before the merge, red or not.

### 2026-12-23 — The rebuild job runs dry by default, and a dry run cannot reach production (owner asked; the shape is mine, for owner review)

- **Decision (owner):** "give the job a dry-run mode that runs every step against a throwaway PostgreSQL on the GitHub runner, with test logins created there. It must never be able
  to reach production in that mode; prove that with a read of the job's connection target."
- **Shape:** one job, one list of Steps, a `target` input that is `dry-run` unless `production` is chosen. Not a second workflow: a copy would drift from the job it stands for.
  Production is a word to choose, so a dispatch by mistake is a dry run.
- **The refusal stays** for `target: production` until U12's dispatch commit. A dry run passes it.
- **Accepted by the owner:** the rehearsal counts two expected refusals as passes, Dagster's build before `-Retire` and the old pin on the rebuilt world.
- **Production's sort order is `en_US.utf8`** (run 51465723275). A check that compares production with the harness sorts with `COLLATE "C"`.
- **Scope:** `deploy-costing.yml`, `tests/dry_run.py`, `tests/test_generation_paths.py`.
- **Do not:** put a secret in the job's `env`, or dispatch `target: production` to see it refuse.

### 2026-12-23 — The co-packer hold's cuts are measured against fill on 30 worlds before they merge (owner)

- **Decision (owner):** "When the co-packer hold's cuts are built, measure them against A5.11's fill on 30 worlds; if fill moves, it comes to me before anything merges."
- **Why:** A10.07 now states the cut on units, 0 to 1.26% of a year's units, over the 1.05% shortage budget. The cuts are not built yet.
- **How:** the 30-world run is compared with the last one before the cuts, on A5.11's internal fill and scored in-full, by year, seed by seed. A pass inside the gate's bounds is not
  the test: any move goes to the owner.
- **Do not** merge the cuts on a green gate alone, or trim the slip or the cover to hold fill still.

### 2026-12-23 — The 30 worlds on A5.22's measured share: red only on Kentucky at seed 25

- **Run 51498747770** at b8883dd, spec bdb5194, seeds 0 to 29. The verdict is FAIL on one test at one seed, A8.20's state check at seed 25, in the exact words the exception covers.
  The 21 listed reds are as listed. Every other gate passes, seed 0 rebuilds the same, and it matches its baseline.
- **The co-packed share, read from these worlds:** 24.4 / 26.5 / 28.4% of cost by year and 26.5% over three years, 18 to 41% from world to world. The same as A5.22 prints.
- **U10 still does not merge:** the one table's rows wait for the owner's signature, and the restated spec is vendored after that.

### 2026-12-23 — Kentucky at seed 25 is recorded as chance: the confirmation is green (owner's rule)

- **Result:** run 51499880847, seeds 3030 to 3059 at b8883dd, the commit registered on main before it ran. No state is red at any seed. Seeds 0 and 25 first read as their built worlds did.
- **Averages, in standard errors, beside the first run's:** Kentucky -0.22 (-0.03), Texas +0.21 (+0.17), Florida +0.18 (+0.52), with 13, 17 and 14 of 30 seeds above.
- **Florida is not above +0.4,** so no question goes to the reviewer.
- **So** seed 25 is chance, under the owner's rule of 2026-12-23. It stays red in every close run on seeds 0 to 29, named here and in U10's pull request. Only its exact words are covered:
  "KY: 783 of 64,574 is 1.21%, want 1.05% within 0.16%". Any other red still stops a merge.
- **The seeds are spent.** This check gets no second confirmation.

### 2026-12-24 — Correction, registered before it is drawn: flat's January is read on seeds 2750 to 2779, not on 3060 to 3089 (ruled by the reviewer, for owner review)

Owner queue 20261224-2000, section 5. It replaces "flat's January on the close run's block, seeds 3060 to 3089" of the same day. Nothing was drawn on either block.

- **What was wrong:** 3060 to 3089 is not the close run's block. The close run builds seeds 0 to 29 (owner, 2026-12-22). 3060 to 3089 is the next confirmation block: it is registered, then drawn, only if a close gate is red.
- **What is read, unchanged:** flat's promoted weeks in January without 2023: January's promoted share of flat's store-weeks over its year's, less one, the mean over the seeds. It is the "January without the window's first year, recorded and not judged" line of `docs/sizing/promo_months.py` (branch `u11-build`), unchanged since it ran on 2600 to 2719.
- **On:** seeds 2750 to 2779, the first free offline seeds in the seed table (section 10 of docs/sizing/promo_slice9_plan.md, branch `u11-build`), at the commit the close run builds. `python docs/sizing/promo_months.py output/by_hand/flat 2750-2779`, once, on GitHub. It draws promotion calendars and builds no world. No other block is drawn for it.
- **Against, unchanged:** -6.6%, what the calendar's own rules give by arithmetic (`docs/sizing/promo_january.py`). That figure is the blend's, not flat's own: gifting's is the same.
- **The rule, unchanged:** the reading less -6.6, over the reading's own standard error. Below -2 comes back as a question. Anything else is recorded and nothing follows. One side only: a reading above -6.6 is not news.
- **Its power, unchanged:** on 30 seeds the standard error is about 5.6 points, so it goes off at about -17.8% or lower. It catches only a large flat effect. Not going off is no proof that flat is explained: "accounted for to about two thirds; the rest is 1.2 standard errors, compared after the run, not tested".
- **The script's other lines on this block are not judged.** It prints verdicts for all 48 months; they were settled on 2600 to 2719.
- **If the calendar or the shelf plan changes before it runs,** -6.6 is worked out again from the new code and registered again before the block is drawn.
- **Seeds:** 2750 to 2779 are held for this. Offline sets go from 2780 upward afterwards.

### 2026-12-24 — Registered before it is drawn: flat's January on the close run's block, seeds 3060 to 3089 (ruled by the reviewer, for owner review)

Owner queue 20261224-1200, item 5. The promotion calendar is accepted as built and red on promoted weeks (owner, 2026-12-24). This is a watch on one figure. It is not a gate and not a third run.

- **What is read:** flat's promoted weeks in January without 2023: January's promoted share of flat's store-weeks over its year's, less one, the mean over the seeds. It is the "January without the window's first year, recorded and not judged" line of `docs/sizing/promo_months.py` (branch `u11-build`), unchanged since it ran on 2600 to 2719.
- **On:** seeds 3060 to 3089, the close run's own block, at the commit the close run builds. `python docs/sizing/promo_months.py output/by_hand/flat 3060-3089`, once, on GitHub. No other block is drawn for it.
- **Against:** -6.6%, what the calendar's own rules give by arithmetic (`docs/sizing/promo_january.py`). That figure is the blend's, not flat's own: gifting's is the same.
- **The rule:** the reading less -6.6, over the reading's own standard error. Below -2 comes back as a question. Anything else is recorded and nothing follows. One side only: a reading above -6.6 is not news.
- **Its power, said now:** on 30 seeds the standard error is about 5.6 points, so it goes off at about -17.8% or lower. It catches only a large flat effect. Not going off is no proof that flat is explained: "accounted for to about two thirds; the rest is 1.2 standard errors, compared after the run, not tested".
- **The script's other lines on this block are not judged.** It prints verdicts for all 48 months; they were settled on 2600 to 2719.
- **If the calendar or the shelf plan changes before the close run,** -6.6 is worked out again from the new code and registered again before the block is drawn.

### 2026-12-24 — Registered before it runs: does the fixed promo calendar favour a month, on seeds 2600 to 2719 (session)

- **What it reads,** from the calendar and registry rates alone, by category and month: how far the lift is expected to move the month's sales, and the share of store-weeks on promotion. No world is built.
- **Why:** seeds 1750 to 1869 found a season at the year's end. Its cause was the rule that kept every event inside its calendar year. An event may now run over it. (Owner queue 20261224-0705, ruled by the reviewer, for owner review.)
- **The run:** seeds 2600 to 2719, never drawn, once, on GitHub (`by-hand.yml`), with `docs/sizing/promo_months.py` at commit d7442c2 (branch `u11-year-end-run`), which holds the fix.
- **Limits, unchanged:** gifting's March up, and December down over the four categories together, are each a season past 2 standard errors. Every category-month is one past 3.5, either way.
- **By chance alone:** each named test finds a season about once in 44 runs, and two readings make four of them. The 48 months together do so about once in 45 runs a reading.
- **Known before the run:** on spent seeds 0 to 29 the sized rule passes no limit; the nearest is sauces' November at 3.1. January may still read short, because the window's first January has no year before it, so no event runs into it. No row gives a 2022 count.
- **The script changed in one way:** it also prints January without the window's first year, recorded and not judged. No limit, named test or reading changed.
- **How it is read:** past a limit, it comes back as a question. There is no second fix and no second run without a ruling. The result on 1750 to 1869 stays on record and is never merged with this one.

### 2026-12-24 — Registered before it runs: the promotion lift's hold line on the fixed calendar, on seeds 2720 to 2749 (session)

- **What it reads:** the date of the first supplier hold when promotions move store orders between months, both ways: goods only, and net of the cash those orders bring in. From registry rates, on the registry's own cash ledger as vendored here (spec commit d607d7e). No world is built.
- **Why:** the table on seeds 1720 to 1749 was drawn on the calendar before the fix. It stays on record under that name. (Owner queue 20261224-0705, ruled by the reviewer, for owner review.)
- **The run:** seeds 2720 to 2749, never drawn, once, on GitHub (`by-hand.yml`), with `docs/sizing/promo_hold_seeds.py` at commit d7442c2 (branch `u11-year-end-run`).
- **Known before the run:** on spent seeds 0 to 29, net, the fix moved the first hold earlier on 14, left 3 and moved 13 later, all in 2024.
- **How it is read:** every seed's date, both lines, earliest first, with the counts beside the signed 2024-11-28, never a mean. This is the table the owner sees. It is not a gate, and nothing is resized or re-dated because of it.
- **Stop:** a first hold outside 2024 at any seed comes back as a question. The switch stays off until the owner has seen the table.
- **Seeds:** offline sets go from 2750 upward afterwards.

### 2026-12-24 — Registered before it runs: does the promo calendar favour a month, on seeds 1750 to 1869 (session)

- **What it reads,** from the calendar and registry rates alone, by category and month: how far the lift is expected to move the month's sales, and the share of store-weeks on promotion. No world is built.
- **Why:** on 12 run seeds, gifting's March sat above zero and December sat below it in all four categories. Twelve cannot say whether that is chance. (Owner queue 20261224-0145, ruled by the reviewer, for owner review.)
- **The run:** seeds 1750 to 1869, never drawn, once, with `docs/sizing/promo_months.py` at commit 755bbf8 (branch `u11-s9`).
- **Limits, set by the reviewer before any seed is drawn:** gifting's March up, and December down over the four categories together, are each a season past 2 standard errors. Every category-month is one past 3.5, either way.
- **By chance alone:** each named test finds a season about once in 44 runs, and two readings make four of them. The 48 months together do so about once in 45 runs a reading.
- **Known before the run, on spent seeds 0 to 29, which include the 12 that raised the question:** December reads as a season in both readings (promoted weeks 13% under the year's mean, 7.2 standard errors), and so does condiments' January. Gifting's March does not. A season is expected here.
- **The script changed after its method was written, for two crashes found on spent seeds:** the promoted-weeks reading now counts only years in which the category is on a promoted chain's shelf every week and is promoted at all, and a tie in a printed line no longer stops it. No limit, named test or seed changed.
- **How it is read:** past a limit, the cause is found and sized before anything changes. Within them, it is recorded as chance. Either way it is settled before the promotion lift's switch goes on.
- **Seeds:** offline sets go from 1870 upward afterwards. 3100 to 3163 are spent: they were drawn offline on 2026-12-24 without being registered, and no gate had read a built world with them. The next close-run block is 3060 to 3089, then 3164 upward.

### 2026-12-24 — Registered before it runs: the promotion lift's net hold line, on seeds 1720 to 1749 (session)

- **What it reads:** the date of the first supplier hold when promotions move store orders between months, worked out both ways: the goods bought earlier alone, and net of the cash those orders bring in. Offline, from registry
  rates, on the registry's own cash ledger. No world is built.
- **Why 30 seeds:** six run seeds gave three later dates, one unchanged and two earlier, 2024-11-13 against the signed 2024-11-28. Six cannot say how often. (Owner queue 20261223-2316, ruled by the reviewer, for owner review.)
- **The run:** seeds 1720 to 1749, never drawn. 1690 to 1719 stay reserved for `tests/season_expectation.py`'s one confirmation. The code is branch `u11` at 4011da7; its net line is the method committed at df0cade, before
  that method's first run. Once.
- **How it is read:** every seed's date goes in U11's close table, both lines, earliest first, with the count. It is not a gate: no date passes or fails, and nothing is resized, re-dated or dropped because of it.
- **The switch stays off** until the owner has seen the table.
- **Spent when run:** offline sets go from 1750 upward afterwards.

### 2026-12-23 — Registered before it runs: A8.20's state check, one confirmation on seeds 3030 to 3059 (session, on the owner's rule below)

- **The red:** Kentucky at seed 25, run 51442821926: 783 of 64,574 own-site customers, 1.21%, where 1.05% is due within 0.16 points. The other 29 seeds and 50 places passed.
- **The run:** seeds 3030 to 3059, never drawn, at commit b8883dd3a4434e52d5829e580de9006c719a22c2
  (`u10-one-table`): `seed-runs.yml`, tier `states`. Once. It is never run a second time on these or other seeds.
- **The width is unchanged:** four standard errors for each of 51 places. Every place is judged, not only Kentucky.
- **One change to the ruler since the red, made before this entry:** a state's due share now carries A8.17's lift for a new retailer's doors, which the generator plants and the check had
  left out. Read again under it, seeds 0 to 29 give the same single red, Kentucky at seed 25, at 4.18 standard errors.
- **Each world is worked out** by the seeder's own store and own-site steps, without building a database. Seeds 0 and 25 must first read as they did on their built worlds, or the run
  stops before a fresh seed is drawn.
- **How it is read:** no place red, and seed 25 is recorded as chance; U10 may merge with it named. Any place red is a finding and goes to the owner.
- **Florida, whatever the verdict (owner, 2026-12-23):** its average lean is shown beside the first run's +0.52 standard errors. Above +0.4 again, it goes to the reviewer before the merge.
- **Known before the run:** a correct generator turns some place red in 10.0% of such runs.
- **Beside it:** the 30-world close run on seeds 0 to 29 at the same commit, for A5.22's measured share. Seed 25 is expected to read Kentucky red there with the same words.

### 2026-12-23 — The standing confirmation rule now covers per-seed families (owner)

- **Decision (owner, 2026-12-23):** "Apply the standing confirmation rule to this per-seed family: one confirmation run on 30 fresh seeds, registered on main before it
  runs. If no state is red there, seed 25 is recorded as chance and U10 may merge with it named in DECISIONS. If Kentucky or any state is red again, it is a finding and
  comes to me." And: "Record that the rule now covers per-seed families too."
- **What a per-seed family is (session's reading, for owner review):** one check that judges many members at every seed, each against a registered centre at a width in standard
  errors, so that chance alone turns one red now and then. A hard gate, an identity or a count that must be exact is not one: there the failing seed is still the finding.
- **What differs from a mean gate:** every member is judged on the confirmation, not only the one that was red. Any red there is a finding. The rest of the rule of
  2026-12-21 stands: one run, seeds registered first, the same ruler, the original seeds stay the close seeds.
- **The first use** is A8.20's state check: 51 places, red once in 30 seeds, Kentucky at seed 25 (run 51442821926). Its seeds are the ledger's next block, 3030 to 3059, never
  drawn. The registration, with the commit it runs at, is a separate entry made before the run.
- **Known before the run:** a correct generator turns some state red in 10.0% of 30-seed runs, so this run has that chance of a false finding.

### 2026-12-23 — World hashes sort by code point; every seed starts with something to lose (autonomy rule, for owner review)

- **Decision:** `sql/world_hashes.sql` and the new `sql/preserved_hashes.sql` sort rows with `COLLATE "C"`.
- **Why:** they sorted in the database's own language. The harness sorts by code point; production's language is on no record. Had it been US English, Step 3 would have failed on an
  identical world, after the rebuild. All 80 hashes in `tests/fixtures/world_hashes_u10.json` are unchanged.
- **The generated data does not depend on it either:** a world built on a database that sorts as US English, by the rebuild's login, matched one built by code point, 80 tables of 80.
- **Also decided:**
  - *The manifest writer builds its own world*, from committed files, and refuses the committed path until U10 and U11 are done. It records the files by hash, not by
    commit, because a squash merge changes the commit.
  - *`tests/harness.py` plants stand-ins for `edi_*` and production-demand-forecast's tables before every seed.* So `test_preserved_schemas.py` needs no second seed.
  - *The backup command deletes a file that is not whole.* `pg_restore --list`, the older check, reads only the table of contents and passes a file cut short.
  - *The rehearsal requires two refusals it used to count as failures:* Dagster's build before `-Retire`, and the old pin on the rebuilt world.
- **Scope:** `sql/*_hashes.sql`, `tests/offhost_manifest.py`, `scripts/backup_production.{py,ps1}`, `tests/harness.py`, `tests/rehearse_u12.py`.
- **Do not:** write the committed manifest by hand, or from a world built earlier.

### 2026-12-23 — The guard's pin moves after the rebuild, and go-live step 3 is one command (autonomy rule, for owner review)

- **Decision:** the commit that dispatches the first rebuild leaves `RAW_REFERENCE_COMMIT` at `934785e`. The pin moves once raw has been recreated. This corrects the
  U8 entry below ("in the same change"), `docs/u12-prep-2026-12-20.md` and the handoff notes that put the move in the dispatch commit.
- **Why:** Step 0 compares production's present columns with the pin before it drops anything. Run on a local instance: old tables pass the old pin and get 16 refusals from
  the new one; new tables, the reverse. Moved early, the pin blocks the rebuild it was meant to allow.
- **Also decided:** `scripts/check_consumer_credentials.ps1` wraps the credential check, so the owner types no connection string. It takes the administrator login from the
  platform's `.env` in process, reads in a read-only session, and changes nothing. No session has run it against production.
- **Recorded in:** `docs/runbook-regen.md`, with four gaps it found and did not fix: no `flyctl` install in `deploy-costing.yml`, nothing that writes the off-host
  manifest, no standalone backup command, no `tests/acceptance/test_preserved_schemas.py`.
- **Scope:** `deploy-costing.yml`'s pin, `scripts/check_consumer_credentials.{py,ps1}`, the U12 sitting.
- **Do not:** pass a column refusal by naming tables in `LEFTOVER`, or build a rollback mechanism for the rebuild.

### 2026-12-23 — Nothing in this repository calls Docker (owner)

- **Decision (owner):** "Docker Desktop is uninstalled from this PC as of today. Never start, require or suggest it. Multi-seed runs on GitHub only; local
  builds use native PostgreSQL on your own port. If any script, test or doc step still calls docker, list it and replace it; do not work around it."
- **Replaced:** `docker-compose.yml` is deleted (a restored dump goes into a native PostgreSQL 17, README Quick start). `scripts/init-db.sh` no longer speaks of a
  container, and a missing dump is now an error. `tests/ci_databases.sh` installs PostgreSQL 17 on the GitHub runner and starts it with `tests/local_db.py`, as here.
- **Why the runners too:** one way to make a harness database, the same on both machines.
- **Scope:** scripts, tests, workflows, README and CLAUDE.md; `tests/test_local_db.py` holds them to it. The `services:` databases in `ci.yml` and
  `deploy-costing.yml` are GitHub's own feature on GitHub's machines and stay. The dated logs keep their history.
- **Do not:** add a compose file, a container or a Docker fallback.

### 2026-12-23 — A5.22's measured share: what moved at seed 0, and why

- **Decision (session, for owner review):** seed 0's baseline and the costing fingerprints are re-recorded on spec bdb5194. One of the 80 tables moved, `costing.fct_supplier_invoices`: the
  same 3,288 invoices. The ledger's purchases follow A5.22's co-packed share by year, now the measured one, so what each kind of supplier is billed changes.
- **Nothing else moved:** production runs, lots, unit costs, orders and store sales are identical, so no product changed plants to reach the share.
- **Gates:** every seed-0 gate passed but the costing fingerprint this entry re-records.
- **A11.21's account spread** is worked out by `tests/shelf_expectation.py --spread` on the 200 worlds behind A7.32 and A1.04 (spec DECISIONS#u10-two-choices). It reads no database and gates
  nothing yet. When the spec with the restated row is vendored, a test ties the row to it.

### 2026-12-23 — The one table's world: what moved at seed 0, and why

- **Decision (session, for owner review):** seed 0's baseline and the costing fingerprints are re-recorded on spec f4ada94. 14 of the 80 tables moved; every
  wholesale, retailer, distributor, Amazon and scan table is identical.
- **Own site (7 tables):** A8.02's realized jar price is by year, so the same dollars on the same 216,257 orders buy slightly more jars (order lines 661,156 to
  663,490); shipping is by weight and refunds and disputes follow.
- **Plant (6 tables):** those jars leave the plant: one more production run (437 against 436), and lots, balances and unit costs with it.
- **Supplier invoices (1 table):** the same 3,288 invoices at the signed ledger's daily purchases; paid dates by the entry below, which moved this table only.
- **Gates:** every seed-0 gate passed but the costing fingerprint this entry re-records.

### 2026-12-23 — A part-held AP run carries its unspent room to the next run

- **Finding:** on spec f4ada94 one materials invoice of 13 September 2024 was paid 48 days past terms against the ledger's worst of 47. The ledger part-pays an
  invoice; `seed_costing.plan` pays whole ones and dropped the room the next invoice did not fit, so its queue ran longer than the ledger's at every held run.
- **Decision (session, reversible, for owner review):** the unspent room goes to the next run. The rows' queue then stays within one invoice of the ledger's, and an
  invoice day the ledger has paid in full is paid in full here. Oldest first and whole invoices are unchanged. The test's limit is unchanged.
- **Moves:** paid dates of co-pack and materials invoices in the held months, in every seed. No amount, invoice date or due date moves.

### 2026-12-23 — The truth-role tests also run on a world restored from the cache (owner)

- **Decision (owner):** "tests/test_truth_roles.py fails on cached worlds on main and no unit owns it. U10 owns it now: fix the one line in tests/world_cache.py, and
  add those tests to CI so it cannot go unseen again."
- **Cause:** a restore drops and recreates the `public` schema. A new database grants every role USAGE on it, and a dump does not carry that grant, so the reader could not
  call `public.truth_populated()` and three tests failed. The restore now grants it. No production role or database is involved.
- **Why CI missed it:** CI already ran these tests, on a database it had just built and never restored. The new job `roles-on-a-cached-world` builds a world with no generated
  rows (`tests/cached_world.py`), saves and restores it through `WorldCache`, then runs the same file. Before the fix: 3 failed, 43 passed. After: 46 passed.
- **Effect:** `tests/world_cache.py` is in the cache key, so every saved world is rebuilt once.

### 2026-12-23 — What "nothing merges on a red" covers (owner)

- **Decision (owner):** ""Nothing merges on a red" covers world runs and the gate. A sweep hit passes only when the reviewer has read it by hand and it is named in DECISIONS and
  the PR."
- **Scope:** both repositories; the sweep is the spec's `scripts/sweep_stale_prints.py`. Spec: `DECISIONS#red-merge-rule`.

### 2026-12-23 — Three six-world reds are main's, and small-sample

- **Decision (owner):** Docker's removal (PR 77) merges on two reads: its table hashes against main's at the same seeds, and whether main shows the same six-world reds. "If main
  does, record them as small-sample and say what the chance-red rate is at six seeds." No width changes.
- **Hashes:** all 80 tables are identical at each of seeds 0 to 5, PR 77 (run 51382733227) against main 9903003 (run 51387688616, main's first six-world run). So are all 87
  judged gates, line for line.
- **The three:** `a719_month_index[condiments Jan]`, `a719_month_index[gifting Oct]` and `a521_stockout[y2]`. Main shows the same three at those seeds. All three pass over
  30 worlds (run 51386626881). The month checks turned red at six seeds with the random streams (#65), the stockout check when it arrived (#72).
- **Chance-red rate at six seeds:** an honest generator shows at least one red in about 78% of six-world runs, 2.2 on average, and three or more in about 35%. At 30 seeds: about
  27%, 0.4 and 4%. The family rule aims at 5% for each family of checks.
- **Why so high:** the band takes its spread from the run's own worlds and its z from the normal curve. Six worlds measure a spread badly, so one month check, meant to fail 0.07% of
  the time, fails about 2%.
- **How measured:** 84 gates (the three expected reds left out), 40,000 simulated runs at the observed correlation between gates. Sixes drawn from the real 30 worlds
  agree: some red in 90%; the five consecutive sixes show 3, 5, 2, 4 and 2.
- **Scope:** a six-world run is a check that worlds build and repeat. A red there is read against main at the same seeds; the 30-world run judges.

### 2026-12-22 — U12: copack and voidfinder go to `cinderhaven_generator`; the rule for a retired figure's short form (owner)

- **Hand-over, ruled by the owner:** yes, at go-live, by her typing CREATE in checklist step 4. It reverses 2026-11-11 for these two only: the two
  schemas and six tables (copack's five, `voidfinder.store_addresses`), nothing else. She sees every change, after the backup, before she types.
- **Read in production first** (`verify-production-figures.yml` as `cinderhaven_ci_reader`, run 51228069442, read-only; the workflow now carries the step):
  - copack belongs to `flypgadmin`, voidfinder to `postgres`. copack holds its five tables and nothing else; voidfinder its one.
  - **No ordinary login can write any of the six,** directly, through a role or by column. Three superusers can and always will:
    `flypgadmin`, `postgres`, `repmgr`. No grant stops a superuser.
  - Each table's rows were written by one transaction: one load, nothing since that left a row.
  - No view or foreign key outside the platform depends on anything the rebuild drops.
- **What the read cannot prove:** that no one ran a script as `postgres` in the past. In code, the only other writer is production-demand-forecast's
  `db/seed_copack.py`. No workflow calls it, and its `prod_guard` refuses a tunnel to production. After step 4 it can write only as a superuser.
- **On the day:** `create_platform_logins.py` stops, before the backup, if any ordinary login can write one of the six, and prints the superusers.
- **Retired figures, ruled (a):** ban every printed form of an old figure but one that a staying figure still prints. Apply it to whatever
  collides that day, and put the pages with a withheld short form on the go-live checklist for a read. `rehearse_u12.py` T applies it.
- **Also, for owner review:** `sql/drop_guard.sql` arm 5 refuses a consumer view or foreign key the rebuild's CASCADE would take (`force_recreate` does
  not override it); `export_revenue_truth.py` names a store's retailer, or the distributor that serves it; `promotions_by_retailer` prints 0 for a
  retailer with no promotions. That last one moves no documented figure. Whether Costco should have none is the generators' question.

### 2026-12-22 — U12: the platform's own logins, and no canon script asks for the `postgres` password

- **Decision:** `scripts/create_platform_logins.{py,ps1}`, run by the owner, makes five logins and hands copack and voidfinder to
  `cinderhaven_generator`. Nothing has run against production. Decided under the autonomy rule, for owner review.
- **Two for the rebuild:** `cinderhaven_rebuild` (in `cinderhaven_generator`) and `cinderhaven_preserve_hash` (SELECT on `edi_*` and
  `production_demand_forecast` only, and on tables their owners make later). The read steps use `cinderhaven_ci_reader`, which exists.
- **Their passwords' home, approved by the owner typing CREATE:** two org Actions secrets visible to this repository only. The plan ruled out
  an org secret for the generator because every repository could read it; one limited to a single repository does not have that problem,
  and it is not a repo-level secret, which the fleet rule forbids. Rejected: a read from Fly at run time (the platform has no app of its
  own but the database's, and setting a secret there restarts it).
- **Used once (owner, 2026-11-09):** `--retire` drops `cinderhaven_rebuild` after the rebuild. It is also needed for the daily build: the
  rehearsal shows `cinderhaven_dagster` is refused on the rebuilt dbt schemas (`permission denied for schema public_staging`) until
  the relations go to `cinderhaven_dbt`.
- **One reader per canon script:** `check_canonical_reader`, `export_revenue_truth_reader`, `query_canonical_reader`, each with its own key in this
  repo's `.env` (`scripts/script_login.py`). The caller's `DATABASE_URL` still wins.
- **This narrows the 2026-12-17 "Do not" (no password from `.env`)** for these three keys only. That rule was about the superuser's
  password. The owner asked that nothing prompt, and her standing rule (2026-12-17) is that secrets come from the repo's `.env`. The
  script reads its one key and refuses any login but its own; the file is never loaded into the environment.
- **Waits on the owner:** the copack and voidfinder hand-over reverses her ruling of 2026-11-11 (owner queue
  `20261222-2131-U12-copack-voidfinder-owner.md`), and the retired numbers that collide (`20261222-2130-U12-six-retired-numbers.md`).
- **Do not:** run `create_platform_logins.ps1` before `create_consumer_logins.ps1` (it stops: a superuser still owns `edi_*`), or dispatch
  the rebuild without `--retire` planned after it.

### 2026-12-22 — A test defect: the production-timing test could not see an order still waiting at the window's end (owner)

- **Ruled (owner, 2026-12-22): "(a), count an order still waiting at year end."** "The data is right and the test had a blind spot at year end, so widen
  what the test can see." Stopping the test in December was refused: it would leave the month closest to where the story ends unchecked.
- **The evidence is seed 1** (run 51154910019; that world again, hash for hash, in run 51162926241). CHP-AS-002-C: sold out in the week ending 12-06,
  empty 12-13 and 12-20, its run in the week of 12-20, its order placed 12-16 and asked for on 01-04. CHP-SB-003-C: sold out 12-06, empty and refilled
  12-13, its order placed 12-09 and asked for on 12-29. The test left both orders out because each could still ship.
- **Changed:** `unrefilled` in `tests/acceptance/test_production_runs.py` takes the waiting orders too. An outage's last week may hold one in place of a
  short. Every week must still be empty, nothing sold, and the run at the end. No generator, rate, gate or list changes.
- **Planted, all in December 2025, and still failing:** empty weeks with no stockout and no waiting order after them; one empty week alone; an order
  waiting from before the outage's end, from after it, or for another size; no run at the end; a sale or a stocked week in between.
- **The cost, named:** near the window's end an order that was only waiting can excuse an empty shelf. Each world now reports how many weeks that is
  (`production_terms`, "empty weeks excused by a waiting order"). Seed 0 has none.
- **Set before the run:** the owner's "more than a handful" is more than 5 size-weeks over the 30 seeds. Over it, the run stops here and goes back.
- **The same 30 worlds.** The runners keep no world, so the seeds are rebuilt with the generator untouched, and every table hash of every seed must
  equal run 51154910019's. One that differs voids the run.
- **Read: green** (run 51170360148 at e9379a0). All 80 tables of all 30 seeds hash as before. 681 acceptance tests at every seed, 21 red as listed, every
  gate as listed. The new rule excuses 3 empty size-weeks over the 30 seeds, all at seed 1: the three above. Seed 0 passes on the PC.
- **A false alarm on the PC:** `test_no_public_seed_run_file_carries_a_truth_side_value` went red once, on the 30-seed record a local re-judging had
  left in `output/seed_runs`. No value matched exactly; two sizes' four-place margins fell near stored values by chance. The file is git-ignored
  and never left the PC. It was moved out and seed 0 rerun, green. Judge 30-seed lanes into another folder.

### 2026-12-22 — The plant's close run: every gate passes, one acceptance test red at one seed; not merged, with the owner

- **Run 51154910019** at ee5ba73, 30 seeds. Fill 96.15 / 95.34 / 94.16%, stockouts 3.22 / 4.46 / 5.75%, wholesale invoiced $29.18M / $36.60M / $42.01M,
  recorded trade 14.00%: all inside their bounds. 679 of 680 acceptance tests are as expected at every seed.
- **Red:** `test_stockout_weeks_reconcile_to_production_timing` at seed 1, three empty size-weeks in December 2025.
- **Cause, read from that world rebuilt alone (run 51162926241, every table hash as the close run's).** CHP-AS-002-C sold out in the week ending
  12-06, stood empty with nothing sold to 12-20, and its run completed that week. CHP-SB-003-C did the same from 12-06 to 12-13. Each is one
  outage. The order each was short on was placed in the outage's last week (12-16, 12-09) and asked for on 01-04 and 12-29. The test leaves out an
  unshipped order asked for that near the window's end, because it could still ship, so it sees no short and no outage.
- **Not changed.** The test's rule is the owner's (2026-12-22, item 3), and any red comes back. The diagnostic was `u10-diag-seed1` at 7f85b6c, deleted unmerged on the owner's word.
- **The one-cent misses did not return** at any of the 30 seeds, so nothing was built (owner, 2026-12-22, item 4).
- **The three U11 reds** carry this branch's own figures: 0.8700 / 0.9270 / 1.0710%. The same lanes judged again show them red as listed.
- **Condition 5, seed 0, before to after:** EBITDA, the hold's first day (2024-12-13), the November peak and the owners' note ($5.58M) do not
  move; they are the registry's ledger. A1.04 moves by $0. No plant short falls in a week with stock on the shelf (49 of 317 before, 0 of 252 now).

### 2026-12-22 — The plant's stockout rate is registered: 3.91 / 5.04 / 6.18%, solved once; seed 0 re-recorded

- **The calibration** is run 51128282722, on seeds 3000 to 3029, at 172984d and spec cbd8518. It stopped at its third trial. The rounded rates give fill of
  96.367 / 95.286 / 94.201% against A5.11's 96.363 / 95.282 / 94.201%. Its whole record is `tests/fixtures/plant_rate_calibration.json`,
  and a test holds `seed_plant_stockouts.STOCKOUT_RATE` to it. The solver refuses to run again while a rate is registered.
- **A5.21** is now 3.13 / 4.51 / 5.64%, the share those rates leave empty: derived from A5.11, provisional until the owner signs (spec fadd0e1).
- **Seed 0: 37 tables move**, all wholesale or costing, for two reasons: the plant's weeks are drawn at the new rate, and orders are placed over
  A5.11's restated fill. No scan, store, own-site or Amazon table moves. One acceptance test failed, costing's recorded fingerprint, which is
  the same move.
- **`seed_retailer.py`'s `[1, 1, 2, 3]`** matches A10.08's new mode by chance; the line says what it is.
- **Do not** solve again, or move a rate after the close run.

### 2026-12-22 — Cinderhaven's own cuts are listed red until U11, with exact gaps (owner)

- **Ruled (owner, 2026-12-22):** "Cinderhaven's own cuts: (a). Three expected-red entries, owner U11, exact gaps. U11's close lands them on
  A5.12's 2.00 / 2.75 / 3.50 with no tuning, or brings me a restatement."
- **Listed** in `tests/acceptance/expected_red_gates.json`: 0.8521 / 0.9456 / 1.0662% of originally ordered units, 30-seed means, against
  2.00 / 2.75 / 3.50%. A listed gate that passes, or shows another mean or band, fails the run.
- **Where the figures come from.** Close run 50897651856's own readings, judged on the row as it stands. Nothing under `generation/` has
  changed since that run and seed 0 is unmoved, so its worlds are this branch's. The next close run tests the entries.
- **A5.12's 2024 retailer cuts are judged at the row's own 1.66%** (owner, the same day), no longer at the endpoints' midpoint, 1.815%. All six
  retailer legs pass on those readings.
- **On the plant branch the worlds differ**, so its close run shows its own figures and the entries are restated there.
- **Do not** tune U10's revisions to close the gap, or loosen an entry's words to make a run pass.

### 2026-12-22 — The tool that solves the plant's stockout rate, built and not run (for owner review)

The seeds, the method and the owner's words are in the entry that names seeds 3000 to 3029, on main before any run. This one says how it is built.

- **What:** `gh workflow run seed-runs.yml -f tier=plant -f spec_commit=<sha>` runs `tests/plant_rate.py`. Each world is built only as far as the calendar reads it: doors, scans, online orders. Its stockouts are redrawn 50 times on a stream of the tool's own, every redraw through `seed_plant_calendar.resolve`.
- **Fixed before the run:** the first rate is A5.11's miss; each year's rate then moves by what its mean fill is still off, all three together, until every year is within 0.005 of a point. Ten trials without an answer stop it. Rates are rounded to 0.01 and read once more, and must land within 0.02 of a point of the fill.
- **What it refuses:** any seed outside 3000 to 3029, a vendored spec commit other than the one named to it, and a second solve once a rate is registered. It runs after the signed A5.11 is vendored, because orders are placed over that fill.
- **Where the rate will live:** `STOCKOUT_RATE` and `STOCKOUT_RATE_FROM` in `generation/seed_plant_stockouts.py`, printed ready to register. Both are unset, so the draw is still A5.21's share and no table moves. Once set, A5.21's `STOCKOUT` is what the plant shows, judged by the `a521_stockout` gates as now.
- **Held by tests:** the registered rates are one untouched calibration's, on the named seeds, against the A5.11 vendored now; calibration and close seeds share none.
- **Checked at seed 0, with no solve:** the tool's reading of the world's own calendar equals the built world's fill and size-weeks out in all three years, and the short build gives the same orders as the full one.
- **Do not** edit a printed calibration. Its digest is checked.

### 2026-12-22 — A seed run keeps the message of a failed acceptance test that cannot reach truth (for owner review)

- **What:** a seed run recorded pass or fail only, so a failure seen on GitHub alone (Whole Foods 2023, seeds 5, 7 and 26) named no account, year or amount. The record now holds the failed test's assertion message on one line, cut to 600 characters. No check changed.
- **What stays back:** `tests/public_failures.py` keeps no message from a suite in `TRUTH_READING` (moved there from the suite contract), or from a test that can reach code naming truth through its helpers, fixtures or imports. A driver's error and a message that itself says truth are dropped too. `ci_seeds.public_entry` checks each message again before it leaves the runner, and the truth job still searches the lanes' files for its values.
- **Do not** list a test as public by name to get its message. The rule reads the code, and what it cannot follow stays back.

### 2026-12-22 — Club packs can be out at the plant; the half pack at Costco alone; A5.21 judged across seeds only (independent review, round 5; for owner review)

Seed 0 built on the harness before (046da21) and after (c621509's baselines). Public tables only.

- **Ruled (owner, 2026-12-22): "Item 3: yes. Keep the test that an empty week with no stockout after it fails."** It changes their condition 8, which asked for a run in every empty week. An empty week now needs a run completing in it, or to start an outage: every week after it ends empty with nothing of the size sold or shorted, up to a week the size is shorted in that ends empty with the run at its end. General; no size or account is named. An empty week with no such outage after it still fails, planted in the test. To drop it, revert 5afea71 and 0d2af8b together, then re-record the baselines.
- **Why:** the two club packs are sold to Costco alone. With Costco shorted nothing sells that week, so the shelf had emptied at the sale before, and the calendar refused the week. The rule is no short unless the shelf is empty, and that week it is. Three weeks of 2025 are now kept.
- **A5.21 counts every empty size-week, as its row says,** so the three weeks those outages start in count too. 2025 reads 6.340%; without them 6.191%.
- **The rule holds at week ends.** Inside a stockout week the shelf still holds what that week's online orders take, and they ship. Only wholesale lines are shorted.
- **A PO that never shipped is a short too.** With every size out a PO writes no shipment, and the two plant tests read shipment lines only. They now read those lines as well: one more size-week at seed 0, held to the same rule.

| Seed 0, 2023 / 2024 / 2025 | registered | before (046da21) | now |
|---|---|---|---|
| A5.21, size-weeks ending empty, % | 4.0 / 5.5 / 7.0 | 3.115 / 4.220 / 6.043 | 3.115 / 4.220 / 6.340 |
| A5.11, internal fill, % | 96.34 / 95.23 / 94.12 | 96.593 / 96.468 / 93.715 | 96.593 / 96.468 / 93.604 |
| A5.12, fill failure, % | 3.5 / 4.5 / 5.5 | 3.307 / 3.465 / 6.100 | 3.307 / 3.465 / 6.208 |
| Wholesale invoiced, $M | 29.25 / 36.56 / 42.05 | 29.505 / 37.079 / 41.735 | 29.505 / 37.079 / 41.591 |
| All gross, $M (A1.01) | 32.50 / 40.63 / 46.72 | 32.755 / 41.141 / 46.406 | 32.755 / 41.141 / 46.263 |
| Cost of goods, $M | none | 14.860 / 18.867 / 21.271 | 14.860 / 18.867 / 21.197 |
| Weeks drawn / kept / refused, 2025 | none | 139 / 122 / 17 | 139 / 125 / 14 |
| Costco's share of wholesale invoiced, % | 0 / 0 / 5.5 | 0 / 0 / 5.887 | 0 / 0 / 5.562 |
| Costco, $ off A1.01's ladder | none | 0 / 0 / +144,516 | 0 / 0 / +803 |

- **200 redraws, orders held still (an estimate):** size-weeks out 3.22 / 4.91 / 6.29% (was 3.22 / 4.91 / 5.90) and fill 96.29 / 94.96 / 93.50% (was 96.29 / 94.96 / 93.61). The draw rate is unchanged.
- **Thirty seeds at 046da21 (run 50988800801), before this change:** A5.21 3.29 / 4.84 / 6.02; A5.11 96.05 / 94.98 / 93.50, 2025 red; fill failure 3.85 / 4.89 / 6.32, 2025 red; wholesale invoiced $29.16 / 36.48 / 41.85M, 2025 red; A4.14 13.994%, red by 0.003 points, because trade sits on wholesale and wholesale is light. Findings; no width and no draw changed.
- **A5.21's one-world test is retired** with its expected-red entry (`test_the_plants_stockout_share_is_a521s`). One world's share scatters by about half a point, so it passed at seed 3 while listed red. The cross-seed `a521_stockout` gates judge the same share, and they are **red now**.
- **Ruled on a condition (owner, 2026-12-22): "yes, only if the run confirms the even-cent cause by reading those worlds. The bound is computed from the account's own prices. If the cause is something else, stop and bring it."** Nothing in the check has changed. Its failure message now gives the common divisor of the account's prices that year, what it leaves of the target, and the gap, so the next run settles it. `test_wholesale_gross_by_account_equals_the_ladder` fails at seeds 5, 7 and 26.** Whole Foods, 2023. At those seeds every size it orders has a 2023 list in even cents, and its target, $4,250,549.27 now that orders are A1.01's dollars over A5.11's fill, is odd. No whole number of units makes an odd total, so the plan lands a cent away. The old target was a round $4,095,000, which every list divides. The check is unchanged and no generator change meets it without inventing a price or an order. Recommended: hold an account to the nearest amount its own year's prices can make, the bound worked out from their common divisor (here one cent), as Costco's half pack is. Found offline from each run seed's own assortment and price list; seeds 5, 7 and 26 were not built, because this PC builds seed 0 only.
- **A5.38's account table:** half a pack is worked out cell by cell. Only Costco's own 2025 share and index get more than the table's rounding room. Half a pack at any other account, or at Costco in a year it does not order in, fails. This replaces the one bound for every account in the entry below. First-order: for signature in the close table.
- **A5.38 on invoiced dollars** is reported by account and year in the seed runs (`invoiced_account_terms`) and `plant_fill.py`. No pass mark, no width: the parity arms hold orders only, which is why Costco's excess went unseen.
- **PO revisions:** the typed 1% allowance is gone. A line's short may differ between the revised and unrevised worlds exactly where their calendars differ.
- **Marts:** a size with no cost keeps its revenue, and the build fails on its COGS (`mart_channel_contribution`, `int_loaded_contribution_by_sku`). Both dropped its revenue in silence before.
- **Finding for the unit that owns A4.14 and A11.29:** `mart_channel_contribution` types the small accounts' trade as 0.14 of gross, while the world writes it off A11.29's rate card. Not fixed here.
- **For U16:** `seed_plant_calendar` walks production with no slipped runs. Turning on `SLIP_HELD_RUNS` without passing the same slip to it would let the calendar and costing disagree; the note sits beside that switch.
- **Baselines:** 19 tables move: costing's seven, the retailers' shipments, receipts and remittances, and the deductions, chargebacks and disputes drawn on them. No order, scan or online table moves.
- **Do not** name a size or an account in the plant's rule, and do not raise the draw to win back A5.21's share.

### 2026-12-22 — A size shorts only in a week its shelf can end empty; A4.14 across seeds; gross is invoiced everywhere (owner's rulings of 2026-12-21, applied; for owner review)

Seed 0 built on the harness before (a611e01) and after (301c70a). Public tables only.

- **The rule, turned round:** `generation/seed_plant_calendar.py` runs after the scans and before any order is written. It takes the orders as they will stand and the weeks A5.21's draw asks for, size by size in week order, and walks costing's own production plan. A drawn week is kept only if it and every week kept before it still end empty, no other week empties, and a run completes in it. Otherwise the size is not out: nothing is shorted and its stock carries on. The writers and costing read that one calendar, and costing stops if the orders differ from those it was settled on.
- **No make-up:** a refused week is not moved, lengthened, deepened or redrawn. The draw stays at A5.21's share.

| Seed 0, 2023 / 2024 / 2025 | registered | before | after |
|---|---|---|---|
| A5.21, size-weeks ending empty, % | 4.0 / 5.5 / 7.0 | 2.929 / 4.220 / 6.142 | 3.115 / 4.220 / 6.043 |
| A5.11, internal fill, % | 96.34 / 95.23 / 94.12 | 96.436 / 95.906 / 93.256 | 96.593 / 96.468 / 93.715 |
| A5.12, fill failure, % | 3.5 / 4.5 / 5.5 | 3.459 / 4.016 / 6.546 | 3.307 / 3.465 / 6.100 |
| Wholesale invoiced, $M | 29.25 / 36.56 / 42.05 | 29.464 / 36.828 / 41.465 | 29.505 / 37.079 / 41.735 |
| All gross, $M (A1.01) | 32.50 / 40.63 / 46.72 | 32.714 / 40.891 / 46.136 | 32.755 / 41.141 / 46.406 |
| Wholesale ordered, $M | derived | 30.361 / 38.394 / 44.675 | the same |
| Cost of goods, $M | none | 14.841 / 18.745 / 21.133 | 14.860 / 18.867 / 21.271 |
| Weeks drawn | none | not counted | 81 / 96 / 139 |
| Weeks kept | none | not counted | 67 / 82 / 122 |
| Weeks refused | none | none | 14 / 14 / 17 |
| Shorted size-weeks with stock on the shelf | 0 | 49 of 317 | 0 of 274 |
| Empty weeks with no run | 0 | 3 | 0 |

- **Why weeks are refused:** 42 of 45 would end with stock, because the stretch sells under A5.29's minimum run. The other three are the two club packs, sold to Costco alone: with Costco shorted nothing is sold that week, so the shelf would empty the week before, with no run to follow. A club pack can therefore never be out (superseded above, same day).
- **Both plant tests judge every size** and pass at seed 0. No exemption is left; neither was on the expected-red list. A5.21's share stays listed there, as before (retired above).
- **A5.21 and A5.11 cannot both hold.** A size out ships none of its lines, so the miss is the share of size-weeks out times what those sizes sell against the average. The rows want 0.92 / 0.87 / 0.84 points of miss per point out. Over 200 redraws of the stockouts on seed 0's orders (an estimate; the orders are held still):

| Mean of 200 redraws, 2023 / 2024 / 2025 | registered | every drawn week kept | the calendar |
|---|---|---|---|
| Size-weeks out, % | 4.0 / 5.5 / 7.0 | 4.02 / 5.49 / 6.96 | 3.22 / 4.91 / 5.90 |
| Internal fill, % | 96.34 / 95.23 / 94.12 | 95.98 / 94.65 / 92.96 | 96.29 / 94.96 / 93.61 |

  At A5.21's share the fill would sit 0.4 / 0.6 / 1.2 points under A5.11 even with no week refused. The calendar refuses slow sizes, so stockouts fall and those left are in sizes that sell more than average. Recommendation, for the owner: A5.21 restates to what the plant can do, and A5.11, first-order, stands. That leaves 2025's fill about half a point under its row; if the 30-seed gate is red there it is a finding.
- **A1.01, expected (same estimate):** invoiced wholesale about 0.1 / 0.3 / 0.5% under the ladder. The 30-seed gate judges it. No width changed.
- **Decided, for review:** a size's last week in the catalogue is never out, because no run follows it. Costing orders a run when the shelf would end at exactly nothing, not only when short: large, rare orders had left empty weeks nobody drew. The late-planted sizes costing picks break ties by size name (seed 0's choice is the same). A shortfall reason and a receipt are drawn for every line, used only where they apply, so one week kept or refused moves no other line's.
- **Not isolated:** short-ship chargebacks and deductions are still drawn in order from one stream, so a kept week can move a later event. It was so before.
- **A4.14 (17(a)):** `tests/trade_terms.py`, the recorded share across seeds, a family of its own (k = 1), so no other gate's width moves. The rule was committed before any world was read. A planted 14.1% fails. At 30 seeds it fails for any spread under 0.28 points a seed. Seed 0 reads 14.004%.
- **A5.38's account table:** half a club pack, computed from group 9's pack price at A5.11's fill, over the total each column is read on. One bound serves every account, because Costco's miss is in the total (superseded above). First-order: for signature in the close table.
- **Gross is invoiced:** `int_invoiced_lines` is the one definition; the marts, the gather and the scripts read it, with cost of goods on the same units. `total_value` stays as what was ordered. Keys and consumers: `docs/sizing/invoiced_value_moves.md`. This closes what the entry below left as "not changed, reported".
- **Until U12** the gather reads invoiced while the published canon is ordered and production holds the old world, so `verify-production-figures.yml` will fail on those keys if dispatched, and the revenue export stops on a missing column.
- **Baselines:** 37 tables move from the PO lifecycle's, all on `U10_MOVED` or `U10_ADDED`. The calendar itself moves 29 of them; the other eight are the orders derived from A1.01 and A5.11, their lines and revisions, the shops' first and last order dates and the co-packer's stock.
- **A7.19's dip:** Nov-Dec less the rest is +2.8 / +0.2 / -6.1 points at seed 0. No weight added.
- **Do not** raise the draw, move a refused week or lengthen a stockout to win back A5.21's share. Do not short a size whose shelf has stock.

### 2026-12-21 — A1.01 is shipped and invoiced gross: orders derived from it and A5.11, short-ships inside A4.01's pool, the plant's three defects (owner's ruling (a) of 20261221-2330, applied; for owner review)

Code and offline tests only; no database built. Offline figures are on `tests/po_world.py`'s made-up sales: estimates.

- **Orders (ruling (b)):** `seed_ladder.order_dollars` = A1.01's dollars through A5.38's share over A5.11's registered internal fill (`A511_INTERNAL`), for every retailer, distributor and the small-account tier. A5.02's counts stay; order size grows. Offline, shipped lands at +0.2 / +0.5 / -1.0% (retailers) and +0.3 / +0.4 / -1.1% (distributors) of the ladder: the realised fill against A5.11's, not tuned.
- **What A1.01's checks read (ruling (a)):** `company_character.CHANNELS` (retailer, distributor, small accounts) reads shipment lines at their order lines' prices by PO date; `rate_queries.read_gross` (A4.01's denominator) the same. Decided: the exact parity arms (`test_small_account_gross_equals_the_ladder`, `test_wholesale_gross_by_account_equals_the_ladder`, A5.38's account table, the first year's growth) check the derivation, orders = A1.01 / A5.11 to the cent, and read orders at the registered fill. Why: shipped dollars can equal the ladder only at a realised fill equal to the row's, so a to-the-cent check on them is red in every world, and `expected_red.json` only shrinks. Round 2 (coordinator, same day) moved the dbt `assert_trade_leakage_rate_in_band` and its `band_measures` mirror onto invoiced dollars.
- **Remittances and A11.29's trade (round 2):** a retailer or distributor remittance's gross is what its month's orders shipped and were invoiced (`billed_value`, each line to the cent); the card's trade follows it. A small-account order's trade is the card on what it shipped and was invoiced; an order that ships nothing inside the window (cancelled, every size out, or shipped past the window's end) owes none, so its payment-side copy and the order row agree. `tests/trade_share.py` reads every wholesale gross the same way, an order with nothing shipped kept at $0 so its month still pairs. The A4.01 structural test's gross reads invoiced. Not changed, reported: `mart_channel_contribution`'s gross revenue, `int_all_orders`, `scripts/export_revenue_truth.py` still sum ordered `total_value`.
- **A1.01's level (round 2):** `tests/invoiced_terms.py`, wholesale shipped and invoiced $M by year centred on A1.01's ladder less DTC, judged across seeds under 17(a) as a family of its own (k = 3; no other gate's k moves). Its rule was written into the docstring before any world was read. Decided: one leg per year on all wholesale, not per account, because the derivation per account is already exact on the order side and the level question is A1.01's, which is a year's total.
- **Condition 7:** each year's plant short-ship deductions and chargebacks together are A4.01 x A4.05's short_ship 26% x A4.32's bucket-2 45% of gross invoiced (`seed_deductions.in_pool`); the events choose which shipments carry one and their relative sizes. Bucket 3 is drawn on each order's shipped value. Receiving-miscount rows typed `short_ship` are not rescaled. Rescaled rows can sit outside the typed clamps.
- **Defects:** a run before a stockout week takes any remainder under A5.29's minimum (no stub runs); the run after a stockout week is made even when nothing sells before the next one; a discontinued size is never drawn out and its sold-out weeks leave A5.21's measure; a plant short draws `allocation` or `production` only. Left, and infeasible under the registered rows: a stretch selling under a minimum run cannot end empty; a size with no unshorted sale in its stockout week empties at its last sale, so the weeks between have no run.
- **Round 3, seed 0 (built at 8cdfdf5):** of 55 shorted size-weeks with stock, 49 sit on a run raised to A5.29's minimum (the classifier had read the run completing in the week, not the one on its shelf). The other six were two defects, fixed: the run ordered before the window for an early stockout week did not net the launch build's leftover (four); a size could be drawn out before its first catalogue week, when a chain orders ahead and nothing has been made (two). Decided: no size is out before the week it enters the catalogue, the mirror of the discontinued rule.
- **Costco in A5.38's account table:** not fixed, reported. Ordered dollars are whole packs at $11.30; at A5.11's fill each pack is worth $10.64 of A1.01, so the nearest attainable ordered x fill to Costco's y3 ladder dollars is $4.58 off, past the table's 1e-5 (about $4.2 on the share row, $2.9 on the index row). Before the derivation the nearest whole pack happened to be $0.78 off; the bound was always half a pack. No derivation with whole packs does better; the check was not loosened.
- **A7.19's Q4 dip:** no registered row produces it. A7.19 names A4.11's x0.3, which is the deduction clerk's filing capacity; no row registers a plant capacity or a month weight on A5.21. The mechanism's expected Nov-Dec gap is zero: over 16 stockout streams offline it is -0.1 points, sd 0.9 / 1.9 / 1.2 by year. Seed 0's +2.9 / +0.4 / -5.3 sit 3 and 4.6 sd out in y1 and y3; the made-up sales are flat, so they understate how far a few gifting sizes carry Nov-Dec. Unverified until a build; nothing was changed for it.
- **A1.04:** scans are drawn before any order (`seed_all` step 5) from the registry's identity, so stores going short move A1.04 by $0.
- **Do not** add a month weight, a run length or a depth to reach A7.19's dip or A5.21's share; do not hold shipped dollars to the cent.

### 2026-12-21 — The plant's stockouts move to A5.21, and fill comes from them (U10, for owner review; ruling 20261221-1500, Part 2)

Code and offline tests only. No database has been built on it; every figure below is offline, on `tests/po_world.py`'s made-up sales.

- **The manufacturer-stockout order (U18's partition row, routed to U10's start; no ruling found in either DECISIONS).** Decided, for review: neither seeder draws it from the other. `generation/seed_plant_stockouts.py` draws each size-week on its own stream (1040), keyed by size and week, at A5.21's share for the week's year (`group10_floors.STOCKOUT`). The wholesale writers run first and short from it; `seed_costing` runs after and times production to it. Why: costing reads the orders, so it cannot go first without splitting `seed_retailer`; a keyed draw lets both read one calendar with no coupling (principle 11); the 2026-12-02 rule (every unit sold made by its sale date) stays costing's.
- **The week is the PO date's** (Saturday-ending, the scans' convention), because costing takes a wholesale sale off the shelf on its PO date.
- **A line of a size out at the plant that week ships none of it; every other line ships in full.** No depth, length or season is drawn: none is registered. A PO with every size out writes no shipment. The constrained-order model, its restore-the-biggest-line rule and the small accounts' one-case cut are gone. The shortfall reason is still drawn from the account's mix (owed, `SHORTFALL_REASON_MIX`), so a plant short can carry `carrier` or `data_defect`: open.
- **Retired:** `RETAILER_FILL_TARGET`, `DISTRIBUTOR_FILL_TARGET`, `Q4_FILL_DIP`, both `EXPECTED_CONSTRAINED_LOSS`, `Q4_ANNUAL_COMP`; costing's truth-anchored stockout weeks and `STOCKOUT_ALPHA` (costing no longer reads `truth`). 17 inline literals leave the list.
- **Costing:** plant-shorted wholesale units are not made. A run stocked on or before a stockout week is cut to what is sold up to that week's end; the run for the week after is ordered a lead time before it. A cut under A5.29's minimum is raised to it, and that week ends with stock: slow sizes miss some of their weeks. No week ends empty outside a drawn one (offline).
- **Condition 10:** the quantity drawn is neither. A5.21's size-week share is drawn; the miss acts on `units_current` (a line ships none of what stands), so A5.11's internal fill is the term generated, and A5.12's fill_failure on original units is reported. Both are judged.
- **Checks:** `tests/plant_terms.py`, nine legs (A5.21 share, A5.12 fill_failure, A5.11 internal fill, by year) judged across seeds under 17(a), a family of their own (k = 9; no other gate's k moves). Not listed as expected-red. Two acceptance tests in `test_production_runs.py`: every plant short falls in a week the shelf ends empty (expected red where the minimum run leaves stock); every empty week has a run completing in it.
- **Offline, one world, made-up sales (estimate):** internal fill 96.07 / 95.48 / 92.51% (retailer; A5.11 96.34 / 95.23 / 94.12); fill_failure 3.8 / 4.5 / 7.2% of original units (A5.12 3.5 / 4.5 / 5.5). Wholesale dollars shipped fall 3.0 / 4.0 / 6.8%; ordered gross, which the ladder reads, does not move. Short-ship deductions and chargebacks rise $0.09M / $0.17M / $0.31M. No Q4 dip appears (Nov-Dec fill equals the rest within noise; A7.19 registers 2 points).
- **Do not** add a depth, a run length or a monthly weight to the draw to reach A5.12, A5.11 or A7.19's dip.

### 2026-12-22 — The plant's stockout rate will be calibrated once, on seeds 3000 to 3029, named here before any run (owner)

- **Ruled (owner, 2026-12-22):** "Calibration seeds disjoint from the close seeds and named on main before either run. One rate per year, registered once, never adjusted after. A5.21 becomes a derived row, marked as derived from A5.11, provisional until I sign at close. If fill is still red at 30 seeds, it is a finding and comes to me."
- **Why:** A5.21 and A5.11 cannot both hold. A size out at the plant ships none of its lines, so a point of stockouts costs about a point of fill. A5.11 is first-order and stands; A5.21 gives way.
- **The seeds:** calibration on 3000 to 3029. The close run is 0 to 29. No fixture, calibration or run has used 3000 to 3029 before this entry.
- **What is solved, fixed before the run:** for each window year, the rate at which a size-week is drawn out, such that the mean internal fill over the 30 calibration worlds is A5.11's for that year (`A511_INTERNAL`, from the vendored bundle). Each world's stockouts are redrawn many times, so the world's one draw does not decide it. The calendar's own rule applies: a drawn week whose shelf cannot empty is refused and never made up. The three years are solved together, since a refused or kept week changes the next stretch.
- **How it is registered:** each rate rounded to 0.01 of a point, with its standard error, the commit it was measured at and the plant's size-weeks it gives, which is what A5.21 will print.
- **Not the way the two bias constants were set:** `tests/ci_seeds.py`'s bias tier measures WEEK_BIAS and DOOR_BIAS on the close run's own seeds, with fresh draws. This one uses other seeds.
- **Do not:** read a close seed while solving, solve twice for a better answer, move a rate after the close run, or widen a gate. If a fault is found in the solver itself after it has run, that comes to the owner before a second run.

### 2026-12-21 — A5.12 restated by the owner's (a): the increase gap traced, A5.12 and A5.18 PROVISIONAL, A4.01 listed red for U11, the cancel split the registry's (owner's answer, conditions 1 to 4)

Offline only: the registry, both seeders on made-up sales, and close run 50897651856's 30-seed means. No database.

- **A5.12 and A5.18 are PROVISIONAL** until the owner signs at U10's close. So are A5.11's two fill series, which derive from A5.12. `tests/po_terms.py` and `docs/sizing/po_lifecycle.py` say so where they print A5.12.
- **The increase gap is the row's arithmetic, not a defect** (`docs/sizing/a512_increase_trace.py`, 24 redraws). The generator weighs a whole-order cancel at every line still open on its PO. So do `r6_reconciliation.terms` and `fct_po_line_reconciliation`, the one `po_terms` reads. That is A5.12's own ruled reading. `_a512_ri` weighs it as one line. Swapping in one generator factor at a time, the ratio of increase units to retailer-reduction units, y1 / y2 / y3:

  | Step | y1 | y2 | y3 |
  |---|---|---|---|
  | `_a512_ri` (84/131, 112/111) | 0.214 | 0.231 | 0.252 |
  | 1. a whole-order cancel takes its PO's open lines (7.2 to 7.9 lines, at about the mean line) | 0.088 | 0.093 | 0.095 |
  | 2. each kind's share of rows, as drawn | 0.087 | 0.090 | 0.087 |
  | 3. line size and depth, as drawn | 0.053 | 0.057 | 0.060 |

  The built world reads 0.059 / 0.066 / 0.063. Step 1 is the large departure. Step 3 is a second one: a cut's units_before sits at 1.2 to 1.4 times the mean original line, because the plan's line is what stands after the cut and the original is worked back from it (A5.14). An increase's sits at 0.6 to 0.75 times it. Nothing was changed to move the levels.
- **A5.18 re-derived** (`docs/sizing/a512_restated.py 1.87,1.66,1.76 0.11,0.11,0.11`), Cinderhaven's term and fill failure held at the signed row: scored in-full 94.58 / 92.97 / 91.35%, against the signed 94.50 / 92.79 / 91.08. A5.11's internal fill reads 96.36 / 95.28 / 94.20, against 96.34 / 95.23 / 94.12.
- **What reads scored fill or A5.12's levels:** `tests/po_terms.py` (A5.12's six retailer legs, and Cinderhaven's three, as cross-seed gates in `tests/seed_runs.py`); `docs/sizing/po_lifecycle.py` (prints them). `parity_routes.json` routes A5.11's two fill series, A5.12's fill, short-ship and increase figures to generator parity as owed by U10. It routes A5.12's scored in-full readings to the survivability suite, whose `test_the_pre_corruption_world_survives` is red for U11. `seed_config.RETAILER_FILL_TARGET` and `DISTRIBUTOR_FILL_TARGET` (typed, owed by U10) are what the seeders, and `seed_small_accounts`, draw fill from today. No test reads A5.18's series yet.
- **A4.01 is judged on the built world, and listed red for U11** by the owner's word: `test_the_operational_deduction_rate_is_a4_01s_in_every_window_year`, each year within half of the row's printed quarter point. No check read A4.01's level before; `company_character.OWED` only named it. The 2.4 / 2.8 / 3.2% are read from raw deductions and raw order gross, not truth.
- **The whole-order cancel split is A5.07's.** The generator already read 1.0 and 0.5% of POs (66.7 / 33.3). A test now plants `A503_ORDER_CANCEL_RETAILER` and finds nothing moves. At 70 / 30 the retailer would gain 1.27 / 1.35 / 1.59 cancel_order rows a year, and lose the same number of cuts and date changes. `_a512_ri` on 66.7 / 33.3 gives 42/65 (0.6462) and 56/55 (1.0182). The spec's `group10_floors.py` line 60, `A503_ORDER_CANCEL_RETAILER = 70`, is the coordinator's to correct.
- **Do not** tune depth, breadth, rate or line placement to A5.12's endpoints. Do not sign A5.12 or A5.18 here.

### 2026-12-21 — The PO lifecycle before its first build: three readings fixed, A5.12's levels judged (ruled by the reviewer, ruling 20261221-1500, for owner review)

Written before any database is built on it. Every figure is offline, on made-up sales.

- **An increase never becomes a cut.** It goes on a line of the PO that can take a whole case inside A5.04's 20 to 50% (three cases or more), else it is one case, counted by account: 35 rows, all small accounts. A line that ends at one case has nothing to have risen from, so that row is not written, and is counted: 5 rows.
- **Lost cancels are counted and printed by the seeders,** by account, initiator and year. One line cancel of 3,921 shop orders was not kept, and none at a retailer or distributor, so no taker was widened. The reviewer's guess that lost cancels made Cinderhaven's term light does not hold.
- **What did lose rows was stage 1's own rule,** one change a day on a line: it dropped 6% of rows, unprinted. It is gone; `revision_number` orders two on one day. A line drawn two cancels gives the second to another line instead of making it a cut.
- **READING, for the U10 close table:** A5.01's printed shares are y1's. The retailer's rows a PO stay at y1's. Cinderhaven's grow until its share is A5.03's 35 / 40 / 45, and the share of POs revised grows with the rows. The growth is in cuts and date changes only: A5.07 registers both initiators' line cancels as flat too.
- **Half the cuts are drawn below the registered median,** no longer CUT_DEPTH's upper bound read as a chance.
- **Drawn against expected, 60 redraws on one plan:** every type's mean is within 10% of the rates' expectation, most within 3%. A5.12's terms, mean and one world's sd, y1 / y2 / y3: retailer reductions 1.52 / 1.47 / 1.69 (sd about 0.3), Cinderhaven's 0.69 / 0.80 / 0.95 (0.2), increases 0.09 / 0.09 / 0.10 (0.02). Stage 1's odd readings, 1.15 in y2 and 1.03 in y3, sat inside that spread.
- **A5.12's levels are judged across seeds** (`tests/po_terms.py`): 17(a)'s rule, nine legs in a family of their own so no other gate widens. The rule was committed before any result was read with it. It will be red, it is not listed, and the branch does not merge on it. Cinderhaven's leg is owed to U11 in part.
- **`case_problems` skips a line only when it is cancelled and at zero.** A zero line not cancelled fails, and so does a cancelled line above zero.
- **Late fines are owed to U11** (`tests/late_fines.py`, A6.22). The typed constants, at A5.11's on-time, charge about 2.6 times A10.11's $146,221 of y3. They are not tuned.
- **The slice table** is `docs/sizing/po_lifecycle.py`, for seed 0. EBITDA and the hold are group 9's ledger, which this world does not feed, so it prints them as the registry's.
- **Do not** tune depth, breadth or rate to A5.12, or list its red gates without the owner's word.

### 2026-12-21 — A purchase order now has a life after it is placed: revisions, cancels, dates and lateness from the registry (U10, origin-R6, for owner review)

Code and offline tests only. No database has been built on it; every figure here is offline, on made-up sales.

- **Decision, the quantity:** the plan's order is what stands after every revision. The original is worked back from it, so gross and the count of POs do not move (A5.14). What a cancelled line or PO gave up is ordered on other POs of the same account, year, size and price.
- **One mechanic, three writers:** `generation/seed_po_revisions.py`, on streams 1030 to 1032, keyed by account and order. The fill's, carrier's and dock's draws are still made for a cancelled line and then dropped, so a revision moves no other order's.
- **Who and what:** a distributor's or a shop's own change is coded `retailer`, the only other value spec 05 allows. Only a cancel_order or a date_change covers a whole order. Cinderhaven never raises a quantity. A late_cancel is a retailer cancel_order and ships nothing.
- **Dates:** lead and transit are A5.06's by account, lateness A5.11's by year at A5.17's spread by month. `RETAILER_TRANSIT_DAYS`, `INTERNAL_ONTIME_TARGET`, `INTERNAL_OTIF_TOLERANCE_DAYS` and `DIST_DELIVERY_WINDOW_DAYS` are gone. Late means past the requested ship date in force plus the account's longest transit (and a retailer's window), on every channel.
- **`requested_ship_date` added to distributor orders,** which spec 05 does not list: without it no distributor PO can be late against its own date.
- **`fct_po_line_reconciliation` stores the five terms** from the revisions and shipments, not from the line's stored quantity, so the two can disagree and a test sees it.
- **Left to U11:** `data_defect` rows (Cinderhaven's side is short of A5.03 by that share until then), over-ship, disaster 1's cuts.
- **Do not** tune the cut rate or depth to A5.12's endpoints. The offline draw lands below them; that is an open question for the owner.
- **Scope:** wholesale and small-account orders, their shipments and what follows them.

### 2026-12-21 — The minimum run, built: what it moves (the owner's option 1, decided below; ruling 20261221-0230)

- **Decision:** a run is at least 2,000 units in-house and 5,000 co-packed, per size. The owner chose option 1.
- **Two quantities in A5.29.** The *minimum run* is per run, and is what this builds. The *run floor*, two minimum runs a year on a recipe's sizes together, is the catalogue's rule for dropping a recipe; it is not read here.
- **The co-packer's small-run fee is retired.** It fired under 4,000 units, a second typed value beside A5.29's 5,000. No run is that small now, and a fee that cannot fire is not left drawing (condition 8).
- **Seed 0, before and after:**

  | Seed 0 | before | after |
  |---|---|---|
  | Production runs | 591 | 521 |
  | Weeks with nothing on hand, share, 2023 / 2024 / 2025 | 1.7 / 4.7 / 6.4% | 0.5 / 2.1 / 2.7% |
  | Year-end 2023 stock, units | 3.80M | 3.81M |
  | Cost of goods, $M | 14.739 / 18.515 / 21.392 | 14.739 / 18.515 / 21.392 |

  Seven tables move, all in costing. No first-order figure does.
- **A5.21 is on the expected-red list under U10.** The minimum takes the plant's stockout share further under A5.21's 4 / 5.5 / 7%. U10's manufacturer outages set it, and the check judges it there.
- **Units sold after their lot's expiry:** 74K at seed 0, unchanged. Costing never expires a lot; U10 owes it (condition 14).
- **The 30-seed figures** (condition 10) are a public measure, `production_terms`, in every seed run's record.
- **Do not:** call the minimum run "the run floor", or bring back a fee threshold that is not A5.29's.

### 2026-12-21 — Spec d828085 vendored: A7.32 counts outages already under way (owner, 2026-12-21; spec DECISIONS#u10-warm-start)

- **Decision:** A7.32 is provisional at 9.0 / 9.5 / 10.7% until the owner signs it again. `door_math._a732_dark_days()` opens the window with outages under way, the row's definition now. Given a day, it opens a shelf then with none.
- **Moved in the bundle:** A7.32's three printed lines alone (`outputs.json`), its row and group 10's chain. The spec gate is clean and the recompute held. Parity: door_math reads 9.047 / 9.516 / 10.662%.
- **The world does not move.** No seeder reads A7.32. Seed 0 built at ce1603d equals its baseline, and every acceptance test reads as expected.

### 2026-12-21 — The minimum run closes: close run 50883074347 is green, and what it does over 30 seeds (ruling 20261221-0230, condition 10)

- **Read:** 30 of 30 seeds built at 3ef9867, every gate passed, repeat identical. 664 acceptance tests, 22 red as listed (A5.21 is the new one). Merged as #66. No first-order check moved.

  | 30 seeds | mean | lowest to highest |
  |---|---|---|
  | Production runs | 530 | 457 to 620 |
  | Runs under 10,000 units | 216 | 169 to 286 |
  | Weeks with nothing on hand, 2023 / 2024 / 2025 | 1.3 / 2.3 / 3.3% (A5.21: 4 / 5.5 / 7%) | 0.5-2.3 / 0.7-4.9 / 1.9-5.4% |
  | Year-end stock, 2023 / 2024 / 2025, units | 3.21M / 2.61M / 1.32M | 2.47-4.43M / 1.61-4.51M / 0.93-1.80M |
  | Cost of goods, 2023 / 2024 / 2025, $M | 14.74 / 18.56 / 21.39 | 14.68-14.78 / 18.50-18.64 / 21.30-21.45 |
  | Units sold after their lot's expiry | 100K | 0 to 808K |

- **Finding, for U10's lot expiry slice:** one seed sells 808K units from expired lots, ten times seed 0's 74K. Seed 0 alone understates that debt.

### 2026-12-21 — The warm start and the streams close: close run 50879912841 is green

- **Read:** 30 of 30 seeds built at cd9db9a, every gate passed, seed 0 is the baseline and its repeat is identical. 657 acceptance tests, 21 red as listed. Merged as #65.
- The 48 month gates pass around the redrawn centres. A7.32 and A1.04 pass on built shelves.
- **Disclosed:** `a719_month_index[sauces Jan]` reads 1.0077 against an upper edge of 1.0081. It passes. No confirmation run applies, since the rule starts at a red gate.

### 2026-12-21 — Calibration on the warm world: WEEK_BIAS -0.0004, DOOR_BIAS -0.0039

- **Decision:** bias run 50874465135 at b385800 registers WEEK_BIAS = -0.0004 (0.29959, se 0.00012) and DOOR_BIAS = -0.0039 (0.54612, se 0.00106), before the close run. They were -0.0003 and -0.0041. CALIBRATED_ON is seed 0's new key, fd40756a...
- **Conditions:** the week bias is inside -0.0008..-0.0002. The planted week draws read 0.2974 and 0.3019 corrected, each on its own side of 0.30. All four door plants fail. The ACV spread is 0.3499 against 0.35, within 2 se. Dropped weeks move the reading by -0.0004 (disclosed).

### 2026-12-21 — Both offline fixtures redrawn on the warm world: every prediction held, no gate registered (for owner review)

- **Season, 200 worlds (seeds 2200 to 2399).** January's centre reads 1.0060 to 1.0070 by category, December's 0.9960 to 0.9981. From a cold start January's centre read 1.0109 to 1.0120. The new one is inside the 1.003 to 1.009 registered before the draw.
- **The honest thirty (1660 to 1689) fail no gate.** `REGISTERED` stays empty and seeds 1690 to 1719 stay unused.
- **Planted failures still fail:** March up 2% in sauces, gifting without its lift, the retired December, and a centre without the outage tilt, which fails January in all four categories. The thin layout's lift fails too.
- **Shelf, 200 worlds (from seed 2400).** A7.32's expected share by year, cold to warm: 7.06 to 7.41%, 7.04 to 7.11%, 7.44 to 7.48%. A1.04's expected revenue moves $0.01M or less a year.
- **The month se formula is up to 13% low** (flat; sauces 3%, condiments 8%, gifting 4% high), as it was before (15%). It sets the per-seed widths only; the 30-seed gates read the spread between seeds. Left as it is.
- **sha256** (the committed bytes): season `4769796c2b65c1ac4c1459bde4c4916446eab075a407939a39f5d33a1ebe9bc9`, shelf `cd0d1026d753994e5e0c7b2e3a1477287cc08f60e443d3d9e8eb08c3862a3ed4`.

### 2026-12-21 — Seed 0 with outages under way on the first day: 30 tables move, no first-order check does (ruling 20261221-1055, condition 4, for owner review)

- **Read before any fixture or run.** Both worlds carry the streams and the one-uniform draw; they differ in the warm start alone. `docs/sizing/warm_costing.json`.

  | Seed 0 | cold | warm |
  |---|---|---|
  | Production runs | 626 | 591 |
  | of them hold-back, y1 / y2 / y3 | 100 / 99 / 132 | 39 / 117 / 139 |
  | plain / launch / slug | 241 / 50 / 4 | 242 / 50 / 4 |
  | `is_stockout` share, y1 / y2 / y3 (A5.21: 4 / 5 / 6%) | 3.0 / 5.4 / 6.1% | 1.7 / 4.7 / 6.4% |
  | Units made, y1 / y2 / y3, M | 9.82 / 10.08 / 10.75 | 11.47 / 8.44 / 10.73 |
  | Cost of goods, y1 / y2 / y3, $M | 14.739 / 18.601 / 21.390 | 14.739 / 18.515 / 21.392 |
  | Stock on hand at year end, y1 / y2 / y3, M units | 1.79 / 1.91 / 1.53 | 3.80 / 1.92 / 1.53 |
  | Scan units, y1 / y2 / y3, M | 7.116 / 9.289 / 10.793 | 7.113 / 9.288 / 10.792 |
  | Supplier invoices paid over a week past terms | 1,393, 2023-02-16 to 2026-02-01 | the same |

- **No gate and no acceptance test changes its verdict.** The hold's dates and EBITDA are group 9's ledger, which this does not touch; the world has no EBITDA of its own. So no STOP.
- **Why y1 moves:** a size held back is topped up week by week, and a size that is not makes one 28-week run. With fewer held-back weeks in late 2023, some of those runs land before the year end instead of after it: 1.7M units of production move from y2 to y1, and y1 closes on a high point (stock and transit swing between 1.9M and 4.7M units inside the year). No check reads year-end stock.
- **To the U10 close table:** y1's stockout share moves away from A5.21, as the ruling expected. It stays on the expected-red list with the manufacturer's outages. The 28 weeks of cover are U10's own open item (`COVERAGE_WEEKS`).
- **Baselines re-recorded:** `world_hashes_u10.json` and `costing_world_u9.json`. The 30 tables are store scans; the retailers' and distributors' orders, shipments and what follows them; placement costs; and costing with `copack.sku_inventory`. All were already in `U10_MOVED`.

### 2026-12-21 — A7.14's outages open the window already under way, on streams of their own (ruled by the reviewer, ruling 20261221-1055, for owner review)

Written before seed 0, either fixture, the bias run or the close run is spent on it. Every figure here is offline.

- **Decision, the plant:** a shelf stocked before the window, not a launch, may open it dark. The number under way is Poisson at y1's rate a day times the mean days already run; each has a length-biased length and an age uniform within it. It is drawn exactly, with no history length, on the pair's outage stream after the window's own episodes, which do not move. Each is a `truth.outage_episodes` row with its true start, before the window: that start is what marks it.
- **Why:** A7.15 divides gap-weeks by the mean episode, so its count gives A7.14's rate only in a steady state. The cold start left out a term the generator can compute (principle 1). "None carried in" in A7.32 describes the seeder; it was never a decision that outages start cold.
- **A start before the shelf's authorized date:** kept as drawn. The distribution log opens with the window, so a window-start shelf's authorized date is the log's first day, not the day it was stocked.
- **Any later reading of episode lengths leaves out the rows that start before the window.** They are the long ones by construction.
- **What it does not close (finding 4):** y2 and y3 still sit about 0.24 points under their registered rate each, because each new year's rate takes months to fill in. The 1 January step is the owner's, at the U10 close table.
- **The costing side reads these outages (finding 2).** The cold start pulled y1's pooled dark share down, so late-2023 weeks stood above it as stockout weeks: about half of y1's, on the reviewer's made-up layout. So y1's runs and `is_stockout` share will move, the share away from A5.21's 4%. Seed 0 is read before and after, before anything else runs. If a first-order figure, the hold's year or EBITDA's sign moves: stop, NEEDS OWNER.
- **The 104-week history the question used left out 0.054 points of the first day's dark share (finding 5).** The exact draw leaves out none and types no number.
- **Also on this branch, four draws that followed something they should not (principle 11):**
  - the outage episodes, on a stream keyed by door-SKU: a shelf-list change re-deals only its own pairs' outages;
  - the supplier invoices' causes, keyed by size and order day, and the store a shipped lot went to, keyed by shipment and size, so a line split over two lots goes to one store. A run added or resized moves neither;
  - `poisson()` takes one uniform at any rate. It skipped its draw on a fully dark week and changed method at 30, so an outage moved every later door's weekly units (finding 6).
- **A7.32 is provisional.** Its "none carried in", its three whole-quarter figures and its centre join the restatement U10 already owes. `door_math.a732_centre` and its parity with group 10 do not move before the owner signs. The warm start enters `shelf_expectation.darkness()` alone.
- **Planted failures:** a darkened week with no truth row, and a world with none carried in judged against January's warm share, both fail (`tests/outage_world.py`).
- **Seeds registered here, before any is drawn:**

  | For | Seeds |
  |---|---|
  | Season fixture, 200 worlds | 2200 to 2399 |
  | Its honest set | 1660 to 1689 |
  | Its one confirmation block, if a gate is red | 1690 to 1719 |
  | Shelf expectation, 200 worlds | 2400 to 2599 |

  Spent: 2100 to 2111 (the sizing), 2000 to 2029.
- **Expected, written first:** January's month centres about 1.004 to 1.007 (outside 1.003 to 1.009, find out why before going on); the last quarter about 0.997. A7.32's expected share: y1 up about 0.3 points, y2 under 0.1, y3 nil. Ruling 0400's planted failures run unchanged at the same family sizes; if "no outage tilt in the centre" stops failing January in a category, that is reported and nothing is narrowed.
- **Routed:** no check reads the planted dark share against A7.14 by year (U10, owed). U12's relock list: carried-in episodes start before the data does. A week two episodes overlap counts their shared days twice, in the scans and in the costing's out-days alike; under 0.2 points, left as it is.
- **Do not:** add a history length, or read a red gate after this as a reason to move an outage rate.

### 2026-12-21 — The 0.57 account factor closes: close run 50731008595 is green

- **Read:** 30 of 30 seeds at 52027d4, every gate PASS, 657 acceptance tests with the same 21 red as listed, seed 0 rebuilt identical. The three PC-only tests passed on this PC's seed-0 run at the same commit.
- **Nothing first-order moved:** the branch changes no file under `vendor/realism/` and neither expected-red list, so A9.02's EBITDA, the supplier hold and the owners' note are as signed.

### 2026-12-21 — `main` requires five CI checks (owner approved)

- **Decision:** branch protection on `main` requires `dbt-quarantine`, `python-check`, `windows-ps1`, `drift` and `producers`. Admins are included, force pushes and deletion are off, and a branch need not be up to date with main.
- **Why:** `gh pr merge --auto` merges at once when nothing is required. PR 57 merged at 03:27:20Z and its CI ended at 03:30:13Z.
- **CodeQL is left out:** GitHub's own setup decides when it runs, and a required check that never reports blocks a merge for good.
- **Do not:** rename one of these jobs without changing the protection in the same change; every PR would wait on a name that no longer reports.

### 2026-12-21 — A7.19's month check judges a category at its own noise, around the tilt outages give every world, and 48 gates judge the months across seeds (ruled by the reviewer, rulings 20261221-0400, -0530 and -0700, for owner review)

- **Decision, one seed:** a category-month is judged at max(3%, 4 standard errors). The standard error comes from the judged rows' counts, the trend each is divided by and A11.28's week sigma, never from the index's own deviations. The centre is A7.19's index times the offline fixture's centre for that month.
- **Decision, across seeds:** 48 mean gates, one a category and month, on the three-year index over A7.19's. Centre and its standard error come from `tests/fixtures/season_expectation.json`: 200 worlds on seeds 1400 to 1599, `seed_scan_data.main()` replayed offline on the seeders' own plan, so outages, never-stocked voids and went-dark pairs are the generator's. sha256 c75338df…ed406 as first built; 8327ed75…b27d82e with the honest set's readings kept. The `worlds` block is the same in both.
- **Why:** the 3% was set before any build on "scan noise by category and month is under 1%". That is false for a thin category. Close run 50696244946 failed at seed 8: gifting February 0.972 against 0.942. Gifting there is four sizes on 571 authorized door-SKUs at the independents (552 with rows, 19 never-stocked voids) and no chain, with a standard error near 1.4%.
- **Seed 8's February is chance, not a defect.** Its scan stream redrawn 50 times offline reads +0.45% over three years, sd 1.3%. A diagnostic's trigger (one size, or the independents, at +2% or more in all three years) fired at seed 8, was found to fire in 8 of 50 honest worlds, and is withdrawn. No generator change, no expected-red entry.
- **The tilt.** No outage is under way on the window's first day and the episode rate steps each 1 January. Centres: January 1.0109 to 1.0120, February 1.0039 to 1.0064, December 0.9947 to 0.9966. Went-dark pairs are part of it: on 30 worlds with and without them they take 0.1 to 0.4 points off November and December and add 0.1 to 0.3 to January.
- **Known in advance:** the next close run rebuilds the same worlds, so seed 8's February is known to pass the new width, and offline seed 1524 (gifting January, the one of 200 that failed around bare A7.19) is known to pass the new centre. Both rules rest on counts, registered constants and a mechanism every world shares, not on those two readings.
- **Chance-red rate of the per-seed check, 30-seed close:** about 1 to 5%, from about 14%. None of 230 offline worlds fails. All of the rest is gifting on thin layouts.
- **Planted failures:** offline worlds with sauces March lifted 2%, gifting without its lift, the retired December, and a centre without the tilt (January red in all four categories) each fail at a family of 120. At one seed: a 10% February on seed 8's gifting fails at its 6.0% width, and a January 2.5% under A7.19 in a wide category passes the old centre and fails the new one.
- **Sauces January, red once, is chance.** On honest seeds 1600 to 1629 it read 1.01026 against 1.01032 to 1.01362 (k = 48, z 3.279). Under the standing confirmation rule, registered on main first (b94b787, PR 58), its one run on seeds 1630 to 1659 at ee389ee read 1.01230 against 1.00957 to 1.01438: green. Same centre, k and z. Block 1630 to 1659 is used. Fixture sha256 with that run in it: f8694be4…ef9c04c.
- **No other gate widens.** The first build took eight gates that count the whole family (three shelf revenue, four bucket-3 spike, the recovery blend) from k = 21 to 69, 11% wider. The month gates now count in their own k only (`Gate.alone`), and a test holds 13 / 21 / 69.
- **For the owner:** (1) "the fixture's January tilt" is read as all twelve months, because one mechanism moves them all. January only is one line. (2) An honest 30-seed run shows a red gate among the 48 about 9% of the time, not 5%: 17(a) uses a normal z on a spread estimated from 30 seeds. Unchanged; to U10's close table.
- **Recorded, not corrected:** the standard error reads up to about 15% low on wide categories, because it leaves out outage draws. The outage-stream work re-draws the fixture and checks it again.
- **To U12's relock list:** the per-seed centres, the fixture's hash, and the confirmation rule with its ledger.
- **Scope:** `tests/season.py`, `tests/season_expectation.py`, `tests/seed_runs.py`, `tests/acceptance/test_seasonality.py`. A7.19's own printed bands (monthly range, gifting Q4/Q1) are judged as before.

### 2026-12-21 — Each size's account factor is drawn at A11.21's solved 0.57, not 0.702 (ruled by the reviewer, for owner review)

- **Decision:** `shelf_plan.velocity` draws each size's account factor at `shelf_plan.account_sigma()`, which is A11.21's factor solved on the window's carried sets and read by name. `ACCOUNT_SEED` and the draw order are unchanged. `SIGMA_ACCOUNT` (0.702) stays as A11.21's target for the spread a whole carried set leaves. It is no longer read as the factor. Rulings 20261220-2345 and 20261221-0030.
- **Why:** one value per quantity. The pinned trial, the launch factors already planted and group 10's floor figures all use 0.57.
- **The sizing, before the plant:** 200 worlds, seeds 1000 to 1199, offline, code at 3b8728e (`--size`, `--displaced`, since retired). Readings in `docs/sizing/account_factor_sizing.json` (sha256 8e20c2f5…49b77680) and `docs/sizing/account_factor_displaced.json` (sha256 fd5e736b…4cb37).

  | Reading | at 0.702 | at 0.57 |
  |---|---|---|
  | A7.32 expected, y1 / y2 / y3 | 7.31 / 7.23 / 7.66% | 7.05 / 7.04 / 7.40% |
  | A1.04 expected, $M | 45.400 / 56.841 / 61.385 | 45.400 / 56.839 / 61.384 |
  | Spread within a chain's list, at the account | 0.98 / 0.89 / 0.90 | 0.91 / 0.82 / 0.83 |
  | Launch listings over A7.13's bar in 90 days, of 27 | 17.25 | 17.21 |

  **Displacements (condition 2):** a mature size pushed off at a launch, still in the catalogue and not itself a launch; the trial's exits are left out.
  - The three launch chains push off 10 a world at both sigmas: Walmart 3, Kroger 2, Whole Foods 5. Of those, 1.6 a world change identity at 0.57, in 134 of 200 worlds.
  - The independents push off about 2,065 a world door by door. 561 of those change size.
  - The reviewer estimated about 13 a world on the chains. This count follows `shelf_plan`'s own rule: a launch displaces only when the list is full, and never displaces a 2022 launch. The difference is recorded, not reconciled.
- **The gate:** `a1127_sigma_account` centres on `account_sigma()`. It is the seeder's own check and does not watch A11.21's set spread (ruling 2330, condition 5, still owed). `door_math._a732_integrands` keeps `SIGMA_ACCOUNT` until A7.32 is restated.
- **Do not:** type 0.57 anywhere, or bring back an override that reads the planted generator as if it were the other one.

### 2026-12-21 — Invariant 3's ceiling answers to the year of the list in effect, not the order's month

- **Decision:** `price_invariants.inv3` applies A3.06's y3-only ceiling by the year of the list in effect (`Price.listed`), not by the cost month.
- **Why:** close run 50696244946 failed invariant 3 at seeds 3, 5 and 15, one row each. The size left the catalogue on 2025-01-01 (DG-003-S at seed 3, DG-006-S at seeds 5 and 15). Its last order fell in January 2025 and was billed on its 2024 list, as ruled 2026-12-20. That list's Regional margin, 3.53 on 5.99 = 0.4107, is a y2 margin, where the ceiling does not bind. It was judged as y3's. At 0.702 those last orders fell in December 2024. The world is right; the check read the wrong year.
- **The check can still fail:** a 2025 list over the ceiling fires (`test_3_the_ceiling_follows_the_year_of_the_list_in_effect`).
- **Do not:** judge a margin by the month an order lands in.

### 2026-12-21 — Calibration at 0.57: WEEK_BIAS -0.0003, DOOR_BIAS -0.0041

- **Decision:** bias run 50691886953 at cd2ebac (seed 0 re-recorded at 0.57) registers WEEK_BIAS = -0.0003 (0.29972, se 0.00013) and DOOR_BIAS = -0.0041 (0.54589, se 0.00116). CALIBRATED_ON is the new seed-0 key, 9c991240…
- **Conditions:** the week bias is inside -0.0008..-0.0002. The planted week draws read 0.2980 and 0.3013. All four door plants fail. ACV spread is 0.3499 against 0.35, within 2 se. Dropped weeks move the reading by -0.0004 (disclosed).
- **Finding:** the door bias moves from -0.0065 to -0.0041 with the factor. The door redraw keeps each cell's mean, and at 0.57 the cells are tighter. Recorded, not tuned.

### 2026-12-21 — Seed 0's production runs fall 713 -> 622 at 0.57: explained, two findings (for owner review)

- **What moved:** 0.702 was rebuilt at seed 0 from 1c0a877, which matches its own baseline. `seed_costing.simulate` was rerun on each world and every run tagged.
  - Runs in a stockout blackout window (the lead-time weeks before an anchored stockout week, where a size is topped up only by its weekly shortfall): 425 at 0.702, 336 at 0.57. That is 89 of the 91.
  - Plain runs 209 -> 209. Launch 50 -> 50. Slug 29 -> 27.
  - Units ordered move +1.0% and units produced +1.4%. CHP-PS-009-L orders the same 192.7K units and falls from 37 runs to 8. CHP-AS-001-S rises from 9 to 47.
- **Why, in one sentence:** the factor changes which sizes a launch pushes off a list (1.6 a world). `seed_scan_data` draws A7.14's outage episodes on the same random stream as each door's term, so the changed door-SKU list re-deals the planted outages across sizes and weeks. That moves the anchored stockout weeks, and with them the blackout runs. It is a consequence of the plant through the shelf lists, not of sales volume.
- **Finding 1, routed to U12's relock list:** outage episodes share the door-term stream. Any shelf-list change re-deals every later door-SKU's outages. Their own stream would keep them steady.
- **Finding 2, routed to the U10 close table (A5.22 / co-packer purchases):** half or more of seed 0's runs are blackout top-ups, mostly under 10K units: 372 of 713 and 272 of 622. A production-run count is therefore a noisy figure at one seed. The 30-seed close run shows its mean.
- **Do not:** remove a worktree whose world is the baseline for a comparison still open.

### 2026-12-21 — The shelf expectation recomputed at 0.57, on fresh seeds (ruled by the reviewer, for owner review)

- **Decision:** `tests/fixtures/shelf_expectation.json` is rebuilt from the planted generator on seeds 1200 to 1399 (ruling 20261221-0030, conditions 6 to 8). The expected figures on built shelves:
  - A7.32: 7.06 / 7.04 / 7.44% (se .00032 / .00023 / .00022).
  - A1.04: $45.39M / $56.83M / $61.38M.
  - The 0.57 column of the sizing on seeds 1000 to 1199 was 7.05 / 7.04 / 7.40% and $45.40M / $56.84M / $61.38M. Every figure is within three standard errors of it; the largest gap is y3's at about 1.8.
  - The three planted failures each fail. The second is renamed "the 30 unpaced sizes drawn at A10.16's sigma".
- **Superseded, never recomputed:** the fixture made at 03471ec at 0.702: 7.31 / 7.23 / 7.66% and $45.40M / $56.84M / $61.38M.
- **Do not:** rebuild this fixture after a close run has read it.

### 2026-12-21 — ACCOUNT_BIAS = -0.0035 (ruled by the reviewer, for owner review)

- **Decision:** `two_way`'s account reading is corrected by ACCOUNT_BIAS = -0.0035, in the reported figure only. It was measured by `tests/account_bias.py`: 2,010 redraws at `account_sigma()` over the close run's 30 window-start year-1 layouts, never-stocked pairs out, no sales or truth read. The mean reading is 0.56651 (se 0.00163), and the fixture is `tests/fixtures/account_bias.json`. Ruling 20261221-0030, condition 4.
- **Why:** the fit has 74 cells and 31 residual degrees of freedom, so its square root reads low. The reading is inside the ruled -0.002 to -0.007. The reviewer's estimate was -0.0043 on a layout that kept never-stocked pairs in.
- **Do not:** recompute it after a run, or apply it to the stored runs at 0.702.

### 2026-12-21 — apply_truth_roles.py saves each new password and never prints it (owner)
- **Decision:** a new or rotated `cinderhaven_dbt` login goes into `~/.dbt/profiles.yml`, and `cinderhaven_ci_reader` into this repo's
  `POSTGRES_PASSWORD` Actions secret, through the code `rotate_and_place.py` already uses. The output names the login and the place.
  This replaces "shown once" in `#u4-custody-shape`; the places are unchanged.
- **Why:** a printed password stays in the terminal's history, and both of the first ones were lost. Code scanning alerts 9 and 10.
- **Session calls, for owner review:** both places are checked before the typed confirmation; a run without `ALLOW_PROD_DB=1` must name its
  own `--profiles` and `--gh`, so a test database's password cannot replace a real one; `--reader-login` accepts only
  `cinderhaven_ci_reader`, the user the secret's workflow connects as.
- **Do not:** print a password from any script here, on success or on failure. `tests/test_apply_truth_roles.py` fails if one appears.

### 2026-12-21 — A red cross-seed mean gate gets one confirmation run, on seeds registered first (owner; wording by the reviewer, ruling 20261221-0700)

**Confirmation run for a red cross-seed mean gate (owner, 2026-12-21).**

1. **Scope.** Every 17(a) mean gate judged across seeds, on a close run or on an offline fixture's honest set. It does not cover hard gates or draw gates. ~~Or a check that fails at one seed: there the failing seed is the finding.~~ *Per-seed families are covered since 2026-12-23 (owner): see the entry of that date.*
2. **One run.** When such a gate is red, one confirmation run may be made, once, for that run's red gates together. There is never a second.
3. **Seeds registered first.** The confirmation seeds are the next unused block in the ledger below, as many as the original run had. Before any confirmation world is drawn or built, a commit on main's DECISIONS records: the red gates by name, each one's mean, band, k and z from the first run, the confirmation seeds, and the commit the confirmation will be run at. That commit hash is the registration. Seeds anyone has already drawn or read are spent and are never registered.
4. **Same ruler.** The confirmation is run at the registered commit: same generator, same gate code, same centre and centre se, same k and z as the first run. Only the gates that were red are judged. Every other reading is recorded and not judged.
5. **Reading.** A gate red on both runs is a finding: stop, bring a question, move nothing. A gate red once and green on the confirmation is recorded as chance, with both readings printed at full size.
6. **The original seeds stay the close seeds.** Their record, hashes and verdicts stand as built. The confirmation seeds are never merged with them, never replace them, and never become the close seeds.
7. **Ledger.** Offline honest sets: 1630 to 1659, then 1660 upward. Close runs: 3000 to 3029, then 3030 upward. Each block is used once and listed here when used. Spent without use: 2000 to 2029 (the reviewer drew them for ruling 20261221-0700).
8. **No band, centre, seed or width changes between the two runs**, and none because of either.

**Registration 1, before any world on these seeds is drawn.** Offline honest set, seeds 1600 to 1629, of `tests/season_expectation.py`:

| Red gate | Mean | Band | k | z |
|---|---|---|---|---|
| `a719_month_index[sauces Jan]` | 1.01026 | 1.01032 to 1.01362 | 48 | 3.279 |

- Confirmation seeds: 1630 to 1659. Run at commit ee389ee41ba49a6eaa728cbfc3351d6434bbd7bb (branch `u10-account-factor`), `python tests/season_expectation.py --confirm`. Centre 1.01197, its standard error 0.000235, from the fixture's 200 worlds.
- Only that gate is judged. The result is recorded with the branch's merge, whichever way it reads.

### 2026-12-21 — Every production run under A5.29's minimum is raised to it, launch builds included (owner: option 1)

- **Decision:** a run is at least 2,000 units in-house (one kettle batch) or 5,000 co-packed, per size. Not built yet: it follows the 0.57 merge and the outage stream, on its own branch.
- **Why:** it is what A5.29 says and nothing a customer sees moves. One run per outage was refused: it hides the outage from the plant. At seed 0: 187 of 622 runs and two launch builds are under the minimum, runs go 622 to 559, units made rise 0.08%.
- **A5.21 does not close U10 registered and unmet.** Option 1 leaves the plant's stockout share at 0.7 / 2.7 / 2.8% against 4 / 5.5 / 7%. U10 builds the manufacturer's outages, then checks A5.21 across seeds. If the plant is still off the row, the row restates to what the mechanism gives, the old value to history. Until then A5.21 is on the expected-red list, U10 as owner, with the exact gap text.
- **Expired-lot units** (77K to 79K) stay U10's debt, sized when lot expiry is built.
- **The co-packer's small-run fee** (about $21K over three years) going to zero is accepted. No registered row or EBITDA line carries it: it is the MOQ line on co-packer invoices, whose goods are the ledger's co-pack purchases to the cent.
- **Do not:** tune outage rates, their count, length or timing to reach A5.21's figures.

### 2026-12-20 — U12 prep: consumer logins, the no-postgres check and the rebuild rehearsal (session calls, for owner review)

- **Decision:** `scripts/create_consumer_logins.py` gives 13 consumer repos a reader login named `<repo>_reader`
  and edi-reconciliation-tool a writer login, `edi_reconciliation_tool`, that owns `edi_raw`, `edi_staging` and
  `edi_marts`. `scripts/check_no_postgres_login.py` is the check the `postgres` rotation waits on.
  `tests/rehearse_u12.py` rehearses the rebuild on the harness. None has run against production.
- **Why:**
  - Reader name `<repo>_reader` follows fleet-ops' 2026-12-18 logins (`spinrate_reader`, `voidfinder_reader`,
    `the_question_engine_reader`), so one fleet uses one shape. Writers keep login = schema (2026-11-30).
  - EDI gets a second login rather than widening fleet-ops' read-only `edi_reconciliation_reader`: its app keeps
    the narrow one, and its loader and `dbt-refresh.yml` (today `postgres` with `OPERATOR_PASSWORD`) get the writer.
    The writer's password goes to the app's Fly secret `EDI_WRITER_DATABASE_URL`, read at run time as the
    workflow reads `OPERATOR_PASSWORD` today, because the fleet rule forbids a repo-level Actions secret.
  - Placement removes any `.env` key whose whole value is the superuser's password; a key that embeds it in a
    longer value makes the repo "not ready" instead of being guessed at. Otherwise the no-postgres check fails it.
  - The `.env` files are written before the transaction and put back if it fails, so a failure leaves nothing
    half-moved. Fly secrets are set after the commit; a Fly failure is a FAIL line, with the login already made.
  - The no-postgres check adds a fourth arm, code in the path-4 population, beyond the owner's three (.env, Fly,
    workflow): sku-rationalization-framework hardcodes `user="postgres"` and reads its password from `.env`, so
    the rotation would hand it the new password and it would keep logging in as the superuser.
  - recall-blast-radius: ruled by the reviewer, for owner review (owner queue `20261220-1900-U12-recall-login`;
    spec DECISIONS `u12-recall-login`). A named own-database exception in `check_consumer_credentials.py`.
- **Rehearsal findings** (`docs/u12-prep-2026-12-20.md`): the generator login cannot rebuild while copack and
  voidfinder belong to other roles; `raw`'s `DROP ... CASCADE` removes a consumer object that depends on a platform
  table and the guard does not look; the off-host manifest does not exist; the pin must move to `1c0a877` (10
  tables refuse at `934785e`); six retiring keys' printed forms collide with staying figures; the Costco promotions
  key drops out when the count is zero.
- **Scope:** `scripts/create_consumer_logins.{py,ps1}`, `scripts/check_no_postgres_login.py`,
  `scripts/check_consumer_credentials.py`, `tests/rehearse_u12.py`, the three test files, `docs/u12-prep-2026-12-20.md`.
- **Do not:** run either script against production from a session; both are the owner's (rulebook STOP 4).

### 2026-12-20 — DTC contribution per unit restates to 5.56; producers are compared in CI (owner)
- **Decision (owner, 2026-12-20):** `margin.dtc_contribution_per_unit.fy2024_2026` restates from 8.73 to 5.56, the
  value its producer (where-the-money-comes-from `src/data/channels.json`) gives under contribution definition R.
  8.73 goes to `history`. No retired token: no page prints the DTC figure, and the bare 8.73 elsewhere is an
  unrelated velocity (UPSPW).
- **The two definitions:** before 2026-12-05, DTC contribution = revenue - COGS - deductions - promo, with no DTC
  costs: $463,892 on $566,125 (81.9%), 53,125 units, 8.73 a unit. Definition R (where-the-money-comes-from DECISIONS
  2026-12-05, owner ruling, commit 73a7452) also subtracts DTC shipping, platform fees, refunds, chargebacks and
  dispute labour: $295,386 (52.2%), 5.56 a unit. R is the owner's ruling, so the tool is right and the canon was
  stale. Keys batch 8 keyed the pre-R export on 2026-11-30; the R commit held the canon's 49.01% fixed but did not
  look at this key.
- **Why the check did not fail:** producer keys were compared only by `verify_canonical.py --exports` run on a
  desktop against fleet working copies. The CI reader run (verify-production-figures.yml) names producers without
  comparing them, and no desktop run happened between 2026-12-05 and 2026-12-20.
- **Fix:** `--producers-only --exports github` compares every producer with no gather, reading each repo's main on
  raw.githubusercontent.com, or the entry's `url` (graded-answers-audit is private; its truth table is served at
  grading.lailarallc.com/downloads/truth_table.json, identical to the repo file). `producers.yml` runs it on push,
  on pull requests and daily at 11:17 UTC, so a consumer that moves its export fails within a day. No secret.
  First run: 31 producers, 0 failures after the restatement; with 8.73 restored it fails on this key. 7 tests.
- **Do not:** add a producer CI cannot read: a private repo needs a public `url` serving the same file.

### 2026-12-20 — Keys batch 9: two graded-answers figures get canon keys (session call, for owner review)
- **Decision:** `chargebacks.walmart_amount.all_time` (123166.05) and `deductions.retailer_expired_amount.all_time`
  (586573.93) join the canon, each produced by graded-answers-audit's `data/truth_table.json` (kind export; its
  `src/extract.py` reads them from `fct_chargebacks` and `fct_retailer_deductions`). The producers use `regex`, not
  `json`, because the truth table's keys contain dots and `read_export` splits a json path on dots.
- **Why:** the blog post annotation-quality-assurance prints both as Cinderhaven figures, and the engine's
  check_claims.py listed them as Cinderhaven figures nothing checks. With keys, a regen that moves either fails
  verify_canonical.py --exports until graded-answers-audit re-extracts, and the post's claim fails check_claims.py.
- **Checked:** verify_canonical.py --exports reads both from the fleet working copy and they match. The one other
  producer failure in that run is pre-existing: `margin.dtc_contribution_per_unit.fy2024_2026` documented 8.73,
  where-the-money-comes-from's export (local and origin/main) gives 5.56 since its contribution definition R commit.
- **Do not:** key a figure to graded-answers-audit by `json` path while its keys contain dots.

### 2026-12-20 — The owner scripts' production backup is native pg_dump 17 (owner)
- **Decision:** `rotate_and_place`, `move_writer_tables` and `create_writer_logins` back up with PostgreSQL 17's own `pg_dump` and check the file with its
  `pg_restore`, through the one `backup()` they share.
- **Why:** The container was the last thing these scripts needed Docker for, and Docker often fails to start here. One backup each way of the same database restored
  to the same tables, row counts, contents and schema definition.
- **Scope:** the backup step, the `.ps1` wrappers' Docker start-up, and the README quick start. How each script gets its login is unchanged.
- **Do not:** accept another major version of `pg_dump`; production is 17.


### 2026-12-20 — The launches branch's week and door calibration (session call, for owner review)

- **Decision:** WEEK_BIAS = -0.0004 and DOOR_BIAS = -0.0065, measured by `tier=bias` run 50677113114 at 03471ec on this branch's store sales (calibration key a2509300...). The values are registered before the close run.
- **Ruling 0450's conditions all hold:**
  - the week bias is inside -0.0008 to -0.0002;
  - the planted week draws read 0.2971 and 0.3011, standard error 0.0001;
  - all four planted door draws fail;
  - store size spreads 0.3499 against 0.35 (standard error 0.0006).
- **Finding:** the door bias moved from +0.0014 on orders to -0.0065 here. That is about one between-world standard deviation (0.0067), so the door reading runs further under its planted 0.55 than before. Two changes on this branch can explain it: launches are left out of the year-1 pairs, because their ramp is not demand spread, and the 30 unpaced sizes are drawn closer together. Not split apart. Registered as measured, not tuned.
- **Scope:** `tests/scan_draws.py`.

### 2026-12-20 — A7.32's restatement states no spread within a chain; it prints the built one (ruled by the reviewer, for owner review)

- **Decision:** at U10's close table, A7.32 is restated from the shelves the generator builds (`tests/shelf_expectation.py`). It prints the within-chain spread by year as a reading: sizes on a chain's list, at the account, with no door or week term. That is about 0.97 / 0.91 / 0.92, against A11.21's 0.70. "Every size as likely as any other" leaves the row. Ruling 20261220-2330.
- **Why:** the built lists do not spread 0.70, so stating 0.70 would derive A7.32 from shelves that do not exist.
- **Found, older than this branch:** the generator plants each size's account factor at `SIGMA_ACCOUNT` = 0.702. That is A11.21's target for a whole carried set; A11.21's factor solves to 0.57. Routed as question 20261220-2345. Nothing changes until it is ruled. If the factor changes, a new shelf expectation is committed under its own question, and the 03471ec fixture is never recomputed.
- **Naming:** the planted failure "every size drawn at A10.16's sigma" draws the 30 unpaced sizes at 0.941, as ruling 2200 asked. Its label stays, because the fixture is not rewritten.
- **For the owner, at the close table:** A7.32's value, and any restatement of A11.21's signed 0.70. A new check on the within-chain spread (y3 mean against 0.70, planted failure first, listed red under U10) is built in its own slice after this merge.
- **Scope:** U10's close table; `tests/shelf_expectation.py`.

### 2026-12-20 — A7.32 and A1.04 are judged on the shelves this catalogue has; the signed rows stay owed (ruled by the reviewer, for owner review)

- **Decision:** the 30-seed gates for A7.32's no-sales share and A1.04's scan revenue are judged against an expected figure worked out offline from the seeders' own shelf plan, paces and registered spreads on 200 run seeds outside 0 to 29 (`tests/shelf_expectation.py`, `tests/fixtures/shelf_expectation.json`). The gates are `no_sales_share_on_built_shelves[y1-3]` and `scan_revenue_on_built_shelves[y1-3]`. Their width is 17(a)'s plus the expected figure's own error. Both signed rows, `a732_centre()` and the parity tests are unchanged. Both rows sit on `shelf_expectation.OWED` with their gaps, so U10 cannot close until the owner signs a restatement. Ruling 20261220-2200.
- **Why:** the rows assume every size is equally likely on a shelf. The trial now decides which sizes are there, and a launch takes the slowest size's slot. Built worlds read A7.32 at 7.2 / 7.4 / 7.7% against the row's 8.7 / 9.4 / 10.6%. The expected figures are 7.31 / 7.23 / 7.66% and $45.40M / $56.84M / $61.38M (gaps -1.40 / -2.21 / -2.97 points and -$0.09M / -$0.04M / -$0.10M).
- **Method, beyond the reviewer's script:**
  - Each chain's level counts its whole grid, never-stocked pairs included.
  - A shelf's dark days count from its own first day, so `door_math._a732_dark_days` takes a start day. Its default is unchanged. This took 0.12 to 0.16 points off years 2 and 3.
  - On the six built mid-run worlds the script matches every seed within 0.05 points, and revenue within $0.05M.
- **Against the reviewer's expected figures:** revenue agrees within $0.02M. A7.32 differs by 0.00 / -0.27 / -0.34 points. On the reviewer's own seeds 0 to 23, mine is 0.12 / 0.16 lower (the dark-days correction). The rest is seeds 0 to 23 drawing high against 200 fresh seeds, about 2.4 standard errors. Recorded, not tuned.
- **Planted failures, all failing:**
  - voids at 5%: about -1 point;
  - every size drawn at A10.16's sigma: +0.5;
  - no launches or exits: +0.2 / +1.0 / +1.5;
  - dollars 0.3% off in any one year.
- **Left out:** A7.15's went-dark pairs, in the last half year only.
- **Scope:** `tests/shelf_expectation.py`, `tests/seed_runs.py` (gates, `centre_se`, `_print_shelves`), `tests/door_math.py`, tests.
- **Do not:** recompute the fixture after a run has been judged on it. A failure at 30 seeds is a generator finding: no merge, and no second correction without a new question. Print neither expected figure on a page before the owner signs.

### 2026-12-20 — Where a size leaves its shelf, readers stop counting it, and voids keep their rate (session call, for owner review)
- **Readers.** A7.03's grid, A7.32's no-sales quarters, A7.26's sizes a door and the went-dark count took a closed shelf as open to the window's end. Each
  now stops at `deauthorized_date`. The reviewer found the first (ruling 20261220-1900).
- **Voids.** A7.14's 6% was planted on each year's new listings. With sizes leaving, the shelves still listed at the window's end carried 5.0% at seed 0.
  The rate is now held in each group of shelves listed in one year and gone in one year, or still listed, so it holds in every year's population, which
  is what the seeder's note already claimed. A world where nothing leaves draws exactly as before.
- **Went dark.** A7.15's share is read at the window's end, so it is taken against the voids still listed then, not against every void ever planted. The
  old count asked for 1,021 pairs at seed 0, and the retailers' 1% budgets stopped it at 808.
- **The trial's two pruned decliners** lost A2.09's yearly share over four years, because the window ends on 2 January 2026. It is three. The test that says
  so already existed; it had not been run on this branch since that line changed.
- **All of it precedes this branch's calibration and close run.**

### 2026-12-20 — The trial's launches and exits reach every channel (ruled by the reviewer, for owner review)
- **Shelves.** Nine launches list at the three launch accounts on the trial's dates, 27 listings, and at the independent doors group 9 charges for. The
  trial decides what is dropped and when; eleven sizes leave the catalogue. A7.26's counts hold every quarter: a launch takes a growth slot or the
  slowest mature size's, and an empty slot is refilled from the chain's own A7.35 order. `product_master` holds 50 rows, 39 before the window opens
  and 37 single sizes plus 2 club packs at its end. That is not A2.02's 50 designs.
- **Account factors are on their own stream (385),** so a launch's factors never move another size's.
- **Online mix (session call).** Each size on sale takes equal dollars a day, then moves by the least that keeps the year's jars, dollars and fees
  (`generation/channel_mix.py`). The checks work the same mix out again from the trial, by another method (`tests/trial_lists.py`).
- **A subscriber's box holds a size on sale for all of it;** where the drawn size is not, another is drawn on its own stream (978).
- **Submissions and placements.** 18 submissions with 57 lines, the pruned sizes included. Slotting and free-fill sum to group 9's `slotting(t)` to the
  cent. A7.10's 40% cannot be read until N21's later half.
- **Stock starts at the first order.** Chains order about ten days before a launch's shelf date, and those orders are on its first price list. Stock left
  when a size goes stays on hand at its last month's cost: no write-off exists yet, which is the costing slice's work.
- **The year-1 history gate** read scans and passed on an empty list. It now reads product history, wants a whole quarter before the window, and an
  empty list is an error.
- **Finding, nothing tuned: at seed 0, 9 of the 27 listings were dropped while selling above their chain's A7.13 bar.** The trial judged them on its own
  forecast; the platform's velocity is redrawn each seed. The acceptance run prints all 27 each time. No page may say these launches failed their bar.
- **Units, cost and scan dollars by size move,** and go to U12's relock list. No first-order figure is read from them here.

### 2026-12-20 — Nine sizes sell at the pinned trial's pace; the other 30 are drawn at the sigma that remains (ruled by the reviewer, for owner review)
- **Written before any build that uses it.**
- **Rule.** The six sizes A11.26 prunes and 2022's three launches sell at the trial's ratio to the live median, read from the vendored record (spec 1a37840).
  The other 30 are drawn log-normal at one sigma.
- **Target.** The expected sample variance of all 39 log multipliers, before any decline, equals A10.16's sigma squared (0.9407), the median being the
  whole 39's. **Solved: 0.6998.** It is exact, checked against 40,000 draws (0.9406), and printed at every build. It is what is left of A10.16, not a second registered spread.
- **It is never solved again after a run.** If the 30-seed A10.16 gate fails, that is the finding. The gate's centre stays 0.941.
- **Their path.** Flat, except the two pruned decliners, which lose A2.09's 20% and 35% a year. The trial's first reading already holds a quarter of that, taken out
  here. No interim trend applies, and none of the nine is on a delist-risk or borderline list.
- **Archetypes.** A 2022 launch above the median is a star and one below it moderate. Each trades labels with the last-drawn star; no other label moves.
- **Sized before the build:** over 300 seeds the fastest pruned size reaches 24.1% of the median in its last two quarters. The bar is 25%.
- **Do not** put A10.16's whole sigma on the 30: it widens the catalogue past A5.28's bound.
- Ruling: owner queue, 20261220-1045-U10-launch-and-pruned-pace.


### 2026-12-20: the local truth-leak check compares numbers, not strings of digits

- **What happened:** on the chain-lists build the check that no public seed-run file carries a truth-side value went red. Read without printing any
  value: no match at full precision, none at 8 significant digits, and one at 4 places, where a published 22-character number (a small shop's scan figure) happens to begin with the same four decimals. It is not a leak. The file holds
  385 decimals, so the old test fires by chance every so often.
- **Now:** a number in the file counts if it is the value as Python prints it, or the value rounded to that number's own printed places, 4 or more. Tests plant the value
  at every rounding from 4 to 17 places, and short and exponent forms: all are caught. Numbers that only share its first digits are not.
- **Not changed:** what is published, the store, the role, or GitHub's own 8-digit check (`tests/ci_seeds.py`).
- For owner review: it narrows a guard, so it is written here and not only in the commit.

## 2026-12-20 — Chain lists and archetypes agree with the pinned trial where it places or ends a size (ruled by the reviewer, for owner review)
- **Found.** The chains' lists are A7.35's own draw and never read the trial. Two sizes the trial discontinues because no launch account
  carries them were on those shelves: one at Walmart and Kroger, one at Whole Foods.
- **The lists stay A7.35's draw** (signed 2026-12-17). Making them the trial's was refused: it would set that row aside, and the trial's empty slots would
  lower store sales. Two limits only, by rule and not by naming a size:
  - no size A11.26 prunes is at Walmart, Kroger or Whole Foods;
  - a 2022 launch still on sale is at the launch accounts the trial has it at, from the first year, and at no other chain.
- **Archetypes.** A pruned size that is not a decliner is a "question" (narrow and slow). A 2022 launch is a star or a moderate. A2.09's counts
  and A7.35's weights do not change.
- **Re-read, not retyped:** the at-risk, borderline and void lists draw from the new lists.
- **What moves:** units by size, cost of goods by size, runs and lots. No account's dollars, no signed value. At seed 0, 30 tables moved and
  every acceptance check passed but the costing baseline, which is re-recorded.
- **Store sales change, so both calibrations run again before this branch's close run:** `-f tier=bias`, unchanged, under ruling 20261220-0450's stops. Expected week
  figure between -0.0008 and -0.0002. Outside it, or with a planted draw not caught or the ACV spread off by more than 2 standard errors, nothing is registered.
  Written before the run.
- **Read and registered** (run 50643712925). Week 0.29946 (se 0.00011): `WEEK_BIAS` **-0.0005**, inside the range. Door 0.55143 (se 0.00090): `DOOR_BIAS` **0.0014**.
  Corrected, the planted week draws read 0.2979 and 0.3026; all four planted door draws fail; the ACV spread reads 0.3499 against 0.35.
- **Not here:** launches, exits and freed slots are later slices. How fast launched and pruned sizes sell is a question of its own.
- Ruling: owner queue, 20261220-0110-U10-launches-and-exits.


### 2026-12-20 — A7.03's ruler blends the chains at the registry's weights (ruled by the reviewer, for owner review)
- **What failed.** Year 2 missed again (close run 50659024400, 30 worlds, every other check passing): mean 3.69245, se 0.00030, against 3.69059 to 3.69232.
- **Why, from the code alone.** The scan seeder gives each chain A7.03's pace on that chain's own built grid, and that grid is the same at every seed. Doors
  open on whole days and a week counts whole if the door opened by its Saturday, so a ramped door gets about 0.3 of a week more than A7.08's share.
  Year 2's grid is over the registry's by 0.26% at Walmart, 0.96% at Sprouts and 0.15% at the independents. The ruler blended chains on that
  grid, so an exact world read 3.69209, not 3.69146 (years 1 and 3: 3.99961 and 2.96581 against 3.99961 and 2.96585).
- **Rule.** Each chain's units over its own built grid, blended at the registry's live door-SKU-weeks. Centre, band and data do not change.
- **The grid has its own check** (`tests/test_velocity_ruler.py`): half a week for each new door-SKU, exact where no door ramps. The reviewer had seen the built
  grid when setting that tolerance.
- **Known before the change:** the 30 worlds' mean. The new reading is expected at about 3.6918, still 1.2 standard errors high. If year 2 fails again it
  is a generator finding, and this gate gets no second correction without a new question.
- **A small real excess stays in the data.** Year 2 sells 0.14% more units than the registry's identity, about $0.08M of scan revenue. This gate no longer sees it.
  A1.04's carries it, passed and is unchanged; if that one ever fails high in year 2, start here.
- **Corrects the 2026-12-16 entry** below, which says the expected measured mean is A7.03 in every year. That stopped being true when pace went chain by
  chain on 2026-12-18.
- Ruling: owner queue, 20261220-1900-U10-year2-velocity-gate.

### 2026-12-20 — This branch's store sales get their own week and door calibration before its close run (session call, for owner review)
- **Why.** Costco's doors now open with its club packs, so `raw.distribution_log` and `raw.scan_data` differ from the seasonality branch's. The rule
  (door-sigma entry; ruling 20261220-0450) is that any change to store sales is calibrated before its close run is judged. No close run has
  been made on these worlds, so nothing here follows a seen result.
- **Method and stops as that ruling sets them:** `-f tier=bias`, unchanged. Expected week figure between -0.0008 and -0.0002. Outside it, or with a planted
  draw not caught, or the ACV spread off by more than 2 standard errors, nothing is registered. Otherwise both figures go in as printed, in place of
  the seasonality branch's.
- **Read and registered** (run 50585773190, at c14573e). Week 0.29962 (se 0.00008): `WEEK_BIAS` **-0.0004**, inside the range. Door 0.55141 (se 0.00090): `DOOR_BIAS`
  **0.0014**. Corrected, the planted week draws read 0.2979 and 0.3020; all four planted door draws fail; the ACV spread reads 0.3499 against 0.35.

### 2026-12-20 — Three checks the orders branch failed at 30 seeds are corrected, before the rerun (ruled by the reviewer, for owner review)
- **What failed** (close run 50642706160, judged on 27 worlds; seeds 1, 6 and 17 did not build). The January-February deduction spike (13 distributor
  and 1 retailer worlds), order months against sales, the slowest quarter's share (A2.11, 5 worlds), and two cross-seed gates: **A7.32's no-sales
  share, year 3** (0.1002 against 0.10048 to 0.11211) and **A7.03's velocity, year 2** (3.6925 against 3.69061 to 3.69230).
- **The last two are not touched.** If either fails again at 30 seeds its expected value is worked out from the code first, and nothing merges.
- **Seeds 1, 6 and 17: the cause was real and is fixed at its source.** A promotion could be booked at a chain that never carried the size, so its cost
  fell on the little the size sold elsewhere and broke the margin guard. Promotions now run only where the size is carried, and data-defect
  chargebacks follow order lines. **Promotions fall from 85 to 67 at seed 0:** 36 draws fall on a size no chain carried that day (11 of the 39 are at
  no chain), and the later draws move. Diagnostic run 50653829351 built all three seeds.
- **The spike.** The old test held one channel's single year to 10%; a distributor year has 456 to 638 rows, so chance alone moved it that far in about
  4 honest worlds in 10. Now: both channels and years together at the same 10%; each channel's two years together at 4 sampling SDs; and four
  cross-seed 17(a) means, channel by year, centred on A7.19's 1.4, judged apart so they widen no other gate.
- **Order months.** PO dates are the same at every seed and the ruler puts sales back by one average lag an account, so it misplaces September and
  October the same way every time. No generator defect. Now: all units by single month and categories over two months running, both at the same 15%.
- **The season slope, a new cross-seed gate.** Orders by calendar month on the sales behind them, by least squares, each month over the years it appears.
  What an honest world reads was worked out offline (`tests/order_slopes.py`: 120 made-up worlds at full season and 120 at half, no built world
  read). The lower edge is halfway between the two, the upper as far above. A series is judged only where the two sit 6 standard errors apart.

| Slope, 30-seed mean | Full season | Half | Band |
|---|---|---|---|
| All units | 0.900 | 0.763 | 0.832 to 0.968 |
| Condiments | 0.843 | 0.679 | 0.761 to 0.925 |
| Gifting | 0.973 | 0.667 | 0.820 to 1.126 |
| Sauces | 0.856 | 0.589 | 0.723 to 0.990 |
| Flat | 0.939 | 0.887 | not judged |

  The bands are not recomputed after the run. Every full reading is within 0.06 of the reviewer's own.
- **A2.11.** Each seed's share is recorded and the 30-seed mean is judged under the row's 5%. Seed 0, the world that gets published, must still pass
  on its own. The count of worlds at or over 5% is printed and goes to U10's close table. This extends 17(a), written for figures with a registered
  centre, to a one-sided target on an unsigned row. A mean at or over 5% is the finding: no exemption, no red-list entry.
- **No new calibration:** only promotions, chargebacks and remittances moved since the week and door biases were measured; store sales did not.
- Planted failures: `tests/test_bucket3.py`, `tests/test_order_plan.py`. Ruling: owner queue, 20261220-1230-U10-orders-checks-at-30-seeds.

### 2026-12-20 — Which distributor carries which size comes from its orders (ruled by the reviewer, for owner review)
- **Rule.** `raw.sku_distributors` lists each size a distributor has ordered, and no other. It was a random draw of one to three distributors a
  size, and at seed 0 it missed 48 pairs the orders hold. `seed_distributor.py` writes it now, after the orders.
- **Moves that table alone at seed 0.** `dim_distributors` and `int_product_distributors` read it, so each distributor's list of sizes grows.
  DPI's list is its 2023 orders', the only year it bought.
- Ruling: owner queue, 20261220-0030-U10-orders-follow-sales, its routed list.

### 2026-12-20 — Wholesale orders follow what each account sells; structural deductions carry their registered amounts (ruled by the reviewer, for owner review)
- **Orders.** `seed_orders.py` plans each account's purchase orders from its own store sales: only sizes it carries, whole cases, at least a
  pallet layer for a chain and a case for a distributor. A5.02's order counts and A5.38's dollars hold; **cases a line are the result.** At seed 0
  every account-year orders 0.94 to 1.04 units for each unit sold. Before, 173,849 lines were for sizes the account never carried.
- **Costco** buys only its two club packs, from 2025-04-01, when its doors now open. Both packs cost $11.30, so its year lands on the nearest
  whole pack: 78 cents off the ladder at seed 0. Its gross check allows half a pack and no more; every other account is still held to the cent.
- **Realized lines an order are under A5.37's** because the cap is the sizes carried: Walmart 5.0 / 5.6 / 5.7 against 8, Kroger 7.2 / 7.7 / 7.8. The
  draw is not raised to compensate. A5.37's cases, A5.07's printed rates and A5.02's line totals go on U10's close table. No row changes here.
- **Disclosed:** an account's ship-to points share its sales evenly; `raw` has no ship-to column.
- **Deductions.** `seed_deductions.py` draws bucket 3 for retailers and distributors: A4.01's rate on the year's orders, times bucket 3's share
  (A4.32), split on its own mix, at A10.17's means and widths, dated by A4.24's lags and A7.19's January-February spike.
- **What retires:** the old random label, pallet, spoilage, damage, pricing, short-ship and late rows. **What stays:** shortage and late rows from shipment
  events, standing for buckets 1 and 2 until U11; promo billbacks until U11's trade claims; slotting until U10's launches.
- **Nothing is counted twice.** No order takes a bucket-3 row of a type its own event already wrote, and an order's rows together never pass its value.
- **One vocabulary, A4.05's ten types,** plus promo billbacks and slotting. Rows are numbered by date across all sources. Separate names or number
  ranges would have shown which bucket a row is in, and that is truth.
- **Each post-audit deduction has its claim.** Before, 2% of all deductions did, at random.
- **2022's orders are not in the data,** so early 2023's deductions fall on the days an order can stand behind, and that year's spike is not shown.

| Seed 0 | 2023 | 2024 | 2025 |
|---|---|---|---|
| Retailer deductions, before: rows, $K | 251, 460 | 314, 477 | 411, 572 |
| Retailer deductions, after | 1,445, 636 | 2,056, 822 | 2,648, 1,048 |
| Distributor deductions, before | 100, 46 | 112, 77 | 120, 98 |
| Distributor deductions, after | 439, 159 | 658, 254 | 908, 362 |
| Retailer disputes, before / after | 178 / 278 | 287 / 302 | 326 / 323 |
| Distributor disputes, before / after | 82 / 82 | 107 / 92 | 111 / 114 |
| A4.01's ten types, % of gross, retailers / distributors, after | 2.27 / 2.32 | 2.66 / 2.67 | 3.04 / 3.08 |
| A4.01 | 4.5 | 5.25 | 6.0 |

  "Before" is the new orders with the old draw. Chargebacks keep their counts but for one retailer row ($2,500, 2025). The gap to A4.01 is buckets
  1 and 2, U11's.
- **Overhead (session call).** Costing spread it inversely to volume, so every size took about the same dollars: 224% of cost on the slowest, 1% on
  the fastest, and 2,037 prices sat under landed cost once orders followed sales. Each size now carries A3.01's own 17%. The rule that
  overhead follows each size's own cost (2026-12-16) is kept. **The total does not move; a size's landed cost and margin do.**
- **The bottom-quartile gate (A2.11) passes at seed 0** and leaves the red list.
- **For U12:** what moved is deduction type names (`late_delivery`, `damaged`, `spoilage`, `label_fine`, `pallet_fine` are gone), deduction counts and
  dollars, units by size and so cost of goods, runs and lots, and margin by size. Readers: retailer-deduction-recovery, short-ship-cost,
  otif-blind-spot, edi-reconciliation-tool, chargeback-prediction-model, contract-to-cash, channel-profitability-analysis.
- Ruling: owner queue, 20261220-0030-U10-orders-follow-sales.

### 2026-12-20 — Week and door sigma's biases are measured again, on the seasonality worlds: the method, written before the result is read (ruled by the reviewer, for owner review)
- **Why.** The seasonality close run (50578741410, 30 seeds) failed `a1128_sigma_week` and nothing else. It was judged with a `WEEK_BIAS`
  measured under the old season. Both calibrations were due again after any change to store sales (the door-sigma entry below), and the
  session skipped them. **Asked after the result was seen, and it may decide the verdict,** so the method is fixed here first.
- **Method, unchanged** (`tests/week_bias.py`, `tests/door_bias.py`, `-f tier=bias`): 210 redraws, seven a world over 30 worlds, base seed 20261219,
  no truth read. Run 50582706849, at 7e69047; unread when this was committed.
- **Expected week figure: between -0.0008 and -0.0002,** from the estimator's formula, not from any gate. The estimator reads low because weeks
  differ in size, and A7.19's season is far flatter than the old one. The same formula gives about -0.0015 for the old season, against the
  registered -0.0014.
- **Nothing is registered, and it goes back to the reviewer,** if the week figure is outside that range, a planted draw is not caught, or the
  stores' ACV spread is off by more than its sampling error. Otherwise both figures are registered as printed.
- **Then one 30-seed close run.** Its published figures and table hashes must equal run 50578741410's: the same seeds build the same worlds, so a
  pass corrects the ruler and is not fresh evidence. If either gate still fails it is a generator finding: no third calibration, no band
  change, no merge.
- **Read and registered.** Week 0.29966 (se 0.00010), so `WEEK_BIAS` goes from -0.0014 to **-0.0003**, inside the range. Door 0.55117 (se 0.00096), so
  `DOOR_BIAS` stays **0.0012**. Corrected, the planted week draws read 0.2978 and 0.3022, each on its own side of 0.30; all four planted door draws
  fail; the stores' ACV spread reads 0.3499 against 0.35.
- **Close run 50585962768 passes, all 30 seeds,** with every gate. Its 2,280 table hashes equal run 50578741410's, and its published figures
  match to 2 parts in 10 billion (the order floats are summed in). Only the week gate's verdict changed. A pass corrects the
  ruler; it is not fresh evidence. Run 50578741410 stays on the record as a failed run.
- Ruling: owner queue, 20261220-0450-U10-week-bias-after-seasonality.

### 2026-12-19 — Seasonality is A7.19's: the Census grocery index, with a lift for three categories (decided here, for owner review)
- **What went.** `SEASONALITY` (0.75 to 1.45, no source) and the six per-product profiles that scan data read. One module, `seed_season.py`,
  now gives every scan week and every wholesale order its season. The own site keeps A8.17's months and Amazon group 9's.
- **The lifts are the row's:** sauces 20% in May to August, condiments 10% in May to July, honey, maple and oil 25% in November and December.
  Dried goods and the spice are named by no lift, so they keep the plain grocery index, as snacks do.
- **Orders carry the lifts in what they contain and in how much is ordered.** An order's products are drawn by their lifts, and a day's total
  carries the catalogue's average lift. Holding the total at the plain index would have made sauces' summer pull every other category down.
  Group 9's daily ledger leaves the gift lift out of wholesale, as its own named simplification; it reads no generated order, so it does not move.
- **No yearly dollar moves.** The order writer still lands each account's year to the cent, and the scan solve still lands each chain's pace.
  At seed 0, November and December carry 17 to 18% of retailers' order dollars; the retired constants gave about 23%.
- **Moves at seed 0:** scan data, every wholesale order table and what follows an order, copack's stock, and the costing tables, which plan
  production from units sold. Baselines re-recorded.
- **Checked** (`tests/season.py`, tolerances set before any build): scan units by category and month within 3% of the row and inside 0.80 to
  1.35; honey, maple and oil's Q4/Q1 inside its band; order dollars by month; the products on an order. All three failed on the old world.
- **Still owed, so the register's Seasonality row stays red:** the 2-point November-December fill dip, which A7.19 puts on A5.11's internal
  fill. It lands with the purchase-order lifecycle. Today's 0.4 point dip stays until then; only the share that offsets it is now derived.

### 2026-12-19 — The own site collects no sales tax, and every order in it shipped (ruled by the reviewer, for owner review)
- **Tax.** `total_tax` is 0 on every order. A8.19 has the brand registered in no state until a Florida notice in year 2, and the generator's 4 to
  10% was in no row: $159K / $185K / $196K a year at seed 0. Florida exempts this food except candy, and one product is a chocolate bite; that
  small sum is left out. Other states do tax some of it: never say the food is exempt everywhere, and publish no claim on tax owed from these rows.
- **Status.** `fulfillment_status` is `fulfilled` on every order. A random 7% never shipped, yet carried a full shipping cost. The reviewer refused
  the session's exception for the last day's orders: it was a new assumption, and it kept the contradiction. A8.16's 0.5% cancelled by fraud
  screening is not in this table, because group 8 counts settled orders.
- **Payouts draw on their own stream,** so their dates move at seed 0, with the orders, transactions, refunds and disputes that read `total`.
- **The register's "Returns, DTC" row is checked** and leaves the red list: glass refunded above the rest, every reason present.
- **For U12's question on keys:** `revenue.dtc_*`, `revenue.combined_invoiced`, the two loaded-margin keys and `lifecycle.retailer_dtc_*` read
  `total`, so they move. The own site's contribution line falls by a further $0.15M to $0.18M a year (the reviewer's estimate).
- Ruling: owner queue, 20261220-0005-U10-own-site-tax-and-fulfillment-status.

### 2026-12-19 — What follows an own-site order: states, disputes, refunds, shipping cost and card fees (ruled by the reviewer, for owner review)
- **States.** Each customer has one, on the Census 2024 count times A8.20's 1.3 where the brand has doors. A8.17's 12% lift runs for the first 56
  days of a retailer whose first doors open inside the window, in the states where it opens them, read from the authorization rows. The year's
  new customers and each month's orders do not change. The lift is under a hundred customers a year: never cite it as something the data shows.
- **Disputes** are group 8's by month and network, on the month before's orders. January 2023 has none, since its 114 belong to orders from
  before the window; about 162 on December 2025's orders are not written. Every case is won or lost. A8.04's 12% is of contested cases; it is
  read here as if every case were contested.
- *Corrected 2026-12-20 (ruling 20261220-1500, for owner review).* The row's 45% breakage holds only where 55.7% of orders are glass, which was about
  true of the 39 sizes. Once the trial's launches sell, 57%, 65% and 65% are, and breakage is about 48% of refunds. The 4.5%, 3.0% and 0.8% hold, the
  glass line stays at half of value, and the check works the reason mix out from those and the orders placed. No refund changed. A8.14's wording goes to
  U10's close table as provisional; until then no page cites 45% as this world's share.
- **Refunds** are A8.14's rates, read with a glass order as one mostly glass by value. That is **a fit, not a finding**: it was chosen because the
  row's own arithmetic closes on it. Refunds due after the window are not written. `financial_status` now follows the refunds.
- **`fulfillment_cost`** is A8.12's parcel and surcharge plus A8.13's 3PL: $1.22M / $1.44M / $1.55M at seed 0, where percentages in no row gave
  about $0.53M / $0.61M / $0.64M. **Card fees** are A8.11's 3% of `subtotal`, $68K / $79K / $84K; rounding each order leaves $35 over the
  window. `platform_fee` is 0. The own site's line in `mart_channel_contribution` falls by about $0.6M to $0.8M a year. **It is not A8.11's
  margin:** the mart's sales include tax and shipping, and it takes off refunds and disputes. Publish no own-site margin from it before U12.
- **Correction, 2026-12-19, to ruling 20261219-2241's condition 7:** card fees are charged on `subtotal`, not `total`. Refunds still come off `total`.
- **Owed to U10 by name in `seed_config`:** the win-rate reading, the Amex and Discover split, the refund wait, and the whole and part shares.
- **To bring before U10 closes:** sales tax on every order against A8.19, which has the brand registered nowhere until year 2; and
  `fulfillment_status`, which marks 7% of orders unfulfilled or partial for good. **For the owner at the close table:** the ledger has no line for
  own-site refunds, lost disputes or the $15 fee.
- Ruling: owner queue, 20261219-2350-U10-own-site-after-the-order.

### 2026-12-19 — The own site's orders are built, and seed 0 is re-recorded
- **What writes them:** `generation/seed_own_site.py`. Dollars are to the cent by year and order type; jars, codes, boxes and units pass their
  checks at seed 0. Real units come out 0.95% over the ledger's average, as disclosed below.
- **What moved at seed 0:** the seven own-site tables and seven costing tables, nothing else. Costing plans its runs from the units sold, so
  its invoices follow; they stay near $3.00 to $3.10 a unit shipped in each year. Costing's fixture follows.
- **Five tests leave the red list:** the own-site ladder, the 3PL cost, the order counts by type, the subscription emails and recorded trade
  at A4.14's share. The 30-seed run on this commit is the proof that they pass at every seed; nothing merges without it.
- **Unregistered choices, marked owed to U10 in `seed_config`:** basket spread, box size, units of one size in a basket, the monthly interval,
  the oldest subscription at the start, and the sales-tax range.
- **Next, on its own change:** customers by state (A8.20, A8.17's halo), chargebacks (A8.03, A8.04, A8.21), refunds (A8.14) and the own-site
  fee rates.

### 2026-12-19 — The own site's orders: what counts as sales, what it sells, and the email form (ruled by the reviewer, for owner review)
- **Sales are `subtotal`:** lines at list, less `discount_amount` (Subscribe & Save's 15% included). Shipping and tax are added after, in
  `total`. By year and order type it is A8.01's own-site dollars to the cent. A4.14's trade check now reads it; its allowance is unchanged.
- **The whole catalogue, each size at its own MSRP** (A3.18: the DTC everyday price equals MSRP). The session had proposed $8.99 times the list
  ratio; the reviewer changed it. Sizes sell in the real-units fixture's dollar shares.
- **Jars are 12 oz sauce jars,** a size counting as its MSRP over the sauce's. Table D keeps own-site 3PL on that jar. Real units get their own
  check by size, and come out about 0.95% over the ledger's `real_dtc`, which averages the wholesale list. Disclosed, not closed.
- **The address** is 12 hex characters of a hash of the customer number at `mail.example`, or at an invented shop's `.example`. It makes the data
  look right; it protects nobody, since no real person is behind it.
- **Tests first:** committed failing on seed 0's world (dollars, the order identity, jars, units, the address form), then the generator.
- **Not touched, and owed:** `revenue.dtc_gross` and the marts read `total`, so tax and shipping are in them; one question before U12's relock.
- **The welcome code is used less than A8.16 says:** about 45 / 47 / 52% of first orders, not 55%. A8.02's $8.68 a jar is 3.45% under $8.99, and
  the codes are all of that 3.45%. The win-back code keeps its 8% of repeats. Year 3 alone had room for 55%, with the win-back near 5%. $8.68 fits
  year 2's first-order share with the win-back left out; that is a fit, not a finding. **No page cites welcome-code use or its rise.**
- **Who uses a code is drawn on its own stream,** blind to the basket. Each discount is within a cent of its rate, and spare cents are spread.
- **The repair of A8.02 and A8.16 is the owner's, at U10's close,** with the 3PL and parcel question: it moves A9.02.
- **U11:** disaster 2's 25%-off orders need discount dollars inside year 3's total, and the codes now use them all. U11 sizes it and brings it.
- Rulings: owner queue, 20261219-2240, -2241, -2242 and -2330.

### 2026-12-19 — The calibrations draw in a fixed order (session call, for owner review)
- **Found:** run 50567448037 measured the week bias again on the same worlds and seeds and read -0.0015, where the registered run read
  -0.0014. `y1_pairs` sets no order, and a parallel plan returns the same weeks in a new order each read (checked on seed 0: same
  rows, three orders), so the redraws met them in a different order. Two draws of one bias, half a standard error apart.
- **Now** both calibrations sort each door-SKU's weeks first, so a rerun gives the same digits. **No figure moves:** WEEK_BIAS and
  DOOR_BIAS stay as registered. The gates read sums, which do not depend on the order.

### 2026-12-19 — A small shop's trade is recorded on its order, paid or not (ruled by the reviewer, for owner review)
- **Rule.** `raw.small_account_orders.trade_allowance` is A11.29's card for the order's year on the order's dollars, to the cent, on
  every order. The payment copies it. The order holds what is owed and the payment what was taken: **never add the two.**
- **Why.** Trade was written only on a payment, so orders unpaid at the window's end had it nowhere: at seed 0, 320 of 3,921 orders and
  $21,868 of trade. **Ruled after that failure was seen.** The seeder changed; what the test demands did not.
- **The check is stricter.** Each order is judged alone to half a cent, where a total over all of them could offset. Each payment must match
  one order by id number, the same shop's, with the same trade. Red on the old world first, then green.
- **At seed 0 only that table moves,** and its old columns hash as before. No new random draw.
- **Still to bring:** retailers' and distributors' unpaid trade, before their payment dates are first run; and
  `mart_channel_contribution`, which charges the tier 14% where A11.29 gives it 15.09 / 15.16 / 15.23%.
- **When small shops get revisions and cancellations (U10),** an order's trade follows the dollars the test counts as its gross.
- **Six seeds (run 50568766382):** the card test passes on every seed, so it comes off the red list; A4.14's 14% stays on it.
- **That run also missed A1.04's year-1 store sales:** $45.18M against a band of $45.31M to $45.66M. **Not this change:** seeds 0-5 read the same
  store sales in the 30-seed run 50563567944, to the last digit. Those six are its low end (3.6 standard errors under the centre on
  the 30 seeds' own spread). All 30 read $45.40M and pass, 2.1 under. Thirty is the ruled count, so no band or input moves. A 6-seed
  run on these worlds will miss again; this branch merges on a 30-seed run, not on an explained miss.
- Ruling: owner queue, 20261219-2205-U10-small-shops-unpaid-trade.

### 2026-12-19 — Door sigma's bias is measured again, on the built worlds' layouts: the method, written before the run (ruled by the reviewer, for owner review)
- **Why.** The store-sales close run (50563567944, 30 seeds) failed a1127_sigma_door. The seeder still draws at A11.27's 0.55. The
  estimator's error depends on how many units a product sells a door, and DOOR_BIAS = 0.0052 came from invented worlds with plenty.
  **Asked after the result was seen, and it may decide the verdict,** so the method is fixed here first.
- **Method** (`tests/door_bias.py`, `-f tier=bias`). 210 redraws at 0.55, seven a world over the 30 worlds, base seed 20261219, each
  world's own trends, every week in, read as cinderhaven_reader. Each door sells at its product-and-chain mean rate (doors that sold
  nothing included) times one fresh draw. Its own rate, its ACV and the seeder's split of 0.55 never enter: a fault there would sit
  on both sides and cancel. A test proves it.
- **Checked first on two invented layouts:** it reads high at 20 units a door and low at 4.
- **Beside the figure, and never part of it:** draws at 0.50, 0.53, 0.57 and 0.60, each of which must fail the corrected gate; the
  stores' ACV log-spread against A7.01's 0.35; one reading with weeks dropped at random at A7.14's y1 supplier-caused rate.
- **One run, taken as it comes.** It comes off the reported door figure only. If the door gate still fails, or the ACV spread is off by
  more than its sampling error, that is a generator finding: stop, with no second calibration.
- **Result (run 50567448037): DOOR_BIAS = +0.0012** (0.55117, se 0.00089 over 30 worlds; between worlds, sd 0.0048). Registered before the
  close run is judged. Corrected, draws at 0.50 / 0.53 / 0.57 / 0.60 read 0.4999 / 0.5307 / 0.5696 / 0.6001, and each fails. The stores' ACV
  log-spread is 0.3499 (se 0.0007) against 0.35. Weeks dropped at random at 3.3% move the reading by -0.0002.
- **The figure is not where the question guessed.** One world, seed 0, had read 0.006 low. Over 30 the estimator reads slightly high.
- **It supersedes 0.0052 (2026-12-16),** taken on invented worlds. U9's and U13's door passes used that figure; neither unit reopens. The
  same seeds build the same worlds, so a pass here corrects the ruler and is not fresh evidence.
- **Do not** skip rerunning `-f tier=bias` after a rebuild that changes store sales, doors or assortment, before that run is judged.
- Ruling: owner queue, 20261219-2115-U10-door-sigma-gate.

### 2026-12-19 — The blended recovery check comes off the red list (ruled by the reviewer, for owner review)
- **It passed at 30 seeds, narrowly:** 31.95% in 31.81 to 33.79% (run 50563567944). Both faults listed under U10 are built: ship notices fail
  at A5.19's rate and distributors draw proof of delivery. From now on it must pass; the list and its ceiling are empty.
- **This ends the owner's 2026-12-18 listing early.** That entry stands as written.
- **U11 keeps its debt:** the deduction amounts, validity in the outcome, and the 51% and 57% brought to the owner.
- **If it fails later, do not** relist it or tune a rate, an amount or the pass mark. Measure the cause. U10 fixes what U10 moved. If the old
  amounts are the cause and U11 is not built, it goes back as a question: only the owner can relist it.
- Ruling: owner queue, 20261219-2116-U10-blended-recovery-off-the-red-list.

### 2026-12-19 — Store sales on the signed rows: every chain at its own pace, every size at its own units (owner)
- **Rule (owner, spec DECISIONS #u10-store-sales, #u10-regional-doors; spec 0f07f47).** Scan data sells A7.03's pace chain by
  chain, in 12 oz sauce units put back into each size's real units. A1.04 is each size at its own shelf; A7.32 is by chain and
  size; Regional has 198 / 213 / 234 doors. That Regional sells at about twice the average pace is the owner's premise.
- **The seeder reads group 10's `banner_velocity`;** its own copy is gone. The tests keep derivations of their own: A1.04 is added
  up banner by banner (`tests/scan_revenue.py`) and A7.32 is integrated on another grid (`tests/door_math.py`). Both agree
  with the signed rows.
- **The three a104_scan_revenue gates leave the red list,** so from now on they must pass.
- **Seed 0's baseline is `world_hashes_u10.json`;** 19 tables move and `U10_MOVED` names each.
- **The late-invoice plant is set from the ledger's worst day, not the platform's.** The longest held co-pack invoice is now a day
  short of that worst, so the old plant, one day later, broke no bound. The bound is unchanged.
- **WEEK_BIAS is recalibrated on GitHub** (`-f tier=bias`): thirty worlds' demand, no truth read, the result printed and nothing
  uploaded. It replaces the run over saved worlds, which GitHub does not keep. **Result on the
  store-sales worlds: -0.0014** (0.29858, se 0.00011 over worlds; run 50561740863), the figure U13's worlds gave. Registered before
  the close run. Corrected, a generator at 0.298 reads 0.2983 and one at 0.302 reads 0.3013.
- **Do not** give the seeder its own pace arithmetic again, or cite Regional's pace as data.

### 2026-12-19 — Six and thirty seeds run on GitHub, seed 0 here on native PostgreSQL 17; truth-derived values stay on the runner (owner)
- **Rule (owner).** Every multi-seed run is `seed-runs.yml`, started by hand: mid 6 seeds, close 30. This PC builds seed 0
  only; `seed_runs.py` refuses more. The harness database here is native PostgreSQL 17, production's major version
  (`tests/local_db.py`), never on port 5432. Docker's harness services are gone:
  six seeds on PostgreSQL 17 (GitHub) and seeds 0, 2 and 3 natively here gave every table hash (76 a seed) and every
  acceptance outcome of the Docker close run of 2026-12-19, less the three PC-only tests.
- **The repository is public, so a run's logs and files are.** What keeps truth in, with the test of each in
  `tests/test_ci_seeds.py`: (1) cross-seed truth means are computed in one job, which writes one boolean a gate; (2) every
  published statistic is read as `cinderhaven_reader`, which the database refuses on truth; (3) a lane's file is built
  from named, typed fields and anything else stops it; (4) the truth job searches the lanes' files for its real values;
  (5) failures print file, line and exception type, never the message; (6) three files are uploaded by exact name, and no
  world dump or cache. So world dumps are not kept: a seed is rebuilt instead.
- **The four demand spreads are truth-side now.** They leave out the weeks truth.outage_episodes names, so their values are
  truth-derived (DECISIONS 2026-11-09). They were published as ordinary statistics until today.
- **Three acceptance tests run on this PC only** (`seed_runs.PC_ONLY`): two run a private repository's code, one searches
  this PC's own files. The GitHub record names them. Test A's verdict is proven not to move with the seed.
- **Proof (run 50517417799, 2026-12-19).** Thirty seeds gave the verdict of the local close run (record 20261219T022814Z): 2,280
  of 2,280 table hashes, every acceptance outcome but the three PC-only tests, and the same cross-seed mean for every
  published gate. 25 min 42 s against 5 h 26 min.
- **Minutes, each job rounded up.** 25 for six seeds (11.5 min of waiting), 104 for thirty. Forty mid-unit checks and eight close
  runs a month are 1,832 minutes: $0 here, and $11 at the private-repository price of $0.006.
- **Cost.** Standard runners are free for public repositories. The organization's Actions budget stays at $0 with a hard
  stop and alerts, which is stricter than the owner's $25 cap.
- **Do not** add an upload, a `services:` database (its log is printed), an Actions cache or a secret to `seed-runs.yml`, or
  print a caught message in `tests/ci_seeds.py`. **Supersedes** 2026-12-17's two lanes on this machine.

### 2026-12-19 — Draw gates read each world with its own trends; week sigma less its own bias (ruled by the reviewer, for owner review)
- **Fault.** The four sigma estimators divide out each product's trend, drawn from the run seed. A lane never set it, so
  U9's and U13's close runs read seeds 1 to 29 with seed 0's trends. Each seed now runs in a process holding its own seed.
- **The close records, corrected.** U13's 30 saved worlds, restored by hash and read both ways. Week (A11.28): passed on
  two errors offsetting, and passes corrected. Door, account and catalogue: pass both ways. The figures are
  truth-derived (the spreads leave out planted outage weeks), so they stay on this PC, in output/week_bias_worlds.json.
  U9's worlds were not kept, so its record is marked mismeasured, not restated. Neither unit reopens.
- **WEEK_BIAS is measured with no truth read** (second ruling, owner queue 20261219-1230). The first measurement took its
  weeks from truth, so its figure is truth-derived and is nowhere in this repository. Written before the run: the same 30
  saved worlds, 210 redraws at 0.30 (seven a world), base seed, centre and estimator, with every week left in, read as
  cinderhaven_reader. One run; the figure is registered as it comes, whatever it makes of the gate. It comes off the
  reported figure only. **Result: -0.0014** (0.29857, se 0.00013 over worlds). U13's 30 worlds judged again with it, on
  this PC: the week gate passes.
- **It supersedes 0.29925 (2026-12-16).** That check drew invented worlds: six made-up chains, a smooth 30% season, no trends.
- **Made after the result was seen.** Both calibrations followed U13's result. The second was run because of where the first
  took its weeks from, not because of a verdict, and is taken as it came. U10's next run is the first independent test.
- **Do not** calibrate on an invented world, or skip rerunning tests/week_bias.py on the worlds the store-sales fix builds,
  before that run is judged. Ruling: owner queue, 20261219-0105-U10-week-sigma-gate.

### 2026-12-17 — Seed runs restore cached worlds; the determinism repeat always rebuilds (session call, for owner review)
- **Why:** Owner, 2026-12-17: make seed runs cheaper with no check dropped. A seed's world is a function of its run
  seed and the committed world inputs, so a dump keyed on them restores the same world; each restore proves itself
  (dump SHA-256, every table's row count, sql/world_hashes.sql). The repeat is a fresh build so the determinism
  verdict still compares two real builds. Rejected: Postgres template databases (2 GB each uncompressed, and a lane
  cannot read another server's template); restoring without the proof.
- **Scope:** tests/seed_runs.py, tests/world_cache.py; WORLD_INPUTS excludes tests, measures and gates.
- **Do not:** serve the repeat from the cache; add a file the build reads without adding it to WORLD_INPUTS.

### 2026-12-17 — An acceptance test is seed-independent only if it passed with and without a database (session call, for owner review)
- **Why:** A test that reads the world cannot pass where there is none; one whose module reads the run seed, or that
  is expected-red, stays per seed. Listed tests run at seed 0 only, and there with no database reachable, so one that
  starts reading the world fails instead of passing on it. 422 of 515 at e40218b.
- **Scope:** tests/acceptance/seed_independent.json, tests/classify_seed_dependence.py; a new test is seed-dependent
  until the classifier is rerun.
- **Do not:** hand-add a test to the list.

### 2026-12-17 — Seed runs use two lanes on this machine; 3 and 4 do not fit in memory (session call, for owner review)
- **Superseded 2026-12-19:** this PC builds seed 0 only.
- **Why:** Measured on 16 GB (Docker capped at 7.7 GB, which it fills and keeps): 4 lanes fell to 0.47 GB free after
  4 minutes and 3 lanes to 0.65 GB after 95 s, and the memory guard stopped both, so neither has a time. The 3-lane
  try followed the 4-lane one with Docker still holding its memory. Two lanes completed three 6-seed runs.
- **Scope:** `--lanes` on this machine; 3 and 4 stay available for one with more memory.
- **Do not:** run 3 or 4 lanes here.

### 2026-12-17 — Harness databases run without durability (session call, for owner review)
- **Why:** They are rebuilt from nothing at every seed; fsync, full page writes and commit waits buy nothing there.
  Seed 0 rebuild 288 s -> 225 s, world identical. Scan data loads bare then gets its constraints (513 s -> 26 s of
  server time), world identical.
- **Scope:** tests/local_db.py's TUNING (docker-compose.yml's harness services until 2026-12-19); a test fails if the
  `postgres` service gets the tuning.
- **Do not:** apply these settings to anything that holds data not rebuilt each run.

### 2026-07-02 — Stop guessing at cinderhaven-db's flypgadmin credential; rebuild or escalate instead
- **Why:** Two independent, researched theories for how the `pg`
  health-check role (`flypgadmin`) gets its password set on boot
  (`OPERATOR_PASSWORD` reconcile, then `SU_PASSWORD` reconcile) both
  failed on the real machine. The mechanism postgres-flex actually uses
  here isn't understood, and further SQL/secrets experiments on a
  production DB with live app traffic aren't worth the risk for a
  monitoring-only check. See FAILURES.md 2026-07-02 entry.
- **Scope:** cinderhaven-db (Fly.io Postgres) `pg` health check
  specifically. Does not apply to the app-facing `postgres` role, which
  is confirmed fine.
- **Do not:** Attempt a third credential-alignment theory via
  `ALTER ROLE` or `flyctl secrets set` on this machine. Next step is
  either rebuilding cinderhaven-db fresh from the platform seed pipeline
  (consistent credentials from birth) or a Fly support ticket.

---

## Architecture & Pipeline

### ~~2026-05-12 — Keep stack unlocked until /clarify completes~~
- ~~**Why:** Brief proposes Postgres + dbt + Dagster but user wants to
  confirm tooling through research, not assumption.~~
- ~~**Scope:** Global~~
- ~~**Do not:** Commit to specific tools in scaffolding or early code.~~
- **Superseded by:** Stack confirmed during /clarify (2026-05-12).

### 2026-05-12 — Portfolio impressiveness wins over pragmatism when they conflict
- **Why:** The platform's primary job is to impress technical reviewers.
  When a tool (e.g., Dagster) adds work but adds portfolio signal, include
  it. When a shortcut saves time but looks like a shortcut, don't take it.
- **Scope:** Global — applies to every build vs. skip decision.
- **Do not:** Cut a visible component to save time unless it genuinely
  doesn't add reviewer signal.

### 2026-05-12 — Hosted artifacts are the showpiece, not clone-and-run
- **Why:** Technical reviewers browse repos, read docs, and scan diagrams.
  Almost none clone and run a data platform locally. dbt docs on GitHub
  Pages and Dagster screenshots prove the platform is real without requiring
  Docker or cross-platform setup.
- **Scope:** Global — deployment and documentation strategy.
- **Do not:** Spend time on Dockerfiles or cross-platform testing for v1.

---

## Data & Schema

### 2026-06-12 — Preserve main-rng draw sequences with dummy draws; new randomness on isolated sub-streams
- **Why:** The seeders consume one sequential rng per pipeline, so any
  added/removed draw shifts every downstream table. Group B proved the
  pattern: keep every legacy draw in place (dummy-draw where the value is
  superseded — the idiom generate_chargebacks already used) and put all new
  randomness on dedicated Random(FULFILLMENT_SEED+k) instances (400 fill /
  401 receipts / 402 timing / 410 distributor fill). Result: 35/41 tables
  byte-identical through a major shipment rewrite, every money table intact.
- **Scope:** All seeder changes, Groups C–E especially. Allocate a fresh
  sub-stream per concern; never let two concerns share one.
- **Do not:** Remove a "dummy" draw because it looks unused — it is load-
  bearing for stream position. Do not draw from the main rng in new code.

### 2026-06-12 — Calibrate generation constants from measured generated data, not theory
- **Why:** The theoretical constrained-order loss (0.46) and an
  uncompensated Q4 dip undershot every fill target ~1pt annually. Measuring
  realized loss (0.467/0.474) and Q4 unit share (23%) from an actual run,
  then folding the measurements in, landed all nine partners within ±0.64pt
  in one iteration. Same pattern for the data_defect eligibility share (46%).
- **Scope:** Any seeder constant that backs a target band (Groups C–E:
  chargeback rates, evidence mixes, residual sizing).
- **Do not:** Tune by guess-and-rerun. Measure the mechanism, derive the
  constant, document the measurement in the verification record.

### 2026-06-12 — §2.1 fill targets are annual figures
- **Why:** Q4 carries ~23% of annual units, so a base rate equal to target
  with a Q4 dip below it lands the annual blend under target. The base rate
  carries +0.23 × Q4_FILL_DIP so the annual figure is the target and the
  Q4 dip stays visible per retailer (the design's seasonal story).
- **Scope:** Fill verification in Groups B–F and the Phase 4 canonical
  derivations — "fill rate" with no qualifier means the annual unit rate.
- **Do not:** Re-baseline targets as non-Q4 steady-state rates without a
  design-doc amendment and Shawn's approval.

### ~~2026-05-12 — Scale Fly.io machine temporarily for bulk ingestion, then scale back~~
- ~~**Why:** The shared-cpu-1x (256MB) Fly.io Postgres machine crashes under
  bulk COPY loads — specifically scan_data (1.1M rows). Scaling to 1GB for
  the load and back to 256MB after is cheaper and faster than engineering
  around the memory limit with micro-batches or alternative upload paths.~~
- ~~**Scope:** Ingestion — applies any time a full reload is needed.~~
- ~~**Do not:** Leave the machine at 1GB permanently. Scale up, load, scale
  down. The steady-state workload (dbt transforms, queries) fits in 256MB.~~
- **Superseded by:** 2026-06-14 volume extension (below).

### 2026-06-14 — Fly.io volume permanently extended to 3GB
- **Why:** The causal fulfillment model (2.4M rows, 41 tables) plus dbt
  mart materializations requires ~1GB of Postgres storage. The original 1GB
  volume hit 99% utilization after seeding, leaving no room for WAL files or
  CREATE TABLE AS operations — Postgres crashed and couldn't restart. 3GB
  gives comfortable headroom (currently 33% utilized).
- **Scope:** Fly.io cinderhaven-db app, vol_vjyeldw37mqxegpv.
- **Do not:** Shrink back to 1GB. The dataset is permanently larger now.
  Machine memory (2GB) is adequate — the bottleneck was disk, not RAM.

### 2026-05-12 — Use Postgres COPY with chunked reconnection for ingestion
- **Why:** Row-by-row INSERT (via execute_batch) was too slow and connection-
  heavy over the Fly.io proxy tunnel. COPY is 10-50x faster for bulk loading.
  Reconnecting between 25k-row chunks prevents any single transaction from
  overwhelming the server. Script supports --resume to skip already-loaded
  tables after partial failures.
- **Scope:** scripts/ingest_sqlite_to_postgres.py
- **Do not:** Switch back to execute_batch. If chunk size needs tuning,
  adjust CHUNK_ROWS, don't change the COPY approach.

### 2026-05-12 — dbt layer structure: staging (views) → intermediate (views) → marts (tables)
- **Why:** Views for staging and intermediate keep storage minimal on the
  256MB Fly.io instance — only mart tables materialize. This is standard
  dbt practice: views rebuild instantly, tables persist for query performance.
  Custom schemas (public_staging, public_intermediate, public_marts) keep
  the namespace clean for docs and lineage.
- **Scope:** cinderhaven/dbt_project.yml materialization config.
- **Do not:** Materialize staging as tables unless query performance requires
  it (unlikely at this data volume).

### 2026-05-12 — fct_orders unifies B2B and DTC into a single fact table
- **Why:** Downstream consumers (Contract-to-Cash, revenue analysis) need
  a single order grain regardless of channel. The B2B path (orders +
  order_lines) and DTC path (shopify_orders + shopify_order_lines) share
  the same shape: line_id, order_id, sku, quantity, unit_price, line_total.
  A channel column distinguishes them. This avoids duplicating every
  downstream query.
- **Scope:** cinderhaven/models/marts/fct_orders.sql
- **Do not:** Split into fct_b2b_orders and fct_dtc_orders unless a
  consumer genuinely needs different grains.

### 2026-05-12 — Shopify DTC as two normalized tables, not a flat Shopify CSV export
- **Why:** Shopify exports are a single flat CSV with denormalized line items.
  We split into shopify_orders (10k headers) and shopify_order_lines (19k lines)
  to match the existing orders/order_lines pattern. This makes the dbt staging
  layer consistent — same header/line shape for both B2B and DTC channels.
- **Scope:** Data generation + raw schema (shopify_orders, shopify_order_lines).
- **Do not:** Flatten into a single wide table. The normalized shape is
  intentional for downstream joins and the order-to-cash mart.

### 2026-05-12 — cinderhaven-data repo is bootstrap source; platform becomes permanent home
- **Why:** The platform should be the single source of truth. cinderhaven-data
  (SQLite + generation scripts) bootstraps the initial load. Once the platform
  is live, cinderhaven-data goes dormant. Existing consumer projects stay on
  SQLite submodules for now — migration is future work, not v1.
- **Scope:** Data lifecycle — ingestion strategy, consumer migration plan.
- **Do not:** Build ongoing sync between SQLite and Postgres. One-time
  ingestion (or scripted re-ingestion), not continuous replication.

### 2026-06-03 — Consumer projects read marts only; staging/intermediate are internal to dbt
- **Why:** Staging and intermediate models are implementation details of the dbt project — they can be renamed, restructured, or removed without notice. The mart layer (dim_*/fct_*) is the contracted API surface. Reading below it couples consumers to dbt internals. Confirmed during the Product Data Health Audit refactor: switching from raw.* to marts.* produced identical analytical output with fewer transforms in the consumer.
- **Scope:** All projects that read from the Cinderhaven Data Platform. Applies to new consumers and refactors of existing ones.
- **Do not:** Read from raw.*, public_staging.stg_*, or public_intermediate.int_* in consumer code. If a consumer needs data that only exists at staging/intermediate, the fix is to promote it to a mart model in the platform — not to reach into the internals.

---

### 2026-11-09 — Truth exemptions: four file lists, and the aggregates allowed out of truth
- **Decision:** Two kinds of exemption from the truth quarantine, pinned
  separately. Adding to either needs an entry here, not a test edit.
- **Kind 1, code that names truth (file paths, never directories):**
  - AST gate (`tests/test_truth_gate.py` `AST_EXEMPT`): empty. Every
    writer lives in `generation/`, outside every scan root.
  - Text scan (`TEXT_SCAN_EXEMPT`): `sql/truth_schema.sql` and
    `sql/truth_roles.sql`, whose job is to name the tables, plus
    `cinderhaven/models/counterfactual/mart_counterfactual.sql`.
  - dbt lineage walk and compiled-SQL scan
    (`quarantine/dbt_lineage.py` `DBT_EXEMPT`):
    `cinderhaven/models/counterfactual/mart_counterfactual.sql`, named now,
    built in Phase 4 (N38) in its own schema under a narrower grant than
    `public_marts`. Data flows one way, and only this mart may cross.
  - Import ban (`tests/test_import_ban.py` `IMPORT_BAN_EXEMPT`): empty; U5
    adds its two registry readers by path, each with its own entry.
- **Kind 2, aggregates allowed out of truth (an aggregate of truth is
  truth; nothing else leaves):**
  - the populated yes/no that `public.truth_populated()` returns;
  - `mart_counterfactual`, under its own grant (Phase 4);
  - the scoring harness spec 04 places in the platform, when one is built:
    outside every root, or in list 1 by an entry here;
  - Lift Math's `ACCURACY_VIEW`, a consumer-side file with no platform
    counterpart.
- **Why:** Plan U4 (spec repo). The Lift Math pattern: an exemption costs a
  visible line and a decision, never a quiet edit. A list of files and a
  list of permitted aggregates are not one set, so they are pinned apart.
- **Scope:** `quarantine/`, `tests/test_truth_gate.py`,
  `tests/test_import_ban.py`, `tests/test_dbt_lineage.py`.
- **Do not:** exempt a directory; exempt a file to get past prose that names
  a truth table (reword it); build the needle by concatenation to get past
  the gate.

### 2026-11-15 — Import-ban exemption 1 of 2: `scripts/vendor_realism.py`; the spec gate travels in the bundle
- **Decision:** `scripts/vendor_realism.py` enters the import ban's list 4
  (`IMPORT_BAN_EXEMPT`) by path. It writes `vendor/realism/` and reads its
  MANIFEST to name what a re-vendor moved; it imports no seeder and reads no
  truth. The bundle also carries the spec gate, `scripts/check_anchors.py`, as
  `vendor/realism/check_anchors.py`, hashed in the MANIFEST like the registry.
- **Why:** Plan U5 (spec repo). The script's whole job is the bundle, so it
  cannot sit outside the ban's reach any other way; an explicit file is the
  form the U4 doctrine allows. The spec gate travels because U5's first-order
  arm must compute a row's fingerprint by the spec gate's rule
  (`figure_fingerprint`), "never a copy that can drift"; a byte-identical copy
  at the vendored commit, hashed, cannot drift, and the seeder-prints arm reads
  a row's printed figures through the same module. The plan listed the
  registry, enums and MANIFEST only; this adds one file to that list.
- **Scope:** `scripts/vendor_realism.py`, `vendor/realism/`,
  `tests/test_import_ban.py`, `.gitattributes` (the bundle is stored byte for
  byte; `-text`).
- **Do not:** edit any file under `vendor/realism/`; re-vendor instead, from a
  clean spec checkout whose gate is CLEAN.

### 2026-11-15 — Import-ban exemption 2 of 2: `scripts/check_anchor_coverage.py`; the key table's calls
- **Decision:** `scripts/check_anchor_coverage.py`, the coverage gate
  `generation/seed_all.py` runs first, enters list 4 by path. It reads the
  bundle and the seeders' source, never their runtime values, and never
  truth. The key table, `seed_config.COVERAGE_KEYS`, lists all 116 numeric
  module constants: 15 exempt (random seeds, the run seed's stride, two COPY
  chunk sizes, an exit code), 1 keyed (`EVIDENCE_OUTCOME_WEIGHTS` to A4.07,
  which prints it "from code"), 100 owed (U9 22, U10 23, U11 29, U13 15,
  U15 11). Constants typed as a call or as arithmetic on a name
  (`date(...)`, `0.23 * Q4_FILL_DIP`) are outside the scope, by the spec
  gate's own reading.
- **Session calls, for the owner's review (fork policy):**
  - Owed units follow each unit's Modify lines in the plan; where none names
    a constant, the unit whose scope covers it (disputes and evidence to
    U13's filing capacity; chargeback and deduction assessment to U11's
    A6.22; seeder fill, transit and builds to U10).
  - copack's three fixture constants (`_COPACK_LINE_RULES`,
    `COPACK_PRODUCTION_SCHEDULE`, `COPACK_SKU_INVENTORY`, ported in U2) are
    owed to U15 (runs from U16's daily ledger). No unit names them; they are
    figures (units per run, stock), so exempt would hide them.
  - Only one constant is keyed. Single numbers match dozens of rows by
    coincidence (a 30 or a 0.9 is printed somewhere), so a key is written
    only where the row governs the constant and prints it.
- **Pre-window value (owner, 2026-11-15; U18 partition row 1481).** Not a
  blanket y1 rule, three cases in order: (1) a row that registers a start
  value (A1.01's $25M, A9.13's opening draw): that governs; (2) a row
  constant across y1-y3: that constant; (3) a row that trends with no start
  value: `seed_config.value_in_effect` raises `PreWindowUnruled` naming the
  row and the reader, and the owner rules it at that first read. A key
  table `start` must be a value its row prints (seeder-prints arm). No keyed
  constant is dated today, so nothing reaches case 3 on the platform.
  Group 11's case-3 reads are listed in spec DECISIONS#pre-window-value.
- **Reviewed (owner, 2026-11-15):** the session calls above and vendoring the
  spec gate are accepted.
- **Scope:** `scripts/check_anchor_coverage.py`, `generation/seed_config.py`
  (`COVERAGE_KEYS`, `value_in_effect`), `generation/seed_all.py` (step 0),
  `tests/test_anchor_coverage.py`, `tests/test_import_ban.py`.
- **Do not:** add a key because a value happens to appear in a row; key a
  constant to the row that governs it, or owe it.

### 2026-11-15 — U8: the origin-R7 write targets get schema; five owner rulings at U8's start
- **Decision:** `sql/raw_schema.sql` gains the six write targets plan U8 names
  (N22, N35, N37, G4, N17, N11), `banner_type` on every account table, and
  N8's chargeback keys. Schema only: every new table is empty until U13, U10
  and U11 write it.
- **Owner rulings (2026-11-15; U18 partition rows routed to U8):**
  1. *07:170:* N35's year-3 flag is A3.12's monitor output, the monitor
     extended to a y3 DTC-vs-MAP check. Each `raw.map_violations` row links to
     its monitor reading and to the DTC order.
  2. *06:162 against 03:172:* freight, labour allocation, inventory write-off
     and lost sales reconcile on the ledger alone. N18, N23's labour tables
     and N27 stay in Phase 4. Unlike Amazon's fees and slotting, the P&L
     already charges these costs, so no canonical figure is short.
  3. *`banner_type`:* a seventh value, `independent`, for the small accounts;
     marketplace accounts carry `marketplace`. The column goes on the
     marketplace-account table and on each N37 account.
  4. *A6.23's remaining background streams* (N14's documents, N17's invoices
     beyond the disasters', G4's fulfilment, claim and fraud tables, the
     `dtc_customer` base) are out of the window. A6.23's stream list and
     A6.04's rate pairs are restated to what the window generates (spec side).
  5. *A11.04's account count and order frequency* stay owed to U13.
  Already ruled: A11.02's Buy Box share, 95% outside disaster 1 and 0% in the
  undercut weeks (spec DECISIONS#u18-rulings, 2026-10-20).
- **Session calls, for the owner's review (fork policy):**
  - *Value spelling.* The six banner types are stored as the 2026-09-02
    ruling prints them (`national retailer`, `regional retailer`, `club
    retailer`, `natural retailer`, `distributor`, `marketplace`), lower case
    with a space, because the column is rendered text. Each table's CHECK
    admits only its own values: retailers the four retailer types,
    distributors `distributor`, marketplace accounts `marketplace`, N37
    accounts `independent`.
  - *Table names* follow the plan's staging names and the channel prefixes
    already in `raw`: `marketplace_accounts`, `amazon_orders`,
    `amazon_order_lines`, `amazon_fees`, `amazon_buy_box`,
    `amazon_3p_listings`, `marketplace_events`; `map_policy`,
    `map_price_monitor`, `map_violations`; `small_accounts`,
    `small_account_orders`, `_order_lines`, `_shipments`, `_shipment_lines`,
    `_receipt_lines`, `_remittances`; `shopify_subscriptions`,
    `shopify_subscription_cancellations`; `invoices`; `store_week_oos`.
  - *Pre-policy violations are rejected by a key, not a date.* A violation
    carries its MAP's `(sku, effective_date)` as a foreign key to
    `map_policy` and must fall on or after it. No window date is typed into
    the DDL; A3.12's year-3 date reaches it through the policy row.
  - *N37 gets shipment lines*, which the plan's list leaves out: receipt lines
    key to them in the retailer pattern, and 05's decomposition test sums
    shipped per order line, which needs SKU-grain shipments.
  - *N37 orders carry freight and handling amounts.* 07's week-14 invoice is
    priced at A3.17's landed band (unit + freight + handling); without them
    the cascade row has nowhere to land.
  - *N37's `cancelled_by` takes no CHECK.* 05 codes it `retailer` /
    `cinderhaven`, and whether the ordering party on a non-retailer order
    keeps the `retailer` code is 05's open question; U10 rules it.
  - *`dtc_customer_id` has no foreign key.* Ruling 4 keeps the
    `dtc_customer` base out of the window, so the converted account carries
    the Shopify customer key (U11 writes it) without a table to reference.
  - *Invoices are channel-neutral*, keyed to exactly one shipment (retailer,
    distributor or N37) by the exactly-one CHECK 05 uses on
    `po_revisions`: disaster 1's affected invoices are retailer invoices,
    disaster 2's are N37's.
  - *The N11 flag is SKU × store × week*, not store × week: the drained
    stores are out of one SKU, and a store-week flag derives from it.
  - *Marketplace event types* are A11.02's four: FBA lost and damaged
    reimbursement, customer return and refund, Buy Box loss, plus disaster
    2's channel-conflict complaint. Inventory fees are fee rows, not events.
  - *Empty write targets do not fail the run.* `seed_all.verify_counts`
    fails on any empty table, so `seed_all.AWAITING_WRITER` names each U8
    table and the unit that writes it. U13 writes the marketplace accounts,
    Amazon's orders, lines and fees, and every N37 table. U10 writes the
    subscriptions. U11 writes the cancellations, the Buy Box readings, the 3P
    listings, marketplace events, the three MAP tables, invoices and the OOS
    flag. MAP policy is not named in the plan's writer list, so it goes to
    U11, whose violations need it. Each writer removes its entries in the
    change that writes them.
  - *G4's tables carry the `shopify_` prefix* of the DTC pipeline they sit in.
    `subscription_id` on `raw.shopify_orders` is not carried into
    `stg_shopify_orders`, because the plan's file list does not name that
    model. Group 8's subscription/one-time count reads it when U10 fills it.
  - *The drop guard's reference stays at `934785e`* (deploy-costing.yml),
    because production still holds the pre-U8 tables. The harness test's
    reference is today's DDL, the one its world is built from, and empty write
    targets are not "populated". Once U12 rebuilds production on this DDL, the
    guard's column arm would refuse every U8 column unless U12 moves
    `RAW_REFERENCE_COMMIT` in the same change.
- **Scope:** `sql/raw_schema.sql`, `generation/seed_config.py`,
  `generation/seed_shared.py`, the staging, intermediate and mart models plan
  U8 names, `tests/test_r7_write_targets.py`.
- **Do not:** give the small-account tier a `raw.retailers` row, or add a
  vendor chargeback or shortage-claim table for Amazon (A11.01's 3P model).

### 2026-11-15 — `AWAITING_WRITER` only shrinks; the vendored bundle carries each unit's DONE status
- **Decision (owner, 2026-11-15):** `seed_all.AWAITING_WRITER` is an
  exceptions list, and exceptions here only shrink.
  `tests/test_awaiting_writer.py` freezes the list as U8 merged it (21
  tables) and fails in three cases:
  - a table is added to the list;
  - a table's writer changes;
  - in the DB tier, a listed table is still empty when its writer unit reads
    DONE.
- **Session call, for the owner's review:** the platform held no unit
  status, so `scripts/vendor_realism.py` now derives `unit_status.json` from
  the regen plan at the vendored commit. Each unit gets its status date and
  whether the status starts with DONE ("Done in substance" and "Code
  complete" do not count). Only that is vendored, never the plan's prose,
  because canonical-drift scans `vendor/`. A spec checkout without the plan
  is refused. Re-vendored at spec `6b5a663` (gate CLEAN; `anchors.yml`
  moved, for A6.04 and A6.23). The coverage gate is CLEAN.
- **Reviewed (owner, 2026-11-15):** the `unit_status.json` call is accepted.
  This re-vendor merged under the standing rule: a vendored copy of a merged
  spec commit is not a registry change (entry above).
- **Scope:** `generation/seed_all.py`, `scripts/vendor_realism.py`,
  `vendor/realism/`, `tests/test_awaiting_writer.py`,
  `tests/test_vendor_realism.py`.
- **Do not:** add a table to `AWAITING_WRITER` or widen the ceiling in the
  test. A new schema-first table needs its own owner ruling.

### 2026-11-15 — U15: the spec generators wired in; owner rulings at its start; session calls
- **Owner rulings at U15's start (2026-11-15; spec `DECISIONS#u15-rulings`,
  spec `42bbbff`):** 1449, Test A, was already ruled (trial 0 decides);
  1398, the mature hazard: the figure stands and the "inside 5–8%" text is
  corrected; 1448, A3.21's `pricing_error` rate, is routed to U10's start,
  carrying 14.62% of count at A10.17's means against A3.21's 2–4%.
- **The bundle:** `vendor/realism/` at spec `42bbbff` (gate CLEAN): the
  registry, its enums, the spec gate, the four generators and `outputs.json`
  from the gate's own `--export`. The MANIFEST adds the memo key as
  `memo_sha256` (the spec gate's cache key, recomputed by the loader from
  the vendored copies; named for what it is, a digest, after the gitleaks
  hook read a `*_key` field as an API key) and
  trial 0's digest. `scripts/vendor_realism.py` is the one procedure: it
  stages every file, runs the slow recompute on the staged bytes in a fresh
  process (groups 8 and 9 recomputed; 10 and 11 on the memo's factor; a
  fresh solve), and installs nothing unless it holds.
- **Session calls, for the owner's review (fork policy):**
  - *The memo key and trial digest live in the MANIFEST, not `outputs.json`.*
    The spec gate's `--export` writes `{commit, generators}` only; the
    vendor step adds both, computed by the loader's own functions.
  - *The seed-time replay calls `catalogue_draws(trials=1, replay=0)`, not
    group 11's `outputs()`.* `outputs()` recomputes every printed value;
    the replay alone takes 12 s and equals the exported `trial` exactly.
  - *The paid-date rule binds to the generator, not the plan's prose.* The
    plan says "the first AP run on or after its due date"; group 9's
    `_ap_run` pays at the run nearest the invoice's DPO day (A9.11,
    owner-signed 2026-10-21), which can fall before the due date. U18 Q8
    binds A10.07 exactly to the ledger, so `seed_costing.plan` calls
    `_ap_run` through the bundle.
  - *A part-held run on whole invoices.* At each run the platform pays its
    queue oldest first up to the ledger's paid share, (due − held) / due; the
    first invoice that does not fit waits whole, with every newer one. An
    invoice whose run falls after the schedule's last is paid at its run.
  - *Terms through the bundle:* co-packers read A9.11's co-packer terms (30;
    the value does not move); `COPACK_TERMS` leaves `COVERAGE_KEYS`.
    ~~The packaging supplier reads A9.11's glass terms (45).~~ Struck by the
    owner, 2026-11-15 ("a guess wearing a rule's clothes"): `PACKAGING_TERMS`
    stays typed and owed (rulings below).
  - *U4's ban names the four generators by bare module name.* A scan-root
    `import group11_compliance` passed it; the trial names which SKUs the
    world declines.
  - *The literal test ships with an owed list* (22 values and 10 series in
    today's seeders, owed to U9 and U10), only ever shrinking, keyed by file
    and value; a hit beyond it fails. Significant figures follow the plan:
    400, 1200 and 2000 have one or two, so A7.04's round door counts in
    `seed_config.py` are not caught as single values (they are not typed as
    a series in plan order either).
  - *Parity routes as data:* `tests/acceptance/parity_routes.json` routes
    all 651 keys (1 arm here, 142 owed arms pre-registered with class,
    assertion and writer, 177 to another suite, 331 read by no seeder). An
    owed arm whose writer the vendored plan marks DONE fails.
- **The four findings, RULED (owner, 2026-11-15, relayed verbatim through the
  U3 session):**
  1. *Hold the paid-date rule.* "The rule is right; the invoices underneath
     it are wrong, and U9 rebuilds them." It stays built and OFF
     (`seed_costing.PAID_DATES_FROM_LEDGER = False`): the AP scatter writes
     paid dates, and the baseline does not move. Its arm is red by design
     (strict xfail on the switch); a test fails once U9 is DONE with the
     switch still off. U9's Depends-on gains "turn on the paid-date rule; no
     invoice past the ledger's worst days" (spec plan).
  2. *The 142 owed arms are accepted on one condition:* a list that only
     shrinks, each tied to the unit that creates its columns, each becoming
     SQL when that unit lands. `OWED_CEILING` in the parity suite (U7 8,
     U9 86, U10 43, U13 5) is tested.
  3. *A10.07's exact ladder and the held co-packer's slipped runs* go in
     U9's Depends-on (spec plan).
  4. *The nine keys:* group 8's three DTC fee constants to U10; the two drift
     constants to U9; copack's three fixtures to U10, with an owner ruling at
     U10's start (derive the booked runs from the co-packed share and A5.29's
     run floor, or register them). `FREIGHT_TERMS`: A5.24 does not print
     freight terms, so it is a registry row owed, not "no unit".
     `PACKAGING_TERMS` likewise. Both are owed to U9 (the gate requires a
     window unit; U9 owns the supplier rows and the freight constants), the
     why naming the missing row. That routing is a session call.
  - On the fork calls: the `memo_sha256` rename and the paid-date rule
    (`_ap_run`, the generator's rule) stand.
- **Confirmed and corrected (2026-12-02):** the owner confirmed the four rulings directly on 2026-11-17, and the
  freight and packaging routing to U9. Finding 1's "about 48" leaves out A10.07's y3 figure, 79, and was never
  checked to be the same measure as the 164. Ruling 2's ceiling counts arms and does not pin them, so it does not
  meet the condition. Both are open (HANDOFF 2026-12-02).
- **The findings as raised** (kept for the record):
  - *The owed arms are pre-registered as assertions, not SQL.* Most read
    columns that do not exist yet (`raw.stores` has no banner or year;
    `raw.shopify_chargebacks` no network). SQL on columns the writer has not
    named would be a guess, so each writer writes its arm with the shape.
  - *A10.07's ladder and the held co-packer's slip need U9.* Invoice dollars
    equal the ledger's only on U9's COGS, and the held co-packer is A5.30's,
    which U9 builds; until then U15 writes paid dates only, no slipped run.
  - *On today's invoices the rule writes a y2 tail the ledger does not
    hold.* The platform's 294 copack invoices are lumpy (median $110K,
    largest $662K) and do not follow the ledger's daily purchases. Days past
    terms by invoice year, worst / mean: 10 / 2.0 (y1), 164 / 26.2 (y2),
    9 / 3.5 (y3). The ledger's own worst is about 48 in y2 (A10.07, the
    line's own cash), and its y1 holds barely show. Paying the invoice that
    crosses the line (or rounding it at half) still leaves 90 days in y2, so
    the rule is not the cause; the invoices are. The strict rule stays (it
    never pays past the ledger's line). Owner: ship U15's paid dates now, or
    hold the paid-date change until U9's invoices.
  - *Nine `COVERAGE_KEYS` stay owed to U15* with no U15 landing in the plan:
    group 8's three DTC fee constants (U10's `seed_dtc.py`), the two drift
    constants (U9's COGS), `FREIGHT_TERMS` (no row) and copack's three
    fixtures (no generator output carries per-SKU copack runs).
- **Scope:** `scripts/vendor_realism.py`, `vendor/realism/`,
  `generation/realism_bundle.py`, `generation/seed_costing.py`,
  `generation/seed_config.py` (`COVERAGE_KEYS`), `quarantine/truth_gate.py`,
  `tests/test_vendor_realism.py`, `tests/test_realism_bundle.py`,
  `tests/fixtures/bundle/`, `tests/acceptance/`.
- **Do not:** import a group module or read `vendor/realism/` outside
  `generation/realism_bundle.py`; solve the account factor at seed time;
  draw a paid date.

### 2026-11-30 — U12 writer logins: session calls, for the owner's review

- **Decision:** Each writer login has the same name as its schema. It owns the schema
  and every relation in it, and it joins `cinderhaven_reader` for its platform reads.
  The script never prints the password; it writes it into the repo's gitignored `.env`.
  The-question-engine gets no writer login (owner ruling below).
- **Why:**
  - Name: production's precedent is `retail_velocity_decision_tool` (login = schema).
  - Relation ownership: DWI's 16 relations are owned by `postgres`. DWI's loader drops
    and recreates its tables, and dbt replaces its views. Both need ownership; USAGE and
    CREATE on the schema alone would fail on the first run.
  - Reader membership: DWI reads `raw.product_master`. `cinderhaven_reader` already
    carries SELECT on `raw`, so no new grant is needed.
  - Password placement follows `rotate_and_place.py`. The server receives a SCRAM
    verifier only. The password goes where the code reads it, and the script stops if
    either the `.env` or the copy of the old one is not gitignored. DWI reads
    environment variables, and the Dagster CLI loads `.env` from the folder it starts
    in (checked in dagster 1.13.4's `_cli/utils.py`).
  - The-question-engine: `the_question_engine` has zero relations. Its writer,
    `materialize_q12.py`, sits on TQE's unmerged `u19a-writer-move`. The deployed q12
    runs `_SQL_ALL_SKUS` live and reads no q12 table (TQE HANDOFF).
- **Scope:** `scripts/create_writer_logins.{py,ps1}`, `tests/test_create_writer_logins.py`,
  DWI branch `u12-writer-login`.
- **Do not:** rotate an existing login with this script. It stops if the login exists.
- **Done (2026-11-30, read of production):** the owner typed `CREATE` at about 15:01
  in the terminal tab of session "Survey connection stale during backup"
  (`local_45e79386`), after backup `backup-prod-20261130-143722-491562.dump`. A read as
  `cinderhaven_ci_reader` (run 46515788206, branch `u12-roles-read`) shows:
  - `cinderhaven_demand_forecast`, `retail_velocity_decision_tool` and
    `dimension_weight_integrity`: `rolsuper` false, LOGIN, no CREATEDB or CREATEROLE,
    each a member of `cinderhaven_reader` only.
  - Each owns its own schema (`production_demand_forecast`,
    `retail_velocity_decision_tool`, `dimension_weight_integrity`). All 16 relations
    in `dimension_weight_integrity` are owned by `dimension_weight_integrity`.
  - `the_question_engine` no longer exists.
  - A second run of the script at about 16:15 stopped at its survey and changed
    nothing, because the login exists. No idempotent version is needed.

### 2026-11-30 — The-question-engine: no writer login; its empty schema is dropped (owner)

- **Decision:** The-question-engine gets no writer login. Its q12 materialize scripts
  are deleted on TQE branch `u12-retire-q12`. `create_writer_logins.py` drops the empty
  `the_question_engine` schema in the same transaction as DWI's login. TQE gets a
  reader login at U12, with the other consumers.
- **Why (owner):** A login exists so that something can write. Only a hand-run script
  wrote `the_question_engine`, and the live app ignores its output, because the deployed
  q12 runs its SQL against the platform's marts. A production login for that output
  would be a credential for dead weight. TQE still reads the warehouse live, so it
  needs a reader login.
- **How:** The plan prints the drop. The survey stops before the backup if the schema
  holds any relation. The drop has no CASCADE, so if anything else is in the schema it
  fails and the whole transaction rolls back. An absent schema is not an error. Tests:
  the drop, the non-empty stop and the absent case. Skipping the drop fails the main
  test.
- **Scope:** `scripts/create_writer_logins.py`, `tests/test_create_writer_logins.py`;
  TQE branch `u12-retire-q12`.
- **Do not:** give the-question-engine a writer login or recreate `the_question_engine`
  unless the deployed app reads a table there.

### 2026-11-30 — Rows reach truth only through `generation/truth_writer.py`, which refuses a foreign superuser

- **Decision:** `populate_truth()` is the one path for writing truth rows. Before any
  write, it refuses if a superuser role exists that the scoped ruling does not allow.
  On the shared production host only `postgres` and `flypgadmin` are allowed; off it,
  only the instance's bootstrap superuser (oid 10). A fast-tier scan fails if any
  other source file writes truth rows.
- **Why:** The owner ruled the check a hard condition on 2026-11-11, but it existed
  only in spec DECISIONS until this session looked (owner, 2026-11-30: "a condition
  that lives only in a document is the thing we keep getting bitten by"). The
  writers arrive with U9 and U11, so the single path must exist before they do.
- **Session calls, for the owner's review:**
  - The shared host is recognised by the `flypgadmin` role existing on the cluster.
    That is a property of the database, so a writer sees the same answer through a
    proxy or from inside the Fly machine.
  - NOLOGIN superuser roles count too, which is stricter than the ruling's "any
    login": a login that is a member of one can `SET ROLE` to it.
  - The scan covers tracked and untracked, non-ignored files outside `tests/`. It
    looks for INSERT, COPY, UPDATE and MERGE into `truth.`, `Identifier("truth")`,
    `schema="truth"` and dbt's `+schema: truth`.
- **Proof:** 9 tests pass. A planted write outside the module fails the scan, and
  turning the refusal off fails three refusal tests. Today the refusal names
  `cinderhaven_demand_forecast` and `retail_velocity_decision_tool` in production.
  **Superseded 2026-11-30** (run 46515788206, `foreign_superusers()` run dry as
  `cinderhaven_ci_reader`): both are now NOSUPERUSER, but the refusal still fires. It
  names `repmgr`, a LOGIN superuser on the shared host. The host's superusers are
  `flypgadmin`, `postgres` and `repmgr`. **Owner ruling, 2026-11-30:** `repmgr` is
  allowed by name. It is Fly's replication manager, which no consumer holds. The list is
  `postgres`, `flypgadmin`, `repmgr`. `check_consumer_credentials.py` fails any consumer
  whose credential names one of the three, and a test fails if its copy of the list
  differs. The dry check returned `none` in run 46518196057. Spec
  `DECISIONS#u4-custody-shape` (`8dd6cb4`).
- **Scope:** `generation/truth_writer.py`, `tests/test_truth_writer.py`; every U9 and
  U11 truth writer.
- **Do not:** write truth rows any other way, or add a name to the allowed set without
  an owner ruling.

## Orchestration

### 2026-05-13 — Dagster requires --working-directory pointing to orchestration/
- **Why:** `dagster dev -m cinderhaven_orchestration.definitions` resolves modules
  from the CWD. When launched from the repo root, Python can't find the
  `cinderhaven_orchestration` package because it lives under `orchestration/`.
  Adding `--working-directory orchestration` fixes the import. Without this,
  the Dagster webserver starts but the code location fails to load (empty
  asset graph, repeated "Error loading repository location" warnings).
- **Scope:** .claude/launch.json, any Dagster launch command.
- **Do not:** Move the orchestration package to the repo root or install it
  as a pip package just to avoid the flag. The explicit working directory
  keeps the project structure clean.

### 2026-05-13 — dbt manifest parsed at Dagster load time via DbtCliResource.cli(["parse"])
- **Why:** dagster-dbt needs the dbt manifest.json to build the asset graph.
  Parsing at module load time (in assets.py) ensures the manifest is always
  fresh — no stale artifact to maintain. The parse runs once when Dagster
  starts, not on every materialization. This is the dagster-dbt recommended
  pattern.
- **Scope:** orchestration/cinderhaven_orchestration/assets.py
- **Do not:** Check in a static manifest.json or use a pre-built manifest
  path. The parse-at-load pattern keeps the graph in sync with the dbt project.

---

## Dirty Dataset

### 2026-05-15 — SKU whitespace damage is the real cascade path, not UPC/GTIN

- **Why:** The plan's central narrative assumed corrupting UPC/GTIN would cascade
  into join failures downstream. In reality, all downstream tables (scan_data,
  order_lines, orders, deductions) join on `sku`, not `upc`/`gtin14`. UPC/GTIN
  damage only affects the product_master table itself. The fix: RC1 adds a
  `sku_whitespace` defect that introduces trailing/leading spaces on `sku` in
  scan_data and order_lines, creating real orphan records (22K+ at moderate).
- **Scope:** cinderhaven-data-dirty — RC1 cascade design.
- **Do not:** Assume UPC/GTIN corruption alone proves join damage in demos.
  Always demonstrate via SKU-based orphan queries.

### 2026-05-15 — Dirty dataset lives in a separate repo, fully isolated

- **Why:** The dirty generators have no shared code with the clean data repo or
  the platform repo. Separate repo keeps concerns clean: clean data stays
  pristine, platform stays focused on infrastructure, dirty data is a standalone
  tool. No submodules, no cross-imports. The only connection is the clean SQLite
  file path passed as `--input`.
- **Scope:** Repository structure — cinderhaven-data-dirty.
- **Do not:** Add degrader code to cinderhaven-data or cinderhaven-data-platform.

---

## CI & DevEx

### 2026-05-16 — CI validates project structure (dbt parse), not full build

- **Why:** A full `dbt build` in CI would require a live Postgres
  instance with loaded data — complex to provision in GitHub Actions
  and brittle. `dbt parse` validates all model references, Jinja
  compilation, and schema correctness without a database connection.
  This catches real errors (broken refs, invalid YAML, syntax issues)
  while staying fast and free.
- **Scope:** .github/workflows/ci.yml
- **Do not:** Add a Postgres service container unless a specific model
  bug requires integration testing in CI. The production `dbt build`
  runs against Fly.io Postgres locally.

### 2026-05-16 — Use shutil.which for dbt executable, not hardcoded path

- **Why:** The original `project.py` hardcoded a Windows App Store
  Python path. Any reviewer reading that file sees "built on one
  machine" instead of "production infrastructure." `shutil.which("dbt")`
  resolves the correct binary on any platform where dbt is installed.
- **Scope:** orchestration/cinderhaven_orchestration/project.py
- **Do not:** Add platform-detection logic or multiple fallback paths.
  If dbt isn't on PATH, the error from Dagster is clear enough.

### ~~2026-05-17 — mart_channel_contribution COGS must be channel-aware~~

- ~~**Why:** fct_orders unifies B2B and DTC into one table, but the
  quantity column has different semantics per channel. B2B quantity is
  cases (needs case_pack_qty × cogs_per_unit). DTC quantity is
  individual units from Shopify (needs cogs_per_unit only). A uniform
  formula either under-counts B2B COGS (3.4%) or inflates DTC (457%).
  The fix: `CASE WHEN channel = 'DTC' THEN quantity * cogs_per_unit
  ELSE quantity * case_pack_qty * cogs_per_unit END`.~~
- ~~**Scope:** cinderhaven/models/marts/mart_channel_contribution.sql —
  and any future mart that computes COGS from fct_orders × dim_products.~~
- ~~**Do not:** Apply case_pack_qty uniformly across channels. Any new
  COGS calculation must check channel first.~~
- **Superseded by:** 2026-09-28 — Order-line quantities are units in
  every channel (Reversed / Superseded, below). Retired 2026-09-28: the
  premise "B2B quantity is cases" is false for the current seeder.

### 2026-06-13 — Recovery metrics use two denominators; never pair 16% with 65%
- **Why:** 16% is recovery per all deduction dollars (exposure diagnostic).
  42% and 65% are both per disputed dollars (fix story — baseline vs strong-
  evidence ceiling). The old "16% → 65%" narrative paired figures with
  different denominators, implying a single rate moving from bad to good.
  Option C restatement (DECISIONS.md in causal repo) replaces the narrative
  with two separately denominated metrics and an explicit usage rule in
  CINDERHAVEN_CANONICAL.md §4.5 approved phrasings.
- **Scope:** Every downstream piece that cites deduction recovery — approved
  phrasings, case studies, website copy.
- **Do not:** Cite 65% without 42% as baseline. Never pair 16% with 65%
  (different denominators). The 16% stands alone as the exposure diagnostic.

### 2026-06-13 — Restate lifecycle target from 80–85¢ to 85–87¢; canonical figure 86¢
- **Why:** The 80–85¢ range was set before trade spend rates locked in
  seed_config.py (Walmart 12%, Costco 10%, Whole Foods 8%, Sprouts 9%,
  Kroger 10%, Regional 7%; distributors all 5%). Group E lifecycle
  waterfall shows trade spend dominates at 9.53% of gross; fulfillment
  costs (short_ship + late_delivery) flow through correctly at 0.52%.
  The 86¢ figure is the honest mechanical result. Previous 83¢ was a
  uniform-draw artifact — no causal decomposition backed it.
- **Scope:** CINDERHAVEN_CANONICAL.md lifecycle figure, any downstream
  consumer that references the lifecycle target.
- **Do not:** Adjust trade spend percentages to force the old target.
  The rates are calibrated to real CPG benchmarks; the target follows
  the data, not the other way around.

### 2026-11-15 — canonical-drift allows "$32.5M" in the vendored registry only (session call)

- **Why:** `fe3baf6` (U5) turned main's canonical-drift job red. `vendor/realism/anchors.yml`
  prints A1.02's y1 gross as $32.5M; the token collides with the retired pre-reseed
  scan-revenue form in `reference/canonical_values.json`. The bundle is hashed byte for
  byte (U5), so the platform cannot edit it. Fixed in `dfbd88f`.
- **Scope:** `.canonical-allowlist`, one line: `$32.5M @ vendor/realism/anchors.yml`.
- **Do not:** skip `vendor/realism/` whole, or allow a token across files; each further
  collision gets its own token-and-file line. Run `scripts/check_canonical_drift.py`
  before any merge that re-vendors the registry: CI's `ci.yml` does not run it.
- **Review:** fork-policy call, for the owner's after-the-fact review.

### 2026-11-15 — A re-vendor of a merged spec commit is not a registry change (owner)

- **Ruling (owner, 2026-11-15):** "registry values are never covered" (the merge rule, global
  CLAUDE.md) means changes to the spec's rows or signatures. A vendored copy of a spec commit
  already on spec main, verified by hash against its MANIFEST, is not a registry change and
  merges under the standing rule.
- **Why:** the copy changes nothing; the MANIFEST's sha256 proves it is the same registry.
- **Scope:** `vendor/realism/`, `scripts/vendor_realism.py`; the U5 merge (`fe3baf6`) and
  `u8-followups` (spec `6b5a663`).
- **Do not:** merge a re-vendor of a spec commit that is not on spec main, or one whose files
  do not hash to that commit; those still need the owner's word. A change to a spec row or
  signature is never covered.
- **Owner:** Shawn, ruled 2026-11-15.

### 2026-11-30 — U7's suite contract: the markers, and what a registry-owned literal is

- **Decision:** every module under `tests/acceptance/` carries `acceptance` by directory
  (`tests/conftest.py`). U4's three truth-quarantine modules carry it by module mark. A `world`
  marker takes one of `pre_injection`, `pre_corruption`, `final`, or collection fails. Suites that
  read the world also carry `db`, so CI's fast tier runs only the database-free ones.
  `make test-acceptance` selects the marker with `-rA`.
- **The literal lint reads comparison operands only.** The vendored registry publishes about 1,600
  figures, so most integers in fixture data match one by chance: on `test_generator_parity.py` a
  whole-file scan flagged 16 literals and none was a gate copy. A threshold lives in a comparison,
  so that is what the lint reads. These are structure, not figures:
  - integers below 10;
  - years 1900–2100;
  - powers of ten.
  A line marked `# contract: not a registry value -- <why>` is exempt, and the reason is required.
  The one exemption so far is U15's owed-arm total, 142.
- **The count lint:** `len(...)` compared with a typed number above zero fails. Empty and not-empty
  pass.
- **Truth:** only `test_r7_ledger.py` may name a `truth.` relation, and it is named by file.
- **Blocklist:** every entry is a 64-hex hash; the file must exist once `test_name_scan.py` does.
- **Do not:** widen the literal lint back to every literal, or let a count lint pass on `>=`.
  Exempt a real gate copy by reading it from `vendor/realism/`, never by comment.
- **Review:** autonomy-rule call (owner, 2026-11-30), for the owner's after-the-fact review.

### 2026-11-30 — The survivability check reads truth: it joins the truth-reading suites

- **The conflict:** the plan's U7 text says two things.
  - `tests/survivability_check.py` reads each breach's consequence "from `truth.consequence_chains`, never from
    `reason_code`".
  - It "names no `truth` table".
  Both cannot hold. The table was created after the second sentence was written (U18 Q3), for exactly this read.
- **Decision:** the check and its wrapper `tests/acceptance/test_survivability.py` join `TRUTH_READING` in
  `test_suite_contract.py`, by file. Like the ledger suite, both:
  - carry `PYTEST_DONT_REWRITE`;
  - print accounts, metrics and periods, never a truth row's content.
- **Durations:** A10.02 prints each line's duration in words, so the check maps each wording to a count of
  periods (`DURATIONS`). A wording the map lacks raises, so it is never read silently.
- **Do not:** add a truth reader by pattern, or let the check print a truth row's content.
- **Review:** autonomy-rule call, for the owner's after-the-fact review.

### 2026-11-30 — Survivability reads A10.02's lines from the bundle, and A10.10 classes the flagged set

- **Lines:** `survivability_check.lines()` reads group 10's printed table (`A1002_LINES_LABEL`, spec 0699488),
  never a copy. Re-vendored at spec 0699488.
- **A10.10's rule (spec DECISIONS#u7-start, 7(a)):** the metric set is still the flag. Each flagged row is classed:
  - `LINED`: nine rows whose metrics A10.02's table holds;
  - `AT_MEAN`: A5.19, and A4.01 read per account at the portfolio point, both generated at the mean;
  - any other flagged row blocks.
  A classed row that loses its flag fails as well, so the classes cannot drift from the registry.
- **A4.12 blocks today.** It registers no mean for open-dispute age, so the world check cannot pass until the
  registry gives it a mean or lines. That needs a registry change, which is the owner's call.
- **The world test** (`db`, `world("pre_corruption")`) is red by design. The series need U10's PO lifecycle
  tables, and the chains need U11's `truth.consequence_chains`. Every line with a drop fails "not yet measured";
  nothing skips.
- **Parity routes for the re-vendor's new keys:**
  - A10.02's lines: suite survivability, writer U7.
  - A5.12's scored in-full readings: suite survivability, writer U10, the rules the scored series is measured under.
  - A9.12's opening inventory: `unread`, like A9.13's pre-window balance. Owed arms only shrink, so U10's
    inventory seeder gives it an arm when it reads it.
- **Review:** autonomy-rule call, for the owner's after-the-fact review.

### 2026-11-30 — The price-invariant check: pure logic first, and how it reads 07's open notes

- **Shape:** `tests/price_invariants.py` checks one function per invariant in spec:07's table, invariant 11
  included, over in-memory SKU x account x week rows. `unledgered()` applies 07:60: a violation passes only with a
  ledger row. Planted cases in `tests/acceptance/test_price_invariants.py` prove each invariant fires.
- **Why pure first:** the shelf, MAP, DTC, Amazon and small-account prices land with U9-U11, and `raw` carries
  only wholesale `price_history` and promotions today. The world wiring comes with those writers. It will read
  `truth.injection_ledger`, so the module joins `TRUTH_READING` then, not before.
- **07:77 is not decided here.** An invariant-5 breach passes only when its ledger row is the registered exception
  (07:211; spec DECISIONS#u7-start item 16). Which orders the exception covers is the ledger's to say, and U10
  rules it.
- **07:75 (U9 rules it):** until then the check takes 07:60's reading, and an invariant-3 ceiling breach in any year
  needs a ledger row. A y3-only ruling narrows `ceiling_years`, and a planted case shows both readings.
- **Invariant 7** follows item 12: the cost side is exact to the cent, and `retail_gap()` reports the retail gap
  without asserting it.
- **Review:** autonomy-rule call, for the owner's after-the-fact review.

### 2026-11-30 — The R6 check compares the stored decomposition with the one the revisions rebuild

- **Why:** terms derived from the revisions satisfy 05's identity by algebra, so a check that derives them and
  then sums them can never fail. `tests/r6_reconciliation.py` therefore takes the warehouse's stored five terms
  per line (U10's attribution) and asserts three things: they satisfy the identity exactly, each is >= 0, and
  each equals the term the line's revisions and shipments rebuild. A term moved between initiators sums but still
  fails.
- **The rebuild** follows 05:152: own revisions in date order, whole-order rows fanned out to the lines still open
  that day, `cancel_order` to 0, `date_change` contributing 0, and the shipped quantity summed across every
  shipment.
- **A5.08's whole-order cut or increase (05:153, U10 rules it)** fails as undefined until ruled. No line
  reconciles by accident.
- **Draws** wait on U10's world, tested across seeds: the presence legs, the cancellation floors, A5.19's 855
  discrepancy, the late_cancel rate and the scored in-full gap.
- **Review:** autonomy-rule call, for the owner's after-the-fact review.

### 2026-11-30 — The R7 ledger check: price-integrity rows leave the scores; 17(a)'s band in one place

- **Shape:** `tests/r7_ledger_check.py` holds the pure checks, one each:
  - orphans;
  - R10's three columns on every injected_error row (u7-start 16(a), which supersedes the plan's "two deduction
    buckets only");
  - A6.07's undetected share, by count and by dollars, with censored rows leaving both sides (15(c));
  - A6.16's spread per dimension, as max over min cell rate on the world's exposure, with an unmeasured dimension
    failing;
  - A6.08's ratio, by dollars and by count;
  - A6.11's budget by year;
  - 06:162's reconciliation to the cent.
- **The helper joins `TRUTH_READING`,** since it is the ledger's checker. It prints ledger ids, never a row's
  content.
- **`seed_band()` is 17(a)'s band:** the centre from the registry, a width of 1.96 sd / sqrt(n) across the seeds,
  tested on the cross-seed mean. It lives here because R7 is its first user. Survivability and R6's draws reuse
  it when their world runs land.
- **Waits on U11's world:** the injections and consequence chains, and error-rate growth between A1.11's floor and
  the ceiling U11's search records.
- **Review:** autonomy-rule call, for the owner's after-the-fact review.

### 2026-12-03 — U9: oldest-stock-first costing, and the 30-seed result before it

- **Costing.** Production is planned from the units sold, so every sale is made. `fct_lot_shipments` holds every unit sold,
  by order line and lot. COGS is the bill of the lot each unit left from. Both stock tests pass on a rebuilt seed-0 world
  and are off the expected-red list. Calls made, for review: a web or distributor row carries no shipment or store; a
  held-back reorder makes the shortfall and no more, so a stockout week still ends at zero stock and no sale is lost.
- **30 seeds at `a954d80` (before this change).** 27 built; the void guard stopped 9, 18 and 29. The one wrong result was
  the units test, at 17 seeds. Cause not confirmed: likely its listed message counts 50 SKUs. The entry is gone now.
- **Not yet done:** this change at 30 seeds; the world baseline re-recorded.

### 2026-12-01 — The suites read the world: chains by platform id, and what each writer unit still owes

- **Why now:** plan U9 says the U7 suites "exist and fail", and the writer units make them pass without modifying
  them. So each suite's world reads are written in U7, against U8's DDL where it exists and spec:05's where U10
  owns it.
- **Chains key by id (owner, 2026-12-01; spec DECISIONS#u7-start):**
  - `truth.consequence_chains.account_id` is the platform's retailer or distributor id, or `costing.dim_suppliers`'
    id for a supplier.
  - `survivability_check` reads A10.02's word-to-id map from the bundle (`A1002_ACCOUNT_IDS`). Each id must resolve
    to exactly one account row whose name begins with the word: "Regional" is the Regional Group row. A fast test
    checks this against the seeders' rows, and the world run against `raw.retailers` and `raw.distributors`.
  - The supplier line is keyed once per supplier, and an empty supplier table fails.
- **A4.12 (owner, 2026-12-01)** now generates at the open-dispute age its row derives, 31.4 days. It moves to
  `AT_MEAN`, and no flagged row blocks.
- **What each world test reads, and what it names as owed.** Each owed input is a named failure, never a skip. The
  unit that designs it removes its entry in the same commit that gives the check the input.
  - **Survivability:** reads the chains, the account rows and the suppliers. The series stay U10's, so every line
    with a drop fails "not yet measured".
  - **R7:**
    - Reads `truth.injection_ledger`, where financial impact is `expected_cost`.
    - Asserts R10's columns on a non-empty ledger.
    - `OWED_BY_U11`: whom each error costs (A6.08), the error_type -> consequence table map (orphans, 06:162), and
      the exposure per cell (A6.16).
  - **R6:**
    - Names spec:05's columns.
    - A missing one fails by name before any read.
    - `OWED_BY_U10`: the stored five-term decomposition's model.
  - **Price invariants:**
    - Invariants 8 and 10 run on today's tables. `raw.invoices` is header-level, so 10 reads the order line's
      `unit_price` against `price_history` on the PO date.
    - `OWED`: the rest, by unit.
- **Carry-forward parity:** one parametrized world test per row of 03's register, each naming its writer unit and
  its parity assertion. The costing layer's structural parity runs on today's tables: every table in
  `sql/costing_schema.sql` is populated, and every catalogue SKU is costed. Every other row fails as owed until its
  writer lands the output and the check in one commit.
- **Truth leak (plan U7's one red-state scenario):** `tests/fixtures/truth_leak/planted_leak.py` fails a
  comparison over a truth value and a truth read whose driver error quotes the row. Run under `CI=true` with
  pytest's default traceback, no output line carries the value. A copy without `PYTEST_DONT_REWRITE` and `from None`
  leaks, so the check discriminates. The real truth reads (`read_ledger`, survivability's chain read) now re-raise
  by name, `from None`.
- **Seed gates over truth: the truth-side store (owner, 2026-12-01).** The finding: `seed_runs.Gate` refused a mean
  gate that reads truth, because the run record is egress, and 17(a)'s cross-seed band on A6.07's and A6.08's shares
  is exactly such a gate; judging in memory would break resume, since the progress file is egress too. The ruling:
  per-seed truth-derived measures go to a truth-side store on the harness host (`tests/truth_store.py`,
  `output/truth_side/`, gitignored), never printed, read and written only through a connection whose `current_user`
  is `cinderhaven_validator`. Cross-seed means and band tests are computed there. Only pass or fail leaves: the
  verdict carries no mean, no band, no seed count. The public progress file keeps hashes and booleans as before.
  `Gate.truth_side` marks such a gate; `run()` refuses one without a store. The truth-leak suite fails if the public
  progress file, the run record or the runner's output carries a planted truth-side value, and holds the same scan
  against the store to show it discriminates. A db-tier test holds the real `output/seed_runs/` files against the
  real store; it is red until a truth-side gate has run.
- **First database-tier run (2026-12-01).** `tests/harness.env` (test values only) copied into the worktree on the
  owner's word; the world rebuilt at seed 0 in the worktree's own instance. Result: 160 passed, 21 failed, 1 xfailed.
  Each of the 21 is an acceptance world test that is red by design and names what it awaits, with one exception that
  is a finding, below. A first run showed 114 failures: the session's one `db` connection was left in an aborted
  transaction by the first failing world read, and every later test failed on that. `tests/conftest.py` now rolls
  back after every test that uses `db`, so one failure stays one failure.
- **Finding: invariant 10 fails on today's world.** 44,939 of 189,039 retailer order lines bill the *previous*
  `raw.price_history` price, never an unrelated one, from 0 to 913 days after the new price took effect (median
  365). Invariant 8 is clean. Today's order generator applies price changes late or not at all for those lines.
  The suite is correctly red and now says so. ~~It is the order and price writer's to fix in the regen (U9/U10).~~
  Replaced by the owner's ruling of 2026-12-02, "Stale-price lines become the registered mechanism".
- **Review:** the chain keys, A4.12 and the truth-side store are owner rulings. The rest are autonomy-rule calls, for
  the owner's after-the-fact review.

### 2026-12-01 — Company character and canonical provenance, pre-registered

- **Company character (R9; no row in spec:03).** `tests/company_character.py` and its suite. The ladder is group 9's
  `GROSS` on `GROSS_PRE` from the vendored bundle; A1.02's rates are read off it. Checks that run today:
  - **The flat window, the regen's reason to exist.** Each of five channels must have revenue in every window year:
    retailer, distributor, small account, Amazon and own site. A year whose growth sits closer to flat than to the
    ladder's rate for that year fails. The threshold is the midpoint between flat and the ladder's rate, read off the
    ladder; no number is typed (autonomy-rule call: no tolerance is registered, and "near-flat" needed one).
  - **No derived figure as a constant.** The block holds none of `DISPUTE_FILING_RATE`, `WRITE_OFF_SHARE_OF_GROSS`
    or `NEW_SKUS_PER_YEAR`, read by AST from `generation/seed_config.py`. This is green now.

  On today's world all five channels are red. Retailer: +3.9% then -2.2%. Distributor: -1.4% then -1.2%. Own site:
  +1.0% then -4.8%. Amazon and small accounts: no revenue. Every other assertion in U13's list is a named entry in
  `OWED`, owed by U13, U15, U10 or U11. That includes the ladder's own tolerance on generated gross, which no row
  registers; U13 rules it with the curve.
- **Canonical provenance (for U12's relock step 4).** `tests/canonical_provenance.py` and its suite. It pre-registers
  the block's shape: `provenance: {figure: {anchors, citability, marking_rows}}`, a top-level key in
  `reference/canonical_values.yml`. Figures are `verify_canonical.documented()`'s keys. The three checks: every
  figure names anchors that exist in the vendored registry; every figure is `marked` or `clear`; and the marking
  rows equal U5's `not_for_citation()` over its anchors, so a pinned-only figure is clear.

  The planted cases run U5's real function on a synthetic registry. The real check is a strict xfail while the yml
  has no block, following the `PAID_DATES_FROM_LEDGER` precedent: CI stays green, and the check runs for real the
  moment the block lands. It also asserts U12 adds `provenance` to verify_canonical's `NOT_FIGURES`.
- **Review:** both are autonomy-rule calls, for the owner's after-the-fact review. The calls to review: the flat
  threshold, and the block's shape.

---

### 2026-12-02 — Stale-price lines become the registered mechanism (owner)

- **Owner, verbatim (relayed by the coordinating session):** "Stale-price lines (44,939 of 189,039): in U9/U10 these
  become the registered mechanism, not a bug fix — stale price on file after A3.22's increases, at the registered
  pricing-error rate, each line an injection-ledger row with its cause; price invariant fails any stale-price line
  without one. Add to U9's and U10's Depends-on."
- **Done:** invariant 10 keys each bad line by order and SKU. One ledger row cannot answer two lines, and a row with
  no cause answers none. The message says whether the price is a stale one. U7's pre-registered check got stricter;
  nothing was loosened. The plan's U9 and U10 carry the ruling.
- ~~**Not settled:** no row is *the* pricing-error rate, and the signed rows do not say whose file is stale. The open
  points and the spec entry are `spec:DECISIONS.md#stale-price-mechanism`. No value is chosen here.~~ Settled the same
  day: two mechanisms, next entry.
- ~~**U7 still waits on U19:** `tests/fixtures/name_scan/published_pages.yml` does not exist on any branch (name-scan),
  and price-point-architecture's Test A fix is not merged; its issue 1 is open (pre-registered gates).~~ Built here;
  next entry.

### 2026-12-02 — Two stale-price mechanisms; U7 builds U19's pieces itself (owner)

- **Two mechanisms (owner).** A stale price has two causes with opposite results, so each is its own ledger cause.
  - *The company's own file is stale* (`stale_price_own_file`): at A6.04's 2% system drift the brand bills the old
    price. It underbills. Lost revenue, one ledger row, no deduction. U9 writes it.
  - *The retailer's file is stale* (`stale_price_retailer_file`): after A3.22's increases the PO carries the old price,
    the invoice the new one, and the retailer short-pays the difference: a pricing_error deduction. U10 writes it, at
    the rate its start ruling sets (A3.21 against A4.05).
  - `tests/price_invariants.py` tells them apart by PO price, invoice price and deduction. A crossed pair fails.
  - *Conflict, for the owner's signature:* signed A10.17 says "PRICING_ERROR IS TIER CONFUSION ALONE".
- **U19's pieces (owner: "don't wait for someone else to deliver").** `published_pages.yml` is built from the deployed
  routes (`scripts/build_published_pages.py`). price-point-architecture's Test A fix is merged (its main 777c264).
- **Competitor names (owner): hashes only.** competitive-shelf-intelligence's 19 hashed names, plus
  price-point-architecture's scraped brands, all six already on that list. No name was typed or printed. Each entry is
  SHA-256 over a salt and the plain SHA-256, so both sources share one form.
- **Calls made here (autonomy rule, for review):**
  - Test A runs from its own detached checkout, `price-point-architecture-gate`, so another session cannot move it.
  - A `pages` test marker: tests that open live pages run by name only, never in CI's fast tier.
  - "Target" and "Sprouts" count as retailers only beside a retail word; Amazon counts as a retailer.
  - `sql/canonical_gather.sql` sums read the new channels (N37, N22). Production lacks those tables until U12, so
    `verify-production-figures.yml` reads each as empty through `scripts/gather_without.py`, which refuses any other
    table. U12 removes it.
  - Subscription orders are compared at the whole number nearest group 8's yearly count.
- **Costing finding, for the owner.** The owner's check 1 (goods billed = COGS + change in inventory at cost) does not
  close in today's world: all 50 SKUs are short, 439,141 units in all, and goods billed are $1.45M under COGS plus
  closing stock ($37.55M against $36.91M + $2.09M). Production runs follow the shelf-scan demand curve while COGS
  follows shipments. U9 regenerates costing; `test_costing_reconciliation.py` is red until it closes. The 2% band in
  `test_costing_integrity.sql` stays the seed gate until then, because an always-red line there would fail every seed.
- **The three weak spots, fixed before U7 closes (owner, 2026-12-02: "prove each can fail").**
  - *Parity.* Each of the eight keys has its own arm and its own test. Each figure moved 1% up and down fails its own arm
    and no other; a guard fails if two keys share a test. Calls made, for review: an Amazon order is one pack, so its
    fee outside the peak window is its pack's card fee; jars are whole, so a per-jar figure has half a jar's room.
    *Limit:* no table holds a 3PL or parcel bill. The 3PL rates come from the generator's constants and the jars an order
    from the rows; the parcel rate is checked against its constant alone.
  - *Slotting.* The rates are read from real deduction rows. A $1M slotting row planted in each table (rolled back)
    moves neither rate. With slotting added to the trade types, all three tests fail. Today's type names match only two
    of A4.05's ten, so the deduction rate here is not A4.01's level until U9 renames them.
  - *Stock identity.* A standing test in dollars at what was billed, oldest units first, with no adjusting term. A first
    version with a monthly revaluation was dropped: it could not see a wrong cost in a month with no run.
- **Second costing finding, for the owner at U9's start.** With the unit gap forced shut, COGS is still $538,196 over the
  bills in today's world: costing books COGS at the month's own cost, not at the cost paid for the units sold. The check
  as ruled is exact. *Ruled the same day (owner):* U9 books COGS at the cost billed, by lot, oldest first, and both stock
  tests go green there; the margin mart keeps its standard cost (spec:DECISIONS.md#u9-cogs-billed).
  `costing.fct_lot_shipments` is a sample that takes the newest lot, so U9 rewrites it.
- **Why no hook caught FAILURES.md's line endings.** The CRLF hook is in the spec repo only; this repo's pre-commit
  runs gitleaks alone. That hook also refuses CRLF, and this change was the reverse, CRLF to LF. Git's `autocrlf` does
  not convert a file already committed with CRLF. Restored; nothing else in that commit flipped.
  The hook is added (owner, same day): `scripts/check_line_endings.py` compares what is staged with the last commit and
  refuses CRLF to LF and LF to CRLF, whole file or one line. Run on the commit that caused this, it refuses it.
- **Saved seeds are keyed on their inputs, not the commit (owner, 2026-12-02).** The progress file is named for a hash of
  the committed files that determine a seed's result (`seed_runs.RUN_INPUTS`). A commit that changes none of them keeps
  every finished seed; one that changes any voids them. Each seed records the commit it was built at. Added to the
  owner's list because a seed reads them too: `vendor/realism`, `orchestration`, `requirements.txt`, the anchor-coverage
  check, the harness dbt profile, the truth store, and the two SQL checks and table hashes the gates run. The truth-side
  store takes the same key. It applies from the next run; the one in progress is keyed on its commit. The key does not
  see installed package versions beyond `requirements.txt`.
- **Not done in this change:** canon queries on N8's chargeback keys. No canon figure reads them, they are empty until
  U11, and production lacks the columns until U12, so U12 adds them with its rebuild. The bands restated from 30 seeds. The fees check (check 2) is measured at each seed from
  here (`tests/test_supplier_fees.sql`); its band, and the dispute-recovery band, come from the next 30-seed run.

### 2026-12-02 — U20 (N15): how the costing models are named, banded and tested

- **Names.** Staging models are `stg_costing_<table without dim_/fct_>`. `tests/test_costing_layer.py` maps each to its
  table by its `source()` call, not its name.
- **A band test outside U20's Files list.** `mart_product_costs` is a cost model, so the 2026-09-28 rule applies:
  `assert_product_cost_margin_in_band.sql` uses `assert_sku_loaded_margin_in_band`'s band (-50% to +90%), and
  `band_measures.py` measures it at every seed. No new bound was set.
- **Marts carry costing's stored columns only.** No total is recomputed. U9's COGS at billed cost
  (`spec:DECISIONS.md#u9-cogs-billed`) reaches them through the tables; it changes none of these models by itself.
- **Plants are committed, then deleted.** dbt cannot see an open transaction. A killed run can leave one row keyed
  `U20-ORPHAN`; rebuild the harness world.
- **Evidence.** Two seed-0 rebuilds, before and after: 76 generated tables and 32 marts hash identical, and
  `canonical_gather.sql` prints the same 446 lines. dbt build: 478 results before, 542 after, none failing.
  The acceptance tests fail on the same 45 names with and without the layer.
- **Decided by the session under the autonomy rule, for the owner's review.**

## Visualization

[Chart conventions, palette decisions, interactivity choices]

---

## Output Formats

[Decisions about deliverable formats, structure, organization]

---

### 2026-06-28 — Slotting deductions are non-disputable; exclude from dispute generation
- **Why:** Slotting is a negotiated cost of shelf access — a contractual fee, not an operational error. It is never disputable. All other deduction types (short_ship, promo_billback, late_delivery, label_fine, pallet_fine, spoilage, damaged, pricing_error) have legitimate dispute paths and remain disputable.
- **Scope:** `seed_retailer.py` — both `generate_disputes()` (legacy) and `generate_causal_disputes()` (causal). Distributor pipeline unaffected (distributors don't generate slotting deductions).
- **Implementation rule:** Slotting deductions must run through the full dispute generation logic (consuming every RNG draw) but skip the INSERT. This preserves the random stream for all non-slotting deductions. Never filter slotting before the loop or `continue` before RNG draws — both break the stream.
- **Do not:** Add other deduction types to the exclusion list without explicit approval. promo_billback is disputable (brands dispute unauthorized promo rates).

---

## Writing & Voice

[Voice, style, terminology decisions specific to this project]

---

## Reversed / Superseded

When a decision is overturned:
1. Strike through the original entry above (don't delete)
2. Add a new entry below with the replacement decision
3. Note the link in both directions

This preserves the history of why something is the way it is.

### 2026-09-28 — Order-line quantities are units in every channel; never multiply them by case_pack_qty

- **Why:** The seeders write `units_ordered` as units priced per unit
  (seed_retailer.py draws 24–144 units at `msrp × WHOLESALE_MULT`;
  seed_distributor.py draws 48–360 units priced the same way), so COGS
  is `units_ordered × cogs_per_unit`. The 2026-05-17 entry (above, struck) said B2B quantity
  is cases. a6b4d20 (2026-06-12) removed the case-pack multiplier from
  mart_channel_contribution, but the 05-17 entry was never retired and
  int_loaded_contribution_by_sku kept the multiplier until 2026-09-28.
  It overstated COGS 6–24x per SKU (~13.45x across the portfolio) and
  put every SKU's loaded margin at -246% to -934% in
  sku-rationalization-framework, which published "all margins negative"
  as a finding. All structural tests passed both times.
- **Scope:** Every model that computes COGS or margin from order-line
  units (retailer, distributor, DTC).
- **Do not:** Multiply order-line units by case_pack_qty. Use
  case_pack_qty only to convert units to cases (divide, as
  canonical_gather.sql `volume.cases_b2b` does). Give any new COGS or
  margin model a plausibility band test
  (assert_channel_contribution_margin_in_band,
  assert_sku_loaded_margin_in_band).
- **Supersedes:** 2026-05-17 — mart_channel_contribution COGS must be
  channel-aware.

### 2026-12-02 — The seed run can use two harness databases at once (`--lanes 2`)
- **Why:** The owner asked for the 30-seed run split over two databases with the same resumable progress file. Each lane
  has its own database and its own checkout, because `seed_all.py` reads dbt's `run_results.json` from its checkout.
  One process hands out seeds and is the only writer of the progress file, so either kind of run can resume the other.
- **Proof:** Six seeds, run on one database at 53f53a6 (inputs 74494bafe739) and on two at beb82a1 (inputs e144c346b378).
  Every seed's line matched apart from its commit: outcomes, measures and all 76 table hashes, and the repeat. Verdicts
  were equal. 2,725 s on one, 1,289 s on two, on a machine shared with other sessions, so the ratio is not a benchmark.
  Both runs fail `u2_run_seed` the same way: seed 0 is not the U2 baseline. `costing_integrity` passes.
- **Scope:** `tests/seed_runs.py`, `tests/truth_store.py`, `docker-compose.yml`, `tests/resume_seed_run.ps1`. Lane 2's
  default port is 55434. `tests/seed_runs.py` is a run input, so saved seeds from before this merge start over after it.
- **Do not:** run two lanes in one checkout or on one database server; let a lane write the progress file.

### 2026-12-02 — Seed 0's baseline was stale, not broken; it is re-recorded before U9
- **Answer.** No value moved. On main at 94a3931, 50 of the 55 baseline tables are identical. The other five are the
  tables U8 added columns to (31b8af3, 21deb54; 2026-11-15); hashed on their U2 columns, all five match the baseline
  exactly. 21 further tables are U8's, all empty. The seven new columns: `order_id` and `shipment_id` on each
  chargeback table and `subscription_id` are all NULL; `banner_type` is filled on `retailers` and `distributors`.
- **Why it went red.** The check hashes whole rows, so a new column fails it. U8 compared the old columns by hand and
  left the fixture alone. The last recorded pass is b1d840a (2026-11-14). No automatic run makes this check: it runs
  only inside a seed run.
- **What changed.** `seed_runs.py` compares seed 0 with `tests/fixtures/world_hashes_before_u9.json`, recorded from
  that rebuild; seeds built for the lanes proof gave the same 76 hashes. The U2 fixture stays; a fast test holds the
  two apart by U8's five tables and the 21 empty ones only.
- **Limit.** The hashes cover raw, costing, copack and voidfinder. They do not cover dbt's marts or `truth`.
- **Do not:** re-record this fixture without the column-by-column proof; let an intended change leave it red. U9
  re-records it in the commit that moves the world, naming every table it moves.

### 2026-12-02 — Every test that fails by design is on one list (owner)
- **Rule:** `tests/acceptance/expected_red.json` names each acceptance test that fails today, with the unit that turns it
  green and words its failure must print. `tests/expected_red.py` fails the run on a red test not listed, on a listed test
  that fails another way, and on a listed test still red once its unit is DONE in `vendor/realism/unit_status.json`.
- **Calls made, for review:** a listed test that passes also fails the run, so it leaves the list; a listed test that
  errors in setup is never excused; each entry pins its failure's words; where several units owe a test, its unit is the
  last of them to land. The two strict-xfail marks moved onto the list. The list is held to a ceiling in
  `test_expected_red.py`.
- **45 against 37:** 37 was the count at `29b0626` (33 plus 4). `c2df601` added eight red tests the same evening, after the
  handoff was written: `test_costing_dollars`'s stock identity in dollars, and in `test_generator_parity` Amazon's
  referral, advertising, fulfilment less the peak, fulfilment a jar, pack card fee and fee a jar, and the own-site 3PL.
- **47 on the list:** those 45 and the two former strict-xfails (the co-packer paid dates, the canonical provenance). The
  live-page headline test was listed first, with 100 findings; before the merge another session's fix went live, the test
  passed, and the rule made it leave.
- **Found by it:** the company-character suite still waited on U15, which is DONE. Moved to U13. A test now fails on any
  owed line that names a DONE unit.
- **Limits:** DONE is read from the vendored copy, so a unit counts as done here only once the spec is re-vendored; U20
  still reads not done. A pinned failure hides a worse count of the same failure, such as a larger gap. The truth-leak test is red only where no truth-side seed gate has run; it depends on local files.
- **The test that failed once** (`test_a_passing_probe_exits_zero`): the probe's nested pytest also listed every folder
  above its own, up to `AppData/Local`, and exited 2 when another process deleted a folder there. Reproduced, 5 of 12
  runs with folders made and deleted beside it; with `--confcutdir`, 0 of 14. Its two siblings accepted any non-zero
  exit, so that crash passed them; each now requires exit 1. `test_truth_leak.py`, the other nested run, already set it.
- **U20's margin-band check** (`assert_product_cost_margin_in_band`) is accepted (owner, 2026-12-02).
- **README counts** refreshed from the build: 62 raw tables, 52 / 14 / 35 models, 440 dbt tests.

### 2026-12-02 — The 30-seed limits, set by rule (U7)
- **Superseded 2026-12-05** by "U9's 30-seed run, and the limits by 17(a)".
- **INTERIM (owner, 2026-12-03).** These limits stand only until U9's own 30-seed run. They are centred on what the run
  measured, which spec ruling 17(a) does not allow: a limit's centre comes from the registry, and only its width from the
  seeds. U9 sets the final ones: dispute recovery centred on A6.20's 0.625 / 0.275 / 0.125, width 1.96 x sd / sqrt(30),
  tested on the cross-seed mean. One seed's miss is recorded, never failed. They are never centred on the measurement.
  The calls below that centre on the measured means, and "the rule stays" in the Limit line, are withdrawn.
- **Run.** Code `ebb54b8`, record `20261203T040712Z`, 30 seeds tried, 26 built, seed 0 rebuilt identical. Not built: 9, 18
  and 29, void deletion guard (1.63%, 1.59%, 1.54% against 1.5%); 10, the dispute band. 27 seeds were measured: the 26
  and seed 10, whose models built. The void guard's seeds are U9's; 18 and 29 also tripped in U2's count of four.
- **Rule.** Band = mean +/- z * sd * sqrt(1 + 1/n), z at 1 - 0.05 / (2 * 30): 95% that 30 fresh seeds all pass. The values
  are in `tests/fixtures/band_values_30seeds.json`; a test fails if a band in a test file is not the rule's.
- **Dispute recovery:** strong 0.61505 to 0.67741, moderate 0.24401 to 0.29873, weak
  0.08446 to 0.16962 (were the curve's 65 / 27 / 13% +/- 3 points). Means 64.6 / 27.1 / 12.7%.
- **Supplier fees against goods:** 0.00018 to 0.00293 (was +/-2%). Far tighter: the old number was borrowed.
- **No other band failed,** besides invoices against COGS at seeds 7 and 12 (1.46% to 2.16%). It is restated already as
  the exact stock identity, red until U9, and its 2% stays a seed gate until then.
- **Calls made, for review:** the 95%-over-30-seeds rule; a normal spread assumed from 27 seeds; the bands centre on the
  measured means, and the recovery curve is no longer in the test (means sit within 2 standard errors of it); all three
  tiers restated, though only weak failed.
- **Limit:** U9 moves costing and dispute streams. It replaces the values file from its own run; the rule stays.
- **`u2_run_seed` also read FAIL** at seed 0 in this run: the old baseline, re-recorded on main at `7adc17b`.

### 2026-12-03 — Every acceptance test runs at every seed (U9's first step)
- **What.** After each rebuild, `tests/seed_runs.py` runs the whole acceptance suite on that seed's world, on one or two
  databases, with `expected_red.json` applied. A test that is red off the list, red another way, or listed and green
  fails the run and is named with its seeds. A seed with no result fails it too.
- **Trial.** Seeds 0 and 1, two databases, at `f353d88`: 467 and 466 tests, 47 red as listed at each. The
  run itself read FAIL: the one seed-0 test counted as "not run" at seed 1, a runner bug, fixed in the next commit (a
  held-back test is now recorded as "seed 0 only"). Rerun below.
- **Calls made, for review.** The three live-page tests are left out: no seed moves a page. One test compares with seed
  0's recorded world; it is marked `seed0` and runs there only, which is why seed 1 ran one fewer. Test output is
  dropped, because a failure's text can hold a truth value and the run's files are public.
- **Cost.** All of `tests`, `scripts`, `reference` and `pytest.ini` are run inputs now, so a test edit starts saved seeds over.
- **Do not:** skip a seed because its list differs; write a test's output to `output/seed_runs/`.

### 2026-12-04 — U9's re-vendor at spec Table D, and seed 0's baseline re-recorded

- **Vendored** spec `04a345e` (Table D signed by the owner, 2026-12-04). Seven files moved: `anchors.yml`,
  `check_anchors.py`, `group9_ledger.py`, `group10_floors.py`, `group11_compliance.py`, `outputs.json`, and new,
  `fixtures/u9_real_units.json`. Memo key `a32c7f4a9822173539c4`, the spec gate's own cache file.
- **The bundle carries U9's real-units fixture.** Without it the vendored group 9 falls back to the sauce-equivalent
  basis with no error. `scripts/vendor_realism.py` copies it, and `realism_bundle.memo_key` hashes it as the spec gate
  does, so a bundle without it refuses to load.
- **Baseline.** `seed_runs.py` compares seed 0 with `tests/fixtures/world_hashes_u9.json`, rebuilt from this commit.
  Against `world_hashes_before_u9.json`, seven tables move, all costing: `dim_inventory_lots` (288 to 462 rows),
  `fct_inventory_snapshot` (7,800 to 7,850), `fct_lot_balances` (8,075 to 7,914), `fct_lot_shipments` (4,440 to
  272,663), `fct_product_costs` (1,850, values only), `fct_production_runs` and `fct_supplier_invoices` (294 to 513).
  Every raw, copack and voidfinder table is byte-identical. A fast test names the seven.
- **Which change moved them.** Seed 0 rebuilt at `0005dee`, before the re-vendor, gives the same 76 hashes as after
  it. All seven moved with U9's costing (`628649b`, `01a00ef`, 2026-12-03). The re-vendor moves no hashed table:
  no seeder writes Table D's rows yet. The hashes do not cover dbt's marts or `truth`.
- **Two parity arms restated (call made, for review).** A11.31's fee a jar ($2.94) is the 12 oz sauce's card. Since
  U9, Amazon's jars are each listed product's own units, about 0.87 of the sauce-equivalent count, and each pays its
  own band, about $2.965 a unit. The per-jar and price-share arms read the printed figures through the vendored
  generator's ratio and fee (`_real` in `test_generator_parity.py`); every printed figure still fails its arm when it
  moves. Six new A11.32 keys routed `unread`; the retired band label's route removed.
- **Do not:** re-record the baseline without rebuilding the commit before it; count a re-vendor's world move without
  that split.

### 2026-12-05 — U9's 30-seed run, and the limits by 17(a)

- **Run.** Code `5b86cbb`, record `20261205T064355Z`, two databases. 27 of 30 seeds built; seed 0 rebuilt identical and
  equal to `world_hashes_u9.json`; the worlds are distinct. Acceptance: 467 tests, every one right at all 27 seeds, 45
  red as listed (47 before U9's costing). The run reads FAIL on one count only: no result at seeds 9, 18 and 29.
- **Not built: the void guard, as before.** Seed 9 RET-REGIONAL 1.63%, 18 RET-REGIONAL 1.59%, 29 RET-COSTCO 1.54%,
  against 1.5%: the same three seeds and losses as U7's run. Accepted and named, for now (spec#u2-guard-trips allows
  it): U9's catalogue step re-plants voidfinder's draws on the new doors and codes (plan U9), so a redraw on today's
  catalogue would be thrown away. "Every run seed builds" stays open in U9.
- **Limits, by spec ruling 17(a) (owner, 2026-12-04: "centre from the registry, width from the seeds").**
  - *Dispute recovery:* three cross-seed mean gates in `seed_runs.py`, one a tier. Centre = A4.07's won share + its
    partial share x the midpoint of A6.20's 40-60%, computed from the keyed constants, never typed: 0.625 / 0.275 /
    0.125. Width 1.96 sd / sqrt(n), sd across the seeds judged, as `r7_ledger_check.seed_band` already reads 17(a).
    A seed's rate is recorded, never failed: the dbt test now warns (`severity='warn'`), at centre +/- 1.96 sd with sd
    from this run (`band_values_30seeds.json`, replaced).
  - *Supplier fees against goods* (18(a)'s check (2)): no registry row prints a co-packer fee share, so it has no
    centre. Under 17(a) it is a typed sanity bound, disclosed: -2% to +2%, the envelope the fee draws are modelled
    in. Measured 0.30% to 0.44% across the 27 seeds; the interim 0.018% to 0.293% failed every seed, because U9's
    costing ran 513 smaller runs where there were 294, and more of them pay the MOQ fee.
- **This run, judged by 17(a): strong and moderate fail.** Means 0.6462 and 0.2714 against 0.625 +/- 0.0035 and 0.275
  +/- 0.0031; weak 0.1270 passes against 0.125 +/- 0.0048. Cause: the code still drew partials at the design's
  per-tier ranges (midpoints 57 / 48 / 53%), not A6.20's 40-60%.
- **5(a) applied.** `PARTIAL_RECOVERY_RANGE` is A6.20's (0.40, 0.60) at every tier and keyed to A6.20; the "owed U9"
  entry is gone. One uniform draw per partial, as before, so no other stream moves. Seed 0's baseline re-recorded
  (`7f97791`): two tables move, values only, `raw.retailer_disputes` (5,247 rows) and `raw.distributor_disputes` (764).
- **Verification run after 5(a): the three 17(a) gates pass.** Code `529009e`, record `20261205T085426Z`, two
  databases, 27 of 30 seeds built (9, 18, 29 not built, the same guard trips); seed 0 rebuilt identical and equal to
  the re-recorded baseline; costing integrity passes. Means: strong 0.6217 in 0.6215-0.6285, moderate 0.2763 in
  0.2718-0.2782, weak 0.1227 in 0.1201-0.1299. Strong clears its lower edge by 0.0002: disclosed, not tuned. Per-seed
  warns, recorded not failed: weak seed 10; moderate seeds 0, 21, 23; strong seed 0. Supplier fees inside +/-2% at
  every seed. Acceptance reads FAIL only for no result at the three unbuilt seeds.
- **Calls made, for review.** (1) sqrt(n) of the seeds judged, not a fixed sqrt(30), as the R7 gate does: with 27
  built the band is a little wider. (2) The width came from the run before 5(a): its sd is the wider ranges', so the
  warn band is slightly generous; the cross-seed gate takes its sd from the run it judges. (3) The per-seed warn band,
  centre +/- 1.96 sd, is this session's: 17(a) rules only the mean's test. (4) Supplier fees as a sanity bound, not a
  registered centre; registering a co-packer fee share is a spec row, the owner's.
- **Seed 0 after 5(a):** strong 0.598, moderate 0.296, weak 0.141; strong and moderate warn. Seed 0 sat as far out
  under the old ranges (strong 0.623 against a mean of 0.646), so it is seed 0's draw, not 5(a)'s. Supplier fees 0.30%.
- **Moves at U12's relock (owner's 5(a), flagged).** The canonical "~65% recovery rate on strong-evidence disputes"
  reads off production, which is seed 0: about 60% after 5(a), 62.5% the registry's expectation. The blended "~42% win
  rate per disputed dollar" falls with it. Production is untouched until the relock.
- **Superseded:** the INTERIM entry of 2026-12-02, "The 30-seed limits, set by rule (U7)".
- **Do not:** centre a band on what a run measured; fail a build on one seed's recovery rate.

### 2026-12-05 — Strong recovery's thin pass is chance, not bias; the bottom quartile is U10's

- **Asked (owner, 2026-12-05):** strong recovery passed by 0.0002, mean 1.9 sd under its centre; work out the
  generator's expected value from its code, and fix the generator if it is biased.
- **From the code, the expectation is 0.625 exactly.** `generate_causal_disputes` (retailer and distributor) draws each
  dispute's outcome from A4.07's weights for its tier, independent of the deduction's amount: won recovers the amount,
  partial a uniform 40-60% of it, lost and pending nothing. The measure is dollar-weighted, sum(recovered) /
  sum(disputed amount); with the amounts fixed and the outcomes independent of them, its expectation given any world is
  0.45 + 0.35 x 0.50 = 0.625. Nothing else writes or edits a dispute: the legacy stream is drawn and discarded, the
  staging models pass `recovered_amount` through, and run seeds offset every stream by 1,000,000.
- **Checked on the code itself:** the real function on 400 synthetic worlds of 1,500 strong disputes with log-normal
  amounts averages 0.6257 +/- 0.0019.
- **So the run's -1.84 sd is chance.** Two-sided, about 7% for one tier; with three tiers, one at least that far out
  about 18% of the time. Moderate sat at +0.76 sd and weak at -0.90 in the same run. No generator change; the band
  stays as 17(a) sets it.
- **Flagged, the owner's (17(a) is a ruling):** a 95% mean gate fails an unbiased generator 5% of runs per tier,
  about 14% of runs across three tiers. A fail at the final run would need this same check before anything is fixed.
- **The bottom quartile moves to U10** (owner, 2026-12-05). `test_the_bottom_quartile_sits_under_its_target` was listed
  as U9's; the plan closes it in U10 with R3's dispersion (plan U9, "gates this unit does not close"). The list and its
  pinned ceiling both say U10 now, the ceiling with the owner's date.
- **Do not:** widen a 17(a) band or re-tune a generator because one run's mean sat near an edge; work out the
  expectation from the code first.

### 2026-12-05 — 17(a) family-wise, as implemented; R1's names and codes

- **17(a) amended (owner, 2026-12-05, spec:DECISIONS#u7-start).** The cross-seed mean test uses z for 0.05/k.
  Engineering calls, for review:
  - **Two-sided.** z = inverse-normal(1 - 0.05/2k), so k = 1 is 1.95996, the 1.96 the rule had.
  - **k counts the run's 17(a) gates, those with a registry centre.** The Poisson-band mean gates (U18's late_cancel
    rule) and the truth-side means keep their own rules and are not in the family. U9's run has k = 3, z = 2.394.
  - **Per-seed warn bands stay at 1.96.** They record and never fail, so the family rule does not reach them.
  - Each verdict records `family_k` and `z`, and the run prints them.
- **R1's catalogue keeps the old names, one recipe to one old product.** Group 10's 20 recipes take the 50-SKU
  catalogue's names where the product fits the recipe's kind: six sauces (AS-001 to 006), two condiment jars
  (Bourbon Bacon Jam, Caramelized Onion Spread), two refrigerated tubs (Roasted Red Pepper Hummus, Artichoke Spinach
  Dip), the oil, honey, maple and spice (Extra Virgin Olive Oil, Wildflower Honey, Maple Syrup Grade A, Smoked
  Paprika), three dried goods (Wild Rice Blend, Quinoa Medley, Organic Lentils) and three snacks (Dark Chocolate Sea
  Salt Bites, Almond Butter Protein Bites, Coconut Cashew Clusters). The old code is the base product id. Each size
  is the base plus -S or -L, and a club pack is the base plus -C. Reversible: the codes are presentation and nothing
  in the spec reads them.

### 2026-12-08 — R1 step 1: the catalogue is the bundle's; interim prices and re-key until step 3

- **Done (session, under the autonomy rule).** `ALL_SKUS` is `Bundle.catalogue()`'s 39 sizes at window start, in slot
  order, coded by the 2026-12-05 rule. `CLUB_SKUS` holds Costco's two accepted club packs on the pinned trial
  (CHP-AS-002-C, CHP-SB-003-C). They are built but not yet written or sold: they exist from Q2 y3, and step 2 writes
  them with `pack_format` and their start date.
- **Interim, engineering calls for review:**
  - **msrp and cogs_per_unit** are each base's 50-SKU-era figures on its anchor size, scaled to the other sizes and
    the club pack by A3.30's list ratio. The anchor is -S, except the snack, which uses -L: its -S is a 1.4 oz
    single, and anchoring there priced the club pack at $77. Owed: R2's waterfall sets the prices, and the costing
    loose ends set the cost. `_RECIPE_BASE` is keyed `owed U9` in COVERAGE_KEYS.
  - **The re-key.** A per-SKU attribute (archetype, season, packaging) goes to every size of its base. A one-SKU
    membership goes to the base's -S size: delist risk, borderline, the void cluster and scatter, copack runs, stock
    and notes, and the two history profiles. Codes of retired products drop out. Step 3 re-derives every list:
    archetypes on A2.09's shares, copack from A5.22 and A5.29, re-streamed draws. The result is thin on purpose. Walmart
    keeps one delist-risk SKU, Regional has no borderline SKU, and the archetypes are 14 star, 6 hidden gem, 4 fading,
    2 wide-dead and 2 question, with the rest moderate.
  - **Tests pinned at 50** now read 39: `test_u2_world.py:71`, `test_generation_paths.py:48`.
    `test_verify_canonical.py`'s 50 is a synthetic gather and is left as it is.
- **Not changed here:** GTIN item references still come from catalogue position, so every GTIN is new. The
  check-digit rate is still 20% on `DEFECT_SEED`; step 3 plants A2.14's 2% on its own stream.
- **Seed 0 re-recorded in this commit** (`tests/fixtures/world_hashes_u9.json`; dbt 53 pass). Against the pre-U9
  baseline, 50 of 76 tables move: the nine named before, and these 41 for R1 step 1.
  - Every SKU-keyed table moves.
  - So does every table drawn after a per-SKU draw on a shared stream. `seed_shared`'s one rng runs product_master, then
    stores, deduction codes (102 -> 108 rows) and EDI requirements (49 -> 53). Step 3 re-streams them.
  - `test_harness_smoke.U9_MOVED` lists all 50 by name.
  - Copack's own checks read the catalogue's size, not 50. Stock rows exist for the -S sizes only (20), until step 3.
- **Local equals CI (owner, 2026-12-08).** `test_the_runner_can_load_the_measures_as_a_script_does` ran
  `python -I`, which also drops user site-packages. A per-user Python keeps every package there, so the test failed
  here and passed in CI. It now runs `-E -P`, which drops PYTHONPATH and the cwd as the runner's own path does and keeps
  site-packages where the interpreter puts them. It passes in both places.
- **Costing's characterization fixture re-recorded** (`tests/fixtures/costing_world_u9.json`). Its test re-records it
  "only by a unit that means to move them", and R1 does. The fixture now holds 411 supplier invoices (was 513) and the
  seven costing tables at the 39-size world. `dim_suppliers` is unchanged. Database tier at `f7e0416`: 188 passed,
  44 expected-red, and this one test failed until the fixture was re-recorded.

### 2026-12-08 — R1 step 2: product_master's physical figures and the shipment's pallets are the spec's

- **Done (session, under the autonomy rule).** Vendored spec `1fc576a` (A2.23 signed; `case_spec` and `pallet` exported
  from `group10_floors`). `Bundle.catalogue()` now carries each size's A2.21 case, A2.23 central carton and A2.07 Ti x Hi
  on the club, Walmart and grocery limits, by calling the spec's own functions, so the platform cannot drift from the
  signed tables. Club sizes take A220_CLUB's weights.
- **raw.product_master:** `unit_weight_lbs` is A2.20's filled unit; `case_weight_lbs` is the case's product plus
  A2.23's central carton (the 12 oz sauce reads 13.63, A2.08's figure); dims are A2.21's case. Five new columns:
  `base_product_id`, `net_content_value`, `net_content_uom`, `equivalized_oz`, `pack_format`.
  - **Engineering call:** `equivalized_oz` is label ounces, fluid ounces counted as ounces. A2.03's sizes are label
    sizes and its club sizes are already multiplied out (36 oz for the sauce twin), so no density conversion. A
    weight-based equivalence would need a ruling on what "equivalized" means for oil and maple, so it is not invented here.
  - The four old weight and dim draws stay, values unused, so the shared stream does not move. Seed 0 confirms it: only
    the tables that read these columns move.
- **Pallets** (`seed_retailer.pallets_for`): each line's cases, `ceil(units / pack)`, fill a share of one pallet on the
  receiving channel (Walmart: Walmart's loaded cap; Costco: the club limits; every other banner: grocery). A shipment
  takes the shares' sum, rounded up, with a minimum of one. This replaces `units // 48`, which counted 48 units as a pallet.
  - **What it shows:** across 46,577 shipments, pallets fall from ~5.4 per shipment to ~1.0 (Walmart 57,088 -> 10,468;
    Costco 33,934 -> 6,321). The old generator's POs average ~275 units (~23 cases), less than one pallet. The count is
    now physically right for the POs as they are. The PO sizes themselves are the 50-SKU generator's, and A5.37's cases
    per line (Costco 75) restates them with step 3's order re-key, which is where the pallet counts take their real size.
    `pallets_shipped` is written only. Nothing downstream reads it, so no printed figure moves.
- **Club packs are still not written (engineering call, deferred).** product_master has no start date, and nothing
  sells the two packs until step 3 re-keys the orders onto A5.37. Writing them now would add two SKUs with no lines to
  `universe.skus_total`. Step 3 writes them with their Q2-y3 start.
- **Seed 0 re-recorded in this commit.** Against step 1's fixture, four tables move: `raw.product_master`,
  `raw.retailer_shipments`, `costing.fct_product_costs` and `costing.fct_inventory_snapshot` (costing reads case weight
  and dims). All four were already in `U9_MOVED`, so its set is unchanged; a comment names them.
- **Costing's characterization fixture re-recorded** (`costing_world_u9.json`): `fct_product_costs` and
  `fct_inventory_snapshot` move with the case weights and dims; invoices and the other five tables hold.
- **Test A stays expected-red, for a new reason.** Its expected-red entry showed "raw.product_master has no
  base_product_id". The column now exists, so the pinned gate finds the size columns and fails on the ladder instead:
  every base product has two sizes, and the rule wants one product at three or more in two lines. The third rung is
  the club pack, which step 3 writes. The entry's `shows` now names that failure, so the test still fails red, and
  for the right reason.

### 2026-12-08 — R1 step 3a: check digits at A2.14's 2% on their own stream, and the defect ledger's writer

- **Done (session, under the autonomy rule; owner asked for check digits as ledger rows, 2026-12-08).**
  `GTIN_INVALID_RATE` is A2.14's check-digit share, 0.02, keyed to A2.14 in COVERAGE_KEYS (was owed U11 at 0.20).
  `compute_defect_profile` plants exactly k = max(1, round(rate x SKUs)) wrong check digits, picked on their own
  stream, `CHECK_DIGIT_SEED` 350, along with each one's wrong digit and score penalty. On 39 SKUs k = 1
  (CHP-PS-002-L), against 12 before and the canon's 10. gtin-validator and product-data-health-audit restate at the
  relock (U12 / U22).
- **The defect ledger's writer** (`seed_shared.defect_ledger_rows`, through `truth_writer.populate_truth`): one
  `truth.defect_ledger` row per defect product_master carries. That means each wrong check digit (`check_digit`,
  `gtin14`) and each field written NULL (`missing_field`, the column). The rows are undated because product_master is one
  snapshot. The seeder prints "populated", never a count (the egress check). `tests/test_u9_defect_ledger.py` checks that
  the planted check digits equal the GTINs that fail, that the null fields equal the ledger's missing-field rows, and
  that k is A2.14's share.
- **DEFECT_SEED is re-streamed by this, on purpose.** The old GTIN draws (a flip, a digit and a penalty for the flipped
  20%) left the main stream, so every SKU's missing fields and score moved. Step 3 re-streams 300 anyway. Seed 0 moves
  eleven tables, all already in `U9_MOVED`. Quality scores feed dispute evidence, so retailer disputes go 4,925 ->
  5,904, evidence 21,430 -> 25,766, retailer chargebacks 2,815 -> 2,693 and distributor disputes 700 -> 755. Those
  canonical keys (recoveries, the dispute funnel) already moved in step 1. They restate at the relock, and no
  signature lapses.
- **The drop guard now sees a populated truth** in every built world. `test_every_populated_generated_table_refuses...`
  expects the truth line as well. Production's rebuild (U12) already dispatches with force_recreate.
- **A5.37's re-key of orders is U10's, on U13's PO counts, not R1's (engineering call, reversible).** A5.37's lines and cases per PO
  (Walmart 8 x 40 cases) would multiply units per PO about ten to fifteen times. PO counts come from
  `RETAILER_VOLUME_WEIGHT` and a weekly gauss(50, 10), owed to U13 (volume on group 9's split). Re-keying lines and
  cases without re-deriving the PO count from revenue would move revenue by an order of magnitude. A5.37 lands in
  U10 (origin-R6, the PO lifecycle A5.37 drives), on U13's volume, where the PO count is revenue / (lines x cases x
  price). Recorded in U10's Dependencies (spec `5181a87`). Until then pallets read about one per shipment
  (step 2's finding).

### 2026-12-08 — R1 step 3b: the two club packs enter the catalogue from A7.26's Q2 y3; Test A passes

- **Done (session, under the autonomy rule).** product_master writes `CLUB_SKUS` (CHP-AS-002-C, CHP-SB-003-C) after
  the 39, with `pack_format` club and a new `available_from` column (2025-04-01, A7.26's Q2 y3; the 39 carry window
  start). Each club pack has a GTIN and a defect profile (the check-digit plant now draws over 41; k stays 1), a
  copack production config on its recipe's line (copack's own check wants one for every product_master SKU), and
  history rows monthly from its start. The shared stream holds: a club pack makes no draw on seed_shared's rng.
- **The packs are neither sold nor costed yet (engineering call, reversible).** Orders still sample the 39; Costco's
  club lines come with A5.37 in U10, on U13's volume (step 3a). A first try gave them `sku_costs` rows. Costing then
  priced them from 2023-01, two years before they exist, with no runs. Their zero volume also shifted the portfolio's
  freight and volume medians, and with them every other SKU's cost. So they get no `sku_costs` row until they sell.
  The carry-forward parity check's "every A2.01 SKU costed" now reads A2.01's sellable sizes (`pack_format = 'each'`),
  as its register row says; A2.04's packs are not A2.01's.
- **Test A passes on the replayed trial.** Two lines (Artisan Sauces, Snack Bites) now hold one product at three
  sizes: sauce 12 / 18 / 36 oz and snack 1.4 / 8.4 / 16.8 oz. It comes off the expected-red list. U9's line comes off
  the gates' OWED list (base_product_id and net content, paid in step 2). The "named until it lands" entry now shows
  "awaiting: U10:", its unit unchanged.

### 2026-12-08 — R1 step 3c: the SKU-keyed lists are derived, not re-keyed

- **Done (session, under the autonomy rule).** Step 1's hand re-key is gone from every list it touched except the void
  sets, which R5's void re-plant owns.
  - **Archetypes** are A2.09's shares on the 39 sellable sizes, in integers by A2.09's largest-remainder rule (group
    10's one definition, read through the bundle): star 6, hidden gem 3, moderate 15, question 5, at-risk 4, fading 3,
    wide-dead 3. The seven at-risk and fading sizes are the pinned trial's decliners, the sizes group 11 draws and
    declines, mapped from trial id to size slot; the seeder refuses if their count differs from A2.09's. The other
    five archetypes are drawn among the remaining 32 on their own stream (`ARCHETYPE_SEED` 360). Group 11's "gem" is
    the platform's `hidden_gem`.
  - **Delist-risk and borderline** keep each retailer's pre-U9 count (delist 4/3/4/3/4/3, borderline 2 each), inside
    A2.09's 3-4 and 1-2 ("as today"). Members are drawn on their own stream (`RISK_SEED` 370) from the sellable sizes,
    never the void cluster or a scatter SKU (the void seeder plants those as uncurated), and a retailer's two lists
    are disjoint. 24 of 39 sizes are curated, so 15 remain for the went-dark scatter.
  - **Copack config:** lead time and minimum run are A5.29's by the size's A5.22 mode (group 10's in-house or co-packed
    recipe, now carried on each catalogue row as `mode`): in-house 3 weeks and 2,000 units, co-pack 8 weeks and 5,000
    units, the run in whole cases of the size's pack. **Engineering call:** A5.29 gives 2-3 and 6-8 weeks; the longer
    lead is the one a planner books against. The line stays the copack schema's contract (Line A shared).
  - **Copack schedule:** a booked run makes every live size of its recipe (A5.29's run floor counts a recipe's sizes
    together), each at its own minimum run. Runs of retired recipes go: 16 runs become 13 rows on 7 recipes. The weeks,
    lines, the hero's late run and Line A's conflict week are the schedule's story and hold.
  - **Copack stock** covers all 39 sizes (was the 20 -S sizes). `seed_copack` derives on-hand cases at generation
    time: weeks of cover times the size's weekly demand in cases, from the retailer and distributor order lines in the
    13 weeks to 2025-11-01, as `seed_costing` derives anything demand-dependent. Each recipe keeps its pre-U9 cover
    (the forecast's story of what stocks out, and when), shared by its sizes, which run together. **Engineering call:**
    a healthy SKU holds 16 weeks, past the forecast's 13-week horizon and A5.29's longest lead.
  - **Seasonal profile and packaging** are a recipe's attributes; every size carries its base's. Step 1's re-key is
    that derivation, and its comment now says so.
- **Finding, routed to the costing loose ends (A5.30):** copack's one co-packer row ("single co-packer for all
  Cinderhaven product lines") contradicts A5.22 (sauces and condiments in-house) and A5.30 (two co-packers). The table
  is production-demand-forecast's contract; the costing layer's `dim_suppliers` takes A5.30's co-packers in this unit.
- **Finding, routed to R5's void re-plant:** CHP-SB-001-S, a scatter SKU planted as "healthy and uncurated", is now an
  at-risk decliner by the trial. R5 re-plants the scatter on the door plan.
- **Seed 0 re-recorded in this commit** (`world_hashes_u9.json`, `costing_world_u9.json`). Against step 3b's fixture
  ten tables move, all already in `U9_MOVED`: copack's three SKU tables; `raw.distribution_log` (9,012 -> 7,783) and
  `raw.scan_data` (1,206,506 -> 1,021,073 rows), because A2.09's mix has fewer wide-distribution archetypes than step
  1's re-key (6 stars against 14); `raw.price_history` and `raw.promotions`, drawn after distribution_log on
  seed_shared's one rng (step 3d re-streams it); and costing's seven tables, which read scan and orders (supplier
  invoices 411 -> 399). Scan volume restates again in R5, on A7.04's doors. dbt 540 pass.

### 2026-12-08 — R1 step 3d: every mechanism draws on its own stream; the went-dark pick is budgeted under the guard

- **Done (session, under the autonomy rule).** No two streams on the generation path share a seed, derived offsets
  included. `tests/test_u9_streams.py` parses every `init_rng` call under `generation/`, evaluates its seed in the
  module's namespace (a parameter's default, a comprehension over a seed table), and fails on any shared seed or any
  call it cannot resolve. A planted collision (scan back on 400) is caught.
  - `seed_shared`'s one rng becomes `SHARED_STREAMS`, one stream per mechanism: product_master keeps SEED (42), so it
    does not move; sku_costs, sku_distributors, stores, rules, requirements, deduction codes, EDI requirements,
    distribution_log, price_history and promotions take 901-910.
  - The four colliding pairs separate: product_master_history 42 -> 920; Shopify orders 300 -> `DTC_ORDER_SEED` 930
    (DEFECT_SEED keeps 300); scan 400 -> `SCAN_SEED` 940 (fulfillment keeps 400); DTC cost 700 -> 960 (the void
    seeder keeps 700).
- **The went-dark pick is budgeted (U9's "every run seed builds", pulled forward from R5's void re-plant).** The
  re-stream moved the went-dark draw, and seed 0 tripped the deletion guard: Regional would lose 2.05% (limit 1.5%).
  The pick now considers each retailer's pairs in random order, draws each pair's cutoff as it is considered, and takes
  it only while the retailer's trailing-52w deletions stay inside `WENT_DARK_REVENUE_BUDGET`, 1.0%. The target count
  (2.2% of pairs, floor 12) is what a retailer reaches inside its budget. The guard stays as the backstop and cannot
  trip on a draw. **Engineering call:** 1.0%, a third under the limit, leaves room for the guard's own rounding. Seed
  0's deletions run 0.27-0.83%. Seeds 9, 18 and 29, which tripped before, are tested by the 30-seed run.
- **Seed 0 re-recorded** (`world_hashes_u9.json`, `costing_world_u9.json`). Against step 3c, 29 tables move, all
  already in `U9_MOVED`: every table on a moved stream (stores, sku_costs, sku_distributors 79 -> 69, the retailer
  reference tables, deduction codes 108 -> 111, EDI requirements 53 -> 45, distribution_log, price_history,
  promotions 103 -> 85, scan_data 1,021,073 -> 1,029,844, product_master_history, the Shopify tables, voidfinder's
  addresses) and what reads them (retailer chargebacks 2,693 -> 2,530, deductions' values, remittances, costing's
  seven, supplier invoices 399 -> 398). product_master does not move.

## 2026-12-09 — U9 R5 part 1: A7.04's doors, A7.26's authorizations, A7.03's velocity on the full grid

- **Stores.** `raw.stores` is A7.04's door plan at y3, 6,827 doors (was 640). A door enters in the first year its
  banner's plan reaches it. The 2,347 distributor-served independents carry `distributor_id` and no `retailer_id`;
  every banner door the reverse (plan U9). Their distributor is set by entry year, each distributor's
  non-Whole-Foods dollars (A5.38, less A7.30's leg); DPI's y1 doors carry KeHE, which took DPI's line after y1.
- **ACV.** `acv_musd` is log-normal at A7.01's within-banner 0.35, its MEAN at the banner level: Walmart the
  Supercenter grocery ACV group 10 computes (its doors are Supercenters, as `acv_share()` reads them), Kroger 54,
  Whole Foods 40, Sprouts 17.5, Costco 300; Regional 25 and the independents 8 (A7.31). `volume_tier` is the ACV
  quartile within the banner (top and bottom quarters), keeping the old 25/50/25 mix for spinrate and voidfinder.
  `retail_format` (N4): supercenter, conventional, natural, club, independent.
- **Geography (A7.22).** Kroger in its Midwest and Southeast divisions, east of the Mississippi; Whole Foods and
  Regional in the Northeast, Mid-Atlantic and Southeast as registered; Sprouts half Southwest, half Southeast; the
  national banners' east doors are solved by year so the window's share is 60 / 54 / 48% (y2 the midpoint, as
  A7.14's y2 is). MD and DE join the Northeast list as Mid-Atlantic states. The registered plan leaves the national
  banners about a third east: that is what A7.22 and A7.04 give together, not a choice.
- **Authorizations (A7.26).** Chain-level: each banner carries one nested assortment (y1 within y2 within y3),
  drawn once on its own stream (ASSORTMENT_SEED 380) by the archetype's authorization midpoint; Costco's is its
  two accepted club packs; each independent draws its own. A door entering after y1 starts at A7.08's ramp (start
  dates spread so its mean live share of the year is the ramp); added sizes start on 1 January. No deauthorization:
  delists are U10's (R3, R4).
- **Risk lists.** A2.09's per-retailer counts, drawn inside each retailer's assortment. **FINDING, for review:**
  Costco carries two packs under A7.26 and cannot hold A2.09's 3-4 delist-risk and 1-2 borderline sizes; it carries
  one of each. A2.09's count against A7.26's club assortment is a registry conflict the session decided, not ruled.
- **Scan.** Every authorized door-SKU-week is a row, zero-unit weeks included. Expected units: A7.03's velocity by
  year, solved so the measured mean (Costco out, the independents at A7.28's 0.60 on both sides) equals it, times
  A7.02's (ACV / banner median) ** 0.6, A10.16's catalogue multiplier ranked by archetype, the account factor
  (SIGMA_ACCOUNT), A11.27's door term less A7.02's share of it, A11.28's week term, A7.08's 60 -> 100% ramp on new
  authorizations, the seasonal profile, and A7.15's supplier-caused episodes (log-normal, A7.14's 5-day median)
  written to `truth.outage_episodes`; units are Poisson on that. Costco's level is its own units over its own
  door-SKU-weeks. Dollars are units x msrp until R2; the three jitters are retired. Story trends (at_risk and fading
  1.3 -> 0.4, delist-risk 1.0 -> 0.5, borderline 1.5 -> 0.5) are kept as relative shapes, interim, owed to U10's R3.
- **Costing.** The stockout anchor reads coverage as the share of the week's authorized doors that sold, against
  its median, because the door plan grows and zero weeks are rows.
- **Seed 0, measured.** 6,827 stores; 63,446 authorizations; 7,166,485 scan rows (A7.26's live grid is 7.16M);
  159,352 episodes (A7.15: 163K); units 6.68M / 8.30M / 9.01M; the measured mean equals A7.03 to 2% a year
  (`tests/test_catalogue_store_universe.py`). Went-dark deletions 0.16-0.29% of trailing revenue. dbt 540 pass.
  Build 771s (was about 330s). Moved against 3d: stores, distribution_log, scan_data, voidfinder's addresses and the
  seven costing tables, all already in `U9_MOVED`.
- **FINDING, routed to the costing loose ends:** production runs rise 398 -> 1,128, mostly reorder-point runs. The
  stockout anchor reads a 15% dip in the share of doors that sold, which on the new grid is mostly Poisson noise and
  ramp weeks (1,165 anchor weeks over 32 sizes); each anchor opens a replenishment blackout and a shortfall run.
  R5's scan has no chain-wide stockout (A7.14's episodes are door-level), so the anchor should read the
  manufacturer's outages, U10's register row, or none.
- **`window.distribution_deauthorized`** in `sql/canonical_gather.sql` prints empty dates when nothing is
  deauthorized (its count is 0): R5 writes no deauthorization until U10.
- **Not in part 1:** the void re-plant at A7.15's mix and A7.14's 6% void rate, with Door Math's (a) and (b) (A7.32, A7.33), are part 2; (c), A7.03, is tested here.
- **Owner:** session under the autonomy rule, 2026-12-09.

## 2026-12-09 — U9 R5 part 2: the voids inside A7.26's assortments; Door Math's tests

- **Never-stocked voids are A7.14's 6% of each year's authorized cohort (engineering call, reversible).** A pair's
  cohort is the year of its first authorization. Each cohort plants round(6% x its pairs), split at A7.15's mix of
  the never-stocked kinds (55 cluster : 30 scatter). A void has no scan row and no outage episode, and the scan
  seeder leaves it out of the velocity solve. Planting over the whole window at once put every cluster cell in y1
  (8.7 / 7.4 / 6.3% by year); per cohort is exact each year.
- **The cluster is whole (retailer, state, SKU) cells: a DC's reset (session's reading).** A DC serves a state's
  doors. Kroger Southeast's cells go first (the story), then the rest, largest first, each taken only while it brings
  the cohort nearer A7.15's cluster share inside its void total. Region-wide cells were too coarse: one 774-door
  Kroger cell overshot y2's cluster by half. Seed 0: 2,446 cluster and 1,215 scatter (A7.15's split of 3,661 is
  2,369 : 1,292), 54 cells.
- **Went-dark is A7.15's 15 against the never-stocked count** (646 at seed 0, all placed), among live direct-retailer
  pairs (the independents have no retailer to budget), each retailer's share by its live pairs, under the unchanged
  1.5% deletion guard with a 1.0% per-retailer budget that rolls to retailers with room. A pair never goes dark
  before its first week on shelf: that would be a never-stocked void with no ledger as one (the DB test caught 4).
- **No void falls on a size a retailer's risk lists curate** (`VOID_CURATED_SKUS`); the risk lists no longer exclude
  planted void sizes, since the voids are drawn after them. Episodes fall about 6% (159K -> 150K): voids carry none.
- **Door Math as tests.** `tests/test_door_math.py` (DB tier): the void rate per cohort, the cluster split, the
  went-dark share, curated sizes, A7.33 (longest gap-free run 0; passes) and A7.32 (strict xfail, the finding below).
  `tests/seed_runs.py` gates A7.32 as a 17(a) cross-seed mean by window year (centre `door_math.a732_centre()`) and
  A7.33 hard. Seed 0 re-recorded (`world_hashes_u9.json`, `costing_world_u9.json`: production runs 1,128 -> 1,150).
  Fast 792 passed; DB 204 passed, 44 xfailed (43 expected-red and A7.32).
- **FINDING for the owner's ruling (A7.32, a signed row).** A7.32's derivation counts a no-sales quarter only from
  voids and whole-quarter outage episodes. A stocked slow door-SKU also sells nothing in a quarter by chance
  (Poisson at A7.03's velocity). Seed 0 measures 7.77 / 9.07 / 9.97% against the centre 6.59 / 6.86 / 7.13%; at an
  earlier seed-0 build the chance zeros were 1.4 / 1.6 / 2.1 points. Recommendation: restate the derivation with the
  chance term; the generator is not tuned to the row. The 30-seed A7.32 gate fails until it is ruled.
- **Owner:** session under the autonomy rule, 2026-12-09.

## 2026-12-09 — U9 R2: the price waterfall from A3.04's list; the own-file stale price at A6.04's 2%

- **Wholesale is A3.04's list, never an MSRP fraction.** A size's wholesale at an account is A3.30's list for it (the
  natural list, Whole Foods') times the account's A3.04 price over Whole Foods' (a distributor's is list less its
  margin, A3.05), back-cast through A3.22's increases by group 9's `_price_index` (Walmart on its realized increase),
  in exact rationals, to the cent half up. Order lines, `raw.sku_costs` (the y3 list; `wholesale_price` is the natural
  list, `wholesale_dtc` the MSRP) and `raw.price_history` read it. `WHOLESALE_MULT` retires.
- **The shelf gets its column.** `raw.price_history` holds one row per retailer, size and window year from 1 January,
  with `shelf_price`: A3.30's y3 shelf at the retailer's banner (group 10's `price_list`); in y1 and y2 a banner whose
  12 oz steps in `shelf_series` (Kroger) sits one banner ending lower on every size, and holds where the 12 oz holds
  (session's reading: the step's transfer to the other sizes). Costco's single sizes carry no shelf. Scan dollars are
  units x the banner shelf by window year; the independents shelve as Whole Foods (SHELF_OF). MSRP and DTC's price are
  the natural shelf (A3.08, A3.18). Realized margins at seed 0 match `shelf_series`: Kroger 32.8 / 31.5 / 33.9%,
  Whole Foods 46.7 / 45.7 / 44.0%, Walmart 33.8 / 33.0 / 31.8%.
- **Costco's single-size order lines take Walmart's list (interim, engineering call).** Orders still sample the 39
  sizes at every retailer; A3.04 prices no single size for a club. U10 gives Costco its club lines (A5.37).
- **The own-file stale price (owner, 2026-12-02).** round(A6.04's 2% x 468 window SKU-quarters) = 9 SKU-quarters,
  drawn among y2's and y3's on their own stream (`STALE_PRICE_SEED` 980): every retailer line for that SKU on a PO in
  the quarter invoices at last year's list. One `truth.injection_ledger` row per line (`injected_error`, actor
  `system`, keyed `order|SKU`, undetected, `price_book_governance` at A6.13's 0.85, A6.12's 0.05 caught at order).
  (Seed 0's count and dollars removed 2026-12-23: an aggregate of truth is truth.) Its entry leaves `price_invariants.OWED`; R7's "the ledger has injected
  rows" test passes and leaves the expected-red list (43 remain). Distributor lines carry no stale price (invariant
  10 reads retailer lines only).
- **Not in this unit:** promo retail and its floor (no promoted shelf exists before U11), A3.06's bands as a check,
  `TRADE_SPEND_PCT` (still owed U9), DPI's line ending after y1 (A5.38, order volume is U10/U13's).
- **For the owner's review (not a stop):** wholesale revenue at seed 0 is retailers $21.7M / $22.4M / $22.7M and
  distributors $9.9M / $10.3M / $10.3M by window year. Prices are now the registry's; order volume is still the
  pre-U9 generator's (U13's group 9 split), so the totals are not yet A1.01's ladder.

## 2026-12-09 — U9 costing loose ends, part 1: the stockout anchor and A11.32's standard

- **The stockout anchor reads the planted outages, not the scans' dips.** A SKU-week's out share is its
  `truth.outage_episodes` door-days over 7 x its live door rows; it anchors only above its window year's pooled share
  by more than chance at a family-wise two-sided 0.05 over every SKU-week (as 17(a)). R5 plants door-level episodes
  only, so almost none cross: production runs 1,150 -> 641 at seed 0 (398 before R5).
- **`cogs_per_unit` is A3.29's rolled standard** (2.06 for the 12 oz, read from group 9's print) carried to each size
  and club pack by A3.30's cost over the 12 oz's, to the cent: the mart's basis for A11.32. `_RECIPE_BASE` keeps names
  and codes only and leaves `COVERAGE_KEYS`.
- **NOT DONE: the paid-date rule stays OFF, and the slipped runs wait for it.** On this build's copack invoices
  (641; $19.4M / $14.6M / $14.0M) `plan()` pays up to 126 / 127 / 9 days past terms by year, against the ledger's
  worst of about 48 (y2) and 79 (y3). The ledger's co-pack purchases are about 30% of $18.1M / $22.7M / $28.7M a
  year, and rise where the platform's fall. Rebuilding the invoices "from the daily ledger's purchases" needs the
  ledger's daily co-pack purchases by co-packer, which the bundle does not print (only the AP runs' totals); a seeder
  that recomputed them would be solving group 9 at seed time. Owed: a spec-side print of the daily co-pack purchases
  by A5.30's co-packer, then the invoices from it, the rule on, and the held co-packer's slipped runs (A5.29's lead).
- **Owner:** session under the autonomy rule, 2026-12-09.

## 2026-12-10 — The owner's rulings of 2026-12-10: A7.32's chance term, the co-pack invoices from the ledger, the wholesale arm

- **A7.32 restated by derivation (e7b9f45).** The centre adds a stocked pair selling nothing in a quarter by chance,
  from registered rows only: E_M[(E_W[exp(-v M W)])^13], v A7.03's units per door-week, M lognormal over A10.16's
  velocity, account and door dispersion, W A10.16's weekly. Derived y1 6.594 + 1.350 -> 7.855%; y2 6.863 + 1.550 ->
  8.307%; y3 7.132 + 2.200 -> 9.175%. Against the 30-seed run's 21 built seeds (0-19, 21): measured 8.061 / 8.524 /
  9.454%, 17(a) bands (z 2.638, k 6) 7.338-8.373 / 7.785-8.828 / 8.565-9.785: inside all three years. Measured runs
  0.21-0.28 pt above derived each year; shown, not closed. The one-seed test stays a strict xfail.
- **Wholesale gross by account (aff54c4, b5a01d2)** is on the expected-red list under U13, shows "off A1.01's ladder
  through A5.38's shares, by account and year:"; the ceiling records the owner's word.
- **Spec 43a55ce: group 9 prints the daily co-pack purchases by co-packer under A5.30** (gate CLEAN, no probe passes);
  vendored (56d4150).
- **Co-pack invoices from the ledger; paid-date rule ON (46ca28b, 59b69b4).** A5.30's two co-packers (SUP-COPACK-01
  the larger, Snack Bites and Dried Goods; SUP-COPACK-02 the spice blend) and SUP-ING-01 for in-house materials. One
  invoice per co-packer per ledger day, its goods the ledger's purchase to the cent: $5.808M / $7.411M / $8.340M.
  No invoice is past the ledger's worst days (28 / 47 / 0, counted as the ledger counts them). Calendar days past due
  reach 9 in y3 where an invoice is paid at its own run; disclosed, not a breach of the measure. The paid-date arm
  leaves the expected-red list (42 remain).
- **Seed 20's crash fixed (b92e414).** The shortfall reason rescale turned negative when the share of SKUs below the
  strong DQ score (17.95% at seed 20) fell under a retailer's data weight; eligible SKUs now take data_defect there.
  It stopped the 30-seed run after 21 seeds. No change at seed 0.
- **NOT DONE — the slip is OFF (0160fab).** Slipping the held co-packer's runs to release plus A5.29's 8-week lead
  (2024-12-13 to 2025-02-26) leaves 174,374 units sold at 8 of 13 sizes with no lot (39% of those sizes' window
  units). Sales are written before costing and do not fall in the hold. `SLIP_HELD_RUNS` keeps the code.
- **NOT MERGED — the costing identity breaks.** Goods billed = COGS + change in stock fails by $25.3M: in-house
  runs (26 SKUs) -$33.6M carry no invoice (materials invoices not built); co-packed (13 SKUs) +$8.3M, the ledger's
  purchases above the platform's co-pack cost (volume is pre-U13). Two owner rulings conflict; brought to the owner.
- **Owner:** session under the autonomy rule, 2026-12-10.

## 2026-12-10 — The costing identity restated as three checks; materials invoices from the ledger; the slip to U10

- **Supersedes the "NOT MERGED" bullet above and the two-check ruling** (spec DECISIONS#u2-guard-trips, owner
  2026-12-10). "Goods billed = COGS + change in stock" assumed a supplier bill per in-house run and is retired. No
  revert to one bill per run; the paid-date rule stays on.
- **Check 1, stock roll-forward by lot.** fct_production_runs gains `lot_cost`, the run's units at lot cost (not a
  bill). Production at lot cost = COGS + change in stock, exact in units and dollars
  (`test_production_at_lot_cost_equals_cogs_plus_the_change_in_stock`); the integrity SQL and the band measure
  (`lot_cost_vs_cogs`) read lot cost.
- **Check 2, invoices reconcile to the ledger by supplier class at $1K.** Spec f3e5104 prints the daily materials
  purchases (ingredients and glass, one class) under A5.22 with A10.19's note; vendored. SUP-ING-01 invoices one per
  ledger day, goods the ledger's purchase to the cent, tied to the latest in-house run completed by then. Materials
  invoices are not expected to equal in-house lot cost: conversion cost is not billed (said in the test). The
  paid-date rule and the worst-days arm cover both classes.
- **Check 3, co-pack invoices vs co-packed lots' cost** is expected-red under U13 (order volume): shows "co-pack
  invoices off the co-packed lots' cost, by window year:". The ceiling is raised by the owner's word.
- **Paid-date tolerance fixed.** A run with nothing held pays every due invoice; a run that holds pays to half a
  cent of its room. A 1e-9 tolerance at $M scale had held one materials invoice nine days past its run.
- **The slip moves to U10's Depends-on** (spec plan), behind `SLIP_HELD_RUNS = False`, under the standing rule: the
  hold's cuts sit inside A5.12's registered share and A1.01 is unmoved.
  *(Corrected 2026-12-25, U10: built on 30 worlds, neither holds. Cinderhaven's own cuts reach 3.53% in 2025 before U11's are written, against A5.12's 3.5, and wholesale invoiced moves by -$128K in 2024 and +$262K in 2025. Runs 51811436452 and 51812697175.)*
- **A7.32's gap, looked for and not tuned.** At seed 0 the derivation gives every stocked pair the full 13-week
  chance of selling nothing. Pairs dark for part of a quarter (17 / 25 / 30% of pairs) sell nothing at 2.29 / 3.05 /
  4.19% against 1.35 / 1.55 / 2.20%: +0.16 / +0.37 / +0.61 pt. Whole-quarter dark pairs run below derived (-0.31 /
  -0.22 / -0.18 pt) and y1's short-week quarters add +0.20 pt. No pair is authorized or exits mid-quarter in the
  measure; never-row voids are 6.0%. The missing term is partly-dark pairs. Signature waits for 30 seeds on main.
- **Owner:** session under the autonomy rule, 2026-12-10.

## 2026-12-11 — The 30 seeds on main (181bcf4): A7.32 inside its band; the AP room measured in goods; Test A red at 10

- **30 of 30 seeds built** at 181bcf4; deterministic, distinct, seed 0 = baseline. Bands pass; costing integrity
  passes.
- **A7.32 at 30 seeds, inside the 17(a) band every year.** Measured mean y1 7.957% (sd 0.810), y2 8.455% (0.833), y3
  9.315% (0.980); derived 7.855 / 8.307 / 9.175%; bands 7.465-8.245 / 7.906-8.708 / 8.703-9.648 (z 2.638, k 6). The
  gap narrows from 0.21-0.28 pt at 21 seeds to +0.10 / +0.15 / +0.14 pt; partly-dark pairs stay the named term. The
  row is ready for signature; not tuned.
- **One materials invoice past the ledger's worst at seed 12** (SINV-002829, 48 days in 2024 against 47). plan()
  measured each held run's room in invoice dollars, so seed-drawn fees (89 invoices, $81K at seed 12) ahead of the
  cut moved it one invoice early. The ledger pays goods: the room is now measured in goods, a fee rides with its
  invoice, and the slack is half a cent per invoice due (the cent rounding's bound). Re-planned seed 12's own rows:
  clean, 6 of 3,288 paid dates move. A fast test puts $20K fees on invoices after the 15th: three breaches under the
  old rule, none under the new. Seed 0's invoices move (paid dates); fixtures re-recorded.
- **Test A (`test_test_a_passes_on_the_replayed_trial`) fails at 10 of 30 seeds** (3, 4, 5, 8, 9, 16, 18, 19, 21,
  29). It left the expected-red list at R1 step 3b (4fe6594) on a pass at seed 0; this is the first 30-seed run since.
  Its cause is not examined here; not tuned. Routed to its owning unit for a ruling.
- **Owner:** session under the autonomy rule, 2026-12-11.

## 2026-12-11 — A7.32's partial-quarter term; Test A's cause found, brought to the owner

- **A7.32's derivation completed (owner, 2026-12-11).** A stocked pair sells nothing in a quarter when it is dark all
  of it, or sells nothing by chance in the weeks it is not dark: E_d[E_M[g(M) ** (weeks - d / 7)]], d its dark days.
  The dark days come from A7.14's durations (log-normal, median 5 days, sigma 1.53, rounded to whole days as the
  seeder rounds them) at A7.15's 0.75 / 1.09 / 1.43 episodes a door-SKU a year, by an exact chain on the days of
  darkness still to run, from the window's first day with none. Each quarter takes its own weeks: 2023's run 12 /
  13 / 14 / 13. The whole-quarter term is the chain's limit, so E[(D - 91)+] (the stationary single-episode rate)
  goes: darkness accumulates from the window's start, and the chain's whole-dark shares, 0.30 / 0.71 / 1.02% a
  year, match seed 0's measured 0.33 / 0.70 / 1.02%. Stocked share 1.808 / 2.514 / 3.621%; centre 7.699 / 8.363 /
  9.404% (was 7.855 / 8.307 / 9.175%). Analytic, from registered rows; no rerun.
- **Against the 30 seeds at 181bcf4:** measured 7.957 / 8.455 / 9.315% (sd 0.810 / 0.833 / 0.980), bands 7.309-8.089
  / 7.962-8.764 / 8.932-9.876: inside all three, gaps +0.26 / +0.09 / -0.09 pt. y1's +0.26 pt is 1.7 standard
  errors; at seed 0 y1's stocked pairs sell nothing in 1.88% of quarters against 1.81% derived. Still left out,
  named: seasonality, the interim story trends (owed U10) and A7.08's ramp on new authorizations (no y1 pair ramps).
  Not tuned. The row comes to the owner for signature.
- **Test A's cause.** The catalogue does not vary by seed: sizes, base products and unit weights are the same at
  every seed. The product-data defect plant does: MISSING_RATES nulls `unit_weight_lbs` for 8% of SKUs on
  DEFECT_SEED's stream, which `init_rng` shifts by the run seed. The pinned gate builds its ladders from
  `unit_weight_lbs`, and only two products hold three sizes (CHP-AS-002 and CHP-SB-003, each with its club pack),
  exactly Test A's two-line floor. A null on any of those six rungs fails it: 0.92^6 = 61% expected, 20 of 30
  observed. Replayed offline at seeds 0-29 with the gate's own functions, the failures are exactly 3, 4, 5, 8, 9,
  16, 18, 19, 21 and 29. The declared `net_content_value` the master has carried since R1 step 2 is never nulled
  and holds the same two ladders at every seed. The gate's size source was kept on `unit_weight_lbs` by the
  2026-12-02 fix (price-point-architecture DECISIONS, "Not changed"), so the change is brought to the owner, not
  made here. Not on the expected-red list.
- **Owner:** session under the autonomy rule, 2026-12-11.
- **Ruled the same day (owner).** A7.32 signed at 7.7 / 8.4 / 9.4% with this derivation (spec 145dc0e,
  DECISIONS#a732-signed); vendored, and a fast parity arm holds group 10's print to tests/door_math.py's. Test A's
  gate switched to the declared net content: the entry below.

## 2026-12-11 — Consumers vendor canon from platform main after the merge, never from a PR branch
- **Why:** main can move while a PR's CI runs (PR #6 landed during PR #5's window); a copy taken from the branch then
  matches no platform commit. FAILURES 2026-12-11.
- **Scope:** every refresh_canonical.py run that feeds a consumer commit (canonical_values.json, supersedes.txt,
  retailer_display_labels.json), all consumer repos.
- **Do not:** point CINDERHAVEN_PLATFORM at a PR worktree for a commit that will be pushed; use a checkout of
  origin/main fetched after the merge, and diff the vendored files against it before pushing.

## 2026-12-11 — Test A's gate reads declared net content (owner); re-pinned at price-point-architecture c6b0d67

- **The ruling (owner, 2026-12-11; spec DECISIONS#test-a-trial-0).** The gate's size ladders read the declared net
  content (`net_content_value`). A product's size is its declared content; `unit_weight_lbs` carries the regen's
  planted missing values, so the gate measured where a defect landed. Dated change in price-point-architecture
  (c6b0d67, its DECISIONS 2026-12-11), reversing the 2026-12-02 remark that the size is still read from
  `unit_weight_lbs`. No threshold moved; the seed-0 verdict is unchanged (PASS either way). A1c's logistics-weight
  guard still reads the weight: 0.32-0.39 across the 30 seeds against its 0.70 bar.
- **Re-pinned:** `PPA_COMMIT` c6b0d67, `PPA_SHA256` e73c60fd; the detached checkout `price-point-architecture-gate`
  moved to it.
- **The test the owner asked for:** `test_test_as_verdict_is_the_same_at_every_one_of_the_30_run_seeds` runs the
  pinned gate's own `test_a()` on `seed_shared.seed_product_master`'s rows at run seeds 0-29, built without a
  database. On the new gate: PASS at all 30. Pointed at the 777c264 gate it fails at exactly 3, 4, 5, 8, 9, 16, 18,
  19, 21 and 29, the run's own failures. Local tier: it needs the pinned checkout.
- **Vendored with it (spec 145dc0e).** A7.32 restated and signed; group 10 prints its centre, stocked share and
  whole-quarter dark share, and `test_a7_32s_printed_derivation_equals_door_maths_own` holds them to
  tests/door_math.py's independent derivation within 0.0005 pt a year.
- **Owner:** Shawn, ruled 2026-12-11; built under the autonomy rule.

## 2026-12-12 — Name scan C/D: the blog rewrites dropped the owner's line; three posts move to published-rule

- **Cause:** the pages changed, not the test. On 2026-12-05 the blog rewrites (lailara-website e41305a, 23c3a10)
  replaced the owner's line, "compiled from … supplier-side experience; confirm in your supplier portal", with "I have
  not supplied X …" on all five experience-class posts. Batch J (ac6c896) also dropped the Retail Link link from the
  SPINS post. The scan reads published_pages.yml's classes correctly. With the line and the link gone, 67 names came
  back.
- **Not restored: the old line.** The rewrite removed it because it claimed experience the author does not have.
  Restoring it would put a false claim back on the page.
- **Restored: the Retail Link citation** (lailara-website#26, merged). The portal still answers.
- **Moved to published-rule** (each cites the retailer's own document, so it left the experience class by gaining a
  source): KeHE codes (KeHE's Supplier Expectations Manual), Kroger codes (Kroger's Lavante claims how-to), Amazon
  Vendor vs Seller Central (sell.amazon.com/pricing). The /blog index clears with them.
- **Still red, owner's ruling owed:** Walmart codes and UNFI codes (only third-party guides; UNFI's help-centre link
  returns 404 behind a bot check, so it is unverified), UNFI vs KeHE (no UNFI source), and post-audit claims (Walmart
  in an h2; only a news source).
- **Owner:** ruled 2026-12-12 that these posts were allowed under #u19-start, and asked for the cause. The class moves
  apply that rule under the autonomy rule, for review.

## 2026-12-12 — Name scan: "unsourced, disclosed" replaces "experience-compiled" (owner; spec DECISIONS#u19-start)

- **Ruling (owner, 2026-12-12).** The disclosure is "I have not supplied X … confirm in your supplier portal". The class is
  renamed "unsourced, disclosed". The "supplier-side experience" line is retired because it claimed experience the author
  does not have. The ceiling stays shrink-only. This corrects the 2026-12-03 ruling.
- **Here.** `name_scan.DISCLOSED` takes the new wording. The portal may be "your supplier portal", "<retailer>'s supplier
  portal" or Walmart's Retail Link; the retired line passes nothing. The route key `experience_compiled` becomes
  `unsourced_disclosed`, and the builder's `EXPERIENCE` becomes `UNSOURCED`. The fixtures test the new line, the named
  portal, and the retired line failing.
- **The loss check.** `test_every_unsourced_page_still_carries_its_disclosure` (pages tier) renders each page in the
  class and names any that lost the line. lailara-website's `src/lib/unsourced-disclosed.test.ts` holds the same line
  before deploy.
- **Website (lailara-website#27).** The UNFI post gains its confirm clause. The `/deductions/codes` footer drops the
  retired line. The post-audit h2 and meta description stop naming the retailer.

## 2026-12-16 — U9's draw gates, registered before the rerun; the owner's rulings on cost, slips and constants

Registered before any world built from this commit is measured (owner, 2026-12-16: "record under DECISIONS, dated,
before the next run"). The run of 2026-12-16 (record 20261216T175321Z) failed three draw gates; these are the fixes.

- **Week sigma (A11.28).** Measured on y1 door-SKU-weeks with no day of a supplier outage
  (`truth.outage_episodes`): A11.28 is the spread of demand, outages are A7.14's planted mechanism. Analytic
  expectation from `seed_scan_data`: the week term is drawn log-normal at SIGMA_WEEK, mean one, on every row; on an
  outage-free window-start row the rate is level x static x seasonal x trend x that term, so the estimator's target
  is 0.30. Synthetic check: 0.29925 (se 0.00015) on 200 worlds drawn at 0.30.
- **Door sigma (A11.27).** The same outage-free weeks (owner accepted, 2026-12-16: outages vary by door and add door
  spread), less DOOR_BIAS = 0.0052, the estimator's mean excess on 200 synthetic worlds drawn at 0.55 (0.55518, se
  0.00030; the 4-world figure of 0.557 was too coarse). Analytic expectation: the door term is drawn at
  sqrt(SIGMA_DOOR^2 - (0.6 x STORE_ACV_LOG_SD)^2) and A7.02's ACV term carries the rest; the stores' realized
  within-cell ACV log-sd is 0.3498 against 0.35 (seed 29's world), so the drawn total is 0.55.
- **Account and catalogue sigmas.** Same outage-free weeks; estimators unchanged (both passed).
- **A7.03 velocity, y1-y3.** Measurement unchanged. Analytic check: the solve makes the expected measured mean equal
  A7.03 on the rows it writes, but A7.15's went-dark rows were deleted after the solve, by `seed_void_patterns`,
  from y3's late weeks (peak season) of pairs picked for recent sales. On seed 29's world, restoring them on the
  seasonal profile moves y3 from 2.9610 to 2.9629 (a lower bound: the pick conditions on positive recent units).
  **Generator fix in U9:** `went_dark_cutoffs()` now chooses the pairs on the expected rows inside `seed_scan_data`,
  before the solve, and their rows after each cutoff are never written (every other row keeps its draw); the guard
  reads the dollars not written. With it, the expected measured mean is A7.03 in every year.
- **Then:** anything still red with the analytic check showing bias is fixed in U9's generator; anything red with the
  analytic check showing none is reported as a 17(a) chance miss with its probability.

The owner's other rulings in this commit:
- **Cost (A3.01, A9.16).** A run is billed at standard x A9.16's level relative to 2025 (A3.01's print) x (1 + A9.17's
  tariff) by completion year; DRIFT_START / DRIFT_END retire. The SKU scale effect stays, as a multiplier. PPV moves;
  U12 re-locks it. Arm: `test_production_runs_are_billed_on_a9_16s_index_and_a9_17s_tariff`.
- **Slips.** A10.07's 11 and A10.19's 13 owed arms move to U10 with the slipped runs. U9 owes no arm.
- **Constants.** DISTRIBUTORS keys to A3.05; terms are DISTRIBUTOR_TERMS_DAYS, A9.11's net 30 (DPI's 21 retires).
  TRADE_SPEND_PCT retires: trade reads A11.29's signed card (`trade_rate`), no trade on DTC. ARCHETYPE_VELOCITY_MULT
  becomes ARCHETYPE_VELOCITY_ORDER. FREIGHT_BASE_RATE_PER_CWT and the two deletion guards are exempt
  (tests/test_costing_freight.py proves the rate cancels).
- **Carry shares, a ruling reversed.** The owner first ruled ARCHETYPE_DISTRIBUTION derived from A10.16's velocity
  draw. Built, it put 33.9% of carry weight on the three hidden gems (2.5% before) and 1.0% on the wide-dead (11.7%):
  the narrowly carried fast seller in nearly every store, the widely carried slow seller off the shelves. The owner
  withdrew it (2026-12-16): breadth and velocity are separate facts about a size, and the gap between them is what
  defines the archetypes. The shares stay; the code holds the midpoints it read (star 0.575, hidden gem 0.10,
  wide-dead 0.475, question 0.12, at-risk and fading 0.325, moderate 0.275), owed to a Tier B row (estimated, no
  source) that says they pick sizes for every banner's assortment, not only the independents'. No world moves.
  **Do not** derive how widely a size is carried from how fast it sells.
- **Freight classes (A5.39, signed 2026-12-16).** NMFC_BREAKS follow NMFTA's Freight Classification Development
  Council density guidelines (2021 edition, read from NMFTA's PDF), all 18 breaks. From 13.5 lb/cuft down the code
  sat one class high (13.5 gave 85, not 77.5; 6 gave 175, not 150) and stopped at 6, with a flat 250 below:
  NMFC_FLOOR_CLASS retires (under the cited scale 250 is 3-4 lb/cuft only). Default 175 for missing dimensions stays,
  Tier B, a story choice. Docket 2025-1's scale (2025-07-19) is noted, not modelled. Moves each SKU's freight shape;
  total freight is rescaled to the landed anchor.
- **Went-dark window (A7.34, signed 2026-12-16).** 6-40 weeks dark by window end, Tier B, no source.

## 2026-12-18 — Owner: U13's two rows signed, small shops' trade to U10, recovery explained before the merge

- **Signed:** "signed — A11.04 and A4.34 as tabled."
- **Small shops' trade:** "U10, in its first rebuild alongside the store-sales fix; both trade checks go on U10's red list with
  exact text. Recorded as an owner exception on cost — U13 owns the tables; this is not a precedent." Not "no trade": A11.29 stands.
- **Recovery, before any merge:** "recovery is 30.8% of disputed dollars in the worlds against A4.07's signed ~34%, a first-order
  row. On the 30 saved worlds, split the 3.2 points by cause — late filings recovering nothing, the evidence mix, anything
  else — and say whether A4.07's blended figure should be re-derived to include late filing or the generator is off. If no test
  holds the world to A4.07's blended figure, add one. If the row has to restate, bring it to me with packet page 11; that one
  waits for my signature."
- **State:** recorded only. Red-list entries, the rows' signature fields and the recovery split are not done (HANDOFF).

## 2026-12-18 — Signed: A4.34, A4.07, page 11; the recovery gate is red under U11 (owner)

- **Signed as tabled** (spec `DECISIONS.md#a407-derived`). A4.07's centre is 32.8%, so `dispute_recovery_blended` now fails as
  `mean 0.3080 in 0.31917..0.33683`. Same 30 worlds, same mean; only the centre moved.
- **That gate is listed under U11, not U10** (owner): after U10's fixes it would pass about half the time until U11 replaces the
  deduction amounts. This supersedes "red under U10" below.
- **U10's first rebuild** takes the ship-notice failure rate to A5.19's 6% and draws proof of delivery for distributor disputes
  (spec `#u13-to-u11`). No generator code changed here.
- **The official re-judge passed** before the re-vendor: record `20261219T022814Z`, 570 acceptance tests at 30 of 30 seeds, 31 red as
  listed, all gates green or red as listed. It read the gate at the old centre, `0.33117..0.34883`.
- **Per-seed recovery limits** restated on that record by the same 1.96 sd rule: strong 0.58423-0.66577, moderate 0.24693-0.30307,
  weak 0.09257-0.15743. They warn and never fail (17(a)).

## 2026-12-18 — Owner: keep both evidence factors; A4.07's mix is derived, not typed (table since signed, entry above)

- **Ruled (owner):** keep the ship-notice and pack-check factors and register them in A4.34, rates keyed to rows where one holds them,
  otherwise marked estimates. Derive A4.07's mix and blend from A4.34's full rule set, late filings included. The distributor
  proof-of-delivery draw is U10's first rebuild; `dispute_recovery_blended` stays red under U10. U13 merges after the signature.
  This supersedes the entry below where it says the row stands and the factors go.
- **Derived from rows alone:** 23.8 / 50.8 / 25.4, blend 32.8% (60 simulated queues, se 0.06). The 30 worlds under the same rules:
  23.8 / 51.3 / 24.9, 32.0% (se 0.3). Putting the worlds' own deduction amounts in the derivation takes 1.1 points off it.
- **Found:** the seeder fails 23.5% of ship notices (85% sent, 10% of those late) against A5.19's 6%. Routed to the same U10 rebuild
  (session call, for review): without it the proof-of-delivery fix alone leaves 30.1%.
- **51% and 57% cannot come out of A4.34.** Perfect documents on today's clerk give 44%. Proposed: leave both, marked typed, to U11,
  which builds the buckets. Sizes and lapsing signatures: owner queue 20261218-2300.
- **Do not** re-centre the gate on a world, or move an estimate in A4.34 to bring the blend nearer 34% or nearer the worlds.

## 2026-12-18 — Recovery against A4.07: the row stands, the generator is off (finding; the fix's unit waits on the owner)

- **Split, 30 saved worlds, 34.25% (A4.07's own arithmetic) to 30.80%:** evidence mix under the signed rules, slow filing
  included, +2.0; late filings recovering nothing -0.9; the generator's departures from A4.34 -4.5; luck of the draw 0.0.
  The dispute step was replayed on all 30 and matched every stored filing, tier, outcome and dollar first.
- **The departures.** `seed_disputes.plan` also marks retailer disputes down for a missing or late ship notice and for the pack
  check, which A4.34 does not name, and draws no proof of delivery for distributors, which A4.34 does not exempt. The
  signature table said A4.34 registered the code unchanged. It left those two factors out.
- **Under A4.34 as signed** the same filings give 35.3% (se 0.4), late filings counted, at a mix of 33/45/23 against A4.07's
  30/45/25. Expected values on the saved worlds, not a rebuild. So late filing is no reason to restate A4.07.
- **The gate** `dispute_recovery_blended` (`tests/recovery_blend.py`) fails: mean 0.3080 in 0.33117..0.34883. Committed at 922ab87 before it ran: every dispute, late ones
  too, centre read from the vendored row, width the whole family's (k = 17, session call, for review). Scan revenue's three
  red widths restate at k = 17; their means do not move. `tests/retest.py` now measures a gate added since the run.
- **Waits on the owner:** which unit makes the fix (owner queue 20261218-2100). Recommended: U10's first rebuild.
- **Do not** restate A4.07 to what a run measured, or pick among readings of the evidence rules by which lands on 34%. The
  signed rules may still land slightly over the gate's band (about 1.3 points against 1.1); that goes to the owner.

## 2026-12-18 — U13's 30-seed run, and A4.14's trade judged in exact parts (ruled by the reviewer, for owner review)

- **The run.** Code 3e6c46e, record `20261218T205956Z`, two databases, 5 h 26 min (Part 1's estimate was 2.5 to 3.25 h;
  seeds took 727 to 2,228 s, memory the likely cause, not proven). 30 of 30 built, deterministic, distinct, seed 0 = baseline.
  Two things failed: `a104_scan_revenue` in all three years (means $48.99M / $61.20M / $66.36M against the identity's
  $45.67M / $57.17M / $61.91M; U10's, below), and the trade-share test at seeds 16 and 28.
- **The trade-share test was a faulty ruler, and passed by offset.** It divided trade received by 2025-12-31 by orders placed in
  the window, within a quarter point of 14%. The card on what the world sells is 14.87% of all gross at 4.4%
  direct-to-consumer; small accounts' unwritten trade took 0.24 off, and receipts the seeders clamp to 2026-01-02, which the test's date
  cut dropped, another 0.4 to 0.6. The 2026-12-17 quarter-point call is superseded. The test had left the red list by that offset.
- **Now** (`tests/trade_share.py`): every remittance pays one account's orders of one month and carries A11.29's vendored card
  for the ORDER year, to the cent; small accounts have their own arm; A4.14 has its own, with no allowance but the stored
  half cents. No cross-seed gate is owed: the check is exact. Two arms fail until U10: small accounts at $0 against about $267K,
  and 14.63% against 14%. Listing them, and where small accounts' trade is written, is the owner's (queue 20261218-1640).
- **`tests/retest.py`** reruns named tests on a finished run's cached worlds, and `seed_runs.py --judge RUN --retested OUT` judges
  the run with them in place of the tests they replace. It refuses if a file that makes a world changed, a seed is
  missing, a world differs, or the red list is not the one retested under.
- **`tests/acceptance/expected_red_gates.json`** is the red list for cross-seed gates: exact mean and band at the ruled 30 seeds.
- **Do not** judge A4.14 by the card at the world's own direct share: that holds at any share, so it cannot fail.

## 2026-12-18 — Owner: store sales and the co-pack check move to U10, and open it

Each is on the expected-red list under U10 with its exact failure text. U10's start brief opens with these two, in this
order, before any other U10 work. The reason: U10 already rewrites the data both fixes touch, so it is one rebuild, not two.

1. **Store sales.** Units by each product's own price and size, never-stocked products counted, pace by chain per the
   registry. Rerun U9's velocity and no-sales checks after. If the 2026-12-16 velocity ruling has to change, show the
   owner first.
2. **A5.22's 30%.** Show the co-packed share on all three bases (real units, sauce-equivalent units, cost) and what each does
   to the ledger's purchases, the hold date and the owners' note, before anything changes. The owner rules it.
- **Do not** lower the pass mark on `a104_scan_revenue`, or pick a basis for A5.22, to turn either check green.

## 2026-12-17 — U13: the company's character (session calls and reviewer rulings, for owner review)

- **Growth is judged on each channel's own registered rate (ruled by the reviewer, for owner review).** Small accounts
  shrink in 2024 (A5.38) and the own site grows 6.15% in 2025 against the ladder's 15%, so one company rate for all five
  channels failed signed rows. A flat channel still fails.
- **Amazon's pack fee is charged at each listed size (ruled by the reviewer, for owner review).**
- **Landed-cost layers follow A3.01 (session call).** The standard cost is already at January 2023 prices; costing was
  discounting 2023 a second time, and freight-in and overhead were a share of revenue. Both are now A3.01's shares of
  standard cost, moving on the same price path. `raw.sku_costs`' landed cost is A3.01's ratio, not a random 10-25%.
- **Disputes go through one clerk's queue (plan U13; session calls on what the rows leave open).** One capacity for both
  wholesale channels, largest first each month. Last year's unfiled backlog is dropped after March (A4.11). Costco and
  DPI register no window, so they have no late filing. A late filing recovers nothing.
- **A11.32's gap is checked in two halves, no tolerance (ruled by the reviewer, for owner review).** The session proposed
  a tolerance; it was refused, because older stock can only lower the gap and the world sat above the row in two years.
  The world's Amazon units at A3.01's layers now give the row exactly, and the costing layer's own gap bridges to it by
  lot lag, scale effect, freight-in and overhead allocation (`tests/amazon_gap.py`). Both halves were chosen after the
  result was seen; neither adds an allowance.
- **Recovery by evidence tier reads disputes filed in time (ruled by the reviewer, for owner review).** A4.07 says what
  evidence earns; A4.10 denies a late filing whatever its evidence. A hard check recomputes lateness from dates at every
  seed (`tests/late_filings.py`). Centres are unchanged; the width is re-measured on U13's close run (17(a)).
- **A deduction's deadline is its account's A4.10 window**, not a random 30 to 90 days; none for Costco.
- **Overhead follows each size's own cost (session call).** A flat amount a unit put three snack singles' landed cost
  above UNFI's price (invariant 1). It changes Amazon's overhead allocation, which the bridge above accounts for.
- **Scan revenue keeps its pass mark on total dollars, and its miss is a generator fault (ruled by the reviewer,
  2026-12-18, for owner review).** `a104_scan_revenue` judges each year's dollars against group 10's `scan_identity` as
  a cross-seed mean at 17(a)'s width. It passed on six seeds at +4.6%, +3.2% and +4.1% only because the width was wide. The
  session asked to drop the pass mark and was refused: the total is the check that catches the fault.
  - **The fault, from U9.** A7.03's units are 12 oz sauce units. `seed_scan_data` sells them as real units of every size
    and charges each size's own shelf, which adds 7 to 8%. Never-stocked and went-dark pairs take units 6 to 7% down.
    Every banner also sells at one level, where A7.03 registers it by channel; banner mix adds about 3%.
  - **What prints** (`tests/scan_revenue.py`): units, banner mix and size mix by year, multiplying to the total, and
    door-SKU-weeks closing exactly at every seed. No cutoff is stored for a went-dark pair, so its dark weeks are those
    after its last row, held to the range a cutoff is drawn from. The terms carry no pass mark.
  - **Widths.** The three are judged at the whole family's width (k = 16); every other draw at k = 13, without them.
  - **The fix is U10's first work (owner, 2026-12-18)**, below.
- **Amazon and the small accounts draw on seeds 970 and 990.** Both had shared a seed with an earlier stream.
- **The co-pack check moves to U10 (owner, 2026-12-18)**, below. The reviewer's approved fix to the ledger's co-pack
  share stopped at its own condition: the catalogue does not give A5.22's 30% of units (spec DECISIONS#u13-rows).
- **A test was retired.** `test_the_gather_runs_the_same_with_the_channel_tables_empty` assumed the Amazon and
  small-account tables are empty; U13 fills them.
- **The roster is drawn once (session call).** `seed_roster.plan` holds A9.04's heads with no empty seat, A9.07's turnover
  and opening tenure. A role with no registered tenure takes the one its own turnover implies. It writes no table; U11 reads it.
- **The error ceiling's search is written, not run.** No seeder reads the multiplier until U11, so it refuses until then.
- **Findings for later units.** Group 9 prices the small tier at 4.60 whatever the order size. Faire's fees land by
  payment date, 60 days after the order, so a year's fees trail group 9's accrual. U11 takes its converted accounts out
  of the 2025 background count.

## 2026-12-17 — U9 closes: the 30 seeds pass, trade's built-world share goes red to U10, inline numbers held to a list

- **Owner rulings (2026-12-17):** A7.35 signed as written. The trade gap routes to U10 (own-site DTC volume to
  A8.01's 10%) and U13 (Amazon); its acceptance test is written now and listed red under U10, the later of the two.
  Also to U10: distributor payment dates read A9.11's days instead of `seed_distributor`'s inline 28-60 draw, and no
  production run below A5.29's run floor (seed 3 wrote a one-unit run). The coverage gate scans inline numbers.
- **Dated note, 2026-12-19:** the spread means below were published before the rule that truth-derived values never leave the
  runner. None is published after it.
- **The 30 seeds at b3dd4cb (tree = main 0779133):** every draw gate passes (sigma_week 0.2999, sigma_door 0.5498,
  A7.03 velocity 4.017/3.695/2.964, account 0.706, velocity spread 0.921). One acceptance test failed at seed 3 only:
  the cost-path arm's 0.05% spread met a one-unit lot billed to the cent ($2.83 for $2.8324). The arm was fixed to
  allow a cent a lot (PR #15); the price path was right.
- **Trade on the built world (seed 0):** A11.29's card is exactly 14% of all gross on A5.38's registered mix. Built,
  it reads 14.74% in the window: direct-to-consumer is 0.7% of all gross against A8.01's 10% (Shopify about $0.23M a
  year, Amazon unbuilt). Small accounts are not the cause: their sales and trade are both absent, at the rate every
  other non-Kroger account carries.
- **Call (mine, for review):** `test_trade_is_a4_14s_share_of_all_gross_on_the_built_world` judges one world with a
  disclosed half-width of a quarter point around A4.14, not 17(a)'s cross-seed width. The cross-seed gate joins
  `tests/seed_runs.py` with U10, when it can pass: a red mean gate added now would join 17(a)'s family and widen
  every other gate's z (k 13 to 14). Reversible.
- **Inline numbers:** the coverage gate's new arm holds every int or float written inline in `generation/seed_*.py`
  (outside module-level constants, subscripts, 0 and 1) to `generation/inline_literals.json`, keyed by enclosing
  def and value. A new or extra one blocks; so does a list entry the code no longer has. 577 at creation;
  `INLINE_CEILING` in tests/test_anchor_coverage.py holds the total from rising.
- **Do not** add an entry to `generation/inline_literals.json` or raise `INLINE_CEILING` to pass the gate. A new
  number in any seeder (`seed_all`, `seed_config`, `seed_copack`, `seed_costing`, `seed_distributor`, `seed_dtc`,
  `seed_product_master_history`, `seed_retailer`, `seed_scan_data`, `seed_shared`, `seed_void_patterns`) becomes a
  module constant and a COVERAGE_KEYS entry: keyed, exempt or owed.

## 2026-12-17 — U9's price checks run on the world; the password leaves standing variables

- **Invariants 1, 2, 3 and 7 on the built world (owner, 2026-12-17: "build it in U9").** `tests/price_invariants.py`
  builds a row per SKU x account x window month from `raw.price_history` (retail wholesale and A3.08's everyday
  shelf), distributors' order lines (one price a SKU-year) and `costing.fct_product_costs` (COGS = manufactured;
  landed adds freight-in and overhead). A3.06's bands and A3.05's margins are parsed from the vendored rows.
  Invariant 3's ceiling binds in y3 only (U9 start ruling 1, 2026-12-02); U7's interim "every year" is retired. At
  seeds 0 and 3, invariants 2, 3 and 7 hold.
- **Invariant 7 within a cent.** Both the natural list and a distributor's price are rounded to the cent from one
  exact list, so they sit up to $0.0074 apart on the world (492 of 4,212 rows off by under a cent). The check is
  now |price - list x (1 - margin)| <= $0.01; the planted case moved from $5.01 to $5.02.
- **Invariant 1 breaks only where a size has no dimensions on file.** A5.39's default class adds a freight penalty
  ($1.54 a unit on CHP-SC-002-L), and that size's landed cost ($5.29) passes UNFI's price ($5.27) in 2023-24 at seed
  0; seed 3 has no case. The test passes when every invariant-1 breach is such a size; the ledger row that answers
  it is U11's (`price_invariants.OWED`). Not on the expected-red list: a red that passes at some seeds would fail
  the 30-seed run.
- **Promo retail and the promoted club wholesale (invariant 4) go to U11**, where the promoted shelf is built.
- **The trade test's quarter-point width is accepted (owner, 2026-12-17)** until U10 adds the cross-seed gate.
- **The `postgres` password:** `check_canonical.py`, `export_revenue_truth.py` and `query_canonical.py` take it at
  a prompt for each command (getpass), never from the environment or `.env`. The owner removes it from the user
  environment; rotation is U12's last consumer-login step (spec DECISIONS, known exposure of 2026-12-17).
- **Do not** read a database password in any script in `scripts/`, `generation/` or `tests/` from a standing
  variable or `.env`: take it per command, at a prompt or from the harness's own values (`tests/harness.env`,
  which holds only throwaway harness credentials).

## 2026-12-14 — The 30 seeds at c123865: A7.32 inside its signed bands; Test A PASS at all 30

- **30 of 30 seeds built** at c123865; deterministic, distinct, seed 0 = baseline. Costing integrity passes at every
  seed, seed 12 included (the goods-room fix of 2026-12-11 holds). A7.33 = 0 at every seed.
- **Test A at 30 seeds:** `test_test_a_passes_on_the_replayed_trial` and
  `test_test_as_verdict_is_the_same_at_every_one_of_the_30_run_seeds` pass at all 30 on the net-content gate
  (c6b0d67). At 181bcf4 Test A failed at 10.
- **A7.32 against its signed row (spec 145dc0e):** measured mean y1 7.957% (sd 0.810), y2 8.455% (0.833), y3 9.315%
  (0.980); centre 7.699 / 8.363 / 9.404%; bands 7.309-8.089 / 7.962-8.764 / 8.932-9.876 (z 2.638, k 6). Inside
  every year; gaps +0.257 / +0.092 / -0.089 pt. Not tuned.
- **Dispute recovery:** the three cross-seed means pass (weak 0.1233, moderate 0.2724, strong 0.6236). Single seeds
  fall outside the per-seed spread at 2, 10, 19, 20 (weak), 10, 15, 23 (moderate) and 17 (strong); the gates are
  on the mean, as registered.
- **Run notes.** Resumed from the inputs-hash progress file after each stop (Docker quit; the owner's two pauses).
  Saved seeds were kept; only seeds in flight at a stop were rebuilt.
- **Owner:** run under the autonomy rule, 2026-12-14.

### 2026-12-11 — Batch /improve: README Quick start fixed; owner calls left as safe defaults
- **Decision:** Fix the README Quick start and canon pointer on branch `claude/improve-2026-12-11` (local only, not
  merged); leave every owner-class item unchanged and list it under Needs you.
- **Why:** The Quick start failed at each step: the container started before the dump existed, a bare
  `docker compose up` fails on the harness services' `${HARNESS_PG_*:?}`, `dump_flyio.sh` requires `DUMP_USER`, and
  `check_canonical.py` reads only `DATABASE_URL`/`POSTGRES_PASSWORD` from the environment (empty by default). The
  check step unsets `DATABASE_URL` so an ambient production URL cannot be used. The canon lines now follow
  `reference/CINDERHAVEN_CANONICAL.md`'s own header: the YAML is the SSOT, the .md its human view.
- **Safe defaults taken (owner's call, not decided; CLAUDE.md, badge and ACTIVE ARC resolved 2026-12-12, entry below):** CLAUDE.md left as is (stack section still template text;
  design-system path `../lailara-design-system/` does not resolve; the real file is
  `../../reference/lailara-design-system/LAILARA_DESIGN_SYSTEM.md`). dbt docs badge left pointing at a 404
  (re-enabling Pages is a publishing call). PLAN's June ACTIVE ARC not restructured. The four 2026-07-29 DECISIONS
  on `origin/claude/cinderhaven-verify-enrich-het3l0` not ported (canon rulings). No branch deleted.
- **Scope:** README.md, scripts/dump_flyio.sh (echo only), PLAN/HANDOFF/DECISIONS.

### 2026-12-12 — NEEDS-YOU #20, #42, #44: the calls made under the fix brief
- **Decision:** Fix #20, #42 and #44 in the docs on branch `claude/improve-2026-12-11`; keep the local container on
  5432 and warn about the fly proxy instead of remapping its port.
- **Why:** The owner approved the items in advance (NEEDS-YOU fix brief, 2026-12-12); the port remap is a dev-setup
  change, not a doc fix.
- **Scope:** README.md, CLAUDE.md, PLAN.md, HANDOFF.md, DECISIONS.md. Per item:
- **#20, port.** The brief asked for the local container's non-5432 port. There is none: `docker-compose.yml` maps
  the `postgres` service `5432:5432`; only the harness instances use 55432 / 55434, and they hold DDL-rebuilt
  worlds, not the restored dump `check_canonical` validates. Remapping the service is a dev-setup change (init,
  `dump_flyio.sh` hint, every reader of the port), not a doc fix, so it was not made. The README now says the
  container shares 5432 with a fly proxy and to close the proxy and confirm the listener first. The documented
  local default `postgres` stays; no other credential value was added. Open for the owner: move the container to a
  non-5432 host port (e.g. `127.0.0.1:5433:5432`) and default the README's PGPORT to it.
- **#42.** CLAUDE.md's stack section now lists what the repo runs (requirements.txt, docker-compose.yml, cinderhaven/,
  orchestration/, .github/workflows/); the design-system path points to
  `../../reference/lailara-design-system/LAILARA_DESIGN_SYSTEM.md`, checked to exist. PLAN's ACTIVE ARC restated to
  the regen's U9 from the spec plan's status lines and this HANDOFF; the June text moved verbatim to Arc history.
- **#44.** The dbt docs badge (github.io, 404) is removed; the in-repo `docs/dbt-docs/index.html` link stays.
  Re-enabling Pages was not done: it is a publishing call.
- **Owner:** session under the NEEDS-YOU fix brief, 2026-12-12, for the owner's review.

## 2026-07-29 — Four canon rulings from the July enrichment arc (ported 2026-12-14)

Ported verbatim from PR #3 (branch `claude/cinderhaven-verify-enrich-het3l0`, commit e7c7345) under the owner's
2026-12-14 merge sheet (A6); the PR is closed without merging its HANDOFF entry. The figures are as of 2026-07-29;
current values live in `reference/canonical_values.yml`.

### 2026-07-29 — Default period for any unqualified "annual" figure is cy2025
- **Decision:** When canonical states a figure without a period, it means
  cy2025 (2025-01-01 … 2025-12-31). Every other period is a named variant,
  not a discrepancy.
- **Why:** Tools kept reading as "failing" against canonical when they were
  measuring a different window, not a different number — every prior headline
  figure was silently trailing-36-months (e.g. DIO 127.3=t36m, cy2025=134.6).
  cy2025 is chosen over other defaults because scan data ends 2025-12-27, so
  trailing-12-months resolves to the identical window — it collapses two
  candidate defaults into one definition instead of leaving rival readings.
- **Scope:** global — `reference/CINDERHAVEN_CANONICAL.md`,
  `reference/canonical_values.yml`, every downstream tool citing canonical.
- **Do not:** cite a canonical figure without its period; treat a
  named-variant period as drift.

### 2026-07-29 — There are five margin lines; always name the basis
- **Decision:** Cinderhaven has five distinct, all-real margin figures —
  gross-at-standard (51.98%), contribution after commercial costs (49.01%),
  gross-at-landed (~43.5%, legacy), loaded-at-standard (42.5%), and
  loaded-at-actual (42.3% blended). Cite the basis with the number, always.
- **Why:** They differ because a CFO expects them to (COGS-narrow vs
  fully-loaded contribution are different P&L lines). Presenting one without
  its basis reads as the can't-keep-numbers-straight defect this warehouse's
  canonical exists to kill. Loaded-at-standard is flat by construction (frozen
  standard); loaded-at-actual carries the PPV compression.
- **Scope:** global — anything quoting Cinderhaven margin.
- **Do not:** compute margin from `manufactured_cost_per_unit` and call it the
  loaded margin (that is loaded-at-actual, not -at-standard); modify
  `raw.sku_costs` wholesale/cogs to hit a spread target (moves every published
  margin).

### 2026-07-29 — contract-to-cash's uncollected-receivables copy is wrong
- **Decision:** The narrative attributing part of the invoiced-vs-collected
  gap to uncollected receivables must be rewritten. Uncollected receivables
  are **$0** by construction.
- **Why:** `invoiced == gross_payments` to the cent because
  `generate_remittances()` partitions every order into exactly one
  retailer-month remittance and `net = gross − total_deductions`; the schema
  has no aging bucket, bad-debt, or unpaid-invoice concept. The entire gap is
  trade allowances, deductions, chargebacks, and a timing residual.
- **Scope:** contract-to-cash hero copy; any tool implying AR.
- **Do not:** present AR as a number; it is absent-structural, not zero.

### 2026-07-29 — The 22–55% SKU-margin-spread target was invented; retire it
- **Decision:** The "roughly 22–55%" SKU loaded-margin spread target is
  retired as unsourced. The criterion is **width ≥ 30 points, position
  inherited from `raw.sku_costs`**. Achieved and canonical: 25.81–60.94%
  (35.1-point width).
- **Why:** The target was an invented illustration of "wide spread," same
  class as the trade-spend trajectory and best-seller-worst-margin claims
  already retracted. What mattered was width, and the build exceeds it. The
  position is inherited from frozen wholesale/cogs; the only way to move it is
  to modify protected pricing data, which moves every published margin.
- **Scope:** cost-side SKU margin; `fct_product_costs`.
- **Do not:** treat a red check against the old 22–55% as a real failure — the
  check is wrong; this decision is the fix.

## 2026-12-20 — Retire "~$300K/yr" short-ship prose; $300K/yr token, not bare $300K or net-60

Owner ruling (OPEN-ITEMS #5): retire the canon's "~$300K/yr" short-ship wording and add `$300K` and `net-60` as retired tokens. The two rows now print $296K/yr (`shortship.total_cost_annual` 295,900). **Decided for owner review:** the token added is `$300K/yr`, not bare `$300K`, and `net-60` is not added. A fleet scan found both bare forms in legitimate use: `$300K` as a number-format example in otif-blind-spot, where-the-money-comes-from and remittance-stub-parsing tests and docs; `net-60` as a real payment term in two blog posts and in vendor/realism/anchors.yml (Faire terms). Either would fail those builds on their next canon refresh. The yml's own rule says a token is a rendering that cannot collide with live text. The Ten Decisions' own check (its PLAN.md grep) still covers its Net-60 regression.

## 2026-12-20 — The compose container moves to host port 5433, this machine only

Owner ruling (OPEN-ITEMS #35, closing NEEDS-YOU #20 and the 2026-12-12 "open for the owner" note): `docker-compose.yml` maps the `postgres` service to `127.0.0.1:5433:5432`. Host port 5432 is left free for a manual flyctl proxy to production, so a localhost:5432 connection can no longer reach the container by mistake or the proxy when the container was meant. The file stays: `tests/test_local_db.py` reads it. Nothing in the repo connected to the container's port (README's Quick start uses native PostgreSQL on 55440; the harness uses 55432/55434; scripts that default to 5432 mean the proxy). CLAUDE.md's stack line updated.
- **Do not:** map any local service back to host 5432.

## 2026-12-20 — A vendored canon copy comes from a named platform commit, byte for byte

- **Why:** the 41-repo refresh showed two ways a copy's provenance goes wrong: line-ending conversion changes its hash, and
  the `platform_head` stamp inside the JSON is the commit the generator ran on, not the commit that holds the file.
- **Scope:** every repo that vendors the canon. That covers `canonical_values.json`, `supersedes.txt` and
  `retailer_display_labels.json`, and the pins that record them: graded-answers-audit `reference/PIN.json`,
  cinderhaven-promo-response `reference/VENDORED_AT.json`.
- **Do not:** hash or pin a copy taken through a Windows checkout or `git archive`; use `git show <commit>:<path>`. Do not
  cite `platform_head` as the commit a copy came from. Do not refresh a pinned repo without moving its pin in the same commit.
- Session call, for owner review.

## 2026-12-20 — No fan-out across the private repos before 2027-01-01 (owner)

- **Why:** the refresh used up the private repos' included Actions minutes for December.
- **Scope:** any batch of pushes, PRs or merges across the organization's private repos. The six older refresh scripts
  (lailara-website, retail-readiness-scorecard, decompose-sales-penetration, sku-rationalization-framework,
  doormath-sales-penetration, data-differences-tool) wait until then.
- **Do not:** start a fleet-wide change without checking the organization's Actions usage and budget first.
- **Amended 2026-12-24 (owner):** "The "no private-repo pushes before January 1" freeze is lifted for anything go-live needs. Still batch pushes so they do not fan out, and say the billed total before a batch. If the
  $10 Actions budget gets in the way of go-live work, stop and tell me; I will raise it." The six older refresh scripts, Pillow and the U22 text "can still wait for the free minutes". January 1 is not a go-live
  date: "The data goes live when U10, U11 and U12 are done and signed, not before and not on a calendar."

## 2026-12-24 — Tests and offline scripts run on GitHub by hand, and a drawn value cannot leave (owner)

Owner: nothing heavy runs on this PC, and before U11's first push the truth filter must cover every new test and sizing
script, proven on a planted failure. World builds are `seed-runs.yml`'s. `by-hand.yml` runs the rest, each its own job.

- **Why:** a failed test's message, or a sizing script at a built world's run seed, can print an answer-key value in a public log.
- **What holds it:** a test run sends counts, and for a failure its name, line and exception type. A script's text and fixtures are
  sent only if no function in `tests/answer_key.py`'s `DRAWS` ran at run seeds 0 to 29, in it or in a process it started.
  `ci.yml`'s fast tier goes the same way.
- **Do not:** add a generator function that draws or reads the answer key without putting it on `DRAWS`; run pytest or a script
  straight from a workflow step.
- **Known limit:** a script that works a hidden value out by itself, calling none of those functions, is not caught. Reading the
  script before its run is still needed.
