# Cinderhaven Data Platform — Decisions Log

Permanent record of choices that should survive session turnover.
If a decision is reversed, strike it through and add the replacement
below — don't delete.

---

## 2027-01-02 — U12: the rebuild's refusal stays, and opens for one named go-live (owner ruling)

- **Owner:** the refusal stands by default and opens only for one go-live named in the owner's line. The step is not deleted.
- **How:** the first step of `deploy-costing.yml` still refuses every production run unless `GO_LIVE` in that file names a day, the person starting the run typed the same day, it is that
  day in New York, and the run is on `main`. `GO_LIVE` is committed empty. It replaces the earlier plan to delete the step in the dispatch commit (2026-12-23 entry, "The refusal stays").
- **A second run after a good one:** the drop guard refuses it, because the new raw tables do not match `RAW_REFERENCE_COMMIT`. The commit that moves that pin also empties `GO_LIVE`.
- **Not changed:** every other step, secret, guard and test. `tests/test_generation_paths.py` runs the step in each case that must stay shut, and the one that opens.
- **Do not merge** before the owner's go-live line.

## Format

Each entry:
- **Date** — when decided
- **Decision** — one sentence, imperative voice
- **Why** — the reasoning, including what was tried and rejected
- **Scope** — what this applies to (file, chunk, deliverable, or "global")
- **Do not** — explicit anti-instructions, if any

---

## Infrastructure & Ops

### 2026-12-31 — The error ledger's last step is on, built privately (owner)

Owner: "Build the ledger's last step and prove it on GitHub, on the published dataset, with a planted break first. Change no signed row." And: "A6.17 repeat errors: don't plant them. Ask me separately."

- `seed_error_injection.LEDGER_ON` is True. It fills `raw.error_events`, `truth.injection_ledger`, `truth.injection_consequences` and the ledger ids of `truth.setup_errors` and `truth.lot_errors`. No other table changes.
- `test_every_line_shipped_over_is_a_row_in_the_ledger` is off `expected_red.json`, and the put-back test is off `expected_red_disaster_1.json`, which is empty now. The last line of `OWED_BY_U11` on the step goes with it. `price_invariants.OWED` keeps its line on the retailer's stale file: the row is written, and invariant 10 does not read it yet.
- **Do not** plant A6.17's repeats, merge this or run the 30 datasets on it before the owner has settled A6.11, A4.02 and A6.26, which the ledger is read against.
- **Settled the same day** (owner): "Signed, keep all." The three rows keep their figures. A6.11 and A4.02 are signed again on new words (spec c3783bc). A6.17's repeats stay unplanted.
- **Accepted by name, for this close only** (owner, 2027-01-01): the put-back test fails in datasets 3, 4, 12 and 19. Each subscription order missing against A8.02 is one the hold left unplaced, shown on a private run. The same test fails in other datasets too, for the same cause; the owner accepted those by name on 2027-01-01, and that record is private. No test, range or list changes.

### 2026-12-31 — The close's averages: 29 of 30, dataset 1 stopped; six accepted out of range, by name, for this close only (owner)

Owner: "Six averages: accepted by name for this close only, shown at full size, no range widened, no row changed." And: "Dataset 1: left out of this close. Say '29 of 30, dataset 1 stopped' wherever the averages appear. Keep the 85% floor."

Read in private run 52903808310, 29 of 30, dataset 1 stopped. The platform's own verdict there is FAIL, and accepting the six does not change it.

| Average | Reads | Allowed |
|---|---|---|
| `a511_internal_fill[y3]`, 2025 fill, % | 94.8385 | 93.801 to 94.602 |
| `a512_fill_failure[y3]`, 2025 units shipped short, % | 4.7936 | 5.137 to 5.863 |
| `a912_finished_goods[y3]`, 2025, $M | 2.5424 | 2.574 to 2.674 |
| `a912_q4_build[y3]`, 2025, $M | 0.7367 | 0.239 to 0.735 |
| `a101_wholesale_invoiced[y3]`, 2025, $M | 42.2594 | 41.916 to 42.178 |
| `a414_recorded_trade_share`, % | 14.0029 | 13.997 to 14.0026 |

- **The eight deduction-spike checks** read built datasets there for the first time, and pass.
- **Seven more averages are out of range** and already on the list until U11: own cuts in all three years, short-shipped in 2023 and 2024, scored in full in 2024 and 2025.
- **None of the six joins `expected_red_gates.json`.** An entry holds the words of 30 datasets, and 29 built.
- **Do not** read this as an answer for a later run: the acceptance ends with this close.

### 2026-12-31 — Seed 0 recorded on the rows signed for the close (ruling 20261228-1600, reviewer, for owner review)

- **Recorded from private GitHub runs** 52685485922 and 52903808310, which agree table for table, as does the second run's repeat: `world_hashes_u11.json` and `costing_world_u9.json`. 44 of 84 tables moved; the set of tables is the same.
- **Store sales moved, the stores and the distribution log did not.** The calibration key was registered for these store sales on 2026-12-30, so no bias run is owed.
- **It answers one red,** the old costing copy: `test_seed_costing_moves_nothing_but_due_and_paid_dates`.
- **The rows** are spec main 5bfb5ac, vendored by the spec's own vendoring job. Datasets 4, 11 and 19 are accepted without disaster 1, as the owner ruled on 2026-12-27.

### 2026-12-30 — The eight deduction-spike checks have their expected values (owner's order; ruling 20261230-1840, reviewer, for owner review)

Owner: "Then draw the eight expected values on GitHub." Drawn once, in private run 52841961583, after the registration landed on main (PR 133).

- **What was drawn:** 64 datasets, seeds 1870 to 1933, 30 redraws in each. The eight values run from 1.3976 to 1.4033, against A7.19's 1.4; the largest standard error is 0.0020.
- **The file** is `tests/fixtures/spike_expectation.json` as the run wrote it, sha256 92cdb55ba7d74ee6cb3ef975133da6ff9539445b427ca7160d79c4fcfea4ce06.
- **The order of things changed:** the rule was to draw after U10 closed. The draw came before U10's close table was signed, on the owner's order of 2026-12-30.
- **Nothing has been judged yet.** The eight checks stop waiting with this commit, but have read no built dataset. The next full run is the first that does.
- **Do not** draw again. If the build changes before the close run, the drawn values go back to the owner. The script changes only by a ruling; here only its docstring did.

### 2026-12-30 — The store-sales calibration is registered for the signed rows' store sales (owner's run; rulings 20261230-1420 C and 20261230-1800, reviewer, for owner review)

Owner: "Run the store-sales calibration on GitHub now, privately." Private run 52838398469, on datasets 0 to 29, 210 redraws in all for each constant.

- **Both constants read the same at four decimals, so only the key moves:** `WEEK_BIAS` -0.0005 (mean 0.29953, se 0.00012) and `DOOR_BIAS` -0.0038 (mean 0.54615, se 0.00109).
  All four planted door spreads were caught.
- **The door reading sits on the rounding edge:** -0.00385 before rounding, as it did when it was registered. The step to -0.0039 is about a tenth of its standard error.
- **`CALIBRATED_ON`** (`tests/scan_draws.py`) is now the key of the published dataset's store tables on the signed rows. Neither constant changes.
- **Do not** register a key from a run where either constant reads another value: that goes back to the reviewer.

### 2026-12-30 — A4.01 is judged on the average of the datasets (owner)

Owner: "the A4.01 test judges the 30-dataset average, within 0.125 of a point, as the signed row says. Take it off the expected-failure list."

- **Three gates, `a401_deduction_rate` by window year** (`tests/rate_queries.py`, `tests/seed_runs.py`): the average over a round's built datasets, inside the row
  give or take an eighth of a point. The room is the one the test always had. It does not widen with the datasets' scatter, and no other gate's width moves.
- **One dataset is read, not judged.** Its test fails on a year with no gross, a year with no deduction of the row's types, or a reason nobody mapped.
- **Every dataset's rate is printed on every run, in the runner's own log.** It never reaches a public log: less the structural part, it is the drawn errors' own.
  So the gates are truth-side, and only pass or fail leaves.
- **Known limit:** between full rounds nothing checks the rate, and no test fails on the published dataset alone.
- **The lanes cannot judge it.** Their truth job stops a world before the fines are written, so the reading stops there with an error. A build with a disaster on never goes that way.
- **Do not:** put the room to one dataset again, or print a dataset's rate where the public can read it.
  One exception (owner, 2026-12-31): the published dataset's own rate is printed in A4.01's signed row. No other dataset's rate is published.
- **Lands with** the commit that vendors the signed rows, not before.
- **Not merged.**

### 2026-12-30 — Twenty fast tests follow the signed rows (ruling 20261230-0930, reviewer, for owner review; written before its run)

- **Why:** the clean run on the signed bundle (private, 52685485922) failed 20 fast tests. Nineteen still held a figure, a date or a ledger from before the signing. One was the private runner's own setting, fixed there.
- **Figures that follow a row:** the stale-price counts, the plant over A10.13's tolerance, and the residual's share of A4.01's pool. The dollars the owner ruled on for the residual are still checked.
- **Nothing left to break on the signed rows, so made-up inputs, and a new test holds the signed ones:** A6.22's solve runs on A4.32's weights from before; the late launch runs on the hold's days from before. No launch waits on the signed hold.
- **Finished sizings refuse the signed ledger.** `keystroke_hold.py` did already, and its test now requires it; `recovery_together.py` does now. They record what was sized and are not run again.
- **One comment in the build,** `seed_costing.py`: a freight density break equals a new registry figure by chance. No code in the build changes.
- **Keys and gates taken in with the rows:** 21 first-order rows; `PLANNED_GOODS_DAYS` and `PLANNED_BUILD_SHARE` on A9.21; `seed_listings.OFFERS` on A11.35; five stock averages off the expected-failure list.
- **Expected, written before the run:** the 20 pass, the new tests pass, and no other test changes its outcome.
- **Lands with** the commit that vendors the signed rows, not before.
- **Not merged.**

### 2026-12-30 — The label list matches the signed rows, and no owed test is added (ruling 20261230-0930, reviewer, for owner review)

- **What:** `tests/acceptance/parity_routes.json` on the generators at spec 7857280: 11 labels gone, 24 new, 683 to 696. No other entry changes. Eleven of the new are old labels reworded and keep their route.
- **The owed list stays at its ceiling, 26,** and the ceiling is not touched. Four of A10.07's and A10.19's owed labels changed and stay owed: the gross slip is reworded; both edges are the same entry read on the hold's year, now 2025; the first year's is **widened** from the priority-loss day to all three days.
- **Three A10.07 labels are new and would have been owed if the list could grow. None was added.** The third year's days and the hold's own days go to `test_each_supplier_past_the_line_is_held_and_released_on_the_ledgers_days`, which holds the hold and the release exactly. That year's priority-loss and late-fee days stay owed, under the arm on the dates U16's daily ledger derives. The materials' cut is unread: the built data holds the co-packed runs alone, so nothing built can be held to it.
- **A4.08's structural part is unread:** no test reads it alone.
- **Lands with** the commit that vendors the signed rows, not before.
- **Not merged.**

### 2026-12-30 — Registered before it is drawn: the eight deduction-spike checks' expected values, on seeds 1870 to 1933 (owner)

- **What it reads:** how much heavier January and February's deductions are than an average month's when a dataset is built right, by channel (retailer, distributor) and year (2024, 2025), on two readings: every type, and the types that follow an event. Eight values, each with its standard error. No dataset is built: the wholesale seeders run on made-up sales.
- **Why:** the eight `bucket3_alone_spike` checks compare the built datasets with these values. The values they hold now came from seeds 3100 to 3163, drawn on 2026-12-24 without being registered and before a deduction's day was drawn once. They judge nothing, so the checks wait and a close run refuses to start.
- **The run:** seeds 1870 to 1933, never drawn, 64 made-up datasets with 30 draws each, once, on GitHub in the private repository, with `tests/spike_expectation.py` as it is at commit cc76e743a988883d395e7af71b054afbb78d1cb3 (branch `u11-payment-days`), on the build the close run will use.
- **How it is read:** the values are taken as drawn, whatever they are. No built dataset has been read by these checks.
- **Stop:** a value 0.1 or more from A7.19's multiple comes back as a question, and nothing is drawn again. `tests/test_bucket3.py` on that branch holds the file to it.
- **Known before the run:** the script does not see a built dataset's own sales, so which sizes run out, and when, can differ there. No standard error here covers that.
- **Seeds:** 1870 to 1933 are spent once drawn. No other block changes.
- **This entry registers the seeds and nothing else.** The script, the checks and the values are not on main.

### 2026-12-29 — The days-to-pay check undoes the hold's moves in the accounts' mix, and still reads every payment as built (owner; ruling 20261230-2100, reviewer, for owner review; written before its runs)

- **Owner:** "Payment-day tests: put the hold's cuts back, the way the four sister checks work. Payments stay checked to the exact day. Prove it on GitHub with a planted payment-day error that the changed check catches, and have the reviewer confirm in writing. Change no row and merge nothing."
- **The change:** `test_the_days_payments_land_on_blend_to_a9_11s` and its linked twin take the accounts' mix with the hold's moves undone, as the DSO check beside them does. The plain test and `days_missed` join `hold_undone.READ_UNDONE`; the twin's reader was already there. No tolerance, row or generator file changes.
- **Not changed:** `payment_days.problems` reads the payments and invoices in raw. A payment a day off fails here, as in `test_every_payment_lands_on_its_accounts_day_and_none_is_written_past_the_window`.
- **What the check no longer shows:** what the hold's moves do to the blended days. `tests/probes/hold_table.py` prints the days as built beside the row's.
- **Planted on the built world** (`disaster_1_linked.days_missed`): the check passes as it stands, then fails with one payment a day late, with one account's share a tenth of a percent up, and with the hold's largest move left out.
- **Expected, written before the runs:** the planted test passes in all seven datasets run (0, 2, 3, 18, 19, 25, 26); the plain test passes where there is no disaster and is judged by its linked twin elsewhere; the twin passes in all seven; every other red is one already red at 4f61950.
- **Read, 2026-12-29:** as expected in all seven. Runs 52655368187 and 52655372687 with the change, 52659230355 and 52659234358 at 4f61950: the days checks are the only failures gone, none is new, and seed 0's 84 table hashes are the same.
- **Not shown yet:** the same on the signed rows, at the clean run before any merge.
- **This ends** "red on purpose, open with the owner" in the entries of 2026-12-25.

### 2026-12-29 — Three stock tests read A9.12 as the stock held and the plan as A9.21 (ruling 20261230-2300, reviewer; the $0.02M accepted by the owner)

- **The rule:** A9.12's finished goods sit within $0.02M of the ledger's own average, and the build's plan is A9.21's, as the vendored ledger holds it. Each has a planted break in the test.
- **Owner, 2026-12-29:** "Stock test: I accept the $0.02M allowance between A9.12's row and the ledger's average, the same as the neighbouring test. Write it down with the gaps it was set against. It is never widened without my line."
- **The gaps it was set against,** $M, chosen after they were seen:

| Year | A9.12's row | The ledger's average | Gap |
|---|---|---|---|
| 2023 | 1.872 | 1.873 | 0.001 |
| 2024 | 2.392 | 2.387 | 0.005 |
| 2025 | 2.617 | 2.624 | 0.007 |

- **Where they come from:** the row is the mean of twelve months' days; the average is every day of the year, straight lines between mid-months. Worked from the ledger run's stock (52577754106) and A9.12's signed months.
- **What is looser:** the old test pinned the row's three figures and the average's three. The new one compares the two and pins neither. The spec's gate holds the row, and the weekly test holds the reading.
- **Retired:** `test_the_plan_is_still_a912s_days_less_its_raw_and_packaging`, as its own docstring said.
- **Lands with** the commit that vendors the signed rows, not before: all three fail on the bundle before it. Its run shows all three passing by name.
- **Not merged.**

### 2026-12-28 — A supplier whose bills reach the hold's line again inside the same hold gets a second chain, and the hold is recorded once (owner; ruling 20261229-0145, reviewer, for owner review)

- **Owner:** yes, on condition that the reviewer agrees in writing first, that the build on the signed figures comes back the same with the same ten known failures, and that a planted break shows the second crossing is caught.
- **Why:** a payment run that pays part can take a supplier's bills back under the 45-day line, and they can reach it again before the release. The survivability check reads each run of days at the line as a breach of its own and wants a chain with those days. `supplier_chains` allowed one run a supplier and stopped at any other, inside the hold or not.
- **The rule:** the first breach's chain is as before, every stage on it. A later one inside the same hold gets its own days, the release, and a cause that names the same hold.
- **Still stops the build:** a run of days that starts before the hold or is still open on the release day or later, a supplier the ledger does not hold, and a held supplier with no bill that reaches the line.
- **The planted break is on made-up bills** (`tests/test_consequence_chains.py`): with either chain gone, or one stretched over both breaches, the check fails.
- **Scope:** `generation/seed_consequences.py`, the last writer. It writes the answer key alone, so a public comparison of tables cannot show it: the chains table is compared privately, same or different.
- **Do not** fold two breaches into one chain, or loosen the check's match on a breach's days.

### 2026-12-27 — The build aims at the plan for wholesale and fill, never at what the data shows (owner; ruling 20261227-2358, reviewer, for owner review; written before its runs were read)

- **Owner:** 2025 fill and wholesale are restated once, after the final build, and "the plan rows are proven on the published dataset with a planted break before any 30-dataset run."
- **The rule:** `GROSS` and `A511_INTERNAL` keep their names and values: they are the plan, and all the build and the ledger read. What the data shows gets names of its own, `GROSS_SHOWN` and `A511_SHOWN`, which nothing in `generation/` and no vendored module may read. The orders are sized from the plan and the stockout rate was solved to it, so nothing is calibrated again.
- **Kept:** a source test that looks for the two names as text (the bundle is read by name). It is shown failing on two planted readers.
- **The proof, seed 0 only:** e0721303 as it is; the same with the two new names present at made-up figures; and the planted break, orders sized from them. The first two must have one fingerprint and the third another. If the first two differ, stop and bring it; no rerun. The equal pair proves little by itself, since nothing reads them: the planted break is the proof.
- **Read, 2026-12-28:** 52193128683 (as it is) and 52194234877 (the names present) are equal in all 84 tables and fail the same checks. The planted break, 52194238191, differs in 45 tables, and the source test fails on it (52194244988) and passes here (52194241251).
- **The answer key was not compared:** seed 0's public file leaves it out while a disaster is on. It holds without: no generator file changes here, and the proof's only added branch runs for a name nothing in the build asks for (addendum to the ruling).
- **Not decided here:** which row keeps the old key is the owner's, and no row is written until then. It changes nothing the build reads.
- **Not merged.**

### 2026-12-28 — The build's log counts Walmart's quarters drawn again (ruling 20261228-0010, conditions 2 and 3, reviewer, for owner review)

- **The rule:** one log line a dataset, how many of Walmart's quarters were drawn again. It stays on the runner with the rest of the log. The redraw itself does not change, and no row of any table moves.
- **At the close:** how many of the 30 datasets redrew one, beside A10.03's 9.8%, and A5.11's on time at print precision, read from the final build.

### 2026-12-27 — The plant's plan reads A9.21, the planned days, and no longer A9.12 (owner; ruling 20261227-2355, reviewer, for owner review; written before its runs were read)

- **Owner:** "Move the plant's plan to the planned-days row, proven on the published dataset with a planted break first."
- **The rule:** `seed_costing.StockPolicy` reads `PLANNED_GOODS_DAYS` (38 / 40 / 42) and `PLANNED_BUILD_SHARE` (40%), typed in `seed_costing` until A9.21 is signed and vendored. They are the signed A9.12's own figures (58 / 60 / 62 less 20), so nothing built moves today.
- **Why:** A9.12 becomes the stock the plant holds. A plan that read it would plan lower.
- **The proof, seed 0 only, four builds:** e0721303 as it is, this change, this change with A9.12 read three days and ten points lower, and the old plan with the same lowering. The first three must have one fingerprint and the fourth another. If not, stop and bring it; no rerun.
- **Read, 2026-12-28:** runs 52193128683, 52193131910 and 52193134989 have one hash in each of 84 tables and the same failing checks; the planted break, 52193138202, differs in 37.
- **The answer key was not compared** (a build with a disaster on sends no hash of it). It holds because no generator code runs on a different value: the plan's figures are equal, and nothing in `generation/` reads the three constants (ruling 20261227-2355, addendum).
- **What it does not cover:** the ledger's own series (supplier invoices, co-pack purchases, materials) are sized from A9.12 too, and move when the row is restated. The proof cannot see that. It is sized in the next short ledger run.
- **The coverage table** cannot carry `"row": "A9.21"`: the gate refuses a row that is not vendored. When it is, the entry becomes a key.
- **Not merged.**

### 2026-12-27 — Late fines come from late and short loads alone (owner; ruling 20261227-2200, reviewer, for owner review; written before the build)

- **Owner:** "Fix, then restate." The late-fine overlap is approved; nothing else in the build changes. The reviewer approved the list with this one item.
- **The overlap:** A10.11 derives the fines on real late and short loads to the whole of A4.05's late share. A4.32 has 57% of that share caused by Cinderhaven and 43% not, and the 43% was drawn on top with no load behind it.
- **The rule:** `seed_deductions.bucket_rows` draws no `late_otif`, for a partner's own error (3%) or a structural charge (40%). `EVENTS_ONLY` names the type.
- **What goes with it:** no retailer in the data ever wrongly fines a load that was on time.
- **Not moved:** every other type's dollars, row by row. Its share is not dealt to them. The day or order of another row can move, because an order has more room.
- **May move:** both deduction tables, disputes, remittances, payments and what is read from them. The pool is smaller, and further under A4.01, which the owner restates once on 30 datasets.
- **The vendored rows are not edited here:** A4.32's late weights still say 3 / 57 / 40 until the owner signs.
- **Found by the tests:** one planted late charge with no late or short load, in either bucket and in both channels.

### 2026-12-27 — Both costing checks count an online order still waiting at the last snapshot (owner; ruling 20261227-1700, for owner review)

- **Owner, on the frozen build:** the two checks are widened, both builds run once more, and nothing else in the build or its checks changes. Changed after a red, and the close table says so, with both results.
- **The gap:** an online order that waits for stock is sold, and costed, on its order's day (ruling 20261223-1345), and is in stock until it leaves. At the last snapshot its units were counted as sold and as held.
- **The rule.** Waiting: units sold online by the last snapshot that leave after it, from `costing.fct_lot_shipments`. Units: made = sold + held - waiting, size by size. Dollars: closing stock is held less waiting, at the newest lots' cost. More waiting than held for a size is an error. Neither room moved.
- **Still found, each planted** (`tests/test_costing_lots.py`): a unit neither sold, held nor waiting; stock nobody made; a waiting order left out; a waiting unit at the wrong lot's cost; a wholesale line, or an online one that has left, taken for waiting.
- **What it can't see:** a sold unit wrongly dated after the snapshot and also missing from stock.
- **Two ways it can still be red, named before the runs:** goods on their way back at the last snapshot are old lots, and the dollars check prices them as the newest; and an order that took from one lot before the snapshot and from the same lot after it shows one row, at the later day.
- **Do not:** change either check again after its 30-world result. A red that is left is the owner's.

### 2026-12-26 — Seed 0 with no run for a loss just before a stockout week, recorded (ruling 20261227-1600, reviewer, for owner review)

- **Recorded once, from GitHub run 52055695227** at a8ea662: `world_hashes_u11.json` and `costing_world_u9.json`, on this branch only. 37 of 84 tables moved; the set of tables is the same.
- **Store sales did not move,** nor did the stores or the distribution log, so the calibration key stands and no bias run is needed.
- **Eleven acceptance tests are red,** the same eleven as in the record before (run 52029997613): ten beside the hold, and the old costing copy, which this record answers.
- **Read first, words only:** an online order waits from inside the hold, yes; the longest online wait is over 3 weeks, no. Both as before.

### 2026-12-26 — A loss just before a plant stockout week starts no run (owner; ruling 20261227-1600, for owner review)

- **Owner, on the frozen build:** "Kept-case fault: fix it. The reviewer rules on the design in writing first. Change nothing else in the build or its checks. Then rerun the two close runs, the two runs with the disasters off, slice 14's proof and the shared private read."
- **The fault, found after the figures were seen.** The plant plans its last run before a drawn stockout week so the shelf ends that week empty. A partner keeps one extra case, the plan is a few jars short, and the run made for them is raised to A5.29's minimum. The shelf ends the week with stock, so the calendar refuses the stockout.
- **The rule.** A run before a stockout week is decided as if no load had taken anything. If none would be owed without the loss, and the shortfall is under a minimum run, none is started, provided stock is due after the week.
- **What counts as lost:** what loads took that is not on the shelf and not due back before the week, since the last run that lands before the week was ordered, less what wholesale orders have gone short. What an online order waits for is off the shelf's count already.
- **What follows:** in the usual case an online order of the stockout week waits for the next run. A wholesale order goes short only where the loss shows before that week.
- **As now:** a loss of a minimum run or more still starts a run; so does one before a size leaves the catalogue; the restock run of a stockout week is always made.
- **Unchanged:** every rate, seed, band, row, drawn week and slip, and the calendar's own rule, no short unless the shelf is empty. With no load the walk is the one there was. No number is typed.
- **Read again on the fixed build:** the two words on online waits, the list of worlds without disaster 1, and whether the calibration key moved.
- **Read privately on seed 0, once.** With no load, and with loads that send nothing, every walk is the same, hash for hash, as before the fix. The plant's stockouts in the three full years are the ones there are with no load.
- **Not reached by the fix:** a stockout week that is the last week a size is made, or the calendar's own last. Nothing restocks the size after it, so the run is still made there. The reading's terms, fixed before it, had left that week out; the reviewer amended them after it (second amendment). The close table says so, with how many such weeks the 30 worlds hold. If they move a printed figure, it comes back.

### 2026-12-26 — The build with both: its store sales have their own calibration key (ruling 20261227-0700, reviewer, for owner review)

- **Registered** from this branch's recorded seed 0. Bias run 52018997653 gives DOOR_BIAS -0.0038 and WEEK_BIAS -0.0005, main's own, so neither number changes. The ruling fixed that test before the run.

### 2026-12-26 — Seed 0 on the build with both, recorded (rulings 20261227-0500 and -1100, reviewer, for owner review)

- **Recorded once, from GitHub run 52029997613** at ee01a8c: `world_hashes_u11.json` and `costing_world_u9.json`. On this branch only, which never goes to main. 54 of 84 tables moved since the last record (51875643448,
  short-dated beside the hold), the set of tables is the same, and against U10's record the moved tables are exactly the ones `U11_MOVED` names.
- **Nothing moved since 8340a68** (run 52018978068), the build before Costco's non-renewal and the fill check's change: every table is the same. The survivability test is green; it was the only red that was new there.
- **Read first, words only:** an online order waits from inside the hold, yes; the longest online wait is over 3 weeks, no. So it is recorded.
- **Eleven acceptance tests are red,** the ones already red at 8340a68: seven linked checks of disaster 1, the own site's 3PL, parcels and codes, and the old costing copy, which this record answers.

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
- **On this branch, with loads that ship over:** the writer takes off what of a line went back, and a load of more than a case that is still out at the window's end, as the check does. In units and in dollars. Nothing else differs from U10's.
- **This check is not changed again.** It was changed once after a red, and this answers a second one. A first or second rotation under 60 goes to the owner and never gets a chain.
- **Disclosed, not changed:** A5.38's dollar share takes more units than A10.05's clubs buy, so some weak sell-through is built in.

### 2026-12-26 — How loads that ship over stand beside the co-packers' hold (U11 slice 5 with U10 slice 8; ruling 20261227-0500, reviewer, for owner review; written before a build with both)

- **Why now.** U10 left a stop where the two switches met: "not worked out beside the co-packers' hold yet". The first build with both hit it (seed-runs 52007642744, by-hand 52007640194). No world was built.
- **A slip is drawn once,** on the orders as they stood before the hold. The hold draws none. A line it cuts to nothing ships nothing over; cases keyed as eaches follow the quantity the line now has.
- **The hold finds the shelf the loads left.** The no-hold plant it starts from ships them too, so its runs, its calendar and what it shares out are that plant's. Goods back at the week end before the window count as a run that completed there does.
- **The shares are set once, as the window opens** (ruling 20261225-0530, unchanged). A load that leaves inside the window takes goods the shares counted on. What follows is A5.13's own rule: the week's last wholesale orders ship short, a fill failure, and an online order goes short last and waits for the first stock after.
- **What waits is not shared out** (U10's find; the ruling). Units online orders still wait for at the week end before the window, because of an earlier load, come off the shares. They are sold.
- **Two things left as built, and said:** an own-pack load due back inside the window lands after the shares are set, so its goods can stand on the shelf while lines were cut; and one size can have one online order sent another flavour as the window opens and another, placed later, waiting because of a load.
- **An own-pack slip grows with a line that takes a re-order,** as it does with any line's current quantity.
- **A short from a load inside the window** is a fill failure and writes no `allocation_shortage` row: the slip is found at the dock.
- **A wait across the year end** (the hold sits on one): the order's revenue and its units' cost stay in the month it was placed. The cost is the bill of the lot it left from, a run of the new year, so next year's prices reach that December's cost of goods, for those units alone. `ship_date` says the week they left.
- **Read before seed 0 is recorded, words only** (`tests/online_waits.py`, on the first build with both): does any online order wait from inside the window; is the longest online wait over the 3 weeks the sizing found (2026-12-23). If the second is yes, nothing is recorded and it goes back to the reviewer; it may be the owner's.
- **With the over-shipping switch off** the build must be what it was, table for table: checked by hash on GitHub.
- **First build with both** (seed-runs 52009775628, 242fa1f): an online order waits from inside the window, yes; the longest wait is over 3 weeks, no. With over-shipping off, the build before this fix and the build after it are equal, every table and the costing copy (52009778854, 52009781863).
- **Two checks behind the build, brought into line; no rule of theirs changes.** The register's "Out of stocks -- manufacturer" row did not take the owner's 2026-12-23 rule for a week an over-shipped load emptied; it now reads it as `test_production_runs` does. The hold's undo check plans the orders again from the store sales, and since PR 130 Costco's are cut to what arrived; it now puts back what members wanted, from `truth.sales_lost`, inside a transaction that is rolled back. The build itself plans every order before that step.
- **Open: `test_the_pre_corruption_world_survives` is red on all three builds,** with over-shipping on and off. It was green on this branch at 7543c26. The public log names no line and no account. Seed 0 is not recorded here until its cause is read.
- **Its cause, read privately in words** (addendum to ruling 20261227-0500, reviewer, for owner review): one line, sell-through, and it comes with PR 130, which holds Costco's clubs to what arrived; over-shipping and the misprints do not cause it. Whether the measure or the clubs are wrong is U10's to bring to the reviewer, on the build with 130 clubs. No line, chain, series or test changes to make it pass, and seed 0 waits.
- **Refused:** drawing the slips again after the hold (one cut would move another line's slip); holding goods back from a load inside the window (refused for loads everywhere, owner queue 20261223-1345); sharing out again after each load (the hold is worked out once).
- **May move, against this branch's last record:** what the entry below lists. With the over-shipping switch off, nothing: the code is then what it was.
- **A world that stops because a load would leave an online order unsold** goes to the reviewer (ruling 20261226-2340).

### 2026-12-26 — Over-shipping, the misprints and Costco's clubs that run out join the hold on the joint branch (written before the build)

- **Taken:** `u11-costco-loads` at aec09af, the U11 build whose seed 0 is recorded. This branch never goes to main.
- **May move against this branch's last record (51875643448, e326fa2):** what the late-claim fix, the keyed streams, the misprints, the loads, their fee and Costco's clubs move without the hold (the entries below), and the hold's own moves and `truth.consequence_chains`, which are worked out on the orders and stock those leave.
- **May not move:** what a customer ordered, the own site as planned, a price Cinderhaven bills, either disaster's script. A breach at Walmart, Kroger, UNFI or KeHE stops the build and goes to the reviewer (ruling 20261226-1730).
- **Costco's sell-through (A10.05) now reads what arrived less what Costco sent back,** in `survivability_series.py`, written before it was read on a world with loads. With no load it is the same number. The other lines need no change: the scored fill counts what was never filled, which stops at zero.
- **Its two records are the old ones and red until seed 0 is recorded here, once,** from GitHub's file.

### 2026-12-26 — A breach's chain can name the case-pack disaster (U11 slice 14; ruling 20261226-1730, reviewer, for owner review; written before the build)

- **What.** `seed_consequences.py` undoes two things: the hold's moves, and the lines disaster 1 cut. The breach is the one's whose undoing alone clears it. Both are named where either would clear it, or only the two together. Where nothing does, "scored misses".
- **Where the disaster's lines come from:** the script, in the same process (`seed_case_pack.took()`). Never `reason_code`, which says `allocation_shortage` for both. No new truth table.
- **A line the disaster cut also ships none of what is left.** Undoing it puts back both.
- **"Either would clear it" names both.** The design did not say. Without either one there is no breach, so both made it.
- **Still a stop:** a breach at Walmart, Kroger, UNFI or KeHE, whatever its cause. It goes to the reviewer with the world's number.
- **May move:** `truth.consequence_chains`' `cause`, in a world with the disaster and a breach at Whole Foods or Sprouts. Nothing in raw, no other table, no figure.
- **Judged on `u11-joint-hold` alone.** The arm without the hold has no chain writer and says "not judged".
- **The proof, once ($0, public):** `errors-on-service` builds world 0 without U11's errors and with them, disasters off and the hold in both. It prints one word for each kind of line. The supplier line's "same" is by construction and proves nothing. One world shows wiring, not chance. "Not the same" on any of the first three goes to the reviewer. If over-shipping is switched on, the proof is void for the fill lines.

- **The proof's result (run 51980545618, world 0 only):** fill or in full "not the same"; on time and sell-through "same"; supplier days the same by construction. It goes to the reviewer (question 20261226-2230). Not rerun.
- **Ruling 20261226-2230 (reviewer, for owner review): the move stays as built.** A setup error moves a Cinderhaven change that names it onto that size's line; built fill and cuts hold this. The number of such changes comes from A5.10's weight, not from the errors, so the multiplier stays unwired and no search is designed. That a move pushes fill neither up nor down is not shown.
- **One more reading, fixed before it runs (branch `u11-slice-14-cause`, never merged):** world 0, both disasters off, the hold in; with the errors in, every `data_defect` row stays on its own line. One word for fill or in full. "Same": the move is the whole cause. "Not the same": another path exists, it goes back to the reviewer and the search design is owed. No rerun.
- **Read (run 51983378226, commit e74f2eb, world 0 only): "same".** With every row left on its own line, the errors change no fill or in-full line. The move is the whole cause there. No search is owed. Owed again for the fill lines once over-shipping is in.
- **The proof again, with over-shipping in (run 52042387205, commit 21ec555, world 0 only):** fill or in full and sell-through "not the same"; on time "same"; supplier days the same by construction.
- **Ruling 20261227-1500 (reviewer, for owner review): by design, not a fault.** The world without the errors has no over-shipped load and the other can. Sell-through divides by what was shipped to Costco, and a load is part of that and can short or cancel an order. Loads are a second cause of fill's "not the same", beside the moved change. The proof is one world and exact equality: it shows wiring, not size. "The errors" in its header means every error stream, loads and misprints included; the header is corrected at the close, since the build is frozen.

### 2026-12-26 — What the public may read about the two disasters (owner)

- **Printed figures leave the two disasters out, and the dataset says so plainly** on the canon page and in the README. The data holds them, so a count from the data differs from the printed one.
- **The signed hold date lets disaster 1's cost be worked out roughly.** Accepted. The other hold-table lines print no finer than the rows.
- **Which rows are the disaster's, and its size, stay private.** Written with the final figures, at the close.
- **World 19 waits** for the owner's choice on plant stockouts. Until then a 30-world run that holds it is a rehearsal.

### 2026-12-26 — The 22 lane files of 51877564092 and 51878813777 are deleted (owner, 2026-12-26)

- **Checked first:** no code, workflow, test, registry row or signature reads them; only notes name the runs. All 22 private copies equalled GitHub's files, byte for byte, and hold all 30 worlds of each run.
- **Kept:** both runs' pages and logs, and the 18 other files built with the disaster on.
- **It answers ruling 20261226-2100, condition "the old files come first".**

### 2026-12-26 — Over-shipping, the misprints and Costco's clubs on seed 0, recorded (rulings 20261227-0100, -0200 and -0300, reviewer, for owner review)

- **Recorded once, from GitHub run 52003189154,** one build at 3a12365: `world_hashes_u11.json` and `costing_world_u9.json`, each equal to the run's file hash for hash. **36 tables moved** since the last record (51853965769); the set of tables is the same.
- **What moved them:** the late-claim fix, main's keyed streams and Costco's earlier orders; the misprints; the loads and their fee; Costco's clubs that run out, which move `raw.scan_data` alone. Every table is on one of the four lists written before those builds, or was added to the loads' list with its date.
- **What the ruling asked for first:** the sold-before-made test and the fulfilment cap are green (51999462810, 51999459922), the table check said yes but for the auditors' claims, and those are proved (52001013234).
- **One test followed the record** (by-hand 52007434178): it said `raw.wholesale_returns` is empty, "nothing ships over yet". Loads do now, so it says the table has rows. The list of tables U11 moves from U10's baseline did not change.
- The run was red on the old costing copy alone. On this branch only: nothing is recorded on main until the owner signs U11's close table.
- **Not recorded:** any gate reading, close line or average over worlds. `CALIBRATED_ON` still waits for its one bias run on the final build. Costco at 130 clubs, if it is merged, moves seed 0 again.

### 2026-12-26 — Costco at 130 clubs joins U11's branch (main at a738389; written before the build)

- **Taken whole:** main's vendored bundle (spec 122f144, A5.40 and A5.41 in it), its red-gate figures and its two store-sales constants.
- **May move against U11's last build:** every table, as on main: the clubs' draw redraws the independents' doors in all three years. Nothing here can say a move is wrong table by table; the gates and tests judge it.
- **`CALIBRATED_ON` is main's key,** which is not this branch's: a close or a measure refuses until a bias run on this build gives its own.
- **Seed 0's record is made again from GitHub's run,** when the only red in it is the old record.
- **The clubs' sell-through is not read here:** its check is on the joint branch.
- **Recorded once, from GitHub run 52018971697** at 2882c35: `world_hashes_u11.json` and `costing_world_u9.json`. 52 of 84 tables moved, the set of tables is the same. 46 are the
  46 that moved on main. The other six are `raw.deduction_type_changes`, `raw.map_price_monitor`, `raw.map_violations`, `raw.shopify_subscription_cancellations`, `raw.small_accounts` and
  `raw.wholesale_returns`: inside "every table", and not traced one by one. The run's one red was the old costing copy. On this branch only (ruling 20261227-0100).

### 2026-12-26 — Main's Costco clubs that run out join U11's branch, and a load that goes back is not theirs to sell (written before the build)

- **Taken:** main at 7402180 (PR 130). It walks Costco's clubs on what shipped. With loads on, some of what shipped goes back.
- **Changed:** the step takes off what a load sent and the partner does not keep, from the day it lands, whether it is back by the window's end or not. A kept case is stock. With no load the step is main's.
- **The check on raw** takes off the units returned. A load of more than a case with no return yet is on its way back, for only A5.13's own-pack slip sends more than a case.
- **May move against the last build:** Costco's store sales, the marts and canon keys read off them, `truth.sales_lost`, and costing's demand shape by size and week. **May not move:** any order, shipment, payment or deduction; any other account's sales.
- **Not done here:** `CALIBRATED_ON` is this branch's old key, so a close or a measure refuses until one bias run on the final build. `raw.store_week_oos` is still to be filled and must agree with Costco's empty weeks.
- **U10 checked it by reading,** 2026-12-26: the data side is right. On the same branch it moves `raw.scan_data` and no other table (seed 0, runs 51999462810 and 51999721301).
- **One gap U10 found, in the check alone.** A load that goes back can be cut by the shelf to a case or less, and raw does not show it until it is back. For a line over by a case or less whose return would be due after the window, the check tries both readings, for all such lines together, and passes if either holds. A world with both kinds near the window's end may go red wrongly: it comes back, and the check is not loosened ahead of it.
- **Ruling 20261227-0300** (reviewer, for owner review) asked that a line over by less than a case always be read as going back, unless a cut load of under a case does not always go back. It does not: `seed_costing` sends the smaller of what the slip asks and what the shelf holds, for both slips, and the partner keeps what comes of a one-case slip. So that condition and its twin in `what_no_slip_explains` fall away, as the ruling says.
- **The check's `pre_injection` mark** names the first of U11's worlds it holds in. No load ships over there. The seed runs read it in the final world, where loads do.
- **Seed 0's public file sends the costing fixture's hashes again** with a disaster on, rows and MD5s alone (the same ruling): the record is made from it. Keys, probes and gate figures stay out.

### 2026-12-26 — Over-shipped loads and their fee are switched on in U11's branches (U11 slice 5; owner; ruling 20261226-2340, reviewer, for owner review; written before the build)

- **Owner, 2026-12-26:** A5.40 is signed, and earlier the same day: "so over-shipping can go into the joint table and A10.07 restates once." A5.41 was signed on 2026-12-23. `seed_over_ship.ON` and `seed_assessment.OVERAGE_FEE_ON` go on together.
- **Not on main.** Nothing is recorded or printed there with them on until the owner signs U11's close table. All of it is on the present stockout calendar.
- **Before the switch, in both repositories (ruling 20261225-0900):** the gather's fulfilment keys count a line at no more than its order. Here bba07dc; `otif-blind-spot` 820ce8a, a local branch that merges at the close on the owner's line.
- **One test is red and named first:** `test_every_line_shipped_over_is_a_row_in_the_ledger`, in `expected_red.json`, until `LEDGER_ON`. It must be green once that is on. Passing before then also fails the run.
- **How A6.21 is read.** Its words: "2.5% of receipts differ from the ASN/shipped quantity - retailer miscount 40% (bucket 1), genuine short 45% (A5.12 fill_failure ...), over-ship 15% (A5.13)". A line shipped over is its over-ship part, and it counts. A reader finds it by the order's line. `discrepancy_reason` stays empty, because the receipt agrees with the shipment, and a made-up reason would point at the cause. Our ship notice says what shipped, so against it these lines do not differ: that goes with A6.21's restatement at the close.
- **`assert_fill_rate_in_band.sql` stays as it is.** A red goes to the reviewer. So does a world 0 that stops because a load would leave an online order unsold.

**May move, against the same commit with both off**
- raw: shipments, shipment lines and receipt lines of the three wholesale channels; order lines where the calendar changes; invoices, remittances and payments where a line went short; deductions, both chargeback tables, disputes and recoveries; `wholesale_returns` from empty; online orders that waited for stock, with their parcels.
- The lot that fills a line: label fines and short-dated deductions with it.
- costing: runs, lots, allocations, inventory, balances. The plant's calendar, stockout weeks, Cinderhaven's own cuts, and the hold's moves in the joint arm.
- Which of worlds 1 to 29 carry the line about the plant's calendar. If that list changes it is said before the run is read.
- `truth.*` rows of the loads. The injection ledger holds none until `LEDGER_ON`.
- figures: freight, fill and in-full, deductions, cash dates.

**Added after the fact, 2026-12-26** (ruling 20261227-0100, reviewer, for owner review). Seed 0 moved six raw tables the list did not name; the session missed them, and so did the reviewer.
- The three order tables: `trade_allowance`, the card on what the order invoiced. `retailer_post_audit_claims` and `placement_costs`: `deduction_id`, for the fees are numbered among the deductions. `deduction_type_changes`: a row a changed deduction.
- `retailer_order_lines.po_unit_price`: a retailer's out-of-date file picks its lines by what was invoiced, so a short line changes which carry the old price. It is the retailer's price and not one Cinderhaven bills. Accepted as built; a line in the close table.
- One free check, words only (branch `u11-table-words`, never merged): with those columns left out, are the tables as they were at 73e6740? That commit is before the misprints too, so a "no" is not shown to be the loads'. A "no" on what a customer ordered comes back, and voids the pool reading.
  **Read (51999237886):** seven yes, one no, `retailer_post_audit_claims`. Nothing a customer ordered moved, nor `units_current`. A claim's number is its place in the list, and its draws are its deduction's.
  **Proved by run 52001013234** (ruling 20261227-0200, rule fixed before it): every post-audit deduction in both worlds has the same claim, every claim without a match is of a deduction without one, and the two are one to one. Deductions moved and took their claims with them. Accepted as built; a line in the close table.

**Must not move:** what a customer ordered; a price Cinderhaven bills; either disaster's script; which worlds have disaster 1, and which legs. The pre-injection world has no load, so nothing in it moves.
**Corrected (ruling 20261227-1300):** "which worlds have disaster 1" does move once loads ship over. World 19 comes back by ruling 20261227-0010's own stop, on this unit's build with the hold and without it: a load has
taken the shelf, and a Walmart line the script serves first would have to wait. It is the first world where over-shipping removes the disaster; the four accepted before came back for reasons inside its own script.
`ACCEPTED` is not changed before the owner answers. The 30-world runs name every other such world.

**Runs:** free and public. Seed 0 sends hashes and words. The 30 worlds go through the one job. No pair of runs on worlds 1 to 29 differs by this switch alone. A red is not rerun.

**Owed again:** slice 14's proof for the fill lines, once loads are in (ruling 20261226-1730).
- **The tests' made-up worlds ship nothing over** (by-hand run 51989130709): `po_world.py` and three tests with a calendar of their own turn the switch off, as they do the
  disasters', because they hand the calendar no loads and it refuses to settle without them. `tests/test_over_ship.py` has worlds that do. No limit or expected figure moved.
- **The pinned expected-red list takes one more test**, by ruling 20261226-2340 and the owner's yes (2026-12-26): `test_every_line_shipped_over_is_a_row_in_the_ledger`.
  **Owner:** "It comes off the list when the ledger's last step is built. Tell me when it does." Its `switch` fails the run if it stays after `LEDGER_ON`.
- **What nothing tested beside a load, and now does** (ruling 20261226-2350, reviewer, for owner review; asked for by the owner). No check in the made-up worlds is weaker than
  before the switch went on. Six behaviours had never been built with a load: `tests/test_beside_a_load.py` holds them, on made-up loads. No figure from a build with loads is
  recorded or put in a table until they pass.
- **The spike gates' centres are drawn on worlds that ship over** at A5.13's own rates, by the build's own step (`po_world.settle_loaded`). Chosen over showing that loads do not
  move the statistic: the built worlds have loads, and what goes short after one bunches in time. Settled before the centres are drawn; no seed is drawn for it.
- **Over-settlement** needs its own world with loads when it goes on. **Do not** switch it on without one.
- **The fill check's upper limit reads what a partner kept** (ruling 20261227-0010, reviewer, for owner review). Seed 0 stopped on `assert_fill_rate_in_band`. What follows each
  answer was fixed first; then one build, words only (seed-runs 51993882869, branch `u11-fill-words`, never merged): the 85% limit holds; shipped over ordered fails; the same less
  the goods sent back holds. So the 100% limit now reads shipped less `raw.wholesale_returns`. It was written on 2026-06-12, before any line shipped over, and no row is behind it.
  A new acceptance test holds what that could hide: every line over is one of A5.13's slips, and a load of more than a case is back within A5.41's days or the window ended first.
  **Withdrawn:** the claim in question 2340 that shorts outweigh the extra at every partner. It was never worked out. How far loads move fill is not known until the joint table.
- **Three checks written before a line could ship over** (ruling 20261227-0100, reviewer, for owner review). Seed 0 built at 4976335 with these red (seed-runs 51996048082, by-hand 51996045122).
  - **A unit sold before its lot was made.** The reading, from the code and not proved: a case the partner keeps leaves in its order's ship week, off a lot that may have been made since the PO's day, and costing writes it on the PO's day.
    The rule now also passes a wholesale line's early units when all three hold: the line shipped over and nothing came back; those units, over all their rows, are no more than went over; the truck left after the run was in. Changed once.
    **If seed 0 is still red after it, the reading is wrong and it comes back.** The old test held two readings and its name could not say which failed: now two tests.
  - **The cap on the gather's fulfilment keys** was tested on "nothing ships over". It now takes the units over off the built world, rolled back, and the keys must not move.
  - **The recorded costing tables** are out of date. Red until seed 0 is recorded, once, on this branch, after the other two are green and the table check says yes. Not on the expected-red list.
  - Also: a return is no bigger than its load, and the fill check adds the returns up before it joins them.
- **In disaster 1's week, Walmart's line waits last** (ruling 20261227-0010, reviewer, for owner review). After a load had left, the walk could make a line served first wait for
  later stock while its shipment said it left on its day. Now every online order of the size waits before it, in the calendar's walk and in costing's. If it would still wait, the
  world comes back under the existing reason `short`; seed 0 stops. A world of the 30 that comes back by this changes the list of worlds with disaster 1: its number goes to the
  reviewer first. In that one week this puts a Walmart line ahead of online orders already waiting; everywhere else an online order still ships before any wholesale line.

### 2026-12-26 — Two readers count no unit shipped over (ruling 20261225-0900, ruled by the reviewer, for owner review; written before the build)

- **The gather's fulfilment keys** cap each line at its order, shipped and received. A5.11 defines fill that way. Before, units over on one line hid another line's short. The definition in `canonical_values.yml` changes with it.
- **`generate_distressed_scenario.py`** deducts from what an order was invoiced, so never from units over.
- **May move: nothing.** Over-shipping is off, so no line ships over. Every canon key must be the same to the last digit on seed 0; the database test reads the old query beside the new one.
- **`otif-blind-spot`** makes the same change on its own branch. It merges at the close, on the owner's line.
- **Merges at the close,** before over-shipping's switch.

### 2026-12-26 — A 30-world build with a disaster on runs in one job (rulings 20261226-1700 and 20261226-1800, ruled by the reviewer, for owner review; written before its first run)

- **Why.** `tier=measure` and `tier=close` upload each world's own figures. The same worlds without the disaster are public, so beside them those figures give its size. Runs 51970592733 and 51970595538
  were cancelled for this before a lane with figures finished.
- **The rule.** With `CASE_PACK_ON` or `INVERSION_ON` on, `plan`, `lane`, `truth` and `judge` refuse. The 30 worlds go through `tests/one_job.py` (`-f tier=whole-measure`, `whole-close`): built side by side on one runner,
  nothing uploaded. This holds for the joint arms, any rehearsal and the close.
- **What its log may hold.** A world: built or not, its hard gates and acceptance tests that are not as expected, by name, and one hash of the whole world. Across the worlds: each gate's name and a word, and thirteen
  means at the gates' precision: `a511_internal_fill`, `a518_scored_in_full_owed_u11`, `a512_short_ship_owed_u11`, `a512_cinderhaven_reduction_owed_u11`, `a521_stockout` and `a101_wholesale_invoiced`, 2023 and 2025, and
  `order_season_slope[all]`; with how many worlds, and how many have the disaster. All else is refused by a list in code. A 2024 gate says pass or fail, never its figure.
- **Added 2026-12-26, before the first run with loads (ruling 20261227-0500, condition 2):** a world also says yes or no to `tests/online_waits.py`'s two questions, whether an online order waited from inside the hold and
  whether the longest wait is over 3 weeks. No count and no week.
- **Not in it yet:** the hold's cut for 2025, the season slope as planned, and the two lines "stays in 2024". They need their own reading.
- **The disasters-off run (ruling 20261226-2100).** The other figures come from the same worlds with both disasters off and the misprints on, through the same job. It sends `OFF_MEANS` alone: no world, no word, no hash. No key is on both lists, so no gap
  between the runs can be read. A4.01's total, A4.19, anything by deduction type and any account's own are on neither. It judges nothing. It waits for the owner's answer on the old lane files. A gate whose word differs between the two goes in the private close table and to the reviewer.
- **On that ruling's list and not in the job yet:** trade by line, days to pay, receivables, prices, order changes by who and why, the largest account gap, own site as planned, `short_dated`, `written_off`.
- **`tier=seed0` sends less in such a build (ruling 20261226-1500):** with a disaster on, the tables' hashes and row counts the record holds, and pass or fail by name; with both off, the canon's keys alone; no probe in either. A build with none of U11's switches sends what it did.
- **First, one timing run** (`whole-timing`), which sends its length alone and is not run again. Under five hours: go. Between five and six: back to the reviewer. Over six: the private repository, on the owner's word.
- **Do not:** pass figures between jobs by a file or the Actions cache, both of which anyone can read; add a mean to the list without a ruling; print a difference between two arms.

### 2026-12-26 — A1.11's ceiling is sized once, provisionally (ruling 20261226-1930, ruled by the reviewer, for owner review; written before the run)

- **What.** `docs/sizing/error_ceiling.py`: the largest m at which "passes in year 3" holds, read as "no supplier reaches A10.07's 45 days past terms in 2025". A hold from missed pay runs prints beside it and decides nothing.
- **Growth.** Lines 2 to 6 of the hold table (order changes, return freight, cases kept, sales lost on short orders, wrong tier billed low) together: 2023 cost x gross in t / gross in 2023 x m^(t - 1).
- **Headline, fixed now:** with line 5, and with the owners' note sized once with lines 2 to 6 in at their built size, as issued (rounded up to the cent), then fixed. Beside it: today's signed note, no note, and each of the three
  without line 5 (the same notes).
- **Before it searches:** the signed line and the hold table's line 6 (2024-11-15, $6.099M, EBITDA -0.6123 / -1.0274 / -1.2355) come back, or it stops.
- **Range:** 1.00, 1.40, 1.80, 2.20, 2.60 and 3.00 first; if the days ever fall as m rises, it stops. Then halving to 0.01. An answer outside is said and not searched for.
- **The pool stays as signed** (A4.01), so the ceiling is a high one. No world, no draw, no disaster. One run now; one more at the close on the signed rows; no rerun, no wider range. The value is the owner's to sign.

### 2026-12-26 — The $93,000 of product data chargebacks is gathered, not typed (owner)

- `chargebacks.retailer_data_defect_annualized.all_time` in `sql/canonical_gather.sql` is the figure. The typed `product_data.chargeback_cost_annual.causal_attribution: 93000` was a rounded copy of its old value and goes at the relock (U12).
- In this build a retailer chargeback names a triggering field only where an item-setup error stands behind it. Misprints' fines name none, and a distributor's chargeback has no such column, so neither is in it.

### 2026-12-26 — Worlds 20 and 24 stop on the fill check: the causes to tell apart, written before its rows are read (ruling 20261227-0900, reviewer, for owner review)

- Both stop on `assert_fill_rate_in_band`, one partner each. Its rows are read once, privately. The answer is one of these or "none of them":
  - **the upper limit, by a case a partner kept** (A5.40's small loads stay by design);
  - **the upper limit, by a join that counts a line twice;**
  - **the lower limit, by shorts a load left.**
- **Nothing is changed on the result, and the check is not widened to pass.** If a kept case is the cause, the check and the signed slip disagree, and which gives way is a question to the reviewer.
- No 30-world run on a U11 branch until this is answered.
- **Answered: the upper limit, by a case a partner kept, in both worlds.** The partner was short nowhere.
- **The check changes, after a red** (ruling 20261227-1100, reviewer, for owner review; the owner, the same day: worlds 20 and 24 are fixed before U11's 30-world runs). The limit stays 100%. Left out of it, by line,
  where nothing came back: up to one case of the line's own size over (the owner's rule of 2026-12-23), and more than a case over whose day back is after the window's end. No number is chosen: the case size, A6.10's and
  A5.41's days and the window are the registry's, held to it by a test. Refused: a limit above 100%, and changing the slip.
- **What the limit no longer holds is held by** the slip test (a load never back, a line over by more than a slip sends), `seed_over_ship.check_shipped` (raw ships over exactly what was settled) and a test of the draw.
  The last two stand in for the ledger's own test until `LEDGER_ON`. `check_shipped` runs in the build, for a finished world cannot be settled again: Costco's clubs are held to their stock after the orders are placed.
- **May move: nothing.** No order, sale or dollar. Every table's hash is as recorded on seed 0. Then worlds 20 and 24 are built again, on this build and the joint one; a stop on anything else comes back.

### 2026-12-26 — World 19's calendar, and the public runs with the misprints on (rulings 20261226-1600 and 20261226-1545, ruled by the reviewer, for owner review)

- **World 19: no defect is shown.** The reviewer set one private proof before it ran: refuse the first week the two calendars do not share, in the calendar that keeps it, and work the rest out again. Nothing was left over, so it is one moved week and its knock-ons. The reviewer recommends the owner accept the world by name, with the limit and its counting unchanged. Only the owner clears it; until then a 30-world run that holds it is a rehearsal. The private count is not written here.
- **Accepted by the owner, 2026-12-26:** "World 19: accepted by name, with the two-week limit and the counting unchanged. Your 30-world results may now count." And: "My stockout choice is option 4: the calendar stays as built."
  `seed_runs.CALENDAR_ACCEPTED` holds 19 alone; any other world past the limit still makes its run a rehearsal. What was read before this day as a rehearsal is not recorded for that: the final build is read once.
- **Misprints:** every public 30-world run of U11's code from now on has their switch on, in both of U11's joint arms. A run with it off would be private. No public file says whether a world has one.
- **A false start, stopped:** runs 51970469833 and 51970472907 (`tier=measure`) began on the commits before the switch, because the pushes ahead of them had failed. They were cancelled before any world was built and left no file.
- **Started in their place:** 51970592733 (`u11-build` at ca2f58b) and 51970595538 (`u11-joint-hold` at e30e041), $0. A rehearsal, always red at the end.
- **Do not** start a run after a push without reading the branch's commit back from GitHub.

### 2026-12-26 — The co-packers' label misprints are switched on, on their own branch (U11 slice 13; ruling 20261225-1100; written before the build)

- **Owner:** "Build the remaining deduction types." The misprint was built and approved on 2026-12-24 and waited on lot expiry and the keyed streams. Both are in this build.
- **The one sizing** the ruling asks for was run first (run 51968684606). It sizes the co-packed lots out of specification, which are not built. A misprint's charge is inside A4.01's pool and adds no cost beside it.
- **What may move on seed 0:** `retailer_chargebacks`, `distributor_chargebacks`, the two deductions tables, their keys and types, the disputes and their evidence, the remittances and payments, `truth.lot_errors`,
  and the canon keys those feed. A year's pool is dealt to the same total, so a label charge takes the place of another of its own type.
- **What may not move:** orders, shipments, receipts, lots, production, store sales, the own site and Amazon. If one does, it comes back before the record.
- **Its own file entry is empty:** a misprint's charge names no attribute, for the partner's file was right.
- **Not said here or in any public file:** whether seed 0, or any world, has one. It is in the private close table.
- **Still off:** the overage fee and over-shipping, which wait on A5.40 and A5.41.
- **Do not** add a seed or top a world up so that one appears.

### 2026-12-26 — The late-claim fix, main's keyed streams and Costco join U11's build (owner; written before the build)

- **Owner:** "take the late-claim fix into your build, keep Costco on main, take main and start the joint runs on GitHub." And: "On the final build, read A4.01, A4.02, A4.07, A9.11 and A9.12 directly, not by inference. If any moves, stop and bring it to me."
- **Taken:** `u11-late-claims` into `u11-keyed-names`, then main at 3a667ac (PRs 127, 128 and 129). Both sides' code stands. The gate texts with a new number are main's where U11 had not changed them. `a512_cinderhaven_reduction_owed_u11[y3]`, the costing record and `world_hashes_u11.json` stay U11's until the new build is recorded.
- **May move against U11's last record (51840950037, before the keyed streams):** every wholesale row drawn on the old shared seeds (shipments, payments, billbacks, deductions, chargebacks, disputes, carriers and their truth); Costco's orders, shipments, stock and cost, and the plant's; which payment takes a claim, and the marts and canon keys read off any of these.
- **May not move:** store sales, but for what Costco's change moved on main (none); online orders and their paperwork; item setup; prices; scripted days and sizes of the disasters.
- **Recorded once,** from GitHub's file, on `u11-build` and on `u11-joint-hold`. Anything outside this list comes back before the record.
- **The joint runs stayed a rehearsal** until the owner ruled on world 19. She did, on 2026-12-26.

### 2026-12-26 — Goods Costco sends back come off the clubs' sell-through (U11; ruling 20261227-0600's addition, reviewer, for owner review; written before the line is read on this branch)

- **U10's rule below is taken as it is,** from `u10-arm-hold` at 67d6c52. Its sizing script and its 130 clubs come with U10's own merge. The line is not read here on 60 clubs.
- **Only what went back comes off its delivery.** What Costco kept of a load stays: it was shipped to the rotation. A delivery sent back whole takes no days and keeps its place, as a PO that never arrives.
- **One rule for reading raw:** the clubs' stock check's own (`r7_ledger_check.club_arrivals`). A line over by more than a case with no return yet is on its way back, past the window's end. Returns are summed a line before the join, and raw refuses a second return of one line.
- **Shown equal to what the stock step takes off** (`seed_over_ship.refused`) on made-up loads; on each built world the clubs' stock check holds the same reading to Costco's own sales.
- **One thing raw cannot show:** a load the shelf cut to a case or less, still out at the window's end, looks like a case kept. It stays in, a case at most, and can only make the line read lower.
- **A breach here after this is real** and goes back to the reviewer and U10, with no figure.
- **Seed 0 breaches, on U11's side** (question 20261227-0800; private words): the third rotation is under 60, A10.05's "no re-order", on this branch and on U11 without the hold. On-time deliveries do not
  clear it. The check fails under 60; no check reads the row's 75. The cause is open. Nothing is changed to clear it, seed 0 is not recorded here, and U11's 30-world runs wait.
- **The causes to tell apart, written before the one private reading with figures** (seed 0, U11 without the hold and the hold without U11; ruling 20261227-0800, third addendum): the measure
  gives a PO to the wrong depot; goods held in slow clubs, or in one pack, while others are empty; orders sized over what the clubs' members want, or on sales the clubs could not make; goods inside the
  transit allowance but after the weeks they were for, a ship date moved later among them; whole POs cancelled; the case Costco kept. What comes out is one or more of these in words, or "none of them".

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
  **Corrected the same day:** this line first said "none under 75". The reading compared with 60 both times. World 0's third rotation is under 75 (private run 52022834142); the count at 75 is being read. On the old
  one a single rotation is, the published world's third. The measure changed after that red; the old one had counted goods meant for later weeks.
- **Both calibrations read the same** with the hold in (bias run 52014081037), so only their key is re-recorded.
### 2026-12-26 — Plant stockouts stay as built, and the data says so (owner)

Owner: "Stockouts: option 4. They stay as built and the data's notes say runs are held back to empty a shelf. Draft the close wording: forecast error explains about a tenth of the misses and the rest has no registered cause. A9.12 becomes what is held, with the planned days in a row of their own. The hold and the note are settled once, at the close. No further stockout sizing."

- **Why no cause was built:** forecast error, late runs, both together and a missing ingredient were sized on 30 worlds (branch `u10-stockout-cause`, runs 51982602980 and 51991898626). A5.25's forecast error alone misses 0.45 of A5.11's 4.72 points of fill at A5.42's 18 safety days, and 3.51 at none.
- **No number of safety days reaches A5.11,** so A5.42 stands (ruling 20261227-0010, ruled by the reviewer, for owner review).
- **Now:** README, "Notes on the data". No figure, input or signed row changes.
- **At the close, for signature:** the new words in A5.21, A9.12 restated to what is held, and the planned days in A9.21. The first hold and the owners' note are settled there, once.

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

### 2026-12-25 — A payment takes no deduction dated after it arrived (owner; ruling 20261226-0930, condition 9; written before the build)

- **Owner:** "The 17-month netting line: noted for the close table. Fix it on your branch and show me the before and after."
- **The fault:** a deduction was netted on its order's own payment whatever its day. A post-audit claim comes 180 to 540 days after the order ships, so a payment could net a claim made up to about 17 months after it arrived (the reviewer's estimate; the run gives the figure). It is on main, and neither the keyed streams nor Costco made it.
- **The rule (ruling 20261226-1000, reviewer, for owner review):** a deduction by its day, a fine by its month (raw puts a chargeback on no payment, and its day is its month's first), comes off the account's first payment that arrives on or after it and can hold it whole: its order's own payment where that one is late enough, else the next. Oldest first and never below zero, as before; DPI's go on to KeHE. With no such payment by the window's end it is on none, and raw's `remittance_id` is NULL. No draw is made, and no deduction's day, order, type or amount changes.
- **Every deduction, not post-audit claims alone:** a compliance fine 90 days after the order can miss its payment too. One rule in `seed_payment_carry.carries`, both channels.
- **DPI and KeHE:** a claim on DPI that comes after its last payment is taken on KeHE's. The row stays DPI's, so the distributor reconciliation mart shows those dollars as a gap on both, with opposite signs. They net to nothing.
- **Truth:** `truth.payment_carries` holds each one, as it holds one that did not fit. Raw names only the payment that took it.
- **May move:** `raw.*_deductions.remittance_id`; `raw.*_remittances`' net, total deductions, chargebacks applied and residual; `truth.payment_carries` and `truth.remittance_residual`; the marts and canon keys read off those (cash collected, the reconciliation marts). Nothing else. The P&L's deductions go by their own day and stand. A fine may wait longer where a late claim now takes its room.
- **Two lists grow by one table:** `truth.payment_carries` was empty, and now holds late claims by their numbers. So the misprints' switch and short-dated's may move it too (`test_lot_errors.py`, `test_short_dated.py`; both went red on it in run 51899227533). Nothing else on either list changes.
- **May not move:** any deduction or fine; a payment's day, gross or trade; disputes; the pool; costing.
- **The checks:** a new gate, on deductions alone: no payment nets one dated after it arrived. Before and after, on the 30 worlds: `seed-runs.yml`, tier `late`. Disaster 1's own deduction can be a late one, so each world says pass or what moved, and the figures are averages over the 30. It refuses a build with disaster 1 off. Red comes back and is not rerun.
- **One run crashed (51901681219):** it built all sixty worlds, then stopped in the averages with no verdict and no figure printed. The probe took its years from the first world, and another world was paid in fewer. Fixed at aa719d8: a year only some worlds were paid in is named and left out. The same worlds are read once more, once (ruling 20261226-1300, reviewer, for owner review); that verdict stands.
- **The verdict (51911880440, aa719d8): pass.** In all 30 worlds the rest stood still. The longest wait was 518 days and is now 0. Averages, by the year of the payment: 990 / 1,530 / 1,910 deductions worth $485K / $642K / $722K were taken before their day, and now none. Paid in the year, after less before: +$137K / +$33K / -$125K; on no payment, +$37K. 2026 is left out, because not every world has a payment that year, so the years shown do not add up. A4.19 stood still at a tenth of a point.
- **Not recorded, not merged:** branch `u11-late-claims`, from `u11-keyed-names`. It takes `u11-keyed-names` on once the owner has seen the figures.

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

### 2026-12-26 — The leak search looks for one seed's share by its gate's name, not by its digits (ruling 20261226-0600, reviewer, for owner review; written before the next run)

- **What happened:** the truth jobs of 51877564092 and 51878813777 stopped: "a truth-side value is in a lane's file or this job's". No gate was judged and no verdict was read.
- **Reading, not proven:** a chance match. `setup_errors_on_the_worst_kept_sizes` is pooled, so one seed's figure is a count over a small count, and the search looks for 8 digits anywhere in the text. On the
  public lane files alone it finds 97, 76 and 88 of the 127 fractions with a denominator up to 20: the two runs, and U10's 51885702233, which has no such gate and passed. A real leak cannot be ruled out without truth.
- **Decision:** every plain statistic, and a pooled gate's share across the seeds, is searched as before. One seed's share in a pooled gate is searched in the truth job's own output; in a lane's file the gate's name
  stops the job. In a job that reads one world, seed 0's or a probe's, the share is one seed's. A stop prints the gate's name and nothing else.
- **What the search no longer catches:** a single world's share copied into an unrelated public field under another name. `public_entry` refuses the gate and its counts.
- **If the next run stops:** it is not rerun. The gate's name goes to the reviewer, and the 22 lane files of the two runs are deleted that day. The share across the seeds is a fraction too and can match by chance.
- **No gate, band, seed or input changes.**

### 2026-12-26 — Three tests red in five worlds: one run with disaster 1 off (ruling 20261226-0615, reviewer, for owner review; written before the run)

- **Red in both rehearsals, with the hold and without:** `test_the_calendar_keeps_its_rows[depths]` in worlds 10, 11, 21 and 22; `test_scan_units_by_category_and_month_follow_the_row` and
  `test_the_register_row_keeps_parity[Seasonality]` in world 29. U10's 30 worlds have none of them.
- **The run:** `tier=worlds`, worlds 10, 11, 21, 22 and 29, at 062ab83 with `CASE_PACK_ON` off, branch `u11-disaster-off-worlds`, never merged. Names only: nothing is uploaded, and the line on the plant's calendar is left out.
- **Predicted:** worlds 10, 11, 21, 22: 0 not as expected, `[depths]` green in all four. World 29: either 0 not as expected, or exactly the two.
- **All four green:** disaster 1 is the cause, and `depths` gets a linked check beside `counts` and `promoted weeks`: same reader, same one-event limit, pass or fail, a planted wrong depth turns it red.
- **Back to the reviewer:** any of the four red on depths, any other red, and world 29 either way.
- **Seed 0** has the event at Sprouts too and passes `[depths]`: the event does not always break a tier.
- **Read (run 51890510487): 0 not as expected in all five.** Disaster 1 is the cause of the depths reds, and of world 29's two.
- **Built, before its first run:** the linked check `[depths]`, on the calendar less the disaster's event and with what gave way put back. `[depths]` joins the judged-without list. It must be green in worlds 10, 11, 21 and 22; a red goes to the reviewer.

### 2026-12-26 — The season in world 29, read with the surge at the shelf price (ruling 20261226-0700, reviewer, for owner review; written before the run)

- **Reading, not proven:** where a Walmart event of the size covers the surge week, the season reader takes the wrong shelf price for a promotion's and divides that week by the row's lift.
- **Built:** two linked checks, beside `test_scan_units_by_category_and_month_follow_the_row` and `test_the_register_row_keeps_parity[Seasonality]`: the same readers and widths, the surge's sales at the shelf price, no unit taken out. Pass or fail only.
- **They pull two ways.** The division also takes most of the surge's extra units out, and at the shelf price they stay whole, so a linked check could be red in a world that is green today.
- **The run:** `tier=worlds`, disaster 1 on, on the old streams, names only, $0: worlds 29, 2, 18, 19, 25, 10, 11, 21, 22 and 3.
- **Predicted:** world 29: the two originals red, both linked checks green. Worlds 2, 18, 19 and 25: both linked checks green, the originals green. Worlds 10, 11, 21 and 22: the linked `[depths]` green, both season checks green (`[depths]` itself is on the
  judged-without list by now, so its red does not print). World 3: 0 not as expected. No other red than run 51878813777 shows: world 25's customers by state.
- **As predicted:** both pairs join the judged-without list. Anything else goes to the reviewer and nothing joins. Until then the two originals stay unlisted, and red in world 29.
- **Refused:** taking the surge's units out of the reading.
- **Read (run 51893702547): as predicted in all ten.** World 29's two originals are red and nothing else there; world 25 has its known one; the other eight have 0. The linked `[depths]` and both season checks are green in every world.
  Both pairs are on the judged-without list now.

### 2026-12-25 — U10's keyed streams (68bde19) are on U11's branch
- **Taken as U10 wrote them:** the carrier, ship notice, fill reason, payment format and clarity, promo billback, payment residual and the store a lot goes to. **Not taken**, because U11 writes those rows itself: the receipt, event chargeback, event deduction and data-defect chargeback streams (seeds 401, 403, 404, 301).
- **Gone:** the seeders' two main streams (seeds 100 and 200) and every draw kept only to hold their place, with the old random disputes, evidence and chargebacks nothing was written from.
- **U10's stream test** (`tests/test_keyed_draws.py`) runs on U11's seeders, less the mechanisms U11 retired; its list of draws now also reads U11's own modules.
- **Written before any build.** Beside the list in the entry below, may move: `raw.retailer_shipments` and `raw.distributor_shipments` (carrier, ship notice), both shipment-line tables (the reason of a short line only), pack records if the notice or the carrier feeds them, and `costing.fct_lot_shipments` (the store). May not move: everything the entry below says may not, the units any line shipped, every load's dates, and any other costing table.
- **Tested:** GitHub run 51887305190 (6f81f5b), fast tier and database tests all pass.
- **Trial build, GitHub run 51887307596** (6f81f5b): 22 tables moved and every one is on the two lists. No row count of an order, line, shipment, receipt or payment table changed; the plant's stock and every costing table but `costing.fct_lot_shipments` stand. It is red on the unrecorded baseline and on that table's own record.
- **Not recorded.** The baseline waits for the owner's ruling on U10's two tables and for main. Nothing here goes to main.

### 2026-12-25 — U11's draws are keyed by what an order is, never by its number (owner, "one account can't move another's draws")
- **Was:** the partners' fines and claims, the over-shipped lines, the label charges, a load's proof of delivery, a payment's residual and the corruption pass were keyed by `RS-`, `RO-`, `RREM-` or `LOT-` numbers. Those are places in a list every account shares, so one account's added order re-drew the others'.
- **Now:** `seed_deductions.order_names` (account, day, its number that day), as U10 uses on `u10-keyed-streams`. A payment is its account and month. A lot in the corruption pass is its size, its date and its place among those alike. The ledger's fates of a fine, a price and an over-shipped line follow the same names.
- **Written before any build.** May move, in every world: the retailers' and distributors' chargebacks and deductions, disputes and evidence, receipts, `po_unit_price` on lines a stale file priced, wrong-tier prices and so invoiced dollars and trade, payments, placement costs' deduction numbers, small accounts' receipts, truth's tables of these, which lots' dates arrive damaged, and `raw.po_revisions` through a label charge. May not move: orders placed and their units, scans, the plant's calendar, runs and lots made, the own site, Amazon. Anything else that moves is looked into before a record.
- **Still joint, for a cause:** the pool's dollars, a stale file's chance (a registered number over the year's POs), the case-pack lean's mean, the corruption pass's share. An added order moves those chances a little; it opens no other account's stream.
- **Limit:** the small accounts are one account here, as they are where their orders are drawn. The store a lot goes to (`LOT_STORE_SEED`), carriers, payment formats, promo billbacks, fill reasons and ship notices come with U10's fix.
- **Held by** `tests/test_keyed_names.py`: a key that is a numbered id fails off the source, and an order more for one account may open no other stream for another's; the same check on numbered names must fail.
- **Trial build, GitHub run 51884042652** (f4d1f51): 17 tables moved and every one is on the list above; no order's units, scan, run or lot made moved, and no costing record. It is red on the unrecorded baseline alone.
- **Not recorded.** The seed 0 record waits for U10's fix, so both land in one change. Branch `u11-keyed-names`.
- **Do not:** choose a key or a seed after reading a figure; key a new draw by an id that is numbered across accounts or sizes.

### 2026-12-25 — The joint 30-world runs are made again on the fixed streams (owner's question; answered by the session)
- **Owner:** "Fix first. Give each job its own stream on its own branch, so one account can't move another's draws, and fix the stream test so it catches this. Costco goes on top afterwards. Bring me both tables before either merge." U10 builds it, from main.
- **Yes, every arm is made again before the joint table counts.** U11's branches still hand seed 100 and seed 200 from job to job. What is still written from them: the carrier, a payment's format and clarity, and the promo billbacks (which order, how much, which day). Billbacks are in the deduction pool and the payments, which the table prints.
- Runs 51877564092 (with the hold) and 51878813777 (without) finish as rehearsals: read for reds not on the lists, for the worlds without disaster 1 and for ruling 20261226-0330's world 3. No figure of theirs goes into the table.
- **U11's own leak, fixed on U11's branches:** `seed_assessment`, `seed_over_ship`, `seed_item_setup`, the proof of delivery, the lot's store and the payment residual key their streams by a shipment, order or payment id. Those ids are places in a date-ordered list, so one account's added order re-draws another's. They are to be keyed by what the order is. Fill reasons and ship notices are one sequence over all orders, and go with U10's fix.
- **Do not:** key a stream by an id that is numbered across accounts (`RO-`, `DO-`, `RS-`, `DS-`, `RREM-`, `DREM-`); choose a key or a seed after reading a figure.

### 2026-12-25 — Short-dated beside the hold: the lots are walked with the hold in; what this branch's seed 0 may move (session, for owner review; written before the build)

- **Owner, 2026-12-25:** "Record short-dated and start the joint 30-world run."
- **Found while merging, before any build:** short-dated reads each order's lots from a walk of the plant made before costing (`seed_lot_errors.walk`). It did not know of the hold, so it would have made the held runs on time, and costing makes them late. Costing's own check would have stopped every world. The walk now takes the hold's late runs and the runs ordered before it, the two things costing is given. Nothing else about short-dated or the hold changes, and with no hold the walk is as it was.
- **The test** makes the held sizes' lots both ways on made-up sales, and fails when the walk is not given the hold.
- **This branch's seed 0 has never been recorded.** Run 51853971334 (11d71ac) built it without short-dated; 44 tables differ there from `u11-build`'s, the hold's. **Against that run only short-dated's ten may move:** both deduction tables, both dispute tables, both remittance tables, type changes, placement costs, retailer dispute evidence and post-audit claims. No costing table, no order, no scan. The set of tables is the same. Anything else comes back before the record.
- **Then:** its hashes are recorded on this branch alone, with costing's, and `CALIBRATED_ON` takes the key of its store sales. The two constants were measured on this branch (bias run 51855758685) and do not change.
- **Reading one arm against another (U10's message, ruling 20261226-0500):** on main, `seed_retailer` hands one generator (seed 100) to orders, shipments, remittances, promo billbacks, data-defect chargebacks, audit claims and pack records, and `seed_distributor` does the same on seed 200. The hold changes orders, so between an arm with it and one without, a move in any of those, or in carriers, recoveries or dispute outcomes, can be shifted draws, 2023 included. **The joint table gives such a move no cause unless it was checked,** and says so beside it. Whether main's streams are split first is with the owner.
- **Recorded from GitHub run 51875643448** (e326fa2). Against run 51853971334 exactly short-dated's ten tables moved; no costing table, order or scan did. 44 tables differ from `u11-build`'s record. `CALIBRATED_ON` is the key of its store sales, which short-dated does not touch. Its red tests are the ten of the hold's online and payment-day names already listed as open with the owner, and the costing record, which is this one. None is accepted by recording it.
- **The joint 30-world run is started on this record** (`tier=measure`, $0): a rehearsal, always red at the end.
- **The hold table's short-dated line** was sized without the co-packers' hold. The joint run shows what is built with it.

### 2026-12-25 — Four worlds without disaster 1, not five: 1, 3, 8 and 12 (owner)

- **Owner, 2026-12-25:** "four is fine if four is simply what the build now produces, with no seed, input or rule changed to get there."
- **Read (run 51841089969, all 30 worlds):** 1 and 12, too few subscriptions to cancel; 3 and 8, the shelf's price. The same reasons as before. World 26 has the disaster.
- **Nothing was changed to reach it.** Five were counted at 79a0c35 (run 51739013271). From there to here the disaster's script, the reasons a world comes back, the plant calendar's check, the online orders' code and the 30 seeds are the same; `seed_case_pack.py` differs by its switch and by words. The calendar check's own change (a9d0fd2) came before that count.
- **What did change is the sales under it:** U10's merge, for its own reasons and on rows the owner signed (A2.09's yearly decline on five sizes, with Kroger's window and lot expiry). World 26 was out because the disaster's moved online orders decided one of the plant's stockout weeks differently. On the new sales they do not. Which of the merged changes did it was not taken apart.
- **So:** `case_pack_why.ACCEPTED` holds the four, and an average of the disaster's figures is over 26 worlds and says so. World 26 coming back for its old reason now makes a run a rehearsal, as any other world would.
- **[close table]** Disaster 1 is in 26 of the 30 worlds. This replaces the 25 of the entry "Disaster 1 on seed 0, recorded".

### 2026-12-25 — Disaster 1's hold test is read again with the deduction as the main dataset has it (owner told; U11)

- **Why:** `keystroke_hold.py` takes the deduction at the rates' expected dollars. The world's own differs, and it is dated cash. The private reading of A4.02 showed it.
- **What:** the same test, the same basis and rows, with that one amount as built. It is truth's, so it runs in the private repository, inside `keystroke_truth.py`, and `keystroke_hold.py` refuses an amount anywhere else.
- **Written before it runs:** the year's total is unchanged, so EBITDA must not move. If the first hold moves in either deciding run, it is the owner's (STOP 2). Nothing in the script changes for it. The other parts of the disaster stay expected dollars.
- **Read (private run 51860739465, c818727):** with the deduction as built, the first hold is 2024-11-15 alone and 2024-11-15 after section 1a's costs. Both are the same with the deduction's timing left out, so its size does not decide the date. After section 1a's costs the disaster moves nothing. Alone it still moves the signed line, as the owner has been told.

### 2026-12-25 — Five public logs and three seed 0 files deleted; A4.02's print; what its 2024 move is made of (owner)

- **Owner, 2026-12-25:** delete them "once you have confirmed no record, signature or check depends on them". **Why they had to go:** each showed the deduction pool by type with disaster 1 on, and set beside a run without it that gives away the answer key.
- **Deleted:** the logs of runs 51841089969, 51841086722, 51840950037, 51840956776 and 51843425120, and the `seed0` files of the last three. The runs' own entries stay, so a citation here still names something.
- **Checked first:** no code, workflow or signature reads them. Seed 0's record came from 51840950037: its 84 tables and costing's 7 equal that run's file. The count of worlds without disaster 1, world 19's sentence and ruling 20261226-0200's legs came from 51841089969. All five logs and three files are kept in the owner's private folder, with their hashes.
- **A4.02 (owner):** the printed 2024 split stays "without the disasters", with the with-disaster figure beside it.
- **One more private run (owner):** `keystroke_truth.py` now also says which accounts, types and errors 2024's move is made of. It prints in the private repository alone; its figures are not for this file.

### 2026-12-25 — Online reds with the hold and U11 together: open with the owner, not accepted

- **Seen:** run 51853974283 (11d71ac), worlds 2, 18, 19, 25 and 26. Own-site checks are red in all five, and seven Amazon checks in world 26.
- **The same tests are red in the same worlds with the hold alone,** U10 says from its 30 worlds (run 51841191108, 1bcfdb6): the nine own-site ones in worlds 18 and 19, the seven Amazon ones in world 26. World 2 has none of the five U10 lists as not red there. Six of U11's are linked checks standing for the originals (ruling 20261225-1230).
- **Label:** "open, owner to confirm at the joint table". The owner approved leaving online orders unplaced on smaller figures than were built, and Amazon was not in that first table.
- **What was not compared:** the amounts. A world's log gives names only, and U11's cuts change what is in stock.
- **World 3, which has no disaster 1: 16 not as expected, in three groups** (ruling 20261226-0330, reviewer, for owner review). Same label, no acceptance:
  - nine that are red with the hold alone too (run 51841191108, lane 2). Own site: the 3PL of A8.13, orders by month and type, orders by type, parcels and 3PL by year, each code at its rate, size shares, dollars by year and type, jars by year and type. And the days-payments blend.
  - the six linked own-site checks, `test_the_own_site_as_it_was_planned_keeps_its_rows`: dollars, jars, orders by month and type, orders by type, parcels and 3PL, size shares.
  - U11's own `test_subscription_orders_and_dollars_are_a8_02s_once_the_boxes_disaster_1_stopped_are_put_back`. The ledger names no box there, so it reads the world alone. With the hold alone, 2025's subscription orders and dollars are already off, the two things it reads.
- **Written before the 30-world run:** in a world without disaster 1, those seven of U11's are red only where the own-site test they stand beside is red in the same world. A red without it goes to the reviewer.
- **How it is checked** (ruling 20261226-0615, which replaces 0330's third condition, since a world with a disaster on sends no failure message): by name. The seven are red only where the own-site orders by type or dollars of the
  same world are red; a red without one goes to the reviewer. The joint table shows the seven by name.
- **Read over 30 worlds (run 51877564092, a rehearsal at 44b0d34; its lanes finished, its truth job stopped, no gate judged):**
  - The seven keep the rule in worlds 1, 3, 8 and 12. The subscription test is red in 1 and 3 only, the two where the hold alone (51841191108) names the subscription side.
  - The seven Amazon tests are red in worlds 5, 7, 13, 16 and 26 and in no other. World 2 has none of the five named for it.
  - **The hold's by test, not by world,** green in all 30 worlds without it (51878813777). `test_own_site_disputes_are_group_8s_by_month_and_network`: 1, 4, 5, 7, 13, 15, 16, 17, 21, 22, 24, 27 here; 0, 1, 4, 6, 13, 15, 16, 17, 21, 22
    with the hold alone. `test_an_own_site_order_costs_its_parcel_and_3pl`: 0, 1, 4 to 7, 13, 15 to 19, 21 to 24, 26, 27 here; the same less 0 with the hold alone. Either goes to the reviewer only if red in a run without the hold.
  - Red in all 30, as their originals are with the hold alone: the linked `size shares` and the linked days the payments land on.
- **The label stays on this branch.** No limit, test or list changes.

### 2026-12-25 — Disaster 1's wholesale linked checks beside the hold (session, for owner review; written before the run)

- **Two things now stand between the built orders and the plan:** the hold's moves and the disaster's cut. The linked checks undo the hold's where the unlinked test already does (ruling 20261225-1700), and the disaster's as ruling 20261226-0200 says. `hold_undone.READ_UNDONE` gains the one reader. A line is never both: the build stops if the disaster's size is a held one.
- **The days payments land on are not undone,** as in U10's own test, so that red stays red in the linked check too. It is the hold's, open with the owner. A linked check that undid it would have hidden it. **Superseded 2026-12-29:** the owner ruled that the mix is read with the moves undone, and the payments as built.
- **To be seen:** the other four and the promotions pair green in the six worlds. A red in any of those goes to the reviewer.
- **Read (run 51859293770, worlds 2, 3, 18, 19, 25 and 26): as written.** The other four and the promotions pair are green in all six, and the days the payments land on are red in all six, the hold's. The online reds are the names already listed above and no others; world 25's customers by state is the known one.
- **New, if seen:** an Amazon red in any world but 5, 7, 13, 16 and 26; or in world 2 the 3PL of A8.13, an order's parcel and 3PL, the codes, the jars or the disputes. That goes to the reviewer.

### 2026-12-25 — tier=measure: 30 worlds for the joint table, before the spike gates have their centres (ruling 20261226-0230, reviewer, for owner review)

- **Why:** the owner's joint table needs U11 with and without the hold over 30 worlds, U10's close needs that table, and the spike centres are drawn only after U10 closes. No ruling makes the table wait for them.
- **What:** close's worlds, lanes, truth job and judge. The eight spike gates read no world and print "not judged in this run". It never passes, in code, whatever its gates say; its last line is one fixed sentence, and its last job is always red. It stops once the gates have their centres. `refuse_waiting` is unchanged, and close still stops.
- **What it will show that is already known:** the six tests of ruling 20261226-0200, in worlds with cut lines: dso_on_the_built_account_mix, account_table_and_accounts_that_decline, days_payments_land_on_blend, receivables_and_builds_months, wholesale_gross_by_account_equals_the_ladder and promotions_lift_and_dip_sales. Any other unlisted red goes back to the reviewer.
- **Its figures are a rehearsal** while world 19 is open with the owner (ruling 20261225-2200), and are not ready to sign.
- **Cost:** $0, the public repo.
- **At the close:** its record is named here once it has run, and the close table lists every gate red in it, what changed since, and under which ruling.
- **Do not:** draw seeds 1870 to 1933, 3060 to 3089 or 3164 upward for it; add, remove or reword an expected-red entry from it; or edit `tests/spike_expectation.py` after it is read, except by a ruling.

### 2026-12-25 — Six tests are red in the worlds with disaster 1, outside seed 0 (ruling 20261226-0200, reviewer, for owner review; written before the run that tests the cause)

- **The finding stands.** Run 51850886401 (a7abe8c): in worlds 2, 18, 19 and 25 five tests that hold wholesale to A1.01's ladder and the promotions test are red; world 26 has the five; world 3, which has no disaster 1, has none. Until that run no world but seed 0 had its acceptance tests judged with disaster 1 on.
- **Cause as read, 1 to 5:** the disaster's cut of Kroger's and Sprouts' lines comes after the orders are settled on the ladder. Seed 0 has no cut. **Cause as read, 6, the weaker half:** a Walmart rollback of the size covers the surge week, so the wrong shelf price is read as a promotion's.
- **One run first, $0:** worlds 4, 7, 5 and 16 at a7abe8c, on a throwaway branch that changes the job's list of worlds and nothing else. **Tests 1 to 5 must be red in 4 and 7 (lines cut) and green in 5 and 16 (the disaster, no cut).** Test 6 is recorded and predicted for none. Any other result goes back to the reviewer and nothing is built.
- **As predicted:** each of the six gets a linked check on the world that ships, under the ruling's conditions, and the short-dated record and the pool answer may go on.
- **Read, 2026-12-25 (run 51854036244): as predicted in all four.** The five are red in 4 and 7 and green in 5 and 16. The promotions test is red in 16, where nothing was cut, and green in 4, 5 and 7.
- **Built, before its first run:** five wholesale checks that put the cut's units back at the line's right price, told apart from an ordinary cut by the script's own draw; a promotions check that reads the surge at the shelf; and a check, pass or fail, that the promotions test is red exactly where a Walmart event of the size covers the surge week. The readers and limits are the original tests'. **Any of the seven red in any world means the cause is wrong, and it goes back.**
- **Read, 2026-12-25 (run 51856852207, worlds 2, 3, 4, 5, 7, 16, 18, 19, 25 and 26): all seven green in all ten.** No switch-off run is owed. The one red not on a list is A8.20's state check in world 25, U10's and known. World 19's plant calendar is still open with the owner.
- **Provisional, for the owner's signature in the close table:** in a world with cut lines, the cut accounts' 2024 order dollars sit under A5.38's share of A1.01 by the cut, and the check reads them with it put back; and a Walmart rollback of the size can cover the surge week, where the promotions test is read with the surge at its right price. The prints are the switch-off build's.
- **Do not:** move the cut before the ladder settles, make Walmart's rollbacks give way, or change a limit.

### 2026-12-25 — Short-dated deductions are on (owner's word; written before the build)

- **Owner, 2026-12-25:** "Short-dated goes on once U10's lot expiry has merged." It has (main a289333). The chance is the owner's 0.80, not moved to fit A4.01's pool. No registry row prints it yet: it is owed a row to sign.
- **The rule for the record:** the owner asked for the figures to be read again on the merged code first. GitHub run 51841086722 does that, 30 worlds off and on. Nothing is recorded until all 30 are in.
- **That run ends red, and it was known before it started:** the pool's built total is higher with the switch on, by the short-dated dollars. The probe calls that a move. The owner approved the switch with that stated. Gross and the count of late orders stand still.
- **May move, and must not move:** the two lists under "slice 6b" below, unchanged. Anything else that moves comes back before the record.
- **The 30-world runs hold world 19,** so by ruling 20261225-2200 their figures are marked as a rehearsal.

**Read, all 30 worlds (GitHub run 51841086722), and not recorded.** The pool grows by $45.6K / $79.2K / $95.3K on average, against the type's share of $52.6K / $76.9K / $100.8K. Gross and the orders stand still.

**A finding that stands: the list written before the build was broken.** In 25 worlds the dollars of other deduction types moved in 2024. None moved in 2023 or 2025, nor in worlds 1, 3, 8 and 12, which have no disaster 1, nor in 22.
- **Why:** disaster 1's deduction takes the place of rows of its year's pool, for its own amount. Which rows is dealt on what they say, their order with it, and short-dated moves some rows to other orders. The same dollars give way, of other types.
- **Ruled by the reviewer, for owner review (20261225-2345):** the list's two halves could not both hold once the disaster was kept inside the year, so the line is replaced by one that can be checked to the cent in every world, year and type (slice 6b's list, below). This is the third rule set changed after a red. The generator is not changed.
- **The check** is in `tests/probes/short_dated.py`. It reads truth on the runner, and pass or fail alone leaves. The by-type lines are no longer printed: they were made of the rows that gave way. The old red on the pool's built total is gone with them: the owner approved that growth, and the new rule holds it to exactly the new deductions.
- **Before the record:** one compare run on 30 worlds, all passing; the hold test with both switches on; A4.02's 2024 split off and on. A moved first hold or a changed printed digit goes to the owner first.
- **"Over its share" is now the pool's move less the share,** not the type's own move less the share. The two differ in 2024, in a world with the disaster, by what gave way of the type.
- **Run 51846102398 judged nothing.** Its "before" was `u11-build`, whose code has no short-dated names for the probe to read, so all 30 worlds stopped before a comparison. The next run's "before" is this branch with the switch off and nothing else changed, on a branch of its own, `u11-s6b-off`, which never merges. The check is unchanged.
- **Seed 0 with the switch on** (run 51846615958, not recorded): ten tables moved, all raw and all on the list; no gate and no test is red.
- **The pool by type is not read in this repository** (ruling 20261226-0100, reviewer, for owner review; it replaces 20261226-0015's first condition). Beside the pool with disaster 1 off, any pool by type with it on shows the disaster, and figures with it off are public for good. So on a commit that has the disaster's switch, on or off, `probe`, `seed0`, `compare` and `pool` refuse `deduction_types` and `pool_by_type` outside the private repository. There `ci_seeds.py pool` prints the 30-world average alone, in whole thousands. DECISIONS says that a reading was taken, its run and where it is kept, and no figure.
- **Read again on U10's merged code (run 51848976391, 30 worlds, all passing):** the pool grows by $45.6K / $79.2K / $95.3K on average. Over the type's share: -$6.8K / $2.3K / -$5.6K; the main dataset's own: -$9K / $95K / $105K.
- **The draws, read on 30 worlds (run 51848996878, this branch against itself with the switch off):** the payments' lump passes everywhere, A4.07's four gates stand as they did, and the pack records keep their typed shares. **A4.02 is red:** in each of the three years, in at least one world, a bucket moves by a printed whole point. That is STOP 1. It goes to the owner with seed 0's own figures, which are read privately. **Nothing is recorded until the owner answers.**
- **Why it may have been bound to:** the pool grows, and what is added is not split as the rest of the pool is. That is not checked: the figures are the private reading's.
- **The hold test now has rows with both disasters in,** and prints the date alone for those.
- **Read (run 51857336832): the first hold moves on the main dataset's own reading,** from 2024-11-15 to 2024-11-14 after section 1a's costs, and the same with both disasters in. Alone on the signed rows it goes from 2024-11-28 to 2024-11-15. On the 30 worlds' average it does not move in any row. **STOP 2: to the owner, with A4.02.**
- **After section 1a's costs, note and EBITDA:** $6.099M becomes $6.269M; -0.6109 / -1.0270 / -1.2379 becomes -0.6019 / -1.1220 / -1.3429 ($M). On the average: $6.090M; -0.6041 / -1.0293 / -1.2323.
- **A mistake, 2026-12-25:** a table of averages was pushed here under the wrong run's name (c3a4a8f) and taken out in the next commit (4b553ad).
- **Owner, 2026-12-25, both stops answered:** "the hold table uses the 30-world average. The hold stays 15 November 2024, with my main dataset's own draw (14 November, $6.269M) shown beside it. Record short-dated and start the joint 30-world run." The owner had seen A4.02's split, off and on, before saying so. A4.02 is not restated here: it stays for the pool answer and the close table.
- **In code:** the average is section 1a's last cost (`price_inversion_hold.EARLIER`), so every later hold test starts from it. `short_dated_hold.py` still prints both readings, on the costs before it.
- **Recorded from GitHub run 51853965769** (seed 0 at 4461cc3; nothing under generation, sql or vendor has changed since but the words and the list of the four worlds): ten tables, all raw and all on the list. No costing table moved, so `costing_world_u9.json` stands.
- **Still a rehearsal:** no gate reading, close line or average over worlds is recorded from the 30-world runs, which hold world 19.
- **For the close table:** switching one mechanism on changes which rows give way to disaster 1 (principle 11, as built). In world 13 short-dated's own line rises by less than the pool does.

### 2026-12-25 — U10's consequence chains join the branch that holds the hold and U11's cuts (session, for owner review; written before the build)

- **Taken:** `u10-retailer-cuts` at 9c26392 (code 5457362; rulings 20261225-2130 and 20261225-2300). Only on this branch: `u11-build` has no hold, so its arm has no chains, and that arm's survivability line says so.
- **What it adds:** `truth.consequence_chains`, written last, from the built world, so a breach U11's errors cause at Whole Foods or Sprouts gets its chain too. The survivability test is off the expected-red list here: a missing chain is a real red.
- **It may stop a build.** Walmart, Kroger, UNFI or KeHE below its A10.02 line for long enough, or a supplier past 45 days outside the hold, has no rule. U11's cuts, disaster 1 and over-shipping can do that. It goes to the reviewer by account and world, never by size or cause. No rule is added and no line is widened.
- **May move:** `truth.consequence_chains`, and in worlds 15 and 16 Walmart's second bad quarter, drawn again. U10 read that without U11's cuts; another world may move here.

### 2026-12-25 — The co-packers' hold and U11's cuts in one world, for one measurement (owner's word; written before any run)

- **Owner, 2026-12-25:** "wait: the hold and your cuts get measured together and I restate once. You may size your cuts now, on the branch U10 names for the hold." The branch is `u10-copacker-hold` at 1bcfdb6. This one, `u11-joint-hold`, is that and `u11-build`. **It does not merge to main,** and neither does the hold.
- **U11's own cuts are already built:** A5.10's `data_defect` revisions behind a charged setup error, and disaster 1's cuts of Kroger's and Sprouts' lines. This measures them. No rate, depth, share, width or band is moved to bring them nearer A5.12, or to clear 2025 wholesale, which stays red as a finding.
- **The measurement:** 30 worlds, seeds 0 to 29, four versions: neither (main), the hold only (`u10-copacker-hold`), U11 only (`u11-build`), both (this branch). Read: own cuts, plant fill, fill failure, orders shorted, the scored in-full, wholesale invoiced. Then one restatement of A10.07 and 2025 wholesale goes to the owner, with the online orders left out at their built figures.
- **How the two meet in the plant's calendar** (`settled_with_hold`): the online orders U11 moved, and disaster 1's, are judged on the orders before the hold, since the plant had no hold in sight. The hold then cuts, and the calendar is settled once on what is left. Disaster 1's size is made in-house, so it is never a held one.
- **Checked, not assumed:** the build stops if disaster 1's size is ever a held one (`seed_case_pack.check_not_held`; U10's suggestion).
- **Not joined:** loads that ship over (off) beside the hold; the build stops if both are on. Over-shipping cannot come first: A5.40 and A5.41 are not in the vendored spec, and its switch waits on the signed close table. So the joint table is read without it, and says so.
- **Not printed:** Cinderhaven's cuts by reason, and `tests/probes/hold_table.py`, on a branch with disaster 1 on. Beside main's, a split could give away the disaster's size. The total by year is what the close run's gates already print.
- The misprinted lots (off) are walked without the hold's slip: to be joined before they go on.
- **May come out red, and is then a finding, not tuned:** a wrong price tier on a line the hold cuts (the undone read adds its units back at the invoiced price); a swapped Amazon line in a week its Buy Box was lost whole.

### 2026-12-25 — U11 takes the payment rule: no payment below zero, no trade line cut to pay for it (session, for owner review; written before the build)

- **Merged:** `u11-payment-floor` (70733d0) into `u11-build`. On main's code it moves nothing: 30 worlds, 80 tables, equal byte for byte (runs 51850193322 and 51850648093).
- **What U11 adds to it:** payments are worked out here before deductions are numbered, so a carried deduction is written once, on the payment that took it. A carried chargeback counts in the lump (A4.19) of the payment that nets it, not of its month's.
- **The trade check** reads a payment's chargebacks off its own column, once A4.15's excess is on. `r7_ledger_check.carry_problems` holds that column to the chargebacks themselves.
- **May move on seed 0:** nothing, but for one empty truth table more, if no payment there passes what it pays. If one does: the payments of that account from that month on, the payment its carried deductions name, and what is read from them. Anything else goes back to the reviewer.
- **Not merged to main** before U10 closes.

### 2026-12-25 — Calibration on U11's own store sales: WEEK_BIAS -0.0005, DOOR_BIAS -0.0040, both as they were (registered before the close run)

- **Decision:** bias run 51844580989 at d01ba72 reads WEEK_BIAS = -0.0005 (0.29949, se 0.00010) and DOOR_BIAS = -0.0040 (0.54595, se 0.00110), the values already registered. Only CALIBRATED_ON changes, to this branch's world 0: f787f992...
- **Why:** U11's lost weeks change the store sales, so a close run may not judge week and door sigma on main's key.
- **With the hold in, the same two values:** bias run 51845415450 at 6708182 (`u11-joint-hold`) reads -0.0005 (0.29949) and -0.0040 (0.54595, se 0.00110). No constant differs on this branch. Its own seed 0 is not recorded, so a close run here checks the key again.
- **Measured again on U10's merged sales, the hold and U11 together (bias run 51855758685, 9f103c9):** WEEK_BIAS -0.0005 (0.29949, se 0.00010) and DOOR_BIAS -0.0040 (0.54595, se 0.00110), the same again. All four door plants fail, and the ACV spread reads 0.3499 against 0.35. **CALIBRATED_ON is not changed yet:** it is the key of the seed 0 this branch records, and that waits for short-dated. Short-dated moves no store sales, so no third measurement is owed unless the key says otherwise.
- **No close run follows yet.** Run 51849327987 stopped before it built anything: the spike gates' centres (seeds 1870 to 1933) are drawn once, after U10 closes. They are not drawn early and the stop stays.
- **Worlds 2, 3, 18, 19, 25 and 26 are read by a job of their own** (`-f tier=worlds`; ruling 20261225-2200, condition 4): each world's own gates and acceptance tests, by name alone. It judges no cross-seed gate and reads no truth-side one, so it closes nothing. A red that is not listed goes to the reviewer. All green does not clear world 19.

### 2026-12-25 — Main's trends and expiry on seed 0, recorded; world 19 is open (ruling 20261225-2200, reviewer, for owner review)

- **Recorded from GitHub run 51840950037,** one build at e19a35b: `world_hashes_u11.json` and `costing_world_u9.json`, each equal to the run's file hash for hash. **38 tables moved: the 37 main's own changes moved, and `raw.deduction_type_changes`,** which follows the deductions. The set of tables is the same. All of it is on the list written before the build (the entry below).
- The run was red on the two old records alone. Seed 0 did not stop at the plant's calendar.
- **Tripwire 1 of ruling 20261225-1400 is hit and open.** In run 51841089969 (30 worlds, `u11-s6b` at 8ab1cd4) worlds 2, 3, 18, 19, 25 and 26 say the lost weeks changed the plant's calendar; on the old sales it was 14 and 19. World 19 says by more than two weeks. A 30-world run that holds it is a rehearsal, until a shown defect is fixed or the owner accepts world 19 by name. The two weeks, and how they are counted, do not change.
- **Tripwire 2 is unread in all six worlds.** One free run judges their costing gates, fill gates and plant tests. A red there that is not listed goes back to the reviewer. All green clears nothing.
- **Nothing else is recorded:** no gate reading, no close line, no average over worlds, and `case_pack_why.ACCEPTED` stands. Worlds 1, 3, 8 and 12 have no disaster 1 now, and 26 has it again: that list is with the owner.

### 2026-12-25 — U11 takes main with the sales trends, lot expiry and Kroger's window (session, for owner review; written before the build)

- **Merged:** main a289333 (code at 6129437) and disaster 1, on, into `u11-build`. Checked first: the expiry code on main is the code U11 sized on; fast and database pass at main's merged head (run 51814760665); its 30 worlds (run 51814763638) have one red not on the list, `test_own_site_customers_live_where_a8_20_puts_them` at seed 25. The same red in U11's 30 worlds is U10's, not new.
- **Costing** takes the merge already made and read on `u11-s6b`: main's expiry, with over-shipped goods that come back keeping their own lots' dates.
- **Settings:** the late windows are main's (A5.15, A5.45). The receiving and assessment settings main lists as owed to U11 stay retired.
- **May move on seed 0:** what U10's trends, window and expiry moved on main (PRs 120 and 124), and through them the tables U11 derives from orders, scans and shipments: deductions, chargebacks, remittances, disputes, claims, listings, disaster 1's and disaster 2's rows, and costing. No U11 rate, key, stream or switch changes.
- **Must not move for any other reason:** the schema of every table and the set of tables. Disaster 1 still fits seed 0. A world outside 1, 3, 8, 12 and 26 that loses it goes to the owner before anything is recorded; the five were accepted on the old sales.
- **Recorded only from GitHub's file,** once, after it is read against main's own world 0. The own-cuts gates' readings in `expected_red_gates.json` are the old ones until a 30-world run replaces them.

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

### 2026-12-25 — Disaster 1 on seed 0, recorded: `CASE_PACK_ON` is on in U11's branch; five worlds without it (owner)

- **The owner, 2026-12-25:** "Record disaster 1 with five worlds without it (1, 3, 8, 12, 26); its averages are over 25 worlds and say so." This replaces the four accepted before.
- **From GitHub run 51740554537,** seed 0 at 86054ed with the switch on in the runner's copy, read against run 51737034057 (off). Only DECISIONS differs between 86054ed and this commit's parent. 43 tables moved: the 42 listed and `raw.map_violations`. 229 keys moved, in the listed families.
- **The four recording rules passed** (run 51738618651).
- **The rehearsal rule gives way for those five alone,** each for the reason it has now (`case_pack_why.ACCEPTED`). Any other world without the disaster, or one of the five for a new reason, still makes the run a rehearsal and goes to the owner. Before this no run of the 30 could pass.
- **Every table of legs says how many worlds an average of the disaster's figures is over.** The count is taken again after U10's stock changes merge.
- **Printed figures and the canon stay without the disaster,** the others beside them (owner, 2026-12-24).
- `test_seed_costing_moves_nothing_but_due_and_paid_dates` is off the disaster's red list: its record holds the disaster now. The put-back test stays on it until the last ledger step.
- **[close table]** Disaster 1 is in 25 of the 30 worlds. Every average of its figures is over 25, and says so.

### 2026-12-25 — Disaster 1's recording rules, rewritten after a failed run (ruling 20261225-1500, for owner review)

- **What failed:** GitHub run 51734481490 at a41936f. "The dollars placed are the same" and "every 2023 and 2025 difference is a PO taking another size" were red; "no other account differs" passed. Nothing was recorded. This is a rewrite after a red, and the second of the night (the other is 20261225-1400).
- **The first rule read the wrong column, and could not pass.** A year's dollars are fitted on the plan's own units. Units first asked for are worked back from those through drawn revisions, so they equal the fitted dollars in no year.
- **The second rule was a prediction that failed.** Walmart's last POs of 2023 cover January 2024, and the surge takes its units from the size's other 2024 weeks, January among them. 2023 is fitted again to the same dollars, and cases move with no size changed. The generator is not changed to hide this.

**The four rules, written before the one run they judge** (`tests/probes/case_pack_moves.py`):
1. The dollars placed (lines not cancelled, current units, at the plan's price) are the same to the cent for every account and year but the disaster's three accounts in 2024. A kept cancel's units are ordered again on another PO, so counting the cancelled line too would count them twice.
2. In 2023 and 2025 the POs are the same ones on the same days, and only Walmart's differ.
3. No PO of any account but Walmart differs in sizes or units first asked for, in any year.
4. Walmart, planned on the switched-on sales with the switched-off units put back in the 2024 weeks a 2023 PO covers, has the switched-off plan's 2023 lines. What is put back comes off the surge's own week. It fails too if raw's 2023 moved and the plan's did not, or the reverse; if a size's year does not hold; or if the surge's week cannot take the difference.

- **Rule 4's wording was corrected before any run** (the ruling's addendum). Put back without holding the year's total, it failed 8 of 12 made-up trials where the cause was right; as it stands it passes 12 of 12.
- Each rule has a planted fault that it catches, with no database; rule 1's world has kept cancels.
- One run. A red comes back to the reviewer, with the cause shown on seed 0 itself.
- **Result, added after the run (GitHub run 51738618651, commit fafadb0):** all four rules pass on seed 0. One account moved: 207 POs of 2023 hold the same sizes and other units, 12 of 2025 take another size and 391 hold other units, and no PO is in one world only. 514 other accounts were judged.
- **The count of worlds, with every leg (GitHub run 51739013271, seeds 0 to 29, all built):** five have no disaster 1, not four. Seeds 1 and 12 (too few subscribers), 3 and 8 (the shelf's price), and now 26: the disaster's own online moves would change one of the plant's stockout weeks. Under ruling 20261225-1400 this goes to the owner before the record. Amazon's leg is in 0, 11, 14, 16 and 21; Sprouts' in 0, 10, 11, 21 and 22. Worlds 14 and 19 say that the lost Buy Box weeks changed the plant's calendar, by at most two weeks each.
- **Seed 0 against the written list (GitHub run 51740554537 at 86054ed, on; run 51737034057, off):** the 42 tables and `raw.map_violations` moved, and no other. 229 keys moved, in the listed families: one `margin` key fewer than the list, `margin.gross_at_landed_pct`, which no longer changes at its printed digits now that disaster 2 is in both sides. Red only as the old recorded copies. Fast and database tests green (run 51740557860). Ready to record; it waits on the owner's answer on five worlds.
- **[close table]** Walmart's 2023 and 2025 orders are held only to the same POs, days and dollars. No rule judges which sizes or units they hold.
- **[close table]** The surge's units come from the size's other weeks of 2024, the weeks before it included. Through late 2023's orders, which cover January, the disaster reaches 2023.
- **[close table]** Rule 4 catches a fault of 60 jars in one covered week in 6 of 12 made-up trials, because lines round to cases.

### 2026-12-25 — Disaster 1's last two linked checks, and a third rule for its recording run (ruling 20261225-1300, for owner review)

This answers the two checks the entry below says could not be built. `CASE_PACK_ON` stays off. Nothing here has run on a database or a built world. No limit or band is changed, and raw gets no new row.

**Scan revenue.** The linked check reads each unit the surge sold at the wrong price at its row's right price, then runs the unlinked test's own checks. It says a name only.
- **It needs a record, which the ruling did not name:** `truth.surge_sales`, the units each of the center's stores sold at the wrong price. The finished row holds them mixed with the store's ordinary units. A store that sells little can have none, so a surge row at raw's price could not be told from a right one. My call, for review: it is truth-side and reversible.
- **Planted and caught:** a surge row at raw's price; an ordinary row at the script's price, in the week and outside it; a unit more than truth names; a store named that has no row.

**The retailers' deduction mix.** `seed_case_pack.net` now hands on the rows it takes, and `truth.displaced_deductions` keeps them. They are not errors, so they are in no ledger and not in `deduction_errors`. The check puts bucket 3's rows back and runs the unlinked test's own mix. The retailer's own mistakes among them are kept too, and are no part of that mix.
- **One more check beside the mix:** the rows taken add up to the disaster's deduction, to the cent. The mix allows a gap of one deduction, so one missing row can pass it. The sum cannot miss one.
- **Planted and caught:** each row left out in turn, and a row said to hold a rest that is not there. A deduction of a third of the year fails the mix until its rows are back.

**Lists that change:** `TRUTH_TABLES` in `quarantine/truth_gate.py` and `tests/test_truth_roles.py` go from 13 to 15 tables, and `tests/answer_key.py` names the two functions that hand the rows on. **No baseline changes.** Both tables are empty with the switch off, and the world hashes never cover `truth`.

**With the switch on,** both unlinked tests join `judged_without_disaster_1.json`, so it holds ten. The red list still names its two tests and nothing else.

**The recording run's third rule** (`tests/probes/case_pack_moves.py`), written before the run: no PO of any account but Walmart, Kroger and Sprouts differs, in its sizes or in the units first asked for, in any year. It prints how many accounts it judged. The first two rules would let such an account take another size at the same dollars, and a plant shows it. If this rule fails, the reading of the cause is wrong, and it comes back.

**For the close table:**
- **[close table] Walmart's 2025 orders** are judged only as the same POs on the same days at the same dollars. Once its 2024 has moved, no rule here can fail on which sizes or units they hold.
- **[close table] Until the last ledger step,** the linked checks read the script and what the generator recorded, not the ledger. An error in the script itself passes them. From that step on the put-back test reads the ledger, for the boxes never sent.

**Added before the recording run: the base now has disaster 2 on** (u11-build, 2026-12-25), so the off side is not run 51718821125's world.
- **One more table may move:** `raw.map_violations`, by ids alone: the order it names and the reading it names. Its count of rows, days, sizes and prices may not.
- **`raw.shopify_*` and `raw.small_account*` hold disaster 2's own rows.** The three shops' orders on the site and their wholesale orders keep their days, sizes and dollars. A site order's number may move.
- The other 42 tables and the 19 key families stand as listed. Anything else comes back before the record.

### 2026-12-24 — Disaster 1's linked checks, its two red tests and the rules for its recording run (ruling 20261225-1230, for owner review)

`CASE_PACK_ON` stays off. Nothing here has run on a built world: the proofs are unit tests on made-up worlds. No limit is changed.

**The linked checks** (`tests/disaster_1_linked.py`, `tests/acceptance/test_disaster_1_linked.py`). They read the finished world with the switch on, use the unlinked tests' own functions and limits, and say which check failed and nothing else.
- **Own site, six checks:** orders by month and type, orders by type, parcels and 3PL, size shares, dollars, jars. They read raw, plus the boxes never sent, with each order that landed later on its planned day.
- **Where the link comes from:** the script (`seed_case_pack`), with the site's plan made again. The ledger's entry is not written until its last step is on. **What that proves less of:** the generator says what is missing, so an error in the script itself is not caught here. The put-back test reads the ledger and stays owed for that.
- **Promo calendar, two checks:** event counts and promoted weeks. They read `raw.promotions` less the Sprouts match, plus any ordinary event that gave way to it.

**Two checks could not be built as ruled. They go back to the reviewer.** With the switch on their unlinked tests stay red, and no list excuses them.
- **Scan revenue "at the price on raw's own file that day".** No raw table holds the wrong shelf price. `raw.price_history` keeps the right one through the week, and `seed_case_pack` writes the wrong one into `scan_data`'s dollars alone. The retailer's own PO holds the wrong cost, on one order, not the shelf price. Two ways on: a truth-side check that lets the surge's units be at the script's price, name only; or a row in raw for those days, which changes raw.
- **The deduction mix "once the disaster's deduction is set aside".** The unlinked test does that already: `bucket3.structural_rows` takes out every deduction `truth.deduction_errors` names, and this one is there. It is red because `seed_case_pack.net` takes ordinary rows out of the same pool to make room, and nothing records which. Two ways on: the generator records the rows it took, truth-side; or 2024's retailer pool is read as one total with the disaster's deduction in it, and the other years by type.

**The unlinked tests with the switch on** (`tests/expected_red.py`).
- Eight are in `judged_without_disaster_1.json`, each beside its linked check. They are judged on the switch-off build, the printed one. With the switch on they still run, and the outcome is "judged without disaster 1", red or green: not a pass, not a skip. One that breaks other than by its assertion fails. A linked check that is red or missing fails the run.
- Two are in `expected_red_disaster_1.json`, with the step that removes each. The put-back test waits for the last ledger step, and fails if it is red once `LEDGER_ON` is on. The costing test waits for the record. Either one passing also fails the run until it comes off. The file is empty at U11's close.
- With the switch off neither file is read. A seed whose world came back, or where no size fits, is told so and judged as if the switch were off.

**The recording run's two rules** (`tests/probes/case_pack_moves.py`), written before it. Seed 0 is built twice at one commit, off and on (`tier=costing`, `switch=seed_case_pack.CASE_PACK_ON`). Both must hold, and neither is changed after it.
1. The dollars placed are the same to the cent for every account and year, but for Walmart, Kroger and Sprouts in 2024. Placed is the units first asked for, at the price the plan was priced at. Raw's own price is not used, because a wrong tier is keyed after the plan.
2. The POs of 2023 and 2025 are the same ones on the same days. Where an account's lines of such a year differ, one of its POs that year takes another size, or its lines had already moved in an earlier year. `seed_orders.plan_account` is why: it ranks sizes by what is owed over an average week taken on the whole window, fits the year's units again to the same dollars, and carries what is owed.
- **Its limit:** once Walmart's 2024 has moved, rule 2 accepts any change of size or units in Walmart's 2025, so there rule 1 and the same POs are what is held. What ships and is invoiced otherwise on a PO placed the same is counted, not judged.

**What moves was listed after a run, not before.** The list below was written AFTER GitHub run 51720241450 (seed 0 at 83ba97b, `CASE_PACK_ON` in the runner's copy), read against run 51718821125 (b026cd8, off). It is the record's, not a test of it. The two commits are not the same one; the recording run's are. A table or key family outside it, on that run, comes back before the record.
- **The 42 tables.** `copack`: `sku_inventory`. `costing`: `dim_inventory_lots`, `fct_inventory_snapshot`, `fct_lot_balances`, `fct_lot_shipments`, `fct_product_costs`, `fct_production_runs`, `fct_supplier_invoices`. `raw`, Amazon and the price policy: `amazon_3p_listings`, `amazon_buy_box`, `amazon_fees`, `amazon_order_lines`, `amazon_orders`, `map_price_monitor`, `marketplace_events`. `raw`, the own site: `shopify_chargebacks`, `shopify_order_lines`, `shopify_orders`, `shopify_payouts`, `shopify_refunds`, `shopify_subscription_cancellations`, `shopify_transactions`. `raw`, the retailers: `retailer_chargebacks`, `retailer_deductions`, `retailer_dispute_evidence`, `retailer_disputes`, `retailer_order_lines`, `retailer_orders`, `retailer_pack_records`, `retailer_post_audit_claims`, `retailer_receipt_lines`, `retailer_remittances`, `retailer_shipment_lines`, `retailer_shipments`. `raw`, the rest: `deduction_type_changes`, `distributor_deductions`, `distributor_disputes`, `distributor_remittances`, `placement_costs`, `po_revisions`, `promotions`, `scan_data`.
- **The 230 keys, by family:** `revenue` (47), `deductions` (31), `cogs` (24), `trade` (22), `fulfillment` (22), `cost` (18), `volume` (14), `workingcapital` (14), `chargebacks` (14), `recoveries` (6), `window` (5), `deductions_recovery` (4), `lifecycle` (2), `margin` (2), and one each of `disputes`, `price`, `promotions_by_retailer`, `revenue_invoiced`, `sku_scoring`.

### 2026-12-24 — Short-dated deductions are built and switched off; where their dollars go, and what may move, written before any build (U11 slice 6b; session, for owner review)

`seed_assessment.short_dated`, switch `SHORT_DATED_ON`, off. Off, it makes no draw, no row and no log line. Ruling 20261225-1130.

**Built**
- **The event:** an order that arrives with a lot under A2.12's cut for its partner: 75% of shelf life left at the national retailers, 66% at Regional and the three distributors. One event an order, at the line with the least life left. Every order has one load, so that load carries it; an order in two loads stops the run.
- **The chance is 0.80, the owner's (2026-12-24),** `SHORT_DATED_CHANCE`. It is not solved and not moved to fit the pool. No registry row prints it yet: it is owed for the close's signing list. A6.22's 1.4 lift at Walmart and Kroger applies, never past 1.
- **The money:** A10.17's $600 mean and its band, on the shipment's own stream. 20 to 45 days after it ships, as bucket 3's rows of the type are.
- **Whose:** Cinderhaven's. Nothing is refused and nothing comes back.
- **The lots:** slice 13's walk now takes every size. A test holds that no co-packed lot, line or misprint draw moves. Costing stops the build if it makes other lots, or gives them other dates.

**Where the dollars go: the pool grows, and nothing shrinks to make room**
- **In the code,** bucket 3 and the partners' own errors are each a fixed share of the year's gross (`seed_deductions.bucket_rows`). The plant's short-pays are scaled to a fixed share (`in_pool`). None of them reads what the events took. They only choose other orders. Events are added beside them, at their own dollars.
- **So every short-dated dollar is on top of what is built today,** not only the part over the type's share.
- **Up to the type's share that fills a gap.** Cinderhaven's part of this type is $53K / $77K / $101K, and today none of it is built.
- **Above the share it is excess.** At 0.80 without the lift, about $46K in 2023 and $22K in 2024. Nothing takes it back: the type, and the built pool, are higher by that much.
- **`deduction_solve.py` could tell a type its dollars, but no seeder calls it.**
- **Ruling 20261225-1130 asks for a built total that is equal off and on. By this code it cannot be.** The sizing will say so and be red. The switch waits for the owner. A test (`tests/test_short_dated.py`) holds the trace, so a later change to it is seen.

**The probe's count of late arrivals was wrong on its first 30 worlds, and its dollars were not** (run 51728364427, 2026-12-25). It took a lot's recorded production date. 2% of the co-packers' are damaged by design (A6.25), and every order such a lot filled looked short. World 0 showed 989 expected against about 830 built. It now reads the run's completion day, which the schema names as the way to tell. Changed after that run was read; only the counts "events" and "expected" can move, and no dollar.

**The 30-world read (GitHub run 51737209473, 2026-12-25): the ruling's condition fails in every world and year.** The built pool's total is not equal off and on.
- Built, average: $46K / $78K / $93K, against the type's share of $53K / $77K / $101K. Worlds run from $11K to $217K. Seed 0: $46K / $174K / $203K. No other type is smaller by a dollar.
- The excess sized at $46K and $22K is not there on average: a deduction stops at its line's invoiced value, and averages $333 / $479 / $535.
- The pool is under A4.01's level either way: 74 / 76 / 77% of it off (run 51737026760, without lot expiry), 77 / 80 / 80% on. No world is over in any year.
- Seed 0 with the switch on (run 51740981459): the tables that moved are on the list below or are `costing.fct_inventory_snapshot` and `fct_lot_balances`, which are lot expiry's (they move against a record made without it). To be shown on a switch-off run before any record.
- First hold (run 51741156079): 2024-11-15 after section 1a's costs, and the same with the 30-world average. With seed 0's own excess over the type's share as a cost, 2024-11-14.
- The switch is the owner's.

**Readings, for review**
1. **Regional is the one retailer at 66%.** A2.12 names no account. The other five are national.
2. **Shelf life is read on the day the order arrived,** and "under" is strictly under the cut.
3. **No deduction is more than its line was invoiced.** That lowers the mean a little where a line is small, and nothing is raised for it, as with damage.
4. **It is no ledger row yet, charged or not.** A6.26's map gives spoilage a 20% receiving audit. Ruling 20261223-0130 gives no caught cost for goods lost either way, and the ledger refuses one. So it waits with carrier damage. `truth.deduction_errors` names each charged one. When a caught cost comes, its `control` stays unset, so A6.26's 20 / 20 / 60 decides. The two rulings meet here.

**May move with the switch on, written before any build**

| Table | What may move |
|---|---|
| `raw.retailer_deductions`, `raw.distributor_deductions` | the new `spoilage_shortdated` rows; the order some bucket 3 rows, partners' own errors and slotting fall on; ids |
| `raw.retailer_remittances`, `raw.distributor_remittances` | the payments they come off |
| both channels' disputes and evidence, `raw.deduction_type_changes`, `raw.retailer_post_audit_claims` | they follow the deductions |
| `raw.placement_costs` | the number of the deduction that took a slot's cost |
| `truth.deduction_errors`, `truth.remittance_residual` | the new errors; ids; the split |
| the corruption and ledger tables | only as they follow the rows above |
| marts and canon keys on deductions, A4.01's rate, disputes, recovery and DSO | by dollars |

**Must not move:** every order, revision, shipment, receipt, chargeback, scan and online table, `costing`, `copack`, and the dollars of every other deduction type.
- **The last item is replaced, 2026-12-25, after the 30-world run 51841086722 and because of it** (ruling 20261225-2345). It is now: for every deduction type but short-dated, the type's dollars with `truth.displaced_deductions`' rows put back are equal off and on, to the cent. For short-dated they differ by exactly the new deductions.
- **`truth.displaced_deductions` joins the "may move" table.** It was on neither list.

**The sizing, not run:** `tests/probes/short_dated.py`, 30 worlds, each off and on. By year it prints events, deductions expected, deductions and dollars built, the pool's share, what is over it, how much the built pool moves from off to on, A4.01's pool, and any other type whose dollars change. Built deductions go out in tens and dollars in whole thousands.
- **Left out: the pool's two built totals.** The standing rule keeps A4.01's drawn level on the runner, because less the structural part it is the errors' own. The move between them is printed instead, and equal or not is judged to the cent.
- **Left out, because it needs truth:** the built dollars by who was wrong. The code answers it: bucket 1 and bucket 3 are fixed shares, and all of the change is Cinderhaven's.
- A lot's day is its run's, so A6.25's wrong recorded dates do not reach the count.
- Events are counted in the year the order arrived, dollars in the year they were deducted.

**For the close table**
- The misfit by year: about 200 events every year against a share that doubles. No one chance fits all three.
- $600 a deduction, against jars worth far more, which the partner keeps.
- Nothing is refused.
- The two tubs are built at 18 months; A2.12 gives refrigerated tubs 60 to 90 days. For the catalogue's unit.

**Merged first, a commit each:** u11-build, u11-s13-lots, u10-lot-expiry (a315529, not final), then u11-build's one later commit (2ed9941), which mends a crash with over-shipping on. In `seed_costing.simulate` both sides stay: our waiting online orders and goods coming back, U10's write-offs and planning. One thing is new: goods coming back keep their own lots' dates, and one that dated out on the way is written off (`tests/test_costing_lots.py`).

**Slice 13's list gains `truth.remittance_residual`.** Slice 10's residual has been on since that list was written. Nothing was built with slice 13 on.

**Not checked:** no world, no database test, no sizing. The first hold date with the switch on. This switch beside over-shipping or either disaster.

### 2026-12-25 — The plant calendar's check binds seed 0 only: a check changed after it went red (ruling 20261225-1400, for owner review)

- **What went red:** GitHub run 51734023409, 30 worlds of `u11-build`. Worlds 14 and 19 stopped, because Amazon's orders moved out of lost Buy Box weeks change one or more of the plant's stockout weeks. World 23 stops too with U10's lot expiry in (run 51732263527).
- **The check was slice 11a's change control** (67c015d: "Tables this may move: none"). Only seed 0 is recorded, so only seed 0 can be dealt again. The calendar used was always the one of the orders as placed.
- **Now:** seed 0 still stops. Any other world is built and says so.
- **Disaster 1 comes back only for its own online moves,** worked out in the same build with only those undone. An ordinary move that changes a week no longer sends it away.
- **What is weakened, said plainly:** in 29 worlds a stop becomes a line. No band, limit or figure's check changes, and no world is dropped.
- **The public line is one of two sentences** (`harness.CALENDAR_WORDS`). It names no count, size or week. The count stays in the build's own log.

**Tripwires, set before the next run. Each goes back to the reviewer before anything is recorded:**
1. a world where more than 2 weeks change (the second sentence says so, and a multi-seed run that holds one does not pass);
2. a costing or fill gate red in a world that carries the line;
3. seed 0 stopping, now or after U10 merges.

Before any paid run with disaster 1 on, seeds 0 to 29 are counted. If the worlds without the disaster are not the same 4, it goes to the owner.

- **[close table]** Each world that carries the line, with its count; and "the calendar check binds seed 0 only (ruling 20261225-1400)".

### 2026-12-25 — Disaster 2 on seed 0, recorded: `INVERSION_ON` is on in U11's branch (ruling 20261225-1200, for owner review)

- **From GitHub run 51728316084,** seed 0 at fdfb168 with the switch on in the runner's copy, read against run 51724078182 (3ce80e9, off). No generator file differs between the two commits.
- **30 tables and 111 keys moved: the list below, exactly.** Every key has the value of the earlier run (51718852684). Red were only the two old recorded copies.
- **Printed figures and the canon stay without the disaster,** the others beside them (owner, 2026-12-24). They come from the build of the same commit with the switch off, so nothing printed changes here.
- **`raw.map_violations` has its writer,** so it is off `AWAITING_WRITER`. It may be empty only where the disaster is off or no error is injected.
- With the switch committed on, every seed run on this branch keeps failing tests' messages on the runner and runs only the reviewed probes.
- `docs/sizing/price_inversion_shops.py` reads the disaster's own draws, so the by-hand job now withholds what it prints at a built seed.

### 2026-12-24 — Prints, the case-pack cuts, bad co-packer lots, the short-dated chance (owner)

- **Printed figures stay "without the disasters", with the others beside them: yes.** Both disasters. The printed ones come from the build of the same commit with both switched off.
- **No Kroger and Sprouts cuts in the main dataset: yes.** "The ordinary calendar stands and the dataset says so."
- **Bad co-packer lots: left out,** and named at the close with their size. Nothing is built for them.
- **Short-dated deliveries: 0.80, built switched off.** The owner decides on the switch when the 30-world figures are beside the pool.

### 2026-12-24 — With a disaster or an error on, a failing test's message stays on the runner (ruling 20261225-1230, for owner review)

- Failing tests' messages of a run with a disaster on reached a public log. The project's rule is that they are the answer key's.
- **Owner, 2026-12-24:** "No run with a switch on until the fix covers every public file."
- **The rule is at the source, `public_failures.message`,** where every message comes from: the seed runs' files (`acceptance_outcomes`) and the by-hand jobs' log (`where_only`). It reads the switches' values in the code, so it holds for a switch a commit turns on as well as one turned on in a runner's copy. Which test failed is all that leaves.
- **It is checked again** where a lane's file is written (`public_entry`) and where the lanes' files become `record.json` and the printed verdict (`read_lanes`). Each of the routes has a test with the switch on, and one with it off that still shows the message.
- **Four more routes, found by the reviewer and closed** (addendum to ruling 20261225-1230):
  - `MARKS_ON` (promotions that never ran, or were billed twice) and `CLAIMS_ON` (claims at a wrong rate) plant errors too, so they are on the list.
  - With a plant on, only the probes named in `ci_seeds.WITH_A_PLANT` run, each with what it prints. Any other is refused before a world is built.
  - `seed0`, `probe` and `judge` now stop as the other jobs do: where, and the exception's type, never its message.
  - The by-hand jobs' watch (`tests/answer_key.py`) knows disaster 2's draws and the rest of disaster 1's.
- **Confirmed COVERED by the reviewer at fdfb168** (addendum 2), so runs with a switch on started again.
- **One allowed aggregate, beside those of 2026-11-09:** `docs/sizing/keystroke_hold.py` may read disaster 1's size and its boxes at run seed 0, and prints one total to the nearest $100 for the hold table. Any other by-hand script that reads either sends nothing.
- **`deploy-costing.yml`'s rebuild step keeps what the seeders print on the runner** and says where it stopped. This is a step of U12's; nothing of it runs before then, and a dry run shows the same.
- `public_failures.PLANTS` is the list, and a test fails on a switch that is neither there nor named as planting nothing.
- **The cost:** once a plant is committed on, no public run says why a test failed. The cause is then found by a private run or a rule written for it.
- **Two logs were deleted, on the owner's word** (2026-12-24): runs 51720241450 and 51715061902, the logs only. The runs and their figures files stay.

### 2026-12-24 — Disaster 2 goes on in U11's branch once 2023 and 2024 are explained (ruling 20261225-1200, for owner review)

**The list of what moves was written after a run, not before.** GitHub run 51718852684, seed 0 at b026cd8 with `INVERSION_ON` in the runner's copy, was read against run 51717965264 before this list existed. So the list is the record's, not a test of it: 30 tables and 111 keys, and no check changes because of what that run showed. A table or key outside it, on the recording run, comes back before the record.

**The 30 tables, each with its cause**
- The site: `shopify_orders`, `_order_lines`, `_transactions`, `_payouts`, `_refunds`, `_chargebacks`. Eight orders on the code, and orders numbered again after them.
- The small tier: `small_accounts`, `small_account_orders`, `_order_lines`, `_shipments`, `_shipment_lines`, `_receipt_lines`, `_remittances`, and `po_revisions`. Three shops, their orders, and 2025's other draws dealt again.
- The price policy: `map_price_monitor`, `map_violations`, `marketplace_events`.
- The pool: retailers' and distributors' `deductions`, `disputes`, `remittances`. `seed_deductions.pool_base` reads the built own site.
- Costing: the seven tables of the plant's walk and its bills. 2025 sells more jars.

**The 111 keys, by family:** `revenue` (29), `cogs` (21), `cost` (15), `deductions` (16), `workingcapital` (6), `trade` (7), `volume` (4), `recoveries` (4), `margin` (5), `disputes` (1), `lifecycle` (2), `window` (1); the site's fees and net counted under `revenue`.

**One read before the record,** `tests/probes/inversion_moves.py`, written before its run. Seed 0 is built twice at one commit, off and on (`tier=costing`, `switch=seed_price_inversion.INVERSION_ON`). It passes only if all three hold; none is changed after it.
1. Every size sold the same units in every month of 2023 and 2024.
2. Every 2023 and 2024 cost difference is one step of the fourth decimal in a size's unit cost or unit freight in a month. The ruling's cause: `bill_prices`' scale effect and the freight scale are set on the whole window's volume. A 2024 run may also change size, because the safety stock reads a year ahead; those are counted, and fail the rule if a month's cost moves by more than a step.
3. Every 2023 and 2024 retailer payment that moved, moved by its own deduction rows, trade and fines. Their kinds and years are printed.

**It passed** (GitHub run 51722726223, seed 0 at 4abdf20, off and on). All three rules hold. Of 659 runs made in 2023 and 2024, 172 are of another size or day and 26 are at another unit price; no month's unit cost or freight moves by more than a step. One payment of 2023 and 24 of 2024 moved, each by its own rows, every one of them dated 2025. **Why a 2025 row is on an earlier payment:** a deduction comes off the payment of its order's month (`seed_retailer.generate_remittances`), whatever day it is dated, so a claim or a post-audit of 2025 on an older order changes the older payment.

**Corrected, 2026-12-24.** Two sentences below say the small tier's year "is held to A5.38" and "still holds to the cent". That is what is **placed**. What is invoiced moved by $662.04 in 2025 (0.11%): the three shops' orders are never revised, and 2025's other small orders get their revisions, freight and dates dealt again.

**The deductions follow the site's $3,962, not the $4,624 in all.** The small tier's built dollars are not in the pool's base.

**Prints and the canon stay on the switch-off build of the same commit** until the owner answers `owner/20261225-1200`. `INVERSION_ON` stayed off in that commit.

### 2026-12-24 — Disaster 1's Amazon leg: ruled, and three checks added before the switch (ruled by the reviewer, for owner review)

Ruling 20261225-1000. The landing days, the empty counts, no leg for a size not sold there, and the listing that gives way are approved. So are the four site checks that leave out `BUSINESS25`.

- **Corrects ruling 20261224-2330, detail 1:** `units_listed` stays empty. That each reseller lists half of the 2,000 is in the script and the close table alone.
- **Added to the "may move" list:** rows dated before 5 August can differ between off and on where an ordinary listing gave way.
- **One test of "sold on Amazon".** The ruling read two that could disagree. Both ask for the one-jar pack (`listed_sizes` keeps a size only if it has one), so they cannot. A test now holds them together on every size.
- **The code is the disaster's alone.** An acceptance test counts the orders on `BUSINESS25`: none with disaster 2 off, the script's own with it on.
- **The stockout weeks read the own site too** (`seed_case_pack.site_moved`): the orders that landed later, and the boxes never sent. A week decided differently brings the world back, as Amazon's does. This may bring back a world that stood before.
- **`keystroke_site.py`** names the worlds with the disaster and the worlds with its Amazon leg. If run seed 0 has no Amazon leg, it goes to the owner.
- **At the close:** the size's Amazon orders run about half again above ordinary from 2 September to 14 October 2024, then stop, the day before Amazon's fees rise.

### 2026-12-24 — Disaster 1's Amazon leg is built behind the same switch, off; what may move with it on, written before any build (session, for owner review)

`seed_case_pack.CASE_PACK_ON` stays off. No world has been built with this code, on or off. Rulings 20261224-2130, 20261224-2330 (details 1 and 4), 20261224-2230 and 20261225-0200.

**Built**
- **Two resellers** list the size at $5.49 from 12 August to 1 September 2024. They take ordinary ids, names, readings and loss events. The Buy Box is lost on those days.
- **No Amazon order of the size in those three weeks.** Each lands later in 2024, drawn in proportion to every day's own Amazon orders. Orders, jars, dollars and each of the seven fees hold for the year, to the cent.
- **The own site and Amazon together lose at most 2,000 jars,** counted before the online stores write a row. More, and the world comes back.
- **The loss is in the ledger's one entry,** a line for each order, and each says the year is held. The listings, readings, events and Buy Box weeks are named at $0.
- **Two new reasons to come back:** a moved order, the site's or Amazon's, that crosses the edge of a period the canon prints; and a plant stockout week decided differently.
- **No price policy in 2024:** no notice and no `raw.map_violations` row.

**Readings, for review**
1. **An ordinary listing of the size under the brand's price that meets those weeks gives way whole,** as an ordinary Sprouts event does to the match. One at or over the brand's price stays. Its days outside the three weeks go back to the brand.
2. **`units_listed` stays empty.** Detail 1 says each lists half of the 2,000. No ordinary listing gives a count, so one on these two alone would mark them (principle 9).
3. **Amazon's orders land from 2 September to 14 October, not to 31 December.** Section 5 gives the days to the year's end. From 15 October Amazon charges more to ship, so an order landing there would raise the year's fulfilment fee. The year's cents won. Ordinary moves keep to the same side of that date.
4. **The monthly fees follow the orders.** Storage, inbound and advertising move between August, September and October. Each year's total holds.
5. **An order's loss is its margin** after goods, referral, shipping, storage and inbound, before advertising. The own site's stops at the same place. Refunds are left out of both.
6. **"Prints" means the canon's own SQL.** Its periods are read from `sql/canonical_gather.sql`. None begins or ends inside the days an order can cross, so none should come back.
7. **A size the brand does not sell on Amazon has no Amazon leg.** The two tubs are such sizes. The run's table of legs now has a line for Amazon, so it is never silent.
8. **Two listings side by side** break the ordinary rule of one at a time under the brand's price. Detail 1 asks for two. The test allows it with the switch on alone.

**May move with the switch on, beside what the rest of disaster 1 moves**
- `raw.amazon_orders`, `raw.amazon_order_lines`, `raw.amazon_fees`: days, ids and the three monthly fees. No year.
- `raw.amazon_3p_listings`, `raw.amazon_buy_box`, `raw.map_price_monitor`, `raw.marketplace_events`: two listings and what follows, less any that gave way. Later ids shift.
- The ledger tables: more lines in the one entry, and its cost.
- Costing for the size: runs, lots, balances, snapshots, lot shipments and product costs.
- **Must not move:** any canon revenue key by this leg; `raw.map_violations`; every stockout week.

**With the switch off nothing moves.** The rows are the same as the old code's at two spent run seeds.

**The sizings, changed and not run**
- `keystroke_site.py` now counts Amazon's jars with the site's, and asks the printed-period question.
- `keystroke_hold.py` already took the whole 2,000 jars, at what the own site keeps. It now takes the larger of that and Amazon's best pack, a jar.

**Not checked**
- Any world. The database tests are written and not run.
- The 2,000 jars, the landing days and the stockout weeks at run seeds 0 to 29.
- Whether the own site's moved orders change a stockout week. The check reads Amazon's alone, as before.
- Consumer pages that may print a month of Amazon or own-site sales. Only the canon is read.

### 2026-12-24 — Seed 0 with disaster 2 on, read: four site checks did not leave the code's orders out (session, for owner review)

GitHub run 51715061902, seed 0 at 0c12798 with `INVERSION_ON` in the runner's copy, against run 51713112718. `INVERSION_ON` stays off in the commit.

- **Red, beside the moved tables:** four checks of the site's yearly and monthly orders, its 3PL cost an order and its parcel bill. The world holds the disaster's eight orders; the checks compared all of them with the signed plan.
- **The rule is the owner's (2026-12-24): printed figures stay "without the disaster".** `tests/own_site.py` already left the code `BUSINESS25` out. These four came with main and did not. They do now, by that code alone: any other order too many still fails, and a test plants one.
- **No limit, count or signed figure is changed.** The checks are U10's by origin.
- **30 tables and 113 keys moved.** No first-order row's figure moves at the digits it prints. The two figures side by side go to the close table.
- **Owed before the switch goes on:** the same run again, green but for the record.

### 2026-12-24 — Slice 10 goes on: the residual is a part of the lines, and seed 0 is recorded with it (ruled by the reviewer, for owner review)

Owner queue ruling 20261225-0900. `RESIDUAL_ON` is true on `u11-build`. The record is GitHub run 51715039897's file, the same world without the switch being run 51713112718.

- **Moved: two tables,** both remittance tables. No costing table, no `dso_days` key, and no key of a first-order row.
- **12 keys moved.** Retailers' net collected, the six periods, up $318,085 over 36 months. `payments.retailer_mean_deduction_rate` 0.2120 to 0.2079. Five `lifecycle.` keys, among them wholesale cents per dollar, 78.93 to 79.34.
- **The five `lifecycle.` keys were not on the list written before the run,** and the rate was expected to fall a third of a point, not 0.41. They divide the same cash; the ruling accepts them and says so.
- **Nothing reads the lump as unexplained** (the ruling's second condition). `timing_residual` goes through `int_all_remittances` to one column of each reconciliation mart, `total_timing_residual`, and stops. `tests/test_remittance_residual.py` fails if another line of a mart reads it. `tests/tie_out.py` reads the lines.
- **`scripts/query_canonical.py` no longer adds the lump on top** (the first condition). Its waterfall was already wrong: `total_deductions` holds trade and chargebacks, and the print added both to it again. Each dollar now counts once, and the leakage comes to gross less net.
- **Owed before production:** the consumers of `total_timing_residual` are checked, at U12.
- **The `draws` job** no longer turns the switch on: the commit has it.
- **Next:** a green seed 0 on this record.

### 2026-12-24 — Over-ship: the freight line, the readers and one run for the hold; what still holds the switch (session, for owner review)

Branch `u11-overship-ready`, from `u11-build` at 0c12798. `seed_over_ship.ON` stays off. No registry row, signed value or canonical definition changed.

- **A9.01's freight line reads `raw.wholesale_returns`** (ruling 20261223-1345, point 7). `tests/freight_line.py` adds the hauls back to the ledger's outbound freight, by year. With the switch off the table is empty and the line is A9.01's to the last digit.
  - **For review:** the platform computes no P&L. The line stands only in the spec's ledger, whose copy here is locked by hash. So the reader is a checked reading of a built world, and the printed A9.01 and A9.02 are restated by the spec at the close.
  - **For review:** a haul falls in the year the goods were received. One received on 1 or 2 January 2026 is 2026's, which A9.01 does not print. One still out has no row.
- **The gather's fix from `u11-s10` is in** (f9ecf4c): the seven invoice reads take the smaller of shipped and ordered.
- **`scripts/query_canonical.py`'s two fill rates now cap each line at its order,** as the marts do. With the switch off no line ships over, so nothing moves.
- **`docs/sizing/over_ship_return.py` reads the present stock policy,** in both halves. A test doubles the policy and sees both move. Its header said the ledger here was older than the signed one. It is the signed one, by hash. The script now refuses a built world's seed and hands its figures on as its last line.
- **`docs/sizing/over_ship_hold.py` is new and has not run.** It sizes the loads on made-up run seed 5000, checks the signed line comes back, then adds section 1a's costs in order and both disasters. It exits 1 if a load would leave an online sale unsold.
  - Seed 5000 is the seed table's for sizings that draw errors. No world is built on it. Every draw behind the orders takes the run seed; the online orders are made up and take none.
  - **For review:** the figures of 2026-12-23 were sized on run seed 0. The new ones differ by the made-up world as well as by the stock.
- **Planted breaks, each seen to fail:** a freight line that ignores the table; a fill that counts every unit; two costs out of order; a signed line that does not come back; a shelf that does not read the policy.

**Two questions, both answered by ruling 20261225-0900 (reviewer, for owner review):** the first is approved for the close, in both repositories, before the switch. The second is
done here: "SHIPPED WHOLESALE $" reads `int_invoiced_lines`. That print is lower from now on with the switch off, and is in no canon file.

1. **The gather's fulfilment keys** (`fill_rate_internal_pct`, the Walmart and portfolio scores, `gap_walmart_pts`) add up a shipment's units, so a line shipped over hides another line's short. The definition is `otif-blind-spot`'s. Recommended: cap each line at its order in both repositories, at the close, before the switch.
2. **`query_canonical.py`'s "SHIPPED WHOLESALE $"** multiplies a shipment's units by every price on its order. It is wrong today, and a fix moves a printed figure with the switch off. Recommended: read `int_invoiced_lines`, or drop the two lines.

**What still holds the switch,** each checked against the code:

| What | Source | Owner | Waits on |
|---|---|---|---|
| A5.40 and A5.41 are not in the vendored spec, so the seeders refuse to run | `seed_over_ship.py`, `RETURN_WAIT_DAYS`, `RETURN_CWT` | U11's spec batch | the spec's `u11` branch on its main, then vendoring |
| The new sizing and hold | `docs/sizing/over_ship_hold.py` | U11 | ready now |
| The close table signed | `seed_over_ship.py`, above `ON` | Owner | the hold's result; the kept cases in A9.01 or not; A9.01 and A9.02 restated |
| The gather's fulfilment keys, capped a line | `sql/canonical_gather.sql`, and otif-blind-spot | U11 | the close (ruling 20261225-0900) |
| `LEDGER_ON` is off: `test_every_line_shipped_over_is_a_row_in_the_ledger` is red with loads | `seed_error_injection.py` | U11 | the last stream, then A6.07 solved once |
| A receipt with units over has no `discrepancy_reason`, and A6.21 counts it | `seed_retailer.py`, "Generating receipt lines" | U11, slice 6a | a reading |
| The overage fee is built and off | `seed_assessment.OVERAGE_FEE_ON` | U11 | the hold table; it adds nothing to the hold |
| `generate_distressed_scenario.py` deducts from every unit shipped | `invoiced_orders` | U11 | ready now |
| `assert_fill_rate_in_band.sql` fails a partner that ships more than it ordered over the window | its last lines | U11 | a world with loads |
| The list of what seed 0 may move, then seed 0 and the 30 worlds with it on | this file | U11 | the rows above |

**May move with the switch on:** A9.01's freight line and what hangs on it, and the "SHIPPED WHOLESALE $" lines. The two capped fill rates move only by orders left short.

**Not checked:** no world with loads was built, and no database test ran. The freight reader's own runs in `by-hand.yml`'s `database` job.

### 2026-12-24 — Co-packer lot errors are built and switched off: the label misprint. The lot out of specification is not built (U11 slice 13; session, for owner review)

`generation/seed_lot_errors.py`, switch `LOT_ERRORS_ON`, off. Off, it makes no draw, no row and no log line. The one thing that is there in both cases is an empty table, `truth.lot_errors`.

- **Built:** 0.5% of co-packed lots carry a wrong label (A6.04). A retailer's or distributor's line with units from one may be charged as a label fault, at A6.22's 0.40 (0.56 at Walmart and Kroger) and A10.17's $250 mean. Each charged lot is one ledger error, the supplier's, costing what its lines were charged. `truth.lot_errors` has every wrong lot, charged or not.
- **How a charge can know its lot:** costing makes the lots after the orders are written. So when the plant's calendar is settled, the module walks the co-packed sizes with costing's own function on the same orders. Costing then stops the build if its lots, or the lines they filled, are any different.
- **Streams:** seed 1220, used nowhere else in any worktree's or branch's `generation/`. A lot draws on its size, schedule day and run reason; a charge on its shipment and size.
- **The cost is inside A4.01's pool,** which the hold test charges in full. No hold test is needed. Expected at the rates, on seed 0's line counts and A5.22's unit shares: about $2.2K to $3.0K / $2.9K to $4.0K / $3.3K to $4.6K a year.

**Not built, a question for the owner: the lot out of specification (A6.04's 2%, A5.23's hold).** The row gives 40% released in 5 days, 35% reworked, 25% destroyed. No row gives:
- what a rework costs, or how long it takes;
- how the releases fall inside the five days;
- who pays for a destroyed lot.

Its cuts would also lower the fill rate the owner signed (A5.11). Its size:
- **Destroyed lots, if Cinderhaven pays:** $23.6K / $32.7K / $39.5K a year on co-packed lots; $96.8K / $123.5K / $139.0K if A5.23 means every lot. New cost, outside the pool.
- **Fill:** at most about 0.5 points if every reworked or destroyed co-packed lot is cut whole.
- **The hold test is written and has not run:** `docs/sizing/lot_errors_hold.py`, for the destroyed lots alone, after section 1a's costs, and after those and both disasters.

**Readings, each for review:**
1. **Whose lots:** the co-packers' only, because A6.04 names the co-packer. On every lot the charges would be about 2.5 times as many. The older reading, 0.5% of all lines (2026-12-22), is replaced.
2. **A line filled from two lots** counts if any unit is from the wrong one, and answers to the older.
3. **Who charges:** retailers and distributors, as for a setup error. A small shop, the own site and Amazon do not.
4. **One label charge a line:** a line a setup error was charged on is not charged again.
5. **What raw shows:** a `label_fine` with no attribute named, since the partner's file is right. No control could have stopped it (`none`), and A6.10's ASN/label lag of 45 days dates its finding.
6. **A wrong lot keeps shipping** until it is sold out. No row says a finding stops it.
7. **Few lots are made a year,** so many worlds will have none. That is the rate, not a fault. Nothing is topped up.

**What may move with the switch on, written before any build:**

| Table | What may move |
|---|---|
| `raw.retailer_chargebacks`, `raw.distributor_chargebacks` | the new `label_fine` rows, and the ids after them |
| `raw.retailer_remittances`, `raw.distributor_remittances` | the payments those charges come off |
| `raw.retailer_deductions`, `raw.distributor_deductions` | which orders bucket 3 and the partners' own errors fall on: they keep off an order with a wrong lot. The ids |
| `raw.placement_costs` | the number of the deduction that took a slot's cost |
| both channels' disputes and evidence, and the lists of deductions typed late | they follow the deductions |
| `truth.lot_errors`, `truth.deduction_errors` | filled; the partners' own errors |

| `truth.remittance_residual` | it splits a payment's unexplained part over that payment's lines. Added when this met slice 10's switch, before any world with the misprint on was read |
| marts and canon keys on deductions, chargebacks, disputes and DSO | by dollars |

**Must not move:** every order, revision, shipment, receipt, scan and online table, `costing`, `copack`, every setup error's own charge. A world with no wrong lot moves nothing.

**Dealt again when lot expiry lands:** which lot each line ships from, so which lines are charged, their charges, the errors' costs, and the deductions beside them. A run keeps its draw unless its schedule day moves. A run that is added draws its own. Shipping the oldest expiry first gives the same lots as today's oldest lot first only while expiry follows the day a lot is made.

**Not checked:** no world, no database test and no sizing has run on this. This switch beside over-shipped loads or disaster 1: costing's check stops the build if the lots differ, and no test tries either pair. The database checks are in `tests/test_lot_errors_db.py`, and `tests/test_item_setup_db.py` now lets a label charge answer to a wrong lot. `schema.yml`'s and `sources.yml`'s words for `label_fine` still say setup error only: they change with the switch. The ledger's solve with this stream in it waits for `LEDGER_ON`, as every stream's does.

**A6.25's 2% swapped dates:** `seed_corruption_pass.py` already does it. Nothing of that row is left to build here; its words in the close table still need signing.

### 2026-12-24 — Slices 11 and 11a on seed 0, recorded: 16 tables, and no key at the precision it prints (session, for owner review)

GitHub run 51710338029 at eeedee1, against run 51706507286. Both recorded copies take that run's file. Disaster 1 is off.

- **Moved:** the 16 tables on the list written before the build, and no other.
- **21 canon keys moved by dollars, none at the digits it prints:** the four families the list names. Cost by at most $4.91, average inventory by at most $108 of $2.75M. No margin, no days of inventory and no scoring key moved.
- **The plant's calendar held:** no stockout week was decided differently, or the build would have stopped.
- **One fast test was red** (run 51710331699): `test_check_first.py` had the seeder's first three steps written in, and disaster 1's step makes them four. The runner's own list already had it. The test now names all four.
- **Next:** one green seed 0 on this record (ruling 20261225-0330, condition 3). Then disaster 1 goes on.

### 2026-12-24 — Slices 11 and 11a join the build branch; what seed 0 may move, written before the build (session, for owner review)

`u11-s11a` (a14eb64) merges into `u11-build` (4792872). Disaster 1 and its twelve early cancellations stay off (`CASE_PACK_ON`). Against the co-packer invoices' record (run 51706507286).

- **May move, 16 tables, as on `u11-s11a`** (run 51685435967 against its own record):
  - filled for the first time: `raw.amazon_3p_listings`, `raw.amazon_buy_box`, `raw.map_price_monitor`, `raw.map_policy`, `raw.marketplace_events`, `raw.shopify_subscription_cancellations`;
  - orders on other days of the same month: `raw.amazon_orders`, `raw.amazon_order_lines`, `raw.amazon_fees`;
  - costing's 7, all but `dim_suppliers`. Runs are sized from weeks.
- **May move, canon keys:** `cogs.loaded_actual`, `cogs.manufactured_actual`, `cost.ppv`, `workingcapital.avg_inventory_value`, by dollars and not at the precision they print. There they moved by at most $3.85, and average inventory by $856 of $5.2M. This branch has half the stock and twice the runs, so its sizes will differ. `margin.loaded_actual_pct`, `margin.ppv_pct_of_standard`, `margin.sku_loaded_max_pct`, `_min_pct`, `sku_scoring.loaded_margin_pct_p25`, `workingcapital.dio_days` and `.dpo_days` read the same costs. One of those that moves at its printed digits comes back before the record.
- **Must not move:** every other table and key. Every wholesale, dispute and own-site table, and every month's Amazon dollars. The plant's calendar checks itself and stops the build if a stockout week is decided differently.
- **How the two sides meet, by hand:**
  - `seed_assessment.errors`: a deduction carries its key, and disaster 1's is left to its own seeder.
  - `seed_retailer`: slice 10 took `happened`'s refused loads away, so disaster 1's branch reads without them.
  - `seed_own_site`: U10's move to a size with room comes first, then the cancellations are dated. The twelve that leave early read the finished plan.
  - `ci_seeds.py compare` is this branch's, a change before and after. Build c's one comparison is now `costing`, tier and command, and its commits are unchanged.
  - `test_no_test_forgets_a_module_by_hand` leaves out `ci_seeds.py`, which is the runner's program and no test.
- **After it is recorded:** one green seed 0 (ruling 20261225-0330, condition 3).

### 2026-12-24 — The co-packer invoices on seed 0, recorded: one table, no canon key (owner)

On the owner's word ("then bring in the co-packer invoices"), under the list written before the build. GitHub runs 51704576566 (ed11daf) and 51706507286 (d580d13, the rest of main on top).

- **Moved:** `costing.fct_supplier_invoices`, in its dollars; 3,288 rows, as before. No other table and none of the canon keys.
- **The rest of main moved nothing,** as written. Both runs' files agree in every table and key.
- **The checks on the bills passed on this branch's own lots:** co-packer bills equal the co-packed lots' cost, and all supplier bills match the ledger, each within $1K a year. The runs were red on the old recorded copy alone.
- **Fast and database tests** are green with stream 976 and the two repairs (run 51706884537, 0425cd4).

### 2026-12-24 — Two fast tests red on the build branch from seed 3177's fix; both causes named (session, for owner review)

At 76ee06b, ed11daf and d580d13 (runs 51704334787, 51704579708, 51704825722). Neither reads a world, and no figure depends on either.

- **`test_no_two_seed_constants_share_a_number`:** the fix's stream was 979, as disaster 2's is. Main moved it to 976 (d7bf296), merged here. The test was right.
- **`test_only_the_own_sites_own_refusal_leaves_a_world_out`:** it held the step to the words it refused with when A4.07's confirmation was registered. The fix changed them. Leaving a world out was for that one confirmation, which is spent, so the test now asks for the opposite: the step's new refusal stops a run and leaves out nothing.
- **Missed when the fix was taken:** the session ran the own site's tests and not these two. The fast tier on GitHub caught them.

### 2026-12-24 — The rest of main joins the build branch at 6341b24; seed 0 may move nothing (session, for owner review)

On the owner's word ("take main"). Everything on main since the co-packer invoices.

- **May move on seed 0: nothing,** no table and no canon key. The vendored rows are signed text for figures the generator already held (18 safety days, the co-pack demo's opening position, list dates), the booked runs lose a typed quantity that was never read, and seed 3177's fix was already here. Any move comes back.
- **New gates, U10's:** the retailers' score and the short-ship (`scored_terms.py`), and the plant's stock beside the ledger's (`stock_terms.py`), each a family of its own. Ten are on the expected-red list: six name U11, four name U10.
- **The six that name U11 stay on the list** until U11's cuts and over-shipping are built and they pass (owner, 2026-12-24). Their printed readings are main's worlds, not this branch's. Another reading on the final 30 worlds is looked at and not read as a pass.
- **`a512_cinderhaven_reduction_owed_u11[y3]`** keeps U11's longer reason. `parity_routes.json` is main's text, unedited.

### 2026-12-24 — The co-packer invoices join the build branch; what seed 0 may move, written before the build (session, for owner review)

Main at 9df24f9 (#103), option A as the owner ruled it. Against the stock policy's record (run 51702134071).

- **May move, one table:** `costing.fct_supplier_invoices`, in its dollars. A year's co-packer bills become its own lots' cost and the materials supplier bills the rest.
- **May move, canon keys:** none by design. `workingcapital.dpo_days` and the three windows on supplier invoices read dates and a row count. A bill is written on each ledger day that has a purchase, as before, so they should stand still.
- **Must not move:** the row count, 3,288; every other table; every canon key. Any that does comes back before the record.
- **Read with it, on this branch's own lots:** co-packer bills equal the co-packed lots' cost, and all supplier bills match the ledger, each within $1K a year (`tests/acceptance/test_generator_parity.py`). Red on seed 0 if not, whatever is recorded.
- **Three gates come with it,** `a522_copacked_share` by year, a family of their own, so no other gate widens. They are judged on the final 30 worlds, not here.
- **`parity_routes.json` is U10's** and is main's text, unedited.

### 2026-12-24 — The stock policy on seed 0, recorded: 22 tables and 108 canon keys, all named before the build (owner)

The owner, 2026-12-24: "It stands. A4.07's record stays on both branches; take main, then carry on: record the stock policy, then bring in the co-packer invoices." From GitHub run 51702134071 at f8a1e31, against run 51670151794 (24685a4). Both recorded copies take that run's file: `world_hashes_u11.json` and `costing_world_u9.json`.

- **Sizes are main's own:** gross margin 2024 43.07 to 42.88%, 2025 43.22 to 43.19%, 2023 still; days of inventory 85.9 / 79.4 / 70.7 to 38.3 / 38.5 / 37.5; wholesale invoiced $1,289 up over three years.
- **Must not move, and did not:** order lines, `raw.po_revisions`, promotions, scans, prices, Amazon, the own site, and every retailer table but the disputes and their evidence. The three figures the owner accepted for the redeal stand still.
- **The new keys do what they were for:** recovered dollars moved by $6 in all, and no retailer recovery moved.
- **Main comes in by parts, in this order.** Main already holds the co-packer invoices, so all of it at once would mix them into this record. Seed 3177's fix (6341b24) was taken alone first. It moves no table on seed 0 (U10, run 51700480570). Next the co-packer invoices (9df24f9) as their own merge, then the rest of main.

### 2026-12-24 — What "the low edge" is for A4.07's strong tier on the final 30-world run, set before that run (session, for owner review)

The owner: "If strong sits at the low edge again in the final 30-world run, it goes to the reviewer as a question before the close." It does so whether the gate passes or not, and it is not a gate.

- **Low edge:** the strong tier's mean is in the lowest tenth of its band's width on that run, or under the band. At the first run's band, 0.58238 to 0.66762, that is under 0.59090.
- **Why a tenth:** the owner gave no number, and one set after the reading would be chosen by it. The confirmation sat 0.1% of the way up its band.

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

### 2026-12-24 — The dispute draws join the build branch; what the stock policy may move on top of them, written before the build (session, for owner review)

`u11-key2` (83b25c8) merges into `u11-build`. The recorded world is now the redealt one, so this seed 0 shows the stock policy alone.

- **May move, must not move, and the sizes to expect:** as in "Main's stock policy joins the build branch" below, unchanged. A table or key outside it comes back.
- **Tighter than that entry, from the new keys:** a deduction is no longer known by its dollars, and a year's pool deals only its own type. So a small move in a year's invoiced dollars should resize the distributors' deductions and redeal few disputes. The retailers' disputes may change only by their place in the clerk's queue. That entry's sentence "a deduction whose own dollars change is a new deduction" no longer holds.
- **What would show the keys are not doing it:** recovered dollars moving in every year, for the retailers, with `raw.retailer_deductions` standing still. It is looked at and told to the owner with its size. It is not a gate, and no key is changed for it.
- **A first-order row that moves at the precision it prints is a STOP,** but A9.02's gross margin, as there. So is any of the three figures the owner accepted for the redeal, if it moves again at its printed digits: it goes to the owner before the record.

### 2026-12-24 — The dispute draws on seed 0, recorded once more: 11 tables and 30 canon keys, all named before the build (owner, 2026-12-24)

The owner: "If no evidence level fails, record the redeal with the three small figure changes." None did. GitHub run 51670151794, at 24685a4, against run 51656866829 (123c90c), whose tables were the recorded ones. `world_hashes_u11.json` takes the tables from that run's file. No generator file has changed since.

- **Moved, all on the lists below:** the deductions, disputes and remittances of both channels, the retailers' dispute evidence, pack records and post-audit claims, `raw.deduction_type_changes`, `raw.placement_costs`. None of the 8 costing hashes moved. Off the list, nothing moved on seed 0 or on any of 30 worlds (run 51670155164).
- **Three printed figures moved, accepted by the owner:** recovered per disputed dollar 14.4 to 14.1%; retailers' deductions, last 52 weeks, 2.22 to 2.23% of sales; retailers' all-in trade, the same weeks, 18.55 to 18.56%.
- **A4.07's confirmation** (registered on main, PR 114, amended by PR 116; run 51697369478 at c46352a; seeds 3164 to 3193 less 3177). The moderate tier's first red is recorded as chance.

| Tier, centre | First run, seeds 0 to 29 | Its band | Confirmation, 29 worlds | Its band | |
|---|---|---|---|---|---|
| moderate, 0.275 | 0.31912, red | 0.23341 to 0.31659 | 0.28998 | 0.24430 to 0.30570 | pass |
| strong, 0.625 | 0.63156 | 0.58238 to 0.66762 | 0.58424 | 0.58417 to 0.66583 | **pass, by 0.00007** |
| weak, 0.125 | 0.12576 | 0.11868 to 0.13132 | 0.12700 | 0.11818 to 0.13182 | pass |

- **The owner's added test:** moderate above 30.0% would have gone to the reviewer. It reads 28.998%, so it does not.
- **Disclosed: the strong tier passed at its very edge,** low, where the first run read it a little high. The rule has no test for that and none is added after the reading. It is told to the owner, and put to the reviewer as a question that holds nothing.
- **A green here does not prove there is no fault.** Seeds 0 to 29 stay the close seeds, so the moderate tier will read red again on the close run, at these draws, and is named here.
- **`dispute_recovery_blended`** reads 0.14492 and 0.14331 against 0.328. Expected (owner): the validity ruling lowers it, and A4.07 restates at the close. Open under that reason.
- **Spent:** seeds 3164 to 3193. A4.07's tiers get no second confirmation.
- **The reviewer's answer (ruling 20261225-0700, for owner review):** no fault found by reading the draw; a built world's rows were not checked. The band is about 9% narrow and few disputes carry a world, but both push the other way from the two readings. What is left is chance. Nothing changes.
- **On the close run** `dispute_recovery_rate[moderate]` at 0.31912 is named "first red, recorded as chance under the standing confirmation rule". It covers that reading alone. Any other moderate reading, or a red on strong or weak, comes back.
- **New test, no database:** `tests/test_seed_disputes.py` holds the outcome draw to each tier's rate over 8,000 made-up deductions, and a tier that wins five points too often is caught.

### 2026-12-24 — An order's pack record is drawn on the order (ruling 20261225-0030, section 9; the same one record as the entry below)

Found by the sweep, ruled into the same record, and allowed by the owner with the other two (2026-12-24: "all three flaws fixed together in one record").

- **The fault:** `generate_post_audit_claims` made three draws for each claim on the retailers' main run and threw them away, and the pack records were drawn after them, one order after another. The number of post-audit claims comes from the year's pool. So one claim more dealt every pack record again: 2,039 of 3,000 made-up orders got another check. The check is evidence in a dispute, so outcomes and recoveries moved with it. An order added, one cancelled, or a mispick did the same to every order after it.
- **Now:** each thing drawn about a record (mispick, units short, check, scans, format) has a stream of its own, `(PACK_SEED, the order's name, what is drawn)`. The three thrown-away draws are gone. Ruling 20261224-1830 had kept them so that nothing after them would move at that time.
- **No rate is touched.** The mispick's 3%, the scan's 95% and the even mixes stay as typed.
- **Added to the may-move list below, and nothing else:** `raw.retailer_pack_records` and `fct_retailer_shipments`, in its `total_units_packed` and `all_labels_scannable` alone.
- **No printed figure reads a pack record.** The canon keys that read `fct_retailer_shipments` are the fulfillment keys and `shipments.asn_late_rate`, from its dates, its on-time mark and its ship notice. They stay still. What prints is reached only through a dispute's evidence tier: the dispute, recovery and collection keys already listed.
- **On GitHub, in the same batch:** the shares the records are drawn at, before and after, on seed 0 and the 30 worlds, inside the draw's own error; the evidence tiers and A4.07's checks, no new red.
- **Owed:**
  - The mispick share, the scannable share and the two mixes are typed in the code with no registry row beside them.
  - `generate_disputes`, `generate_dispute_evidence` and `generate_chargebacks` in `seed_retailer` still draw on the main run and write nothing. They were there to hold the stream for what followed, and now nothing does. They may go in a cleanup.
- **Tests:** `tests/test_post_audit_claims.py`, the ruling's four and the rates, each of the four with its planted break.
- Not yet run through the fast tier.

### 2026-12-24 — A deduction's draws hold no dollars, and a year's pool deals only its own type (ruling 20261225-0030; owner, 2026-12-24)

The owner, on 2026-12-24 (`owner\done\20261225-0100-U11-record-dispute-draws-once-more.md` in the owner queue): "yes, once more, all three flaws fixed together in one record, under the limits in your note. Gross, fill and the first hold must not move; if a headline figure moves at the precision it prints, it comes to me. The close table shows recovered dollars three times." There is no third record. This entry was committed before any world was built on this branch.

**Two faults, both shown on `tests/test_bucket3.py`'s made-up channel, no database:**

- **The key held whole cents.** A pool's rows are resized when the year's gross moves. At 0.015% more pool, 82 of 2,721 rows kept their key, so nearly every dispute, reason code and type change was drawn again.
- **Amounts and days were dealt in one run over every type and year.** The number of rows is the pool over the mean, rounded. One row more in one type and year moved up to 2,565 of 2,741 rows of the others, 1,309 on average over 29 such tips. The nearest tip was 0.018% more pool away.

**One version, fixed before any build:**

- **The key** (`seed_deductions.deduction_keys`): the order's name (account, day placed, number that day), the type, the day, and a rank among rows alike in those three, the largest first. Rows equal to the cent keep the order of their ids. No dollars, no id, no place in a year's list. `deduction_key`, which held the cents, is gone.
- **The streams:** a type and year's amounts on `(the channel's stream, type, year, "amounts")`; a row's day, and any second look, on `(the channel's stream, type, year, its number, "day")`.
- **A row's number is its place in the draw of its type and year.** Ruling 20261224-1830 numbered by size, so a row that joined renamed every smaller one. Rows are still placed largest first.
- **The retailers' reason codes** are drawn once every row is in hand, so that the seeder ranks a row as raw does. The other readers read the key as before.
- No rate, mix, mean, band or count is touched.

**May move on seed 0, against run 51656866829 (a621), the last recorded world. Written before the build; anything else is a defect and comes back:**

- `raw.retailer_deductions`, `raw.distributor_deductions`; `raw.retailer_disputes`, `raw.distributor_disputes`, `raw.retailer_dispute_evidence`; `raw.deduction_type_changes`; `raw.retailer_post_audit_claims`; `raw.retailer_remittances`, `raw.distributor_remittances` (a deduction on another order can sit on another payment); `raw.placement_costs`, which names a deduction by its id and nothing else.
- The answer key: `truth.deduction_errors`, the partners' own errors in the error ledger and `raw.error_events`, and `truth.remittance_residual`. The last three hold nothing while their switches are off.
- Canon keys: all of `disputes`, `recoveries`, `deductions_recovery`; `deductions.cross_channel_uncontested_*`; `revenue.net_collected_retailer`; `payments.retailer_mean_deduction_rate`; all of `lifecycle`; `margin.contribution_commercial_pct`, through what disputes recover; `sku_scoring.loaded_margin_pct_p25`, which spreads a deduction over its order's sizes; `window.` both deductions tables' and the retailers' disputes' first and last day.
- **The 52-week retailer keys:** `trade.op_waste_retailer`, `_events` and `_rate_pct`, `trade.all_in_retailer_annual` and `_rate_pct`. Their weeks end at the last scan, 2025-12-27, not at the year's end. A deduction dealt another day of 2025 can fall on the other side of that day. Two are printed rates at two decimals: one that moves goes to the owner.
- `deductions.cross_channel_annualized` only if the first deduction falls in another month.

**Must not move:**

- **A4.01's yearly rate, not by a cent.** A type's rows are closed to its share of the year's pool, and every day drawn falls in that year. The rate reads dollars by the deduction's day. So each type's dollars and rows, by year and channel, stand still, and with them A4.05's split, A4.02's buckets, every `deductions` total and row count, and the all-partner `trade.op_waste_*` and `trade.all_in_*` keys, which are three-year averages. A test holds a type and year's dollars to the pool on two different draws.
- **The other first-order rows read nothing that moves.** Gross, account shares and the own site's share, fill, prices and unit costs are settled before a deduction is drawn. A4.14's rate card is on gross. A9.02's EBITDA, A9.11, the credit line, the equity call and the first hold are the registry's own ledger, which reads no built deduction. `dso_days` reads payment days, which do not move.
- **A4.07 is the one with a built reading that moves.** The row is its rates and its evidence mix, and neither is touched. The recovery measured on a built world does move, and is recorded, never passed or failed. Its own checks may not go newly red.
- Fines, orders, shipments, receipts, costing, small shops, own site: every table not listed.

**On GitHub, one batch, side by side.** Each check was written before any world was built. A failed one goes to the owner. It never leads to another key, and nobody compares what two keys recover.

- **The fast tier and the database tests** (`by-hand.yml`).
- **Seed 0** (`seed-runs.yml`, tier `seed0`), red on the old record alone. `docs/sizing/headlines.py` reads its file beside run 51656866829's: every first-order row before and after at the precision it prints, and every table and key that moved against the list above.
- **Thirty worlds before and after** (tier `compare`, `tests/probes/dispute_draws.py`): every table off the list identical, row for row; inside a table on it, what is not drawn again; every first-order figure by year at its printed precision. It names what moved, with no figure.
- **Thirty worlds in one job** (tier `draws`, `tests/draw_checks.py`), for what is judged over all of them:
  - A4.07's four gates before and after. Red if one is newly red.
  - A4.02's buckets by year at whole points. They are the answer key's.
  - The pack records' shares, before and after, on seed 0 and the thirty, against the typed rates.
  - A4.19 under ruling 20261224-1830's rule, in a second job with that switch on in the runner's copy. "For seed 0 and for the 30 worlds alike" is read the strict way: seed 0, the thirty together, and each world alone. One outside goes to the owner. An account outside is named and passes.
  - These print pass or fail. The pack records' shares are the only figures.
- **The first hold** is the spec's daily ledger's, which reads no built world. `docs/sizing/headlines.py` shows `vendor/realism` is the same at both commits. The built world's supplier invoices are off the list, so a hold paid in them that moved would show there.

**Order:** this is recorded against the world before the stock policy, so the branch starts at 603b10d. It then merges into `u11-build`, and the stock policy is recorded on top.

**Limits:**

- One row more can fill an order that another row would have taken: up to 2 of some 2,650 rows of other types moved in each of the 29 tips. That is room, not a shared draw.
- A row's amount still shifts by cents when its year's pool does.
- The clerk's queue takes the largest first, from both channels. A changed amount can still push another dispute out of a month.
- An order that joins an account's day renames that account's later orders of that day.

**Owed, from the sweep of every key in `generation/`** (it adds to "The sweep before the freeze", below, which had none of these):

- **Which plant lots get a damaged date** (`seed_corruption_pass`) is keyed on the lot code, a count of runs, so the stock policy deals it again. A key on size and run day would not. It can wait: the pass runs last and writes only `costing.dim_inventory_lots.produced_date` and its own record of the damage, which no table listed here reads.
- `order_names`' number within an account's day, as in the limits.

**Tests:** `tests/test_deduction_key.py` (the ruling's 1 to 8) and `tests/test_bucket3.py` (its 9, and section 9's row number), each with a planted break. `docs/sizing/placement_keys.py` and its test are removed: they set the keyed pick beside the old one on a shared run of draws that no longer exists, and their result is in ruling 20261224-1830's entry.

- Not yet run through the fast tier.

### 2026-12-24 — One more distributor deduction redraws no other dispute; a resized one is still redrawn (session, for owner review)

U10 traced the stock policy's move in retailer recoveries on main to the old shared stream: four more distributor deductions, and the retailers' disputes were dealt again.

- **Shown on the keyed draws, no database:** `tests/test_seed_disputes.py` adds one deduction of either channel, at a cent and at $9,000. Every dispute in both channels that keeps its filing day keeps its evidence, outcome and dollars. Keyed on the id, all four cases are red. It had added a retailer's only.
- **What the keys do not stop, found while writing it: a deduction whose own dollars change is a new deduction.** The key holds whole cents. A structural deduction's or a partner error's dollars are its share of the year's pool, and the pool follows what the channel was invoiced that year.
  So a small move in a year's invoiced dollars changes the cents of most of that channel's rows, and their disputes and type changes are drawn again. On `tests/test_bucket3.py`'s made-up channel, 0.015% more pool leaves every row on its order, type and day, and only 82 of 2,721 keep their key.
- **So on seed 0, after the stock policy:** the distributors' disputes may be redealt in any year their invoiced dollars moved. On main those were 2023 and 2025. The retailers' keep their draws unless a retailer's invoiced dollars move, and change places in the clerk's queue. This is one more cause for tables and keys already on the list below. It names no new one.
- **Not changed.** The keys are frozen (owner, 2026-12-24: "fixed and recorded once"). Keying these rows on their number in the year's list, as placement does, would be a second keying, so it goes to the owner or stays as it is.
- **Seed 0's two files cannot show it.** They hold a row count and a hash for each table. It needs both worlds' rows, which are read on the runner: a probe with `moves`, run by `seed-runs.yml`'s `compare` tier, 603b10d before and this branch after. **Not written, not run.**
- Not yet run through the fast tier.

### 2026-12-24 — Main's stock policy joins the build branch; what seed 0 may move, written before the build (session, for owner review)

Main at 14fd065: the stock policy (#101) and the DECISIONS-only #102. The co-packer invoices (#103) are not in it. They come in a merge of their own, after this one is recorded. A table or key that moves and is not named here comes back.

- **Cause:** the plant holds about half the stock it did, in about twice the runs. That moves costing directly. It also moves which drawn stockout weeks the shelf can honour (`seed_plant_calendar`), and so which wholesale lines go short.
- **May move, as on main. 21 tables:**
  - costing's 7: `dim_inventory_lots`, `fct_inventory_snapshot`, `fct_lot_balances`, `fct_lot_shipments`, `fct_product_costs`, `fct_production_runs`, `fct_supplier_invoices`. The lots with a damaged date are a share of the lots, so more of them are damaged;
  - `raw.distributor_orders`, `_shipments`, `_shipment_lines`, `_deductions`, `_chargebacks`, `_remittances`, `_disputes`;
  - `raw.small_account_orders`, `_shipments`, `_shipment_lines`, `_receipt_lines`, `_remittances`;
  - `raw.retailer_disputes`, `raw.retailer_dispute_evidence`: the clerk's queue is one for both channels.
- **May move, U11's own:** `raw.deduction_type_changes`, whose rows follow the distributors' deductions; and the answer key: `truth.deduction_errors`, `truth.uncharged_events`, `truth.injection_ledger`, `truth.injection_consequences`.
- **May move only if a retailer's order sits in a week that changes.** On main's seed 0 none did. Our orders are not main's (U11's promotions and revisions), so ours may: `raw.retailer_orders`, `_shipments`, `_shipment_lines`, `_pack_records`, `_receipt_lines`, `_chargebacks`, `_deductions`, `_remittances`, `_post_audit_claims`, and `raw.placement_costs`. If `raw.retailer_orders` or `raw.retailer_shipment_lines` stands still, so must the rest of this line.
- **May move. Canon keys, every period:**
  - costing: all of `cogs`, `cost`; `margin.loaded_actual_pct`, `.loaded_standard_pct`, `.ppv_pct_of_standard`, `.gross_at_landed_pct`, `.gross_at_standard_pct`, `.sku_loaded_max_pct`, `.sku_loaded_min_pct`, `.contribution_commercial_pct`; `sku_scoring.loaded_margin_pct_p25`; `workingcapital.avg_inventory_value`, `.dio_days`, `.dpo_days`; `window.costing_product_costs`, `.costing_supplier_invoices`, `.tail_supplier_invoices`;
  - what is invoiced and paid: `revenue.b2b_invoiced`, `.combined_invoiced`, `.wholesale_distributor`, `.wholesale_small`, `.gross_payments_distributor`; `lifecycle.distributor_cents_per_dollar`, `.wholesale_cents_per_dollar`; `workingcapital.dso_days`;
  - the distributors' deductions and fines: `deductions.distributor_total` and the `deductions.cross_channel` keys; `chargebacks.distributor_count`, `.all_count`; `trade.op_waste_annual`, `.op_waste_rate_pct`, `.op_waste_distributor_3yr_avg`, `.all_in_annual`, `.all_in_rate_pct`, `.all_in_total`; `window.distributor_deductions`, `.distributor_remittances`, `.distributor_orders`;
  - disputes: all of `disputes`, `recoveries`, `deductions_recovery`; `window.retailer_disputes`;
  - only with a retailer's order, as above: `revenue.wholesale_retailer`, `.gross_payments_retailer`, `.net_collected_retailer`; `revenue_invoiced.gross_invoiced_retailer`; the rest of `deductions`, `chargebacks`, `lifecycle` and `trade`, but `trade.promotional_spend`; `payments`; `fulfillment`; `shipments.asn_late_rate`; `price.walmart_realized_wholesale`; `window.retailer_chargebacks`, `.retailer_deductions`, `.retailer_remittances`.
- **The sizes to expect are main's own**, from its two seed 0 files (runs 51622832646 and 51639663064): 2024's gross margin 0.19 points down, 2025's 0.03 down, 2023's still; days of inventory 38 / 38 / 37, from 86 / 79 / 71; runs and lots about doubled. A gross margin that moves by another size comes back.
- **Wholesale invoiced does move on main, by a little:** $1,289 up over the three years, all of it distributors and small shops. Main's entry says it does not. It does not at the precision the rows print.
- **Must not move; any of these is a STOP:** a first-order row at the precision it prints, but A9.02 as above; units, cases and orders placed (`volume`); order lines and `raw.po_revisions`; promotions and `trade.promotional_spend`; scans; the own site and Amazon; prices; `raw.error_events` and `raw.wholesale_returns`, which stay empty. EBITDA and the hold are not in seed 0's file. The registry's ledger gives them, and this merge does not touch it.
- **In the walk, U11's part is kept:** loads that ship over, online orders that wait, and goods coming back all count against the new reorder point and the new run's size as they did against the old. With `seed_over_ship` off, the walk is main's line for line.
- **Owed before `seed_over_ship`'s switch goes on:** its sizings were run on twice the stock. A load now meets an empty shelf more often, so its sizing and its hold test run again on this stock.
- **The recorded copies are ours as they were.** `world_hashes_u11.json` and `costing_world_u9.json` are red until GitHub's file is read and recorded. Main's hashes are not taken: its orders are not ours.
- Not yet run through the fast tier.

### 2026-12-24 — A6.21's change on seed 0, once: 6 tables and 39 canon keys, all named before the build (session, for owner review)

GitHub run 51656866829, `u11-build` at 123c90c, against run 51653637335 (38250fb), whose tables were the recorded ones. The job was red on the old record alone. The fast tier and the database tests are green (run 51656870543).

- **Moved, 6 tables, all on the list below:** `raw.retailer_chargebacks`, `raw.retailer_deductions`, `raw.retailer_disputes`, `raw.retailer_receipt_lines`, `raw.retailer_remittances`, `raw.small_account_receipt_lines`. `world_hashes_u11.json` takes them from that run's file, with its two lines of text. None of the 8 costing hashes moved.
- **Moved, 39 canon keys, all on the list:** the `chargebacks` amounts, counts and two annualized splits, received-complete and OTIF, `revenue.net_collected_retailer`, `lifecycle.retailer_dtc_net`, `window.retailer_chargebacks`.
- **On the list and still:** the distributors' disputes, the dispute evidence, `raw.deduction_type_changes`, `raw.placement_costs`, `raw.retailer_post_audit_claims`; every recovery, dispute-rate, deduction-total and trade key. So seed 0 gained no deduction: it has 8,360 before and after.
- **One retailer fine went, $206.24 in 2023** (1,350 to 1,349). It is a `receiving_discrepancy` fine, for a line refused on quality: the only charge the change takes away, and nothing else in it can take one. The run's file holds counts and hashes, so it does not say whose fine it was.
- **One is few, and it is seed 0's luck.** The typed rate was worth about $1.9K to $2.3K a year on made-up sales. In the 30-world comparison (run 51650617031) seed 0 has the smallest rise in units received complete of the 30, 0.21 points against 0.49 on average, and its fall in A4.01 is among the smallest. It had few refused lines.
- **Net collected moves by more than the fine:** $209.11 in 2023, -$1.85 in 2024, $6.42 in 2025. No deduction total moved. Each payment's timing residual is its own 1 to 3% on top of what that payment takes. So the fine takes its residual with it, and a deduction that lands on another order can sit on another payment, at that one's percentage.

### 2026-12-24 — The list of tests that read no world is made again, and every name on it must be a test (session, for owner review)

- `tests/acceptance/seed_independent.json` is the file the `classify` job sent (run 51656870543, at 123c90c), as it came: 565 tests of 743 pass with a built seed 0 and without one. It was 531 of 678. The four stale names are gone.
- **Held from now on:** `tests/test_seed_run_cheaper.py` collects the acceptance tests and fails on a listed name that is none of them. On the old list it is red. It compares names without their parameters: `requirements.txt` takes any pytest from 8.0, so GitHub installs the newest and this PC has 8.4, and the two name a long parameter differently. So a changed parameter is not caught. When it is red after a rename, start the `classify` job and commit what it sends.

### 2026-12-24 — The check-first test, registered before it runs (owner, 2026-12-24; owner queue 20261224-2000, ruled by the reviewer)

The question, from the blog drafts session: one clerk has fixed hours. Does more money come back if the clerk first checks which deductions are owed, or if the clerk disputes more of them? Owner: "run it, once, at U11's close, in the private repo, stating the billed total first. Whatever it finds, the post follows the result."

Built in `docs/sizing/check_first.py`. **Nothing has been run on seeds 0 to 29**, and no plan has been tried on them. Everything below is fixed from this entry.

- **The worlds:** seeds 0 to 29, at the close run's commit. Every raw table the replay reads, and the dispute tables, are held to the public close run's hashes. One difference, or one world missing, stops the run before any plan. Seed 0 is compared first, alone.
- **One run.** A run that stops before a plan is computed (a build that fails, hashes that differ) may be started again. One that reached the plans may not, whatever it says.
- **The clerk,** the same for both plans:
  - A9.06's disputes a month, with A4.11's November-December cut, at A4.12's 1.5 hours, times 1, 1.25, 1.5 or 2, spread over the month's weekdays. A day with nothing open loses its hours.
  - It sees only what is open that day, and takes the largest first; a tie goes by the key. Work carries over to the next weekday, and a filing is dated the day it ends.
  - It does not look at the deadline: a late filing is denied and keeps its hours. What was not started by the end of March after its year is dropped. What is not finished by the end of 2025 is not filed.
- **Dispute more:** 1.5 hours each, no check. **Check first:** 15, 30 or 60 minutes, then stop if the papers show it is owed, else file it. Those three times are **assumed by the request, no source**.
- **The papers,** all in raw. Owed means:

| Type | Owed if |
|---|---|
| `short_ship`, `receiving_miscount` | a line not cancelled shipped fewer units than ordered |
| `overage` | a line shipped more than ordered |
| `pricing_error` | the order's price on a line is under the invoiced one. Both are on the order's own line; retailers only |
| `late_otif` | it shipped after the requested ship date in force |
| `label_pallet_asn` | the ship notice was not sent, or sent late; retailers only |
| `damaged_unsaleables` | the receipt says the carrier damaged a line; retailers only |
| every other type, trade claims included | never |

- **It never reads who was wrong.** The papers are read by the login the database refuses truth to. The clerk gets a deduction's id, key, day, dollars and ready day. Everything else about a dispute is the seeder's own `seed_disputes.plan`, with this clerk in place of its queue and nothing edited.
- **The same luck:** every draw about a dispute is on the deduction's own key, frozen at d122b8b. Neither the plan nor the filing day is in it. A later filing can fall to a weaker tier, and never pays more.
- **Two checks come first. If either fails, no plan is computed, and the answer is "the queue could not be replayed", with no word:**
  - A: given the written filing days, the seeder's code gives back every written dispute's evidence, outcome and dollars to the cent, in all 30 worlds;
  - B: at today's hours with no check, against the disputes written, on the mean of the 30 worlds, both ways: disputes filed within 2% in each of 2023, 2024 and 2025; dollars disputed within 5%; dollars recovered within 10%. The limits are the builder's judgment, approved by the ruling, and they do not move.
  - Known now: the seeder's clerk ranks a whole month at once and this one sees no day ahead, so it may dispute fewer dollars. If that alone fails check B, the answer is still "could not be replayed", with the gap and its cause.
- **The main reading:** dollars recovered at 50% more hours and a 30-minute check, check first less dispute more, a world each.
  - **Holds:** check first recovers more in at least 24 of the 30 worlds, and the 95% range of the average difference is above zero.
  - **Fails:** dispute more meets the same standard. **Not settled:** anything else.
  - The range is the mean plus or minus Student's t (29 degrees of freedom, 2.045) times the standard error of the 30 differences. The other hours and times are printed in full and cannot rescue the main reading.
- **Break-even:** the average difference at 50% more hours at every 5 minutes from 0 to 90, and the tie read on a straight line between the two nearest. Every tie is printed. With none it says "none up to 90 minutes", and which plan is ahead.
- **Dollars an hour** are on the hours worked. A pending dispute has recovered nothing.
- **Also printed:** how often the check was wrong each way; one line for a perfect check, a ceiling only, which alone reads the answer; and the post's four rows on the disputes as written: as filed, not owed, of those inside the window, of those strong or moderate evidence.
- **Hours come from A9.06, not A4.06.** The request names A4.06. That row is the filing rate, which comes out of A9.06's hours and has none of its own.

**Known before the run: arithmetic on the registered rates points to "fails".** It is not a run and not a finding.

- By the registry's weights the papers can show at most about 20% of the dollars as owed: short ships 11.7, pricing 4.4, damage 3.3, overage 0.6. An owed structural row carries the same papers as a false one, so both are filed.
- A 30-minute check pays for itself in hours only if it stops more than a third of what it opens.
- Strong evidence pays $0.625 a dollar and weak $0.125 (A4.07, A6.20). On equal deductions, recovered an hour per dollar opened: dispute more 0.127; a 30-minute check 0.097, a tie at about 6 minutes; a perfect 30-minute check 0.117, a tie at about 27.
- It leaves out delay, evidence weaker than strong, the clerk's order and the size of what is left. The replay has all four.

**What it may say, and where:**

- Every figure is truth's. It runs in the private spec repository alone, by that repository's `check-first.yml`: by hand, a hard stop at 120 minutes. The script refuses any other repository, and a PC. The figures go to the private close table; the word alone goes to the queue folder.
- The ruling's sentence is printed beside the word and goes wherever the word goes: the result takes the claim out of the post, and does not support the opposite claim. "Holds" goes back to the reviewer first.
- "Fails" or "not settled": locked titles 9 and 10 go back to the owner. **So they do with no word, when the queue could not be replayed** (added before the run): a question with no answer does not support them.
- The close run's hash files are committed to the private repository before the run. GitHub's documentation limits a job's own token to its own repository, so the job cannot fetch them, and no new secret is made.
- If the trade claims' switch is on at the close, the output says so.

**Added before the run, 2026-12-26 (ruling 20261226-1530, by the reviewer, for owner review).** No registered number, rule or limit changes, and no plan has been tried on seeds 0 to 29.

- **The keys** are no longer "frozen at d122b8b". A dispute's draws are on `seed_deductions.deduction_keys` (its order's name, type, day and rank), its proof on its load's name. Neither the plan nor the filing day is in either.
- **Two faults mended.** The plans' own process did not know which deduction is disaster 1's, so it was ready on its drawn day there and on the script's day in the checks. It is handed on now, and the
  process stops before any plan if its desk is not the one the checks read. And a deduction two or more years old could be started in January to March; it is dropped, as the rule above says.
- **Two lines printed beside the result, private:** disaster 1's note, with the main reading without its deduction, which cannot change the word; and the share of the pile's dollars the papers show as owed.
- **The rehearsal passes again at the close commit** before the one run.

**The rehearsal** (`by-hand.yml`, job `rehearse`) takes the whole path, but the close run's hashes, on world seeds 3090 and 3091, entered in the seed table. It says pass, or where it failed. It tells neither check B nor the word, so it is no trial of the test.

- **Passed** (GitHub run 51657800945, at bbcb1db): both worlds built, the papers read, check A exact on both, every plan computed and the table written. The fast tier on that commit is green too.
- **The time, better known:** two worlds one after the other took 4 min 32 s, about 2 min 16 s each, plus a minute to set up. For 30 worlds that is about 35 minutes if two at a time run at full speed, and about 70 if the second gains nothing. The private runner has fewer cores than the public one, so expect the upper half. It replaces the guess of 30 to 75; the hard stop stays at 120. This is an estimate: the private runner has not been timed.

- **Tests,** no database: each of the clerk's rules, the check, the same luck, both desk checks, the word, the hashes and the guard. Planted, and red: a check that reads the answer, one that reads the evidence tier, a clerk that sees ahead; the filing day in the key, the plan in the key, outcomes drawn in turn.
- `ci_seeds._each_world` can now run another script's command. Nothing else of it changed.

### 2026-12-24 — A6.21's change joins the build branch; what seed 0 may move, written before the build (session, for owner review)

It has no switch, so seed 0 moves once. Written before that build. A table or key that moves and is not named here comes back.

- **Two causes, and nothing else:** no line is refused on quality, so the `quality_rejection` receipts and their fines go. And a line the refusal had closed can now be damaged or miscounted, and charged for. At run seed 5000 that is two more deductions, both dock miscounts. Another seed may have more, fewer or none.
- **The keyed draws keep the rest.** A freed load still joins the list a structural or partner-error row can land on. Such a row moves only if the freed load wins it, and its neighbours stay. The row that moves has another order, so its key, its reason code, its day untyped and its dispute are drawn again.
- **May move. Tables:**
  - `raw.retailer_receipt_lines`, `raw.retailer_chargebacks`, `raw.small_account_receipt_lines`: the change itself;
  - `raw.retailer_deductions`, `raw.retailer_remittances`, `truth.deduction_errors`, `truth.uncharged_events`: the added rows, a row a freed load wins, and the fines no longer taken;
  - `raw.placement_costs`, `raw.retailer_post_audit_claims`: the deduction's id alone;
  - `raw.retailer_disputes`, `raw.retailer_dispute_evidence`, `raw.deduction_type_changes`: those rows, and ids;
  - `raw.distributor_disputes`: through the clerk's queue alone. Both channels share its places in a month.
- **May move. Canon keys, by name, every period:**
  - the fines: `chargebacks.retailer_amount`, `.retailer_count`, `.all_count`, `.retailer_data_defect_annualized`, `.retailer_non_data_annualized`; `window.retailer_chargebacks`;
  - what was received: `fulfillment.in_full_walmart_pct`, `.otif_walmart_pct`, `.otif_portfolio_pct`, `.gap_walmart_pts`;
  - what the payments net: `revenue.net_collected_retailer`; `lifecycle.retailer_cents_per_dollar`, `.wholesale_cents_per_dollar`, `.retailer_dtc_net`, `.retailer_dtc_cents_per_dollar`; `payments.retailer_mean_deduction_rate`; `margin.contribution_commercial_pct`; `sku_scoring.loaded_margin_pct_p25`;
  - only by an added row's dollars: `deductions.retailer_total`, `.retailer_rows`, `.operational_waste_ex_billback`, `.cross_channel_total`, `.cross_channel_rows`, `.cross_channel_annualized`; `window.retailer_deductions`; `trade.op_waste_retailer`, `.op_waste_retailer_events`, `.op_waste_retailer_rate_pct`, `.op_waste_retailer_3yr_avg`, `.op_waste_annual`, `.op_waste_rate_pct`,
    `.all_in_annual`, `.all_in_rate_pct`, `.all_in_total`, `.all_in_retailer_annual`, `.all_in_retailer_rate_pct`. None of these moved in the first seed 0 comparison (run 51634371066);
  - disputes: `disputes.cross_channel_filed`, `.cross_channel_recovered`; `recoveries.retailer_amount`; `deductions_recovery.retailer_recovery_rate`, `.cross_channel_recovered_per_disputed_pct`, `.cross_channel_recovered_per_deduction_pct`, `.cross_channel_dispute_rate_pct`; `deductions.cross_channel_uncontested_total`, `.cross_channel_uncontested_rows`; `window.retailer_disputes`.
- **Recovery is held to a cause.** It may move by a dispute on an added row, by one on a row a freed load won, and by the queue: a new row can take a place in a month, or shift a filing day in it. No other dispute is redrawn.
- **Must not move; any of these is a STOP** (rulings 20261224-1235 and -1730): gross, orders, shipments and fill (`fulfillment.fill_rate_internal_pct`), `workingcapital.dso_days`, trade allowances, every other `margin` key, the distributors' deductions and remittances, their fines, small shops' orders and payments, the own site, the costing hashes, A9.02, the first hold.
- **The recorded hashes** are taken from GitHub's file alone, after its run is read. Until then seed 0 is red on them. **Recorded since: "A6.21's change on seed 0, once", above.**
- One conflict in the generator, in `seed_small_accounts.py`: it keeps disaster 2's shops, and the dock as A6.21 has it. Their one order each is received by the same code.
- Not yet run through the fast tier.

### 2026-12-24 — Slice 10: receiving errors read A6.21; nothing is refused on quality (owner queue 20261224-1235, ruled by the reviewer, for owner review)

A6.21 splits every receipt that differs into miscounts, genuine shorts and over-ships. It has no share for a line refused on quality. A retirement has no switch, so this sits on its own branch, `u11-s10-a621`, and its seed 0 build is compared with `u11-s10`'s.

- **Retired:** `RECEIVING_DISCREPANCY_RATE`, `RECEIVING_DISCREPANCY_MIX`, `RECEIVING_CB_ASSESS`, `RECEIVING_CB_FEE_MULT`, `CHARGEBACK_CLAMP`, no row behind any. With them go the `quality_rejection` receipt and its `receiving_discrepancy` fine. `docs/sizing/receiving_split.py` keeps the values, so the ruling's figures can be worked out again.
- **Small shops:** the carrier's damage on a line of 0.8% of shipments (A6.04), miscounts on 1.0% of lines (A6.21), by the retailers' own code, on each shipment's and each line's own stream. They read Regional's typed rate and all three old reasons before.
  The 1.0% is a reading: A6.04 says "retailer", and a shop is the nearest actor it names. A line in the close table.
- **Owed, U11's unless the close table moves it to Phase 4:** "small shops: a damaged or miscounted line draws no credit". The tier takes no deduction (owner, 2026-12-17), so the shop pays for units it did not get. `truth` has no row for one either, before this or after.
- **For the close, a reading:** a small shop's error is sized by A10.17's means, as a retailer's is. A shop's line is worth about $110, so on made-up sales about half its miscounts and nine in ten of its damaged lines lose the whole line.
- **The receiving stream fed nothing else.** `receipt_rng` (400 + 1), the fines' (400 + 3) and the shops' dock stream each had one reader, now gone. The shipment, order, fill and pack streams do not move. The structural rows' places do, off another stream (below).

**Tables that move, and why** (both seeders on made-up sales, run seed 5000, this branch against `u11-s10`; 28 others the same to the byte, orders, shipments and invoiced dollars among them):

- `raw.retailer_receipt_lines`: no refused line, and a line the refusal had taken can now be damaged or miscounted.
- `raw.retailer_chargebacks`: the `receiving_discrepancy` fines go. No other reason moves by a cent.
- `raw.retailer_deductions`, `truth.deduction_errors`: **two more rows in about 8,700, $75.79 in 2024 and $314.06 in 2025, and they are two dock miscounts, each on a line refused on quality before** (GitHub run 51637215586). A line refused on quality was closed to both, its receipt already giving a reason. Those lines are open now, and some are damaged or miscounted and charged for.
  They are not bucket 3 or the partner's own errors, as this entry said first: those are a fixed number of rows for a fixed sum a year, or the build stops. **But 321 of those rows sit on another order,** each for the same type, day and dollars: 291 `damaged_unsaleables`, 30 `receiving_miscount`, nearly all on loads that never had a refused line. A freed load joins the list the pick points into, and every pick past it moves (`seed_deductions.land`; owner queue 20261224-1830).
- `raw.retailer_remittances`: up by the fines, less those rows.
- `raw.small_account_receipt_lines`: the new rates and streams.
- `raw.placement_costs` and **`raw.retailer_post_audit_claims`**: the deduction's id alone, because ids run by date over every row. **The second was not on the question's list; accepted** (ruling 20261224-1730), on two conditions: the two rows above are named, and the claims differ in nothing else on seed 0 and seeds 0 to 29 (next entry).
- Written by later steps, off the deductions and their ids: `raw.retailer_disputes`, `raw.retailer_dispute_evidence`, `raw.deduction_type_changes`. `truth.uncharged_events` can move too, and did not at this seed.

**Seed 0 on GitHub** (run 51634371066, against `u11-s10-seed0`'s 51632786613) moves those tables and one that was on no list: **`raw.distributor_disputes`. The recovery keys move with it, so this branch waits for the keyed draws of disputes and placement** (rulings 20261224-1745 and the one asked in 20261224-1830), and is read again against the world recorded with them. `seed_disputes.plan` draws its outcomes in turn for both channels, so one changed deduction deals every later dispute's luck again. Gross, fill and `dso_days` stood still, and so did the post-audit claims.

**Figures.** Fill and gross do not move. The fines were about $1.9K / $2.2K / $2.3K a year expected, 0.005 to 0.006 points of gross, so A4.01 reads that much further under and built profit is that much higher. The spec's ledger charges A4.01 and never had them: the signed hold does not read it. Canon's received-complete and OTIF rates rise by the units no longer refused.

- **Every reader of the two names, all changed here:** the two dbt tests on operational chargebacks, `stg_retailer_chargebacks`' accepted values and its text, `sources.yml`, `sql/raw_schema.sql`'s comments, `tests/rate_queries.py`, `tests/test_a401_level.py`, `tests/test_assessment.py`, `seed_remittance_residual.FINE_TYPE`, `docs/sizing/assessment_close.py`.
  `a622_feasibility.py` and `background_errors.py` keep a count of main's old seed 0. No consumer repo on this PC names either.
- **Hold table line:** "quality rejections retired: about $4K of fines no longer taken by 2024-11-30; the signed hold never read them".
- **Close table line:** no row gives a rate for a line refused on quality, and A6.21's split has no share for one. The typed rate wrote 8 to 11 lines a year and about $2K of fines. If the owner wants the event, its dollars are A4.05's spoilage and short-dated share, and it needs a rate of its own.
  Beside it, A6.21's restatement: it calls 1.125% of lines the same shorts as A5.12's, which is signed at 3.5 to 5.5% of units. The build follows A5.12.
- **The fine saving is no STOP** (ruling 20261224-1730): A9.02 as printed is the spec ledger's and never read these fines. A move in fill, gross, a printed first-order figure or the first hold still is.
- **Run on 30 worlds** (GitHub run 51637275426, before the keyed draws of the entry below): A4.01's reading falls 0.004, 0.005 and 0.005 points a year on average, 0.015 at most; `damaged_unsaleables`' share falls 0.10 points (0.00 to 0.18); received complete rises 0.49 points (0.21 to 0.72). Gross and units ordered and shipped stand still in all 30.
  **Red: the post-audit claims moved in 11 worlds** (seeds 8, 12, 14, 15, 17, 19, 20, 23, 24, 25, 28), by the shared draws. They are keyed now. The comparison runs again, and this branch does not merge before it reads clean in all 30.
  **Run again on the keyed draws: clean in all 30** (run 51650617031, `u11-s10-a621` at 98ccc97 against `u11-s10` at d122b8b). In every one of seeds 0 to 29, the 11 above included, the claims and the rest stood still. Ruling 20261224-1730's second condition is met. The red above stays on record.
  The readings that may move, on average: A4.01 0.004 / 0.005 / 0.005 points down, 0.015 at most; `damaged_unsaleables`' share 0.10 points down; received complete 0.49 points up.
- **Of the sweep below, three are gone on this branch:** the quality-rejection fines (`cb_rng`), the receipts' stream (`FULFILLMENT_SEED + 1`) and the shops' dock stream (`FILL_SEED - 1`).
- **Do not** add a rate for quality rejections without a row.

### 2026-12-24 — The list of tests that read no world has four names no test carries; who reads it, and how it is made again (session, for owner review)

- **Found:** `tests/acceptance/seed_independent.json` names a renamed test of `test_canonical_channels.py` (three parameters) and one of `test_generator_parity.py`.
- **Who reads it:** `tests/conftest.py`, which marks the tests on it `seed_independent`. A seed run then holds a marked test back at every seed but 0, and runs it at seed 0 with no database. `seed_runs.new_without_a_world` reads it for a retest.
- **A renamed test is not skipped.** It falls off the list, so it is taken to read the world: it runs at every seed, with the database. That costs time and loses no check. The old name does nothing, unless a new test takes it. That test would run at seed 0 alone with no world, and fail there if it reads one.
- **Not edited by hand.** The list is a proof, made by running every acceptance test with a built seed 0 and without one. No workflow could do that, so `by-hand.yml` has a new job: `gh workflow run by-hand.yml --ref u11-build -f jobs="classify"`. It sends the list alone, and none if the run fails.
- **To come with the new list:** a check that every name on it is a test that exists. It would be red today.
- Not yet run through the fast tier.

### 2026-12-24 — A test that loads the seeders again puts the first copy back (session, for owner review)

- **What was wrong:** four test files dropped `seed_config` from `sys.modules` to load it again, and left their copy, or none, behind. The generator was then in two copies: a later test patched one while the seeders called the other. `test_prod_guard_wiring.py` before `test_price_inversion.py` failed; in the alphabet's order it did not show.
- **It was real on GitHub.** Run 51653774154 on `u11-s11a`, fast 1, failed that same test. A part is every fourth file, so one more file changes who runs with whom: there `test_harness_smoke.py` ran before `test_price_inversion.py`. On `u11-build` (run 51653633236) no file that reloads ran before it. The two files alone do not show it: another file of that part, `test_promo_calendar.py`, has to have loaded `seed_shared` before them, as it does. Those three, run here on the old files, fail the same way, and pass on the fix.
- **Fixed at all four:** `test_prod_guard_wiring.py`, `test_generation_paths.py`, `test_harness_smoke.py`, `test_u2_world.py`. They load through one fixture, `fresh` in `tests/conftest.py`, which puts every module back and forgets a seeder first loaded meanwhile.
- **Held:** after every test, a seeder that is not the copy loaded before it fails that test, in any order. No test file may drop a module by hand.
- **Planted:** the order that failed, once through `fresh` and once by hand. By hand, the test that did it and the one after it both go red.
- Not yet run through the fast tier.

### 2026-12-24 — What becomes of a partner's own error is drawn on what its deduction is, not on its id (session, for owner review)

- **What was wrong:** `seed_error_injection.draw` keyed each error's fate on its entity's id. For a partner's own error that is the deduction's id, its place in the list. One more deduction would have redrawn what becomes of every later one: the fault the five keyed kinds had.
- **Fixed:** `Error.drawn_on` holds `seed_deductions.deduction_key`, the same key the disputes use, read by the same function. The ledger row still names the deduction by its id. The frame refuses an error on a deduction that carries no key.
- **Nothing on seed 0 moves.** `draw` has one caller, the last ledger step, and that step returns before it opens a connection while `LEDGER_ON` is False. No seeder that runs reads the new field. The five keyed kinds are untouched.
- **What still moves when a deduction is added:** the chance of never being found. A6.07 is solved over the whole ledger, so one error more moves every chance a little. That is the row, not a redraw.
- **Lost card disputes (slice 12's change to the solve) hold.** They are left out of the solve and take a chance of zero; the key is not read there. Their order numbers move when disaster 2 is on, and no draw reaches their row: found on the notice's day, lost, by the consumer.
- **Planted:** the id put back in the key, the id handed over in place of the key, and a chance of hiding given to a dispute. Each goes red.
- **Other entities whose id moves, when an order is added and not when a deduction is.** Listed, not keyed:
  - a shipment: `late_load`, `ship_notice`;
  - an order's line: `wrong_tier`, `over_ship`;
  - an order: `stale_price_retailer_file`;
  - an own-site order: `card_dispute`, where nothing drawn is used.
- **Why not keyed:** the first five are drawn on that same id when they happen, in the tables the build already holds. Add an order and another load is late, so there is no same error for its fate to follow. Keying the fate alone would keep nothing. They are owed together with their events, as the sweep lists them.
- **Ids that do not move:** an item setup (account and size), Cinderhaven's own stale price entry (its cell, always hidden), and disaster 2's shop (one error, always found, its control named).
- Not yet run through the fast tier.

### 2026-12-24 — Slice 12 merged into the build branch, its switch off (session, for owner review)

- **Merged:** `u11-s12` at 05619b0. DECISIONS, the seed table and the seeder count keep both sides; the generator holds 40 seeders. No test was dropped.
- **Off:** `INVERSION_ON`, which also holds the advertised-price policy, and every other U11 switch. `world_hashes_u11.json` is the file recorded with the keyed draws: slice 12 moves nothing while it is off, and a seed-0 run must say so.
- Not yet run through the fast tier.

### 2026-12-24 — The keyed draws, built once and taken as they fell (session, for owner review; owner, 2026-12-24, and ruling 20261224-1830)

Built once, taken as it fell. The keys were frozen at commit d122b8b before the build, and there is no second keying.

- **Tests and the placement check** (GitHub run 51646284406): green. In both channels and both buckets, every type's rows and cents by year are the same as under the old pick, on made-up sales.
- **The residual's floor, A4.19, sized once** (run 51647476352, made-up sales): 2.10% of remittance gross; 2.19, 2.07 and 2.08% by year; every account inside 1.5 to 2.5%, Regional the highest at 2.47%. It passes the ruling's rule and the stricter one, every account.
- **Seed 0, once** (run 51647920457, against run 51637271009, whose tables were the recorded baseline's; it built `u11-build` at fde5675, which differs from 3c08710 by one test fixture): **10 tables moved, all on the list written before the build**, which also named `truth.deduction_errors`, whose hash no run sends. **25 canon keys moved, all on the list.** None of the 8 costing hashes moved. The job was red on the old baseline alone.
  - Moved: both deduction tables, both remittances, both dispute tables, `raw.retailer_dispute_evidence`, `raw.deduction_type_changes`, `raw.placement_costs`, `raw.retailer_post_audit_claims`.
  - On the list and still: `margin.contribution_commercial_pct`, the retailers', the distributors' and the wholesale `lifecycle` cents per dollar, and every key that only a moved day could reach.
- **Deduction dollars and counts stood still:** on seed 0, each channel's dollars by year and the retailers' rows by year are canon keys, and none moved. By type, the placement check says so on made-up sales alone.
  `tests/probes/deduction_totals.py` reads the built worlds: each channel, type and year, its count and its cents, before and after. It prints what moved by name and no figure. **Not yet run.** `ci_seeds.py compare` now lends its probe to a commit that has none.
  **Run on 30 worlds since: "the rest stood still" in every one** (GitHub run 51651280761, `u11-build` at 309dd25). So by type too, each count and each cent is what it was before the keys.
- **Closed.** With the fate of a partner's own error keyed as well (38250fb, the entry above), the fast tier and the database tests are green (run 51653633236), and seed 0 matches `world_hashes_u11.json` exactly (run 51653637335).
- **`world_hashes_u11.json`** is recorded from that run's file: the ten tables, and its two lines of text. No other recorded copy is made from them. `costing_world_u9.json` did not move, `spike_expectation.json` waits for its own block, and `reference/canonical_values.json` is production's until go-live.
- The recovery keys were re-recorded once, at unchanged odds. Their before and after are in the private close table.

### 2026-12-24 — The keyed draws, built: five kinds, frozen before seed 0 (owner, 2026-12-24; rulings 20261224-1745 and 20261224-1830)

The owner named two kinds, disputes and placement. Three more of the same fault go in the same build, for owner review: "Five kinds of draw were given their own streams, not two." One seed 0 build, taken as it falls. No second keying after seeing any result.

- **Placement** (`seed_deductions.land`). A deduction's day keeps its draw. Its order is won by a race: each order that can carry it waits on a draw of their own, minus the log of a uniform over its dollars, and the shortest wait takes it. The chances are the old ones, dollars over dollars.
  The deduction is told by its stream, type, year and number, the largest first. The old order's draw is made and thrown away, and a second look at another day is on the deduction's own stream. So a day moves only after a deduction that found no order on its first day.
- **An order is named by what it is:** its account, the day it was placed, its number among that account's orders of the day (`seed_deductions.order_names`). Order ids are places in a list, and an order that joins shifts every later one. A draw is never 0, which has no logarithm.
- **Disputes** (`seed_disputes.plan`). Each has a stream of its own for each of seven things: delay, outcome, partial share, closing day, hours, phone, evidence. The key is what the deduction is: partner, order, type, day, whole cents, and its number among rows alike in all of these (`seed_deductions.deduction_key`).
  Ties in the clerk's queue go by the key, not the id. The queue itself is still shared: a larger deduction can take another's place in a month.
- **Type changes** (`seed_deduction_types`). Which lines arrive with no type, and the day one is named, were keyed on the deduction's id. They are keyed on what it is, by the disputes' own function. The residual's floor reads the same draw, in memory, on the same key.
- **Reason codes** (`seed_deductions.reason_code`). A retailer's structural and partner-error rows took their codes in turn from one stream. Each now draws its own, on what it is.
- **Post-audit claims** (`seed_retailer.generate_post_audit_claims`). Look-back, auditor and claim type were drawn in turn on the retailer's main stream. Each claim now draws its own, on what its deduction is. The old draws are still made and thrown away, so the pack records behind them do not move.
  Why seeds 8, 12, 14 and eight more showed moved claims under A6.21's change: the change redealt structural rows, a post-audit row that landed on another order changed places in the list by day and order, and the claims between the two places took each other's draws. Both halves are cured: the row moves only if the freed order wins it, and its neighbours keep theirs.
  What the comparison would still show, and should, is a post-audit row that itself sits on another order.
- **May move on seed 0, once. Tables:** `raw.retailer_deductions` and `raw.distributor_deductions` (order, account, payment, reason code, ids; days only after a second look), `raw.retailer_remittances`, `raw.distributor_remittances`, `raw.deduction_type_changes`, `raw.placement_costs`,
  `raw.retailer_post_audit_claims`, `raw.retailer_disputes`, `raw.distributor_disputes`, `raw.retailer_dispute_evidence`, `truth.deduction_errors`.
- **May move on seed 0, once. Canon keys, by name:**
  - recoveries and disputes: `recoveries.retailer_amount` (all six periods); `deductions_recovery.retailer_recovery_rate`, `.cross_channel_recovered_per_disputed_pct`, `.cross_channel_recovered_per_deduction_pct`, `.cross_channel_dispute_rate_pct`; `disputes.cross_channel_filed`, `.cross_channel_recovered`;
    `deductions.cross_channel_uncontested_total`, `.cross_channel_uncontested_rows`; `window.retailer_disputes` and its `rows.` key.
  - what the payments net, which account and payment a deduction falls on: `revenue.net_collected_retailer` (six periods); `lifecycle.retailer_cents_per_dollar`, `.distributor_cents_per_dollar`, `.wholesale_cents_per_dollar`, `.retailer_dtc_net`, `.retailer_dtc_cents_per_dollar`;
    `payments.retailer_mean_deduction_rate`; `margin.contribution_commercial_pct`; `sku_scoring.loaded_margin_pct_p25`.
  - only by a day after a second look: `trade.op_waste_retailer`, `.op_waste_retailer_events`, `.op_waste_retailer_rate_pct`, `.all_in_retailer_annual`, `.all_in_retailer_rate_pct` (all cut at 365 days before the last scan week); the first and last day in `window.retailer_deductions` and `window.distributor_deductions`, never their counts.
- **Must not move; any of these is a STOP** (ruling 20261224-1830, section 5): gross, orders, shipments, receipts, fill, `dso_days`; chargebacks and fines; the pack records; deduction dollars and counts by channel, type and year, to the cent; A4.01's printed reading, A4.02's split, trade, A9.02, the first hold; small shops, the own site,
  and anything a wholesale deduction does not touch. `trade.allowance_taken_retailer` is held with them: it could move only on a payment cut back to nothing. A key that moves and is not named above comes back.
- **For the close table, for the owner's signature:** "Recovered dollars on seed 0 change once, by luck and not by any rate." The recovery keys before and after go in that table alone, in the private spec repo. Before is `u11-build` at 3c08710. Here: recovery keys are re-recorded once, at unchanged odds.
- **The residual's floor (A4.19) is sized once on the frozen code**, and ruling 20261224-1830, section 4, already says what each result does: the whole and every year in 1.5 to 2.5% passes, an account outside is named at the close, the whole or a year outside is a STOP.

#### The sweep before the freeze: every other draw made in turn, and what it is owed (ruling 20261224-1830, section 3)

Every `init_rng` and every `keyed_rng` in `generation/` was read once. What a switch can add a row to: `UNDERBILL_ON`, `OVERAGE_FEE_ON`, `SLIP_HELD_RUNS`, `LEDGER_ON`, `OVERSETTLE_ON`, `seed_over_ship.ON`, `MARKS_ON`, `RESPONSE_ON`, `RESIDUAL_ON`, `CLAIMS_ON`, and the scripted disasters. Read again with slice 12 merged: disaster 2's switch is `INVERSION_ON`, off. It draws on its own keyed stream, adds orders on the own site and at small shops, and numbers the site's later orders again. It adds no deduction.
**Keyed now: the five kinds above, and nothing else.** The rest is owed, by name. None is keyed in this build, because fines, receipts and orders are on the must-not-move list.

- **Deductions, disputes and claims, still in turn:**
  - `seed_deductions.bucket_rows`: a structural or partner-error row's day and its dollars. Its rows are counted from the pool, so only a change in gross adds one, as the promo lift does. Redealt when a row is added.
  - `cb_rng` (`FULFILLMENT_SEED + 3`) in `seed_retailer`: the quality-rejection fines, in receipt-line order. Redealt when a row is added.
  - `seed_retailer`'s main stream (100): carriers, remittance format and clarity, the old billbacks, and the pack records behind the post-audit claims. The pack records hold while the number of post-audit rows holds. Redealt when a row is added.
  - `seed_distributor`'s main stream (200): carriers and the old billbacks. Redealt when a row is added.
  - `rem_rng` (`REMITTANCE_SEED`) and `dist_rem_rng` (`+ 10`): the residual on top of each payment. Redealt when a row is added.
- **Orders, loads and their lines, in turn:** `STREAMS` in `seed_orders` (one an account), the fill causes (`FULFILLMENT_SEED` and `+ 10`), the receipts (`+ 1`), the ship notices (`ASN_SEED`), the late loads of an account's month in `seed_po_revisions` (`LATE_SEED`). Redealt when a row is added.
- **Small shops and the own site, in turn:** `SMALL_SEED`, `FILL_SEED` and its two neighbours; `OWN_SITE_SEED`, `CODE_SEED`, `STATE_SEED` and `REDRAW_SEED` in `seed_own_site`; `CARD_SEED`, `SURCHARGE_SEED`, `DISPUTE_SEED` and `REFUND_SEED` in `seed_own_site_after`; `AMAZON_SEED`; `PAYOUT_SEED`. Redealt when a row is added.
- **Stores and the catalogue, in turn, and no U11 switch adds a row there but a promoted week's sales:** `SCAN_SEED`, `shelf_plan`'s streams, the void and address draws, the roster, `STALE_PRICE_SEED`, `seed_config`'s and `seed_shared`'s.
- **On a stream of its own, but keyed on a number that shifts when an order or a deduction is added.** Not in turn, and the same harm: redealt when a row is added.
  - on a shipment or order id: `seed_assessment`'s nine kinds of error and `late_by`; `seed_disputes.proof_of`; `seed_item_setup`'s label charge; `seed_over_ship`; `seed_costing`'s lot store; `seed_po_revisions`, on an account's nth order.
  - on a payment id: `seed_remittance_residual`.
  - on the error's entity, which for a partner's own error is the deduction id: `seed_error_injection.draw`, what becomes of each error in the ledger. `LEDGER_ON` is False, so seed 0 draws none of it. **Keyed since, by `deduction_key`** ("What becomes of a partner's own error", above).
- **Which switches are touched:** a switch that adds deductions alone now redeals none of the five kinds. One that adds an order (the promo lift, the disasters) still redeals the lists above, so its before and after must say so.

### 2026-12-24 — Disputes and structural deductions each get their own draws, keyed and recorded once (owner, 2026-12-24)

Owner: "Dispute and placement draws: agreed that both get their own streams, fixed and recorded once. Seed 0's recovered dollars before and after go in the close table."

- **Built** in the entry above. What follows is the fault as it was.
- **The fault in `seed_disputes.plan`:** it draws in turn, so one more deduction gives every later dispute a new outcome. **The fault in `seed_deductions.land`:** it points one number into a list of the orders that can carry the row, so one more order on the list moves every pick past it. Both wholesale seeders place through it; the small accounts take no deduction.
- **Shown, no database:** `tests/test_seed_disputes.py` adds one deduction and compares every other dispute. It asserted that the old code failed, and now asserts that none is redrawn. `docs/sizing/placement_keys.py` sets the keyed pick beside the old one. No seeder reads it.
- **The promo lift's hold table holds no redealt luck.** On seeds 2720 to 2749 the lift moves no deduction: `promo_response.py --net` takes A4.01 off each order's receipts as a rate, and no deduction row, dispute or recovery is drawn. Its note needs no sentence. On a built world the lift does redraw them all, since it changes gross and renumbers the orders.
- **The sweep and its owed list** are in the entry above.

### 2026-12-24 — A change with no switch is read before and after on one runner, and only what moved is sent (session, for owner review)

Rulings 20261224-1235 (section 3) and 20261224-1730 (condition 2) ask what A6.21's change moves on seed 0 and seeds 0 to 29. Run since, twice (the A6.21 entry).

- **`seed-runs.yml -f tier=compare -f before=origin/u11-s10 -f probes=receiving_change`, started on `u11-s10-a621`.** Ten runners, three seeds each. Each world is built at the branch before by that branch's own code, then at this one, and read by the same probe as the role that cannot read truth.
- **May move, and is sent in points:** A4.01's rate by year, `damaged_unsaleables`' share of A4.05's pool, received-complete.
- **Must stand still, or the job is red and names it:** gross by year, units ordered and shipped on the three wholesale channels (fill), and every post-audit claim but for its `deduction_id`.
- **Why the moves and not the readings:** `tests/rate_queries.py` keeps A4.01's drawn rate out of every message, because less its structural part it is the injected errors' own. So the levels stay on the runner. The probe tier and seed 0's job refuse this probe.
- **Rejected:** two probe runs, one a branch, set side by side. They would have put those levels in a public log.

### 2026-12-24 — Slice 10: the remittance residual, built behind its switch, off (owner queue 20261224-1230, ruled by the reviewer, for owner review)

`generation/seed_remittance_residual.py`, `RESIDUAL_ON = False`. The floor's sizing passed (next entry). Still owed before the switch: the readings with it on, below.

- **On:** a payment loses its lines, its fines and its trade, nothing on top. `timing_residual` names a part of the lines and fines: the payment's own draw on its gross (centre 2%, half a point of spread, stopped at 1.5 and 2.5%), no less than its lines in `raw.deduction_type_changes` and its `other`,
  no more than its lines and fines. No line is flagged; the schema's comment says the column is never added.
- **Truth:** `truth.remittance_residual`, the lump by true type. The untyped lines' dollars first, the rest pro rata over the payment's other lines and fines. The twelfth truth table.
- **Hold line: "remittance residual: inside A9.02, adds nothing; built cash up $243,206 by 2024-11-30 on made-up sales, the signed hold never read it".** That corrects the built world and is never set against a cost. `dso_days` and A9.11 do not move.
- **Moves when it goes on:** both remittance tables, `truth.remittance_residual`, `revenue.net_collected_retailer.*` up, `payments.retailer_mean_deduction_rate` down about a third of a point, `total_timing_residual` in both marts. No deduction, chargeback or order row moves (tested on both seeders).
- **"Unexplained" is not the lump.** A10.13's tie-out reads the lines: `other`, and what is still untyped on the day (`tests/tie_out.py`). Its check on the built world is the survivability suite's and is still owed. Both marts' differences come out at the dollars they name.
  A plant for each, the lump read as unexplained, fails (`tests/test_remittance_residual.py`).
- **For the close:** A4.19 is re-signed at 52 / 44 / 38% of the pool as built (39 / 34 / 30% of the signed pool), beside A4.21's 20% and A10.13's 12.29%. They are three stages: what the advice left out, what had no backup either, what was never classified. The row's half point is read as one payment's spread. Those are before the floor, which raises them; with it the lump is 2.09% of gross on made-up sales. A6.04's remittance mis-application is not built.
- `REMITTANCE_RESIDUAL_TARGET` is keyed to A4.19, no longer owed.

- **Readings with the switch on** (`dso_days`, A9.11, every first-order key; any move is a STOP): `seed-runs.yml -f tier=seed0 -f switch=seed_remittance_residual.RESIDUAL_ON`. The job turns the switch on in the runner's own copy, which goes with the runner. The file it sends names the switch. That run is red
  by design, the world having moved; its keys are set beside those of the same commit's run without the switch.

### 2026-12-24 — Slice 10: the residual's floor, sized before it is built (owner queue 20261224-1230, ruled by the reviewer, for owner review)

- **Ruled:** a payment's lump is a part of its deduction lines, never added to them, and is no less than its lines raw shows arriving with no type (A4.21) plus its `other` (A4.05). So the three stages nest on every payment.
- **`docs/sizing/remittance_residual.py` now counts** the payments the floor binds on and gives the lump as % of remittance gross, by year and account. Outside 1.5 to 2.5% it is a question, not a tolerance to widen.
- **The ruling's floor is what raw shows:** the lines in `raw.deduction_type_changes`, and `other`. A line under $250 (A11.11), or named after the window, also arrived untyped and raw never says so. The script prints that wider floor second, for comparison; nothing is built on it.
- **It passes** (GitHub run 51634362406, made-up sales): the lump is 2.09% of remittance gross over all accounts, and 1.99 to 2.43% by account, all inside 1.5 to 2.5%. Regional is the near one, at 2.43%.
- **The wider floor puts Regional at 2.68%, outside. It is comparison only, and nothing switches to it.** It counts lines raw never shows arriving untyped, so no reader could check it.
- **Regional's floor binds on 16 of its 34 payments.** On about half its payments, the lines that came with no reason already add up to more than the 2% drawn for what the advice leaves out. There the lump is those lines and not a draw. Regional sends the least backup of the retailers
  (A4.22), on few and small payments, so one untyped line is a large part of one. Its figure is therefore mostly A4.21's and A4.22's doing, and A4.19's 2% sets the other half.
- `seed_deduction_types.arrives_untyped` is that step's own draw, given a name. Its table does not move.
### 2026-12-24 — Slice 11: disaster 1's twelve cancellations leave early, with their later boxes (owner, 2026-12-24; ruling 20261225-0230)

The owner: "Twelve cancellations: leave early. The same product's subscribers who would have left later in 2024 leave that week. Mark it scripted for the disaster, and show the [count removed, 2026-12-31] boxes the main dataset loses in the close table." Built behind `CASE_PACK_ON`, which stays off. Written before any world is built with it on.

- **Who leaves.** First the ones the old method can move, nearest first. Then the size's subscribers who began before 12 August and would have left between 19 August and 31 December, nearest first, ties by subscription. Twelve in all.
- **What stops.** Every box after the day drawn, one inside the week too. Nothing is made up in its place. The 30% of orders the site loses is taken first, on the plan as it was, so no accepted number moves.
- **Reading, by the builder:** nobody leaves on one of their own box days, since the table's rule puts a cancellation after the last box. The day is drawn from the others.
- **The mark.** The year's end is `leave_early_to` in `seed_case_pack.SCRIPT`, the one table under "Scripted for the disaster, not measured" that `COVERAGE_KEYS` marks "scripted for disaster 1, not measured". The twelve were there already.
- **No raw column gives it away.** Orders and cancellations are numbered again with no gap. The reason is the ordinary "cancelled by customer".
- **The ledger names each box.** Its own row is the subscriber's cancellation, `not_in_raw` holds the box's day and sale, and its margin is a subscription order's at A8.11's rates. `docs/sizing/keystroke_hold.py` counts each on its own day in the deciding line.
- **The build's own count prints as pass or fail.** A fail stops it. The number, its sales and its margin print in the private repository only (`keystroke_truth.py`).
- **The build's count may differ from the sizing's.** The sizing counted seed 0's boxes after 18 August. The build also drops a box between the day drawn and 18 August, so it can have more. The sizing also let in subscribers who began inside the week, up to 17 August; the ruling's words are "begun before the week", and the build keeps to them. That can swap a subscriber, so it can go either way.
- **A correction:** the question's ranges for the cost over the seeds that reach twelve were too low at the top. The figures were removed on 2026-12-31 (owner): no count of these boxes, and no sales or margin for them, is written here.
- **What may move with the switch on**, beyond the entries below: `raw.shopify_orders`, `shopify_order_lines`, `shopify_transactions`, `shopify_payouts`, `shopify_refunds`, `shopify_chargebacks` and `shopify_subscription_cancellations`. The cards, refunds and disputes are drawn on the plan in order, so other orders' can change too. Then what reads the site's orders: the plant's calendar, costing and the marts. `raw.shopify_subscriptions` does not move.
- **Read with the disaster's link:** A8.02's subscription orders, by year and by month, and the subscription year's dollars. `tests/own_site_linked.py` puts the boxes the ledger names back and asks for the signed figures, on the finished world, pass or fail. The existing checks read the world with no errors, so they do not see the disaster and are unchanged.
- **These come back if red, and nothing is tuned:** A8.06's monthly churn and A8.07's 30% share, by name, and any other check. A8.07's is in `tests/test_subscription_cancellations.py`. No test of A8.06's monthly rate on the built rows was found, so its reading is owed at the close.
- **Seed 12 has too few.** It comes back, builds with disaster 1 wholly off and says so. A run that holds it is a rehearsal. `keystroke_site.py 0-29` should name seed 12 alone; it exits 1 for it.
- **Result, added after the run (GitHub run 51685431557, commit 30fb2c6), and ruled (20261225-0430, for owner review):** four of the 30 worlds have no disaster 1, not one. Seeds 1 and 12 have too few subscribers who began before the week. Seeds 3 and 8 have a shelf that $5.49 is not under, which ruling 20261225-0100 already sends back. Each builds with it wholly off and says so. No check is changed. Seed 0 has it.
- **The first hold, with the boxes never sent in it:** 2024-11-15 alone and after section 1a's five costs, the date the owner has accepted. Seed 0 with the switch off moved nothing beyond build c's list (run 51685435967).
- **Ruling 20261225-0230 also approved three readings of ruling 20261225-0100.**
  - The public log says only whether a center was passed over. Seed 0's private reading is read and recorded before the close.
  - A one-case line the plant cannot fill ships none, as an ordinary short with no cut row.
  - Sprouts' match carries the ordinary scan-down, its funding fixed to a billback. If the ordinary rule would have the brand pay the whole cut to $5.49, it comes back.
- **For the close table:** 2024's subscription orders with the disaster off and on, and the boxes' count, sales and margin. The figures were removed on 2026-12-31 (owner). The world without the disaster keeps all of the boxes.

### 2026-12-24 — Slice 11a, build c: a correction to its list of what may move (ruling 20261225-0330, for owner review)

Seed 0 was built with build c on GitHub (run 51674513396, commit 2d2529f) and read against run 51664173792 (commit 283f97a). The entry below, "Slice 11a, build c", stays as written. Its list was too short.

- **Missed table:** `costing.fct_supplier_invoices`. A co-packed run's surcharge and credit are a share of its goods, so a resized run changes them. `test_seed_costing_moves_nothing_but_due_and_paid_dates` is red on it.
- **Missed keys, 21 of 448:** `cogs.loaded_actual`, `cogs.manufactured_actual` and `cost.ppv`, each for 2024, 2025 and the trailing 12, 24 and 36 months; and `workingcapital.avg_inventory_value`, those five and 2023. Cost moves $0.06 to $3.85. Average inventory moves -$23.15 to +$855.77, on $4.4M to $5.2M.
- **"No canon key should move" is replaced by: no key moves at the precision it prints.** That is the ruling's check of the two files.
- **The cause, as the ruling traces it:** an order moved over a week's edge changes two weeks' totals and no month's. Runs are sized from weeks, so some change by a few jars, and lots then end at other points. It is not yet shown on seed 0's own runs.
- **What has to show it:** `gh workflow run seed-runs.yml --ref u11-s11a -f tier=compare`. It builds both commits and holds the ruling's four checks (`tests/probes/costing_moves.py`), written before anyone read a result. A check that fails is a defect and comes back. No check is changed after it.
- **Readings in those checks, by the builder:** a run is its size's nth, so one made in another week is the same run. The job prints how many were ordered on another day. `invoice_amount` differs too: the database adds it up from the surcharge and the credit. A lot's dates are not read, since the damage pass changes one.
- **The share test's first form failed.** It asked for the build's share on the 12 oz sauces within 0.2 points of the ruling's 5.4%. The build's is 5.14%. The two are not the same quantity: 5.4% is for a size on sale for good, with no whole days, cents or listings. The band was the builder's own. The test now reproduces 5.4% and 2.6% on the ruling's terms and pins the build's own figures to one decimal, 5.1% and 2.7%. No seed was read to choose it.
- **`costing_world_u9.json` is not recorded again yet.** It waits for the four checks and for the order of records on u11-build.
- **Result, added after the run (GitHub run 51680003248, both commits built there): all four checks pass.** Orders moved on 36 sizes. 59 runs differ, on 22 of those sizes. None was ordered on another day, so runs were resized only. The reviewer ruled on the "nth run" reading before anyone read this (ruling 20261225-0330, addendum).

### 2026-12-24 — Slice 11a: the monitor reads the own site against its price policy in every world (ruling 20261225-0330, point c; for owner review)

Before this, a `dtc_vs_map` row in `raw.map_price_monitor` meant disaster 2 was on. `seed_map_policy.everyday` now writes ordinary ones, behind no switch. No world has been built with it.

- **No new number.** Each size, each Saturday it is on sale from the policy's first day (A3.12). Saturday is the day the monitor already reads other sellers' listings. The price is the everyday one, MSRP (A3.18). 1,937 readings on 39 sizes, none in breach. The policy's other 9 sizes had left the catalogue by 1 January 2025.
- **What may move on seed 0, written before any build:** `raw.map_price_monitor` alone, from 6,424 rows to 8,361. Its ids are numbered again from January 2025. No other table and no canon key. Anything else that moves is a defect.
- **What still sets disaster 2's readings apart:** they fire, and they fall on the day of an order, not on a Saturday. A reading that fires is what the monitor is for. The weekday is for the reviewer.
- **`raw.map_violations` is unchanged and stays empty with the switch off.** Ruling 20261224-2230, section 5, leaves it to the disaster: no ordinary order goes under the policy. Ruling 20261225-0330 asks for it to be checked against 20261224-2130's test, that a disaster's rows are not picked out by being alone. It fails that test. The two rulings do not agree, so it goes back to the reviewer.
- **Ruled since (ruling 20261225-0330, addendum, for owner review):** 20261224-2230 holds, so `raw.map_violations` stays empty with the switch off. The weekday stays too: the monitor has two sources, a Saturday reading of every listing and every own-site price, and a reading on the day an order went under the policy. The one that fires is what the monitor is for.
- **Seed 0, added after the run (GitHub run 51680007140, commit 5ac0682, against run 51674513396):** `raw.map_price_monitor` alone moved, 6,424 rows to 8,361, and no canon key, as listed above.

### 2026-12-24 — Slice 11a, build c: other sellers' listings on Amazon, the Buy Box and the price monitor (owner; ruling 20261225-0200, for owner review)

`generation/seed_listings.py`, in every world, behind no switch. No world has been built with it.

- **Owner's numbers, waiting for vendoring:** 14 days, 7 to 21 (A11.33); 15% under, 10 to 20% (A11.34); and A11.35's 2.2 sellers. They are typed in the module and marked `owed` to U11 in `COVERAGE_KEYS`, because the vendored registry has none of the three rows. When it does, they become keys. The vendored A3.13 still says 10 to 20%. No code reads that share.
- **Listings under the brand's price** take the Buy Box while they are up. A11.02's 95% sets how many there are, about 1.3 a size a year. One on a size at a time. Length and depth are both read as a peak at the usual value.
- **Orders move.** A size has no Amazon order in a week its Buy Box is lost from Sunday to Saturday. Those orders go to other days of the same month, on the same side of the peak dates. At run seed 2600 (spent) 6,162 of 213,071 orders change day, and every month's dollars by size and pack, fees by type and refunds are the same to the cent.
- **The plant's calendar is a stop.** `seed_plant_calendar` works the calendar out again with the orders on the days drawn. If one stockout week is decided differently, the run stops. It needs the store sales, so it has not run: seed 0's build on GitHub is the first look.
- **The two shares, worked out from the inputs before any draw was read:** 5.1% of listings on the 12 oz sauces under $7.49, and 2.7% on all 38 sizes under their own minimums. The ruling's 5.4% and 2.6% reproduce on its own terms. The build differs because it counts whole days, whole cents and whole listings, and sizes come and go. Pooled draws on seeds 2600 to 2719 (spent) agree inside their own error.
- **Readings, by the builder:**
  - Standing listings: 44 on the 38 sizes, on 18 of them, two or three each. 18 is the most that leaves more than half with none. Which 18 is drawn.
  - A standing listing asks the higher of the brand's Amazon price and its own-site price. On some sizes Amazon's price is the lower, and a listing at that price would set the monitor off every week for nothing.
  - One reseller a listing, named by its number: "Reseller 0042". No row says how many resellers there are. Disaster 1's two will be named by the same function.
  - A listing already up when the window opens is listed on the day it is first seen, 2023-01-01. One still up at the end has no end date. Units are empty.
  - The monitor reads each Saturday, against the own site's everyday price. The Buy Box has a row only for weeks the size is on sale all seven days.
  - From 2025 a listing under its minimum gets its notice on the first reading that finds it. The notice is in the loss event's `resolution`. None lasts to a delisting request: the longest is 21 days and the cure is 30.
- **Refused listings.** 1 to 14 January and 1 to 14 October 2023 are each two whole weeks on one side of the peak dates. A listing that covers either leaves its orders no day to go to. It is refused, never made up, and the log counts it. 34 of the 120 spent seeds have one or more, seed 0 has one.
- **Disaster 2's readings** join these and all are numbered again by day, so its ids say nothing.
- **Seed 0 moves with no switch.** Filled: the three tables, and more rows in `raw.marketplace_events`. Moved: `raw.amazon_orders`, `amazon_order_lines` and `amazon_fees`, by day, id and row order; and costing's `fct_production_runs`, `dim_inventory_lots`, `fct_lot_balances`, `fct_inventory_snapshot`, `fct_lot_shipments` and `fct_product_costs`. No canon key should move. The margin keys are at risk, since they read costing. Anything else that moves is a defect.
- **Do not** tune a length, a depth or a seed to pass the calendar's stop. If it stops, it comes back.

### 2026-12-24 — Slice 11: disaster 1 as built, changed by ruling 20261225-0100 (by the reviewer, for owner review)

It changes the entry below where the two differ. The switch stays off, and no world has been built with it on.

- **Cuts are ordinary ones.** Cinderhaven's cut of a Kroger or Sprouts line takes A5.04's drawn share, 10 to 50% either side of 35%, on the disaster's own stream, reason `allocation_shortage`. What is left ships none in the moved week, as any line of a size that is out. The ledger names the revision's row and the shipment's row, and each unit's margin counts once. A line of one case has no case to give up: it is not cut, and it ships none.
- **When there are no cuts, and when it comes back.** No plant week that year, or a week the plant refuses on the orders as they are: no cuts, as accepted. A week the plant takes, and then cannot short once Walmart is served first: it comes back. It never falls back to a cut to none.
- **The deduction is netted across Walmart's 2024, not its September.** No month is emptied. The late money is in the hold test's deciding line: all of it on 9 September, taken off the year evenly.
- **Walmart's shelf is in the $5.49 check.** The match's funding is fixed to a billback. It was drawn by A3.24, so about 3 in 10 would have been off-invoice.
- **A world that comes back.** Run seed 0 stops. Any other is built again with disaster 1 wholly off, says so in its first lines and in the run's table of legs, and makes the run a rehearsal that cannot pass. The reasons are a closed list in `generation/case_pack_why.py`, with no figure in it. The truth job does the same. This was fixed before any switch-on run.
- **Which center was taken, and which were passed over, is not in a public log.** The ruling has the run print it, but it is the answer key and these logs are public. The public table says only whether the script's own rule passed a center over. `docs/sizing/keystroke_truth.py` prints the rest in the private repository.
- **Counted without a build, seeds 0 to 29:** `docs/sizing/keystroke_site.py`, now with the 60 stores and the $5.49. **In every one of the 30, fewer than 12 subscriptions can be cancelled in the week** (run 51664169890). The other three checks of that run fail in none. With the switch on, as the script stands, seed 0 would stop and the other 29 would be built without disaster 1. `docs/sizing/keystroke_cancels.py` sizes five ways to read the 12. No number, week or method is changed.
- **The reading for seed 0's first switch-on build:** `docs/sizing/keystroke_canon.py` compares two seed 0 runs, off and on: every printed canon figure whose digits differ, the dollars-a-door table, and A4.05's 2024 mix. A4.02's split reads `truth.deduction_errors`, so it is the answer key: `keystroke_truth.py`, private only.

### 2026-12-24 — Slice 11: disaster 1 is built behind its own switch, off, without its Amazon leg (rulings 20261224-2130 and 20261224-2330, for owner review)

`generation/seed_case_pack.py` holds all of it, behind `CASE_PACK_ON = False`. Every scripted value is in its one `SCRIPT` table, beside its source: "scripted for the disaster, not measured". The resellers, the Buy Box and Amazon's lost orders wait for the owner's two listing estimates.

- **It runs where the others already do.** A new step 2.4 writes the stores' weeks after the scans and before any order is planned. After that the ordinary planners, the plant's calendar, the deductions, the disputes, the promotions and the ledger each call one function of the module.
- **Which order, and when the stores fill again:** the center is the first whose order of the size, on or after 2024-08-06, stands. Its stores are empty until that order arrives. The empty weeks are in the sales the order is planned on, so Walmart's plan is made again until it gives the arrival it was made with. Six tries, then the build stops.
- **It stops the build and names the run seed, never a silent fallback** (`ComesBack`): fewer than 60 stores with the size; no order that stands, or one that never settles; a deduction larger than its month's pool; too few one-time orders for the 30%; more than 2,000 jars; fewer than 12 subscriptions that can move; a reseller price that is not under every grocery shelf; the promo lift on. No plant week to move, or one the plant's rule refuses, means no cuts, and the log says so. That was ruled.
- **Readings, by the builder:**
  - The wrong cost is kept to the cent, since `po_unit_price` holds cents.
  - A center's stores are the ones with a door open on 2024-08-05.
  - The cut takes a line to none. That is deeper than A5.04's 10 to 50%. The shipped quantity follows the cut, and the lost margin counts once, on the revision's row.
  - An ordinary Sprouts promotion of the size that overlaps the match gives way to it, since a size has one price at a time.
  - The deduction's room in its month comes from Walmart's rows with no event behind them (buckets 1 and 3).
  - What the surge adds to the chain's units, less what the empty shelves lack, is taken from the size's other rows of the year.
- **The margin lost on the site is a one-time order's.** `contribution_per_order("one_time")` keeps 35.6% of a 2024 dollar. The 26% in the plan is every own-site order's in 2023, boxes among them, and no box moves. So 2,000 jars at $9.99 is about $7,100, not $5,200.
- **`docs/sizing/keystroke_hold.py` is written and has not run.** What decides is the ledger's cost, whole on its days. `docs/sizing/keystroke_site.py` says which of seeds 0 to 29 have too few subscriptions or orders. Both run on GitHub.
- **A scripted outage is not counted** with A7.14's and A7.15's (`truth.outage_episodes.scripted`).

### 2026-12-24 — Slice 11a: ordinary rows before a disaster's, three tables (ruling 20261224-2230, for owner review)

A table that only a disaster fills prints the answer. A mark only the generator makes is refused; a rare event that life would show once is allowed.

- **`raw.shopify_subscription_cancellations`:** one row for each subscription that ends. 30% are a failed payment (A8.07), dated when the next box would be charged. The rest are "cancelled by customer", on any day in the month before it (a reading: no row says which day). No row says why customers leave, so nothing more is written. Its own stream, `CANCEL_SEED`, for each subscription.
- **`raw.marketplace_events`:** one refund event for each returnless refund in `raw.amazon_fees`, naming the fee. They are one refund: never add them. All events are numbered by day, disaster 2's complaint among them. That complaint stays.
- **`raw.map_policy`** is written in every world. Disaster 2's $7.17 floor is not in it, and `raw.map_violations` stays the disaster's alone.
- **Seed 0 changes with no switch,** in these three tables only. No canon key moves. `tests/fixtures/world_hashes_u11.json` is recorded again once, from GitHub's run, with all three in. Until then the seed 0 hash test is red on them.
- **Not built:** `raw.store_week_oos` (a flag filled from the planted episodes is the answer key), `raw.invoices` (the owner's line at the close), and the Amazon listings, which wait for the owner.
- **Disaster 2's finder:** the shop that called on 2025-04-07 is the first converted shop, not the Faire shop. `detected_by = consumer` agrees with A6.30 as read; the row does not define its words.

### 2026-12-24 — Slice 11: the order that picks the case-pack disaster's item, written before the count (ruling 20261224-2130)

- **The order:** AS-001 in 12 oz at Walmart, Kroger and Sprouts; another size at all three; Walmart and Kroger; Walmart and Sprouts; Walmart alone; none. The lowest code inside a step. The size packs 12, is made in-house and stays on each list for weeks 32 to 39 of 2024.
- **Read as:** "AS-001 first wherever it fits" means at all three chains. Where another size is at all three and AS-001 is at fewer, the other size is the item. AS-001 has the lowest code, so it is first inside every later step.
- **`docs/sizing/keystroke_item.py`** draws the shelf plan alone for seeds 0 to 29 and prints counts and seeds, never the item. It informs the owner's choice. The order is not changed after it runs, and nothing of the disaster is built.
- **The count** (run 51653774154): AS-001 at all three chains on seed 11; another size at all three on 0, 3, 8, 10, 12, 21 and 22; Walmart and Kroger on the other 22. No other step was used and none could not be read. So every world has the disaster, 8 with a Sprouts leg.
- **The owner's answer, same day:** the rule stands. One distribution center's record is wrong, and the own site loses this item's orders. Five scripted numbers are accepted, marked "scripted for the disaster, not measured". Still not built.
- **Tests expect a missing Sprouts leg from the item's own step,** never from a typed list of seeds. The 30-world run prints which legs each world has.

### 2026-12-24 — Correction, registered before it is drawn: flat's January is read on seeds 2750 to 2779, not on 3060 to 3089 (ruled by the reviewer, for owner review)

Owner queue 20261224-2000, section 5. It replaces "flat's January on the close run's block, seeds 3060 to 3089" of the same day. Nothing was drawn on either block.

- **What was wrong:** 3060 to 3089 is not the close run's block. The close run builds seeds 0 to 29 (owner, 2026-12-22). 3060 to 3089 is the next confirmation block: it is registered, then drawn, only if a close gate is red.
- **What is read, unchanged:** flat's promoted weeks in January without 2023: January's promoted share of flat's store-weeks over its year's, less one, the mean over the seeds. It is the "January without the window's first year, recorded and not judged" line of `docs/sizing/promo_months.py` (branch `u11-build`), unchanged since it ran on 2600 to 2719.
- **On:** seeds 2750 to 2779, the first free offline seeds in the seed table (section 10 of slice 9's plan), at the commit the close run builds. `python docs/sizing/promo_months.py output/by_hand/flat 2750-2779`, once, on GitHub. It draws promotion calendars and builds no world. No other block is drawn for it.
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

### 2026-12-24 — Disaster 2's cost is one sum a shop, and nothing is said about which jar earns more (ruled by the reviewer, for owner review)

- **Ruling 20261224-1930.** It corrects ruling 1215, section 4. Nothing the owner accepted changes.
- **The jar claim is withdrawn.** "Across the parcel band a jar sold on the code earns about what a wholesale jar earns: from 9 cents more to 25 cents less. The disaster is not money lost on the jars. It is the shops' wholesale orders that stop, and the Faire shop that leaves." $20 to $24 is A3.26's band; $22 is its middle, not a centre.
- **The cost, each shop:** the margin on the wholesale orders it would have placed, less what its orders on the site left. Both are after trade and goods. No floor and no cap. The Faire shop's term is its lost orders alone.
- **Expected:** about $520 to $810 over the parcel band and the days the later shops may move; $711 with both moving on the first day they can, at a $22 parcel. It was about $1,620.
- **One row a shop holds its sum,** marked `not_in_raw`. The resale orders are named at no dollars. Two rows, one above zero and one below, would put a gain in `raw.error_events` as what the error cost so far. The frame does take a row below zero; a planted test shows it.
- **The small tier's year is held to A5.38, as placed** (corrected 2026-12-24, ruling 20261225-1200: what is invoiced is not held). Raw shows four shops that stop ordering, not a lower total.
- **With and without the disaster are compared by the code `BUSINESS25`, never by order id.** The site's orders are numbered again when it is on.
- **Four orders, on seeds 0 to 29,** the worlds the close signs. `docs/sizing/price_inversion_shops.py` draws the site's plan by run seed and names any seed whose first shop placed more than the owner's four orders, or where a shop also orders without the code later. No shop is picked again. A seed over four stops the switch.
- **`own_site_slice12.py` runs at `seed=5000`.** Without it the by-hand job withheld the output. No printed figure matched anything: the watch names the function it saw run, and at a built world's seed that function draws the answer key.
- **Do not** add a floor, a sentence that says which jar earns more or less, or a second row for the resale jars' margin.

### 2026-12-24 — Disaster 2's shops in the small accounts: every year still holds to the cent, as placed

- The three converted shops take the places of the last three accounts the direct channel opened in 2025. Each places one order, three cases at tier 3, and its dollars and its order come out of the channel's own before the rest is drawn.
- The Faire shop's orders after its complaint go to shops on its own channel, each to the one with the fewest orders that year. No draw is made for it, and the band of three to five holds.
- The converted shops' orders ship as placed: no revision, never late.
- With the switch off nothing moves: the tier's accounts, orders and lines come out the same, checked against the commit before.

### 2026-12-24 — Disaster 2, the channel price inversion, is built and off (owner)

- **Owner, 2026-12-24:** "a 25% code mailed to the business-email list. The four scripted choices are accepted and marked in the registry as scripted for the disaster, not measured. Printed figures stay "without the disaster", with the other figures beside them."
- **Built:** `generation/seed_price_inversion.py`, behind `INVERSION_ON = False`. Every scripted value is in its `SCRIPT` table, which says it is scripted. The coverage gate reads that table and prints it as exempt, scripted. The world with no errors has none of it, switch or no switch.
- **One switch.** It replaces `seed_map_policy.MAP_ON`. The price policy, its readings and its flags come on with the disaster.
- **Without the disaster is exact.** Every order added carries the code, so the site less the code is the plan to the cent. The first shop's full-price orders before it moves are the plan's own orders, and only their buyer changes. `tests/own_site.py` leaves the code's orders out of its checks.
- **The shops are the ones that order nothing else on the site from March 17,** in the list's order. The other five hold the code and do not use it.
- **The two later shops** move on a working day drawn from April 14 to May 18, so each still has two windows to come back in.
- **The Faire shop** is the first by id with an order in 2025 before the complaint. The checker read "any order before it"; a shop that stopped in 2024 would have passed.
- **The error's dollars** were three parts here, with the resale jars counted twice. Corrected the same day: see ruling 20261224-1930, above.
- `converted` reads the shops' addresses from the site's rows; `seed_small_accounts` places them in the next commit.

### 2026-12-24 — List dates stay (owner, relayed by U10)

- **Owner's words, as U10 relayed them:** "U11's accepted promotion calendar stays as built".
- Retailers' lists change on the first day of a quarter, and that is disclosed. U10 restates A7.08.
- Nothing is owed to U10. The −6.6% comparison, the month run and the hold table stand with no rerun.

### 2026-12-24 — Lost card disputes are in the ledger and outside A6.07's shares (owner)

- **Owner, 2026-12-24:** "Card disputes: in the answer key, outside the 30%. A6.07 reads "errors that could go unfound"; print both shares (30% of those, about 17% of the whole key)."
- **Why outside:** the bank sends a notice, so a lost dispute could not go unfound. A6.07 is about errors somebody has to notice.
- **Built:** `Error.announced` in `seed_error_injection.py`. The solve leaves announced errors out, so every other error's fate is the same with them or without. `seed_dtc.lost_disputes` names one error a lost dispute, all four reasons, at the order's total, found on the notice's day by the `consumer` (A6.30's own word), resolved `disputed_lost`.
- **Both shares:** `undetected` and `r7_ledger_check.undetected_share` give the share over the errors that could go unfound and over the whole ledger. A print of one shows the other. A6.09's mix leaves the disputes out too.
- **Not in it:** won disputes, which cost nothing, and the $15 fee, which no raw row holds (owed).
- `LEDGER_ON` stays off, so no table moves. A6.07's words are not changed here: the owner reads them at U11's close.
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

### 2026-12-24 — What a structural deduction recovers: two readings, sized side by side, neither chosen (session, for the owner at U11's close)

The owner's sentence of 2026-12-23 asks for weak evidence on every deserved deduction and cites A4.08's 15%, which is bucket 2's. As built, structural deductions recover 11.72% too. `docs/sizing/recovery_together.py` now prints both readings.

- **Weak, as built:** every deserved deduction on A4.07's weak weights. **Settled:** bucket 2 at A4.08's signed 15%, structural ones at nothing.
- **A4.08:** settled reads $.0443 / .0368 / .0339 a pool dollar and a 2025 gain of $725K / $970K. Weak reads .0404 / .0335 / .0309 on the row's two buckets.
- **A4.09, A9.02's well-run brand and A9.08 are the same in both.** They read only the partners' errors.
- **A4.07's blend, by reading** (GitHub run 51636511944 at aed8779, 48 made-up windows, expected). The owner was told "about 17%" on 2026-12-20, then 16.3% and 17.6% on 2026-12-23. No reading gives 17% now.
  - Weak: 18.40% (17.75 / 18.82 / 18.49 by year).
  - Settled, structural ones filed and lost: 14.24% (13.27 / 14.80 / 14.43).
  - Settled, structural ones never filed: 24.41% (24.32 / 24.66 / 24.25). The partners' share of what is disputed rises from 24.6% to 38.9%.
- **The first hold and the owners' note are the same in all three:** 2024-11-28, $6.00M on 2024-12-01.
- **In raw:** A4.06 files the largest first whatever its validity, so "never filed" goes against a row. "Always lost", and a flat 15%, each need odds A4.07 does not have. The weak reading needs nothing new.
- **Nothing is built on the settled reading,** and `seed_disputes.py` does not move. **Do not** pick between them by where the blend lands.

### 2026-12-24 — U11's close: disputes with all three pieces, and store sales at the prices paid on the signed centre (session, for owner review)

GitHub run 51633770315 at 13cc12c, made-up windows and run seeds, registry rates. Every figure is expected; no built world is behind any. No switch, row or signature moved.

- **A4.07's blend is 18.40%** (standard error 0.05) with validity, A4.34's higher score and A4.31's claims together. The 17.6 to 17.7% carried before had the old score; that setup gives 17.61% here.
- **A4.08 rises only through a term the row does not have.** The validity rule pays 11.72% on structural deductions too. With them $.0583 / .0484 / .0446 a pool dollar; on the row's own two buckets .0404 / .0335 / .0309, under the signed .0527 / .0437 / .0403. **Which one the row means is the owner's** (the entry above).
- **A4.08's 2025 gain is read with that term off:** $734K and $979K, against $721K and $966K signed. The row's formula has two buckets at both ends.
- **A9.08:** 1.265x today's process, 1.365x a hired analyst, 1.752x with well-run papers. The owner was told 1.18x, 1.31x and 1.75x. The headline is the owner's to choose again.
- **The hold and the note do not move:** 2024-11-28, $6.00M on 2024-12-01.
- **Store sales at the prices paid: $42.13M / $52.71M / $56.88M** on A1.04's signed centre (`docs/sizing/store_sales_paid_row.md`).
- **The 14%'s shortfall, accepted calendar: $1,893K / $2,285K / $2,781K,** 6.47 / 6.25 / 6.62% of wholesale. Kroger, Whole Foods, Walmart and UNFI hold 71% of it. Costco and small shops have the highest rate, 13.7%, and little of the money.
- **Still owed:** the bridge and the paid row off a built world with the lift and the claims on.
- **The same run's one red, `test_u11s_baseline_adds_four_tables...`, is older than this work.** It failed at 7de2822 too: `world_hashes_u11.json` moves seven Shopify tables `U11_MOVED` does not name. u11-build's e046ece records the baseline again, and its fixture and its list agree. It goes green when that is merged here.

### 2026-12-24 — Seed 0 after main came in: 26 tables moved, all expected (session, for owner review)

One build on GitHub, run 51632782456, at commit be9a517, every U11 switch off. `world_hashes_u11.json` is recorded from it.

- **17 from main's 9fe48fd:** seven `raw.shopify_*`, three wholesale shipment lines, seven costing tables.
- **8 from main's 6df45e7** (accounts pay at A9.11's days): both remittances, both deduction tables, `raw.retailer_disputes`, `raw.retailer_post_audit_claims`, `raw.placement_costs`, `raw.deduction_type_changes`.
- **1 from U11:** `raw.promotions`, the calendar over the year's end.
- **Against main's own baseline** only U11's named tables differ, the same list as before. The seven own-site tables now equal main's.
- `raw.retailer_dispute_evidence` was on the expected list and did not move.
- **`costing_world_u9.json`** is recorded from the next build: seed 0's job now sends those hashes, with the recorded damage taken back.

### 2026-12-24 — The promotion calendar is accepted as built, red on promoted weeks (owner, 2026-12-24)

Owner: "Promotion calendar: accept as built. Record the run as red on promoted weeks, with the three causes, and carry it to the close table. The promo lift's switch still waits for the hold table at the close. The January list-change finding goes to U10
today as a question, in your words, with your figures. Do not fix it in U11."

- **The run on seeds 2600 to 2719 is recorded RED on promoted weeks. It is never a pass.** No third run, no new seeds, no limit changed. The table, the causes and A7.18's line are in the plan, section 14, for the close table.
- **The three causes,** the four categories together, 2024 and 2025: the years do not join, about 3.5 points off January; lists change on 1 January, about 3.7 off; Kroger's and Whole Foods' cycles give about 1 back. By arithmetic -6.2%, the run -6.3% (1.8).
  2023 is lower still: no year stands before the window.
- **Flat is accounted for to about two thirds; the rest is 1.2 standard errors, compared after the run, not tested.** It was the worst of four. The arithmetic has no figure of its own for flat: -6.6% is the blend's, and gifting's too. A size that a launch
  displaces is any alike there and the slowest in the seeder, so a flat effect could hide in it. Never write "explained". The close run watches it.
- **March reads about 5% high in every category:** how Kroger's four-week cycle falls into the month.
- **`RESPONSE_ON` stays False.** Its condition is now the hold table at the close, every cost in order.
- **List dates are a question to U10, not a U11 task** (`20261224-1400-U10-list-change-dates`). `shelf_plan.chain_shelf` dates every list change on a quarter's first day, the year's growth on 1 January. A7.08 and A7.10 date them to reset windows. A7.26 counts
  scan rows as doors x sizes x 52 weeks, which supports 1 January. Nothing changes in `shelf_plan`, or in how the calendar treats a size listed that day.
- **U11's own debt, recorded and not fixed:** a size listed inside a scan week cannot open in that week's cycle, so at Kroger one day costs four weeks. It matters because of the dates above.
- **The counting is held to the seeder's code at Kroger too** (ruling 20261224-1200, item 6), with a size listed inside the first scan week. That case is exact. Writing it showed a small slip for a size that leaves or swaps inside the year: at most
  0.1 point on January and 0.3 on any month. It is stated in the script, and no figure above moves by more than 0.1.
- **The season fixture's one-seed plants leave seeds 0 and 8** for 1000 and 2317. A job that draws a built world's marks sends nothing, so it could not be recorded on GitHub. 2317 has the widest gifting of the fixture's own 200 worlds.
- **Scope:** the calendar may join the U11 line.

### 2026-12-24 — The two registered runs on the fixed promo calendar: every first hold stays in 2024; the months are red on promoted weeks (session, for owner review)

Both ran once, at d7442c2, GitHub run 51622603424. Both blocks are spent. Tables: `docs/sizing/promo_slice9_plan.md`, sections 14 and 15.

- **Seeds 2720 to 2749, the lift's first hold against 2024-11-28.** Net: 17 earlier, 1 the same, 12 later, 2024-10-30 to 2024-12-15. Goods only: 20, 3 and 7, 2024-11-14 to 2024-12-11. None leaves 2024, so the registered stop does not fire.
- **Seeds 2600 to 2719, the calendar's months.** Expected sales pass every limit. Promoted weeks do not: gifting's March, and January in sauces, condiments and flat. It is recorded as red on weeks, never as a pass.
  Ruled by the reviewer, for owner review (20261224-1100): the owner accepts it or asks for a fix. No third run, no new seeds, no change to the limits. Accepted the same day (above).
- **Its causes, by arithmetic and with nothing drawn** (`docs/sizing/promo_january.py`). In the two later years January is 6.2% short over the four categories together; the run has 6.3%. Two causes take about 3.6 points each: the join of the years, which the ruling
  named, and sizes that change on 1 January, which it did not. Kroger's and Whole Foods' cycles and the new doors give 0.9 back. March is up because its five Saturdays hold two Kroger cycle openings, in every category.
  Flat is accounted for to about two thirds, 6.6 of 10.0; the rest is 1.2 standard errors, compared after the run, not tested.
- **When a category is promoted is in no row.** Four options are priced on seeds 0 to 29. None moves the allowances by more than about 0.1 point of gross, on average, or takes a first hold out of 2024. The choice goes to the owner; the calendar stays as built.

### 2026-12-24 — Slice 10: the remittance residual and the receiving split, sized; both wait for a ruling (session, for owner review)

Nothing is built and no table moves. Expected dollars, from the registry.

- **A4.19's base is remittance gross,** in the row's own words: "2% of REMITTANCE GROSS AMOUNT (denominator named), tolerance +/-0.5 pts". The owner ruled on 2026-11-30 that it sits inside A4.01's pool, carved from the known lines pro rata by type. The code adds
  2% of the known lines on top of them.
- **Old against new, 2023 / 2024 / 2025:** $104K / $137K / $162K on top, 0.32 to 0.35% of all gross, against $573K / $720K / $828K inside the pool, 1.76 to 1.77%. The new one adds nothing to A9.02; the old one was never in it. Net cash rises by the old one.
- **What the ruling does not settle, and the later slices raised:** whether raw loses dollars, rows or neither. The residual is 39 / 34 / 30% of the signed pool. A10.13 (signed) lets 12.29% go unexplained and A4.21 has 20% arriving with no detail. Owner queue 20261224-1230.
- **`dso_days` and A9.11 do not move:** the key reads gross and dates, and A9.11's "open deduction residual" is A9.15's balance.
- **Remittance mis-application (A6.04's 2% of remittances) is not built.** Its base is N17's invoices, and cash application is Phase 4's (ruling 20261220-2300, item 10).
- **A6.21's three parts are all written elsewhere** (miscounts on A6.04, shorts on A5.12, over-ship on A5.13). The typed receiving rate and mix still write only quality rejections at retailers, which A6.21 has no share for, and three old reasons at small shops.
  Ruling 20261223-1456 kept rejections until the row was read. Owner queue 20261224-1235.
- **Run on GitHub (run 51626794999), on made-up sales and run seeds 5000 to 5005,** where no world is built:
  - *The residual on the row's base* comes to 1.99% of gross over six worlds, 1.75 to 2.05% by account. Of 249 payments a world, 9.3 have too few operational dollars to hold it, $7,437 missing over three years. It is 42.5% of the operational dollars.
    So the 2% can be met with nothing moved between payments.
  - *The on-top residual main draws* takes $243,206 from payments to 2024-11-30. That is what the correction gives back to the built world by the hold's month. The signed hold never read it.
  - *Quality rejections at retailers:* 7.8 / 9.2 / 11.2 lines a year and $1,858 / $2,209 / $2,320 of fines, 0.005 to 0.006 points of gross, against the eighth of a point A4.01's check allows.
- **Written ahead of the ruling:** `tests/residual_terms.py`, the checks that do not depend on the form raw takes. No seeder is held to them yet.

### 2026-12-24 — The canon prices what was invoiced, not every unit that shipped (session, for owner review)

- **What was wrong:** `sql/canonical_gather.sql` priced every shipped unit, while a payment, trade and the marts stop at what the line's order asked (owner, 2026-12-23: nobody is billed for units shipped over). `workingcapital.dso_days.*` finds a
  month's payment by equal dollars, so a retailer's month with one over-shipped line would have found none and dropped out of the mean with no message. Gross would have read high by the same units.
- **Fixed at all seven places,** units as well as dollars, so `price.walmart_realized_wholesale` is dollars billed over units billed.
- **Nothing moves today.** The over-ship switch is off, so no line ships above its order.
- **Planted:** a load shipped a case over, on the gather's own text run in memory. Its month keeps its days to collect, and drops out on the old text.
- **The gather now reads `units_current`** on all three order-line tables. It fails on a database built before that column, so U12 rebuilds first, as for the trade columns.
- **Left alone:** `scripts/query_canonical.py`'s "Shipped $" says shipped, not invoiced. It joins a shipment's total to every line of its order, so it is not a dollar figure to rely on. It is no canon source.

### 2026-12-24 — Small shops take the over-settlement 30 to 60 days on, or never; the two sizings on A9.11's days (session, for owner review)

Owner queue 20261224-0705, point 5, **ruled by the reviewer, for owner review.** The switch stays off.

- **The rule.** A small account pays order by order, a few times a year. Its excess goes on a payment 30 to 60 days after the month's own, both ends A4.30's, or on none. Retailers and distributors keep theirs: the first payment from day 30.
- **The check reads how a channel pays from raw:** two payments for one shop's one month, and it is order by order. **My reading, for review:** the ruling says "an account with more than one payment for a month's orders". Many shops never have
  two orders in a month, so read shop by shop they would look like monthly payers and take the excess a year late. The check reads the small channel as one.
- **Never taken is counted for small shops apart, with what they accrued** (`trade_share.excess`).
- **Planted:** a small payment that takes a month's excess before day 30, and one after day 60. Both go red. So does the seeder run whole on the monthly rule.
- **The sizings, run on GitHub, expected and from registry rates:** the excess $387,026 / $619,542 / $727,346 against the signed $508,363 / $637,935 / $740,076, on small shops' old rule. 2023 is lowest because the built world has no 2022
  orders, so its first takings wait for January's payment and 30 days more, while the signed year carries the end of 2022. Claims that go to a later payment: 7.4 a world, was 19.0. A4.07's blend: 17.7%, unchanged. Both are in
  `docs/sizing/promo_slice9_plan.md`, sections 5 and 9.
- **Run again on this rule (GitHub run 51626794999):** the excess $383,636 / $612,572 / $720,004, with $8,100 after the window. Small shops take $1,625 / $2,322 / $2,741, where the old rule gave $5,015 / $9,291 / $10,083. Never taken there: $2,018 whose own payment
  does not come, $5,648 with none after it, $17,750 with none 30 to 60 days on. Their longest lag is 60 days. Retailers and distributors do not change.

### 2026-12-24 — Slice 12, the parts no open question touches: an injected error must name its control, and the advertised-price policy by size, off (session, for owner review)

- **The CHECK the owner ruled at U7's start (item 16(a)) is in the DDL.** A `truth.injection_ledger` row that is an injected error carries a `preventable_by`; `none` is a value. A `price_integrity` row may leave it empty. Every writer already does this.
  `tests/test_truth_roles.py` plants a row without one, and its other refusals now name a control, so each is refused for its own reason.
- **`generation/seed_map_policy.py`, `MAP_ON` off.** A3.12 prints $7.49 for the $8.99 jar and says how it was made: about 85% of MSRP, rounded down to a .49 ending. The other sizes are made the same way. That is a reading, not a row.
  No code and no subscription order goes under it at any size. Nothing calls the module, and its three tables stay on `AWAITING_WRITER`.
- **Waiting on the owner** (20261224-1500, after rulings 20261224-1215 and 1220): the 25% code and its days, the shops' orders on the site, the violation rows, the floor, and the disputes' ledger rows. None of these is built.
- **Sized:** `docs/sizing/own_site_slice12.md`, GitHub run 51627878697, registry rates. Corrected: even one resale order a shop moves 2025's EBITDA print, -$1.181M to -$1.180M. Only A8.02's jar stays, up to nine orders. A site-wide promo in 2023 and 2024
  would take the first hold to 2024-11-15; disaster 2 itself does not move it.
- **A6.07 is pinned, not signed.** Disputes go to the owner because of the ruling of 2026-12-23: the 30% covers the whole ledger, no stream exempt. Always found and counted, they would hide 52% of the others by count and 21% of their dollars, against 29% and 19%.
- **A9.01 carries the disputes' cost,** on its own-site line: disputes lost, and the $15 fee on each. A9.02 has it only through A9.01. The fee, $26,680 over the window, is in no raw row: owed, U10 or Phase 4.
- **The Faire shop that churns** loses about $1,085 of 2025 orders. A5.38's print holds, but its check holds the tier's year to the cent, so those dollars are placed at other shops when the year is drawn, never removed after.
- **`tests/channel_inversion.py`** checks what no open question touches: the three converted accounts, their one wholesale order each, the Faire complaint and the ledger entry's words and days. On made-up rows, a planted fault for every rule. It is wired to no
  built world yet. The script's `detected_by = customer` is refused by the ledger, whose words are A6.30's; `consumer` is the one for it.

### 2026-12-24 — Slice 9 on U10's days to pay: the last-day rule goes, and an unpaid month counts as never taken (session, for owner review)

456f15b merged. Every switch stays off.

- **A payment dated the window's last day takes the excess like any other.** Slice 9 passed it over because both seeders moved every later payment back to that day. Ruling 20261224-0545 ended that: a payment due later is not written,
  and one dated 2026-01-02 is a real one. The rule is out of the seeder and out of the check together. Planted the other way round: a last-day payment that is passed over goes red.
- **A month with no payment is never taken, and is counted, with what it accrued.** The seeder and the check had built their months from the payments, so an unpaid month was in no count.
- **Closed by PR 92 (6df45e7):** slice 9's line on the last-day dating, about $2.65M, and the 0.7 days it took off cy2025's `workingcapital.dso_days.*`, left there for U12.
- **Two sizings read A9.11 through the bundle** (`docs/sizing/pay_days.py`): `over_settlement.py` and `all_claims.py` print the old days and the new side by side, on made-up payment days and wrong claims. ~~Not run yet.~~ Run the same day; the entry above has the figures.

### 2026-12-24 — U10's days to pay merged into U11: an unpaid order names no payment, and its slotting waits (session, for owner review)

main's 6df45e7 merged (it brings 598d1bc, the cancel floors). No U11 switch is on and no baseline was recorded.

- **An account-month due after the window has no payment** (ruling 20261224-0545), so every U11 lookup from an order to its payment can now miss. A deduction on such an order keeps its own day and names no payment. A slotting deduction
  is not written, and its placement cost names none. A trade claim goes on a payment that exists, or is not written.
- **`seed_over_settlement`:** U11's whole module stays. `stored()` and `accrued()` are main's to the character.
- **The payment checks read what was invoiced**, a line never above its order: `tests/payment_days.py` priced every shipped unit, the same figure only while no load ships over.
- **Planted:** both seeders whole with the claims and the excess on, a deduction and a fine on unpaid orders, a claim due after every payment, and slotting off an unpaid order. It goes red with any of the four guards taken out.

### 2026-12-24 — U10's one table and typed settings merged into U11: the first hold reads 2024-11-28 from the bundle (session, for owner review)

main's 9fe48fd merged. No U11 switch is on, nothing was tuned, and `vendor/realism` is main's to the byte (spec d607d7e).

- **Conflicts:** U10's `SHORTFALL_REASONS` (A5.10, 30 to 20) and its one-argument `reason()` replace the two typed mixes at all three wholesale seeders. The line that ships over or short while a load is out stays ours. The receiving
  rates stay owed by U11. The old one-time chargeback settings stay out: U11 had removed them.
- **The costing fingerprint** `costing_world_u9.json` is left as U11's. Neither side's is right for the merged world; it goes red on seed 0 until it is recorded again from a build.
- **`docs/sizing/data_defect_count.py`** now holds the typed data_defect shares it was sized on, as history: U10 deleted them.
- **Registry values U11 reads that changed, old / new:**

  | | old | new | what it moves in U11 |
  |---|---|---|---|
  | first supplier hold (A10.07, A10.19) | 2024-12-13 | 2024-11-28 | no code: the hold tests ran on the spec and already used 2024-11-28 |
  | the note (A10.19) | $5.58M on 2025-01-01 | $6.0M on 2024-12-01 | `plant_fill.py`'s print |
  | EBITDA, $M (A9.02) | -0.449 / -0.826 / -1.010 | -0.592 / -0.988 / -1.181 | the prints of `over_ship_return.py`, `plant_fill.py`, `po_lifecycle.py` |
  | achievable EBITDA, $M: controls, full | 0.846, 1.092 | 0.643, 0.888 | `notices_and_caught_cost.py`'s print |
  | scan revenue, $M (A1.04) | 45.487 / 56.881 / 61.485 | 45.395 / 56.837 / 61.381 | the centre of `tests/scan_draws.py`; `scan_revenue_names.py`; `promo_response.py`'s share |

- **Read by U11 and unchanged:** the deduction pool, mixes, means and weights of groups 4, 5 and 6, trade, the over-settlement, days to pay, dispute hours, cost a jar, doors and velocity. A11.21's factor changed its label, not its 0.57. No fixture of U11 rests on a changed value.
- **Three tests of the key table** name one owed setting as their example, and now say U11 owes it.
- **Expected to move on seed 0, the same 17 tables that moved for U10:** the three wholesale `shipment_lines` (the reason only), seven `raw.shopify_*` tables, and in costing the lots, balances, snapshot, lot shipments, product costs,
  production runs and supplier invoices. If a wholesale order, deduction or shipment count moves with them, the cause to look for is the plant's calendar: it walks the own site's jars, which are slightly more.

### 2026-12-24 — Slice 6a on seed 0, the day drawn once: ten tables re-recorded (session)

- **Built at ced1287,** every switch off. Both deduction tables moved, and the eight that read them: remittances and disputes in both channels, `raw.retailer_dispute_evidence`, `raw.retailer_post_audit_claims`, `raw.placement_costs`, `raw.deduction_type_changes`. They are the ten the builder named before the build. No other table moved.
- **Deductions keep their number**, at retailers and at distributors.
- **Every acceptance test came out as expected.** The eight `bucket3_alone_spike` gates said "waiting for centres" and read nothing.

### 2026-12-24 — Slice 6a: one order in four carries the same deduction type twice; nothing limits it

Owner queue 20261224-0540, **ruled by the reviewer, for owner review.** Recorded, nothing built: (a) approved, (b) at most one of a type on an order refused. Counts are `docs/sizing/spike_day.py`'s, 16 made-up worlds, 40 draws each, bucket 3 only, the day drawn once.

- **For the close table:** "Bucket 3 places each deduction apart, by the order's dollars. About one order in four carries the same type twice. About 13 retailer and 5 distributor orders in three years lose over half their value. Nothing limits either."
- **Over all orders, three years:**

  | | retailer | distributor |
  |---|---|---|
  | all orders | 2,925 | 1,511 |
  | bucket 3's deductions | 6,377 | 2,039 |
  | orders with two or more | 1,420 (48.5%) | 535 (35.4%) |
  | **orders with one type twice or more** | **805 (27.5%)** | **244 (16.1%)** |
  | orders that lose over half | 13 | 5 |
  | - to several deductions, none over half alone | 7.7 | 1.9 |
  | - deductions on one of those, average | 7.8 | 4.5 |

- **Orders with it twice or more, by type** (an order with two such types is in both rows):

  | | retailer | distributor |
  |---|---|---|
  | `short_ship` | 333 | 99 |
  | `damaged_unsaleables` | 317 | 74 |
  | `receiving_miscount` | 199 | 48 |
  | `other` | 135 | 28 |
  | `label_pallet_asn` | 82 | 15 |
  | `pricing_error` | 70 | 11 |
  | `spoilage_shortdated` | 40 | 7 |
  | `late_otif` | 2.4 | 0.6 |
  | `post_audit` | 1.3 | 0.1 |
  | `overage` | 1.2 | 0.1 |

- **It is chance.** Each deduction picks its order apart from the others. A retailer order gets about two and a few get eight; eight from ten types must repeat one. So "most stacks repeat a type" says how large a stack is and nothing more.
- **Read `short_ship` with this in mind:** bucket 3 keeps it off every order that really shipped short. So the 333 retailer orders with two of its `short_ship` deductions shipped complete, and so did the 99 at distributors. That is bucket 3 by design: a deduction with nothing behind it. The reviewer named it and did not rule on it.
- **Why not one of a type an order:** it would move deductions on about 1,050 orders to stop what matters on about 10, and push them to smaller orders, which lose a larger share. A type seen twice in raw would then never be two of bucket 3's, which tells a reader where the partners' own errors are. No row carries such a rule.
- **Owned by** bucket 3's placing. The draw of the spike gates' centres is not held by this.
- **Do not** add a one-per-type rule, a cap or a floor here, or quote "10 orders in 4,400" as how rare a repeat is: that is the stacks.

### 2026-12-24 — Slice 9 on seed 0, switches off: four tables re-recorded, and the leak check reads a pooled gate (session)

- **Built at f8ac863:** `raw.retailer_orders`, `raw.distributor_orders` (`trade_allowance`), `raw.retailer_disputes` and `raw.distributor_disputes` (`disputed_amount`) moved. Each gained that column and kept its row count. No other table moved.
- **The leak check on this PC's files stopped with a TypeError, not a leak.** A pooled gate (35c94c1) stores a pair a seed. `tests/ci_seeds.py` `searched` already looked for its share; this PC's copy of the check now does too.
- **A build with slice 9's three switches on** finished at 4011da7 (a trial commit, never merged). `check_the_card` held. Red and waiting on the builder: the calendar's owed costs, the scan season by category and month. Red as expected: the
  costing record, which moves with orders and is re-recorded when the switch goes on, and A4.31's dollars.

### 2026-12-24 — Slice 6a: the spike gates wait for their centres, which are drawn once and last

The coordinator's call, **for owner review.** Owner queues 20261224-0155 and -0545. `tests/spike_expectation.py` is committed with this entry and **not run.**

- **When:** once, after U10 closes, on the code the 30-seed run will use, and before that run is read.
- **Why last:** bucket 3 keeps off orders that carry a real event, and an order's room counts the slotting taken from it. U10's slotting rows, Kroger's on-time window, the stock policy and U11's own switches each still change that. A block is used once.
- **Seeds:** 1870 to 1933, 64 worlds, 30 draws of bucket 3 in each. **Not registered by this entry.** The registration names whichever commit of the script is final then, and lands on main before the draw.
- **Until then the eight `bucket3_alone_spike` gates say "waiting for centres".** They read no built world and neither pass nor fail, in a seed-0 run and a 30-seed run alike. A close run refuses to start while they wait. They stop waiting by themselves when the fixture holds those seeds.
- **Owed:** a line in `r7_ledger_check.OWED_BY_U11`. A test holds the line and the wait together.
- **Planted:** a run that checks a waiting gate, a gate that reads a world on the 3100 to 3163 centres, one judged pass or fail, and one printed as either, all fail.
- **Deductions other than slotting keep their day.** Re-dating them onto their payments is not ruled, and U11 does not ask for it.
- **The script was tried on two spent seeds,** 3100 and 3101 (`--try FILE`). The fixture was not touched.
- **Seeds spent:** 3100 to 3163 (the first centres, drawn from the close run's range without being registered). Also 4000 and 4100 to 4115, the builder's own model runs. Next confirmation block 3060 to 3089, then 3164 upward, leaving those out. Offline sets start at 1934. The one seed table is section 10 of slice 9's plan.
- **Do not** draw the block before then, or judge a world on the old centres.

### 2026-12-24 — Slice 6a: a deduction's day is drawn once; an order that refuses it moves it to no other month

Owner queues 20261224-0155, -0400 and -0445, **ruled by the reviewer, for owner review.** `seed_deductions.land`, sized first in `docs/sizing/spike_day.py`. Bucket 3 and the partners' own errors (bucket 1) are placed by the same code, so both move.

- **What changed:** the day is drawn by A7.19's weight, then an order by its dollars among those in that day's window that can carry it. Another day only when none can. Before, a refused order drew the day again, so a type leaned to the months where fewer orders are refused.
- **Amounts are on a stream of their own.** Where a deduction lands changes no amount. Against the commit before, single amounts are drawn afresh this once, because they shared the placing's stream; each type's dollars and count a year are the same.
- **January and February over the average month,** 16 made-up worlds, before / after: every type 1.41 to 1.44 / 1.398 to 1.403. `short_ship` 1.42 to 1.54 / 1.398 to 1.414 (standard error 0.004 to 0.009).
- **The 1.39 to 1.43 that seemed left over was the sizing, not the generator:** every world had been given the same 20 draws, so their luck did not average out. On shared draws `short_ship` again reads 1.36 to 1.48.
- **2023, January / February,** every type: retailers 0.14 / 1.53 before, 0.15 / 1.49 after; distributors 0.12 / 1.66 and 0.11 / 1.48. January's orders are 2022's, which are not in the data.
- **A second day** is drawn for no type in 2024 or 2025, and for 2.3% at most in 2023 (`post_audit`). Before, every refusal drew one. The largest share of refusals is `late_otif` at distributors in 2025, 64.5 / 65.8%. No type's dollars move by more than 0.7 points at any account.
- **A known property, not capped, and not from this change: a few orders lose most of their value.** Largest share 98.6 / 98.7% at retailers, 86.2 / 83.7% at distributors. Over half: 12 / 13 of 2,925 retailer orders and 5 / 5 of 1,511 distributor orders in three years, middle ones worth about $3,100 and $5,200. One deduction does it on 41 / 42% and 57 / 59% of them.
- **What those orders carry** is near bucket 3's ordinary mix with more `post_audit`: 25% of the dollars at retailers and 46% at distributors, then `short_ship` 25 and 20%. `pricing_error` is 3 and 1%; its mean here is $264, not the $900 ruling 0400 quoted. Of the 7.7 and 1.9 orders that take a stack, 6.3 and 1.2 hold a type twice. That is the ordinary case, not a mark of a stack: owner queue 20261224-0540 ruled it chance, nothing built. The entry above on one order in four has the count over all orders and the close table's line.
- **Tables that move, every switch off:** `raw.retailer_deductions`, `raw.distributor_deductions`, and what reads them: `raw.retailer_remittances` and `raw.distributor_remittances` (what each payment lost), `raw.retailer_disputes`, `raw.retailer_dispute_evidence`, `raw.distributor_disputes`, `raw.retailer_post_audit_claims`, `raw.placement_costs` (the deduction's id alone), `raw.deduction_type_changes`. In truth, `truth.deduction_errors`. Orders, shipments, chargebacks and small accounts do not move. The deduction, post-audit, placement and truth rows are from a made-up world built before and after; the rest are read in the code.
- **Planted:** the day drawn again fails the event types' gate in both channels and both years over 30 made-up seeds after a bad autumn; drawn once, all eight pass. No gate reads `short_ship` alone. The day drawn again also fails a direct check: in 2024 and 2025 the days are the same whatever orders are refused.
- **The spike gates' first centres are spent** (seeds 3100 to 3163): their worlds drew the day again. The entry above says when they are drawn anew.
- **Do not** add a cap or a floor on an order here. That would be a number no row carries, and the owner's.

### 2026-12-24 — Slice 6a: A6.17 is two kinds planted, one read, one out; its readings are committed before any ledger world

Owner queue 20261224-0150, **ruled by the reviewer, for owner review.** The builder accepts it. **Replaces the entry below on kinds, sizes and the 44.7%.** No generator changed: the plant is built after `LEDGER_ON` has passed once, in its own commit.

- **Planted:** over-shipped lines and wrong price tiers. A repeat is one of the errors the other rows give, so first errors are drawn fewer.
- **Read, not planted:** setup errors. One wrong record is already charged on every load until it is fixed, so a planted repeat would count the fault twice. A6.01 stays 25% of go-lives.
- **Out:** ship notices (no record finer than the partner), late loads, the partners' and carriers' own errors.
- **Definition:** a planted error struck again if another names it, inside 90 days of the day it was found. A setup error did if a later load was charged for it inside those 90 days, its file still wrong.
- **The ruler:** `r7_ledger_check.repeat_share` now divides by the planted kinds only. `charged_again` reads setup errors.
- **What each should read** (`docs/sizing/repeats_in_the_rates.py`, made-up worlds; `tests/fixtures/repeat_expectation.json`):

  | | found, three years | struck again | nothing left to strike |
  |---|---|---|---|
  | over-shipped lines | 172.3 | 26.5% | 41% |
  | - at retailers and distributors | 98.2 | 44.2% | 2% |
  | - at small shops | 74.0 | 3.1% | 93% |
  | wrong tiers | 2.6 | 43.0% | 5% |
  | **both planted** | **174.9** | **26.8%** | 41% |
  | setup errors, read | 8.8 | 50.4% | |

- **Close table: the planted kinds read 26.8%, not 45%.** A small shop seldom takes a size again inside 90 days. The chance of a repeat is 45% wherever there is a line to strike, and it is not raised to make up for the shops.
- **The small shops, said plainly.** The entry below left them out without saying so; its 44.7% is without them. This round's first run had them in and read 26.8%. The builder then left them out, saw 44.2%, and put them back: the ruling says over-shipped lines are in, and a scope cut made after seeing the reading is tuning. Whether the row means them is the owner's, at the close.
- **Setup errors read 50.4% beside 45%, not far.** 40% have their file right by the day they are found. Of the rest, 84% are charged again. If the hidden 30% are the cheapest ones, it reads 62.3%.
- **Paired run,** 1,000 made-up worlds, same first draws before and after. Errors a year do not move: over-shipped lines 48.9 / 70.5 / 99.0, wrong tiers 0.9 / 1.6 / 1.5. **A4.01 does not move:** only wrong tiers are inside it, $202 / $279 / $291 before and $204 / $287 / $294 after, under 0.0001 points of gross.
- **Close table, hold line.** "A6.17's repeats: $30.3K dated by 2024-11-30 before, $30.5K after. Expected change: at most $405 ever out. Hold 2024-11-28 unchanged." **One world is not the average:** in 4 of 30 paired worlds the hold moved to 2024-11-15, because the draw put different errors on earlier days. Test seed 0's own hold when the plant is built, before it is kept. **On the merged ledger (GitHub run 51626794999):** the first hold is 2024-11-28 in 29 of 30 paired worlds and 2024-11-15 in 1.
- **Followed by the same kind within 90 days, % of errors found, before / after:** over-shipped lines 45 / 51 at the same partner, 3 / 28 on the same size. Wrong tiers 18 / 54 and 1 / 44.
- **"Passed once" is** `python tests/seed_runs.py --seeds 1` with `LEDGER_ON` true: seed 0 built once, with every ledger check in the acceptance suite. No 30-seed run is spent before the plant.
- **Do not** set the 45% chance higher, or change the kinds or these readings, after a ledger world is read.

### 2026-12-24 — Slice 6a: A6.17's repeats inside the other rows' rates, sized and not built

Asked for by owner queue 20261223-2358. `docs/sizing/repeats_in_the_rates.py`: registry rates on made-up sales, 400 made-up worlds before and after. Question `20261224-0150-U11-a617-replant-sizes`. **No generator changed.**

- **What was sized:** a found error strikes again at 45% on one of the lines (a ship notice: loads) the partner takes of that size in the next 90 days, and first errors are drawn fewer so that each kind's total a year stays.
- **In:** setup errors, ship notices, over-shipped lines, wrong tiers. Cinderhaven's own stale price-file entries are never found (U9), so they never repeat. **Out:** late loads, miscounts, the partners' own errors and files, carrier damage. Cinderhaven has no record to fix there.
- **Totals and A4.01 do not move:** $52.9K / $54.2K / $58.5K of these kinds inside the pool before, $53.0K / $53.2K / $57.5K after, standard error about $1K. The shares are solved for that.
- **Close table, hold line.** "A6.17's repeats inside the other rows' rates: **none.** $141.1K dated by 2024-11-30 before, $139.9K after, a gap inside its own error. Hold 2024-11-28 unchanged." Read from the spec's ledger in a process of its own: the vendored copy is older and answers 2024-12-13.
- **Followed by the same kind within 90 days, % of errors found, before / after, made-up worlds:**

  | | same partner | same partner and size |
  |---|---|---|
  | setup error | 15 / 53 | 0 / 45 |
  | ship notice | 85 / 91 | no size |
  | over-shipped line | 85 / 90 | 9 / 49 |
  | wrong tier | 16 / 53 | 0 / 46 |

  Ship notices have no size, so a repeat there shows a reader little.
- **`repeat_share` should read 44.7%,** written before any world is read. It is 45% times the 99% of found errors with a line left to strike. Nearly all of the rest are cut by the window's end. The ruler must first be held to the kinds that are in: today it divides by every error found.
- **A side effect:** with setup errors' total held, go-lives that go wrong would read about 22 / 18 / 17%, under A6.01's 25%.
- **Corrected:** `docs/sizing/repeats.py` counted an error found on the day it happened as its own repeat. On the same size, over-shipped lines are followed 9% of the time, not the 22% first printed and quoted in the ruling. Every other kind moved by 2 points or less, all kinds together 90% to 89%, and no dollar moved. It makes the ruling's case stronger.

### 2026-12-24 — Slice 6a: the spike gates' centres are drawn offline and committed before any built world is read

Owner queue 20261223-2358, point 7, **ruled by the reviewer, for owner review.** `tests/spike_expectation.py`, `tests/fixtures/spike_expectation.json`.

- **Spent, and judging nothing since the day is drawn once:** the centres below. See the entry on the spike gates waiting.
- **Each gate's centre** is the mean reading of 64 made-up worlds (seeds 3100 to 3163, bucket 3 drawn 30 times in each), with its standard error:

  | | retailer 2024 | retailer 2025 | distributor 2024 | distributor 2025 |
  |---|---|---|---|---|
  | every type | 1.433 (0.004) | 1.393 (0.004) | 1.424 (0.008) | 1.405 (0.007) |
  | the event types | 1.441 (0.006) | 1.391 (0.005) | 1.430 (0.011) | 1.407 (0.009) |

- **The width is 17(a)'s**, from the seeds' own scatter and the centre's error, in a family of eight (`bucket3_alone`). About 0.03 to 0.04 for retailers and 0.06 to 0.08 for distributors at 30 seeds, on made-up worlds. A right world fails one of the eight about 5 times in 100. They widen no other gate.
- **The rule for `short_ship`, set before the model was read:** it goes in if the choice of made-up sales, flat or following the season, moves no centre by more than the width. The most it moved one was 0.011.
- **What the centres cannot see:** the built world's own sales. Which sizes run out, and when, differ there, and no standard error covers it. If a gate fails, that is the first thing to look at.
- **Do not** draw the fixture again, or change a seed count in it, after one of these gates has read a built world.
- **Planted:** a mean 5% past the width fails at every gate, either side, and one 5% inside it passes. Also a flat channel year, the event types flat, `short_ship` flat, and half of A7.19's rise.
- **Found, not changed:** `bucket_rows` draws the day again when it refuses an order. So a type's calendar leans to the months where fewer orders are refused. On made-up worlds `short_ship` alone reads 1.36 to 1.48 on average, and one world's strays from that by 0.12 (retailer 2024) to 0.34 (distributor 2025). Drawing the day once and only the order again gives 1.39 to 1.43, straying 0.03 to 0.04. It moves both deduction tables' rows and no pool dollars. Question 20261224-0155-U11-spike-day. **Changed since: the entry above.**

### 2026-12-24 — Slice 6a: no repeat is planted in U11's world yet, and none is named (A6.17)

Owner queue 20261223-2358, **ruled by the reviewer, for owner review.** The builder accepts it and drops its own recommendation below: a label picked by a draw has no cause behind it, and the check that reads it could not fail.

- **`recurrence_of` stays empty.** No existing error is called a repeat, and none is added on top of the other rows' rates.
- **A6.17 stays U11's debt** (`OWED_BY_U11`): `repeat_share` reads 0 against 45%. `LEDGER_ON` does not wait for it.
- **The true reading:** a repeat is a later error made because the first was found and not fixed at source, at the same partner and the same size where the kind has one, with the first errors drawn fewer. It is sized offline before it is built.
- **The cost clause:** a repeat takes the first error's control and its `cost_if_caught` ratio, never zero, and keeps its own dollars. A reading, for the close table.
- **Do not** write `recurrence_of` by a draw over errors that are already there.

### 2026-12-24 — Slice 6a: A6.17's repeats are sized and not built

- **The row does not settle how.** It gives 45% within 90 days. It does not say whether a repeat is one more error or one of those the other rows already give, nor what makes two errors the same one. Question `20261223-2358-U11-a617-repeats`, with the owner queue.
- **Sizes** (`docs/sizing/repeats.py`, registry rates and made-up worlds): added on top, about 720 repeats on 2,360 errors, $36K / $95K / $138K, about $122K of it by 2024-11-30. That moves A4.01 and the supplier hold. Named among the errors already there, it moves nothing.
- ~~**Recommended:** name them.~~ Refused, above. About 90% of the errors found are already followed within 90 days by another of the same kind at the same partner.
- No switch was added: nothing is built to switch. It stays on `OWED_BY_U11`.

### 2026-12-24 — Slice 6a: staging carries the price on the retailer's own PO

- **`stg_retailer_order_lines.po_unit_price`** is raw's column, with a not-null test. It was owed since 2026-12-23. dbt has not been run on it.
- **One mart should read it: `fct_retailer_shipment_lines`**, beside `unit_price`. Where a retailer took a price deduction, it is the units times the difference, over the order's lines. **No mart is changed.** `fct_retailer_deductions` reaches those lines by `order_id`.
- **Never `int_invoiced_lines`,** nor what is built on it: an invoiced dollar is read at `unit_price`. A test says so.

### 2026-12-24 — Slice 6a: the January and February spike is read on bucket 3 alone, across the seeds

Owed under owner queue 20261223-2015. It is judged as `judge_truth_side` judges, under the login that already reads truth. The reader login gets nothing.

- **Eight gates**, a channel and a year each: `bucket3_alone_spike` on every type of bucket 3, and `bucket3_alone_spike_event_types` on the types the public gates must leave out. The partners' own errors and the plant's short-pays are taken out first (`bucket3.structural_rows`).
- **`short_ship` is read** (2026-12-24, queue 20261223-2358, point 7). Bucket 3 puts none on an order with a line shipped short, so the order tells its rows from the plant's. `tests/test_assessment.py` holds the split to the seeders' own rows, every one, both channels, and two planted breaks fail it.
- **The centre and the width** are the entry above. The 10% either side of 1.4 first written here is gone from these gates.
- **Planted:** one flat channel year (its own two gates fail, no other), the dropped types flat (the public gates' rows do not change), and half of A7.19's rise.

### 2026-12-23 — Slice 6a: the setup errors' 30-seed bar is wired, and the truth job builds the wholesale steps

- **The gate** is `setup_errors_on_the_worst_kept_sizes` (`tests/setup_error_share.py`): the bar written on 2026-12-23 below, 60% give or take 10 points, unchanged. It follows `judge_truth_side`: two counts a seed go to the truth-side store, and one pass or fail leaves.
- **Pooled, as written:** every seed's errors together, not the mean of the seeds' shares. A gate can now say `pooled`. A run with no error, or a seed not read, fails.
- **At six seeds** a right world fails it about 3 times in 100, on counting alone. At 30 it is under once in 10,000.
- **GitHub's truth job** built the store sales alone, so no gate there could read an order. It now runs `seed_all.py`'s steps down to `seed_item_setup` (`ci_seeds.TRUTH_STEPS`; a test holds them to `seed_all.py`), without dbt or costing. `judge` also holds both deduction tables' hashes to the lanes'.
  The job took 14 minutes for 30 seeds on 2026-12-23 and its limit is 120. **Not measured:** how much longer it takes now, and its memory with three of these builds at once. Read both on the next six-seed run.
- **Planted:** a flat 25% rate, every error on the worst-kept sizes, no error at all, and shares averaged by seed. Each fails.

### 2026-12-24 — Slice 9: a promotion may run over the year's end

Owner queue 20261224-0705-U11-calendar-year-end, **ruled by the reviewer, for owner review.** `seed_promo_calendar.starts` and `lay_out`. No switch: a switch would keep a calendar known to be wrong.

- **The rule:** a place's year is laid on a circle and turned by a week drawn evenly, so every week is as likely to be promoted as any other. An event can open late in the year and end in the next. It belongs to the year it
  opens in. The next year's events of that size start after it ends. No weight, and no new number: A7.18 names no month and does not say an event ends by 31 December.
- **Refused:** keeping the old rule and saying so, and weighting the positions.
- **Kroger and Whole Foods are as they were:** their events open with the ad cycle and the month.
- **What is left, and is said:** the window's first January has no year before it, so no event runs into it and it may read short. No row gives a 2022 count. About 14 promoted size-weeks a calendar, on made-up run seeds, fall after the window and are never sold.
- **What moves with every switch off, read off the code:**
  - `raw.promotions`: dates, and `promo_id`, which numbers the events by day. Counts, types, depths and funding by account and year do not move. An event can now end after the window's last day.
  - Its two dbt copies, `stg_promotions` and `fct_promotions`.
  - The canon's `window.promotions`, a pair of dates and a count. The count does not move.
  - **Nothing with dollars.** `promo_cost` is empty until the claims are on, so `int_shelf_space_cost_by_sku`, `int_loaded_contribution_by_sku`, `mart_channel_contribution` and `trade.promotional_spend.*` add up the same nothing.
  - Nothing in truth: `truth.promo_marks` and `truth.promo_events` are empty until their switches. `raw.distributor_mcb_windows` is another draw.
  - Every other reader of `raw.promotions` is behind `RESPONSE_ON` or `CLAIMS_ON`, or is a test. A seed 0 build must confirm the list.
- **Planted:** the old rule, which leaves the two ends short; a year that forgets the last one's tail, which the length check finds.
- **It merges only after the registered runs,** seeds 2600 to 2719 and 2720 to 2749. If either says stop, it comes back as a question.
- **To make again:** `tests/fixtures/world_hashes_u11.json` (`raw.promotions`) and `tests/fixtures/season_everyday.json`, whose replays ran on the calendar before this.

### 2026-12-24 — A7.19 describes everyday sales (owner)

- **The owner's answer:** A7.19 describes everyday sales, before our own promotions. The row is no longer provisional on this. The entry below said it was.
- **The season as scanned is a second figure, with its own name,** for the close. It is recorded and never judged. No output prints one beside the other without both names.
- **When a category is promoted is in no row.** The anchors and the sourcing notes were searched: A7.18 gives counts and lengths, A3.10 depths, A7.16 shares. Only Kroger's cycle and Whole Foods' month are timing. So it is an
  unregistered choice, left to chance as built. `docs/sizing/promo_timing.py` prices it beside two others. None is built, and no option is recommended before it has run.

### 2026-12-24 — Slice 9: A7.19 is read on everyday sales, and the promotions come out by raw and the row's text

Owner queue 20261224-0145-U11-season-and-promotions, **ruled by the reviewer, for owner review.** `RESPONSE_ON` is still off. The queries have not run on a database.

- **A7.19 is provisional:** its index, its lifts and both bands are of everyday sales, what a week sells before Cinderhaven's own promotions move it. The owner's word comes before `RESPONSE_ON`, the signature at the close.
- **The route is the check's own** (`tests/everyday_sales.py`). A store-week sold under the year's everyday price shows who ran an event and how deep. The lift, the dip and what the sisters lose come from A7.17's text. No seeder function, no keyed draw.
- **How an event was shown** is in no raw column. It is taken at A7.16's incidence, and its spread widens the month by a standard error from the counts and the rates. So this check does not test it; `tests/test_promo_response.py` does. The fallback the ruling allowed, the keyed draws for display, was not needed.
- **It fits.** On 30 spent seeds it was not built on (1000 to 1029), no honest seed is red and all 48 cross-seed gates pass. The 3% did not move.
- **Corrected once, on an honest seed that was red** (1734): a small size beside a dominant one on promotion was divided by too little. The average is now over the ways an event can be shown, floored one by one, as the row implies. The 30 seeds above were read after that.
- **A second check reads the response itself,** `test_promotions_lift_and_dip_sales_as_the_row_says`: the lift and the dip, off raw. The month check cannot see them once they are out.
- **One plant in the ruling's table cannot fail where it asks.** A 2% month at one seed is inside the season check's 3% width, with promotions or without. Its cross-seed gate finds it. At one seed the plant is 5%.
- **Recorded with no pass mark:** each seed's months as scanned, and gifting's Q4 over Q1.
- Every fault and the check that fails it: the plan, section 12.

### 2026-12-24 — Slice 9: the promo calendar has a season of its own, at the year's end

Registered on main before it ran (platform PR 88). Run once, seeds 1750 to 1869, at 755bbf8, in a clean checkout. The whole table is in the plan, section 13. **Nothing in the calendar is changed.**

- **A season, in both readings.** December, the four categories together: promoted weeks 14.3% under the year's mean, 11.2 standard errors. Its expected sales: 1.8% under, 8.0 standard errors.
- **January is part of it.** Promoted weeks are 9 to 22% under in all four categories, each past 3.5 standard errors. Condiments' expected sales are 4.0% under. February and March carry some of what the ends lose: up to 10% over.
- **Gifting's March is chance:** 1.7 and 1.0 standard errors against a limit of 2.
- **The seeds are spent.** No row registers a season for promotions, so the cause is sized and brought as a question before `RESPONSE_ON`.

### 2026-12-24 — Slice 9: does the promo calendar have months of its own? The method, written before the run

Owner queue 20261224-0145-U11-season-and-promotions, point 4, **ruled by the reviewer, for owner review.** `docs/sizing/promo_months.py`. Written before any new seed was drawn; the result is the entry above.

- **Seeds 1750 to 1869,** 120 of them, once, after their registration is on main. Offline sets start at 1870 from then on.
- **Two readings a seed.** The 48 expected tilts `promo_season.py` gives. And from the calendar alone, the share of a category's store-weeks on shelf that are on promotion, each month's over its year's. No sales are in the second, so it is the stronger. Launches, exits and Costco are out of both, as in the season check.
- **A year counts in the second reading** if the category is on a promoted chain's shelf every week of it and is promoted at all. At seed 8, gifting misses a year that way. A seed with no such year is left out of that category's months. In the first reading it stays, with a tilt of nil.
- **Limits, set by the reviewer.** Gifting March up, and December down over the four categories together, are each a season past 2 standard errors. Any other category-month is one past 3.5, either way. The two readings are judged alike.
- **What a chance calendar does:** each named test reads a season about once in 44 runs by luck, and there are four of them. The 48 together do so about once in 45 a reading.
- **Nothing is computed again after the run.** If it finds a season, the cause is found and sized before anything is changed. Either way it is settled before `RESPONSE_ON`.
- **Session, for review:** the ruling counts the rest as 46. The script judges all 48 at 3.5, so December's four are also read one by one, and gifting March is read downwards as well.
- **Planted:** a calendar that favours March (`--plant`: each place's year laid out twice, the one with more weeks in March kept) must be found.

### 2026-12-24 — Slice 9: the window's last day takes no excess, and three corrections

Owner queue 20261224-0145-U11-over-settlement-as-built, **ruled by the reviewer, for owner review.** `OVERSETTLE_ON` is still off.

- **A payment dated the window's last day takes no excess.** Its turn has not come. The seeder and the check (`tests/trade_share.py`) each apply it, the check from raw alone. The check also reads the share taken late and the longest lag.
- **Correction, the sizes.** Expected $416,492 / $626,759 / $732,056 against the signed $508,363 / $637,935 / $740,076. Never taken: about $153K. 2023's gap stays named: no 2022 orders. The entry below said 2025 came $27K over because of last-day payments. It does not: the window ends on 2026-01-02, and the sizing had 2025-12-31.
- **2026-12-24, later the same day:** the sizes here are on the old payment days, and the last-day rule and the last-day dating are gone (PR 92; the entry above on U10's days to pay).
- **Named, not fixed here: the last-day dating.** `seed_retailer.py` and `seed_distributor.py` date a payment due after the window on 2026-01-02. Expected from registry rates: about $2.65M gross, $2.24M less the card, before deductions, nearly all of December 2025's orders.
  - **No dated canon key holds it.** Every period ends 2025-12-31, so `revenue.net_collected_*` and `trade.allowance_taken_retailer.*` leave it out, as they should.
  - **What does:** `workingcapital.dso_days.*`, for every period with 2025 in it. A retailer's December reads about 9 days short, so cy2025 reads about 0.7 days short. The `window.*` lines print the date. The payment facts and marts with no date filter hold the rows.
  - No first-order row reads them. U12 rules on it.
- **`trade.structural_allowance.*` is labelled "accrued, by PO date".** Dollars old against new are in the plan, section 9.
- **Correction, A7.16's share.** The 2026-12-23 entry's 36 / 37 / 36% counted phantom events. They never sold. Without them it is about 35 / 36 / 35% over the same 12 run seeds. `expected_red.json` says so now.

### 2026-12-24 — Slice 9: the lift's 30 seeds are spent, and an event's cost is checked by the claims' switch

- **Seeds 1720 to 1749 ran once,** as registered, at 891c0af. Net of what the orders bring in, the first hold is earlier than 2024-11-28 on 12 seeds, on it on 2 and later on 16: 2024-10-31 to 2024-12-15. Goods alone: 21, 6 and 3. Every seed's date is in the plan, section 2, for the close table. Nothing was changed because of it, and `RESPONSE_ON` stays off until the owner has seen it. Offline sets go from 1750 upward.
- **`promo_cost`:** the calendar's check follows `CLAIMS_ON`. Off, every cost is empty. On, every event carries its own `event_cost`, to the cent, a phantom's included. The check uses the seeder's own `event_cost` and its own reading of what each account paid. It proves the cost was stored on the right event, not that the rate is right; `tests/test_trade_claims.py` holds the rates. It prints no dollar.
- **The season check is not changed.** With the response on it fails a right world, and A7.19 does not say whether its months have promotions in them. Question `20261224-0145-U11-season-and-promotions`.

### 2026-12-24 — Slice 9: A4.15's over-settlement, the order keeps the card and the payment takes more

Owner queue 20261223-2140, **ruled by the reviewer, for owner review.** Written before any world is built with it. `generation/seed_over_settlement.py`, behind `OVERSETTLE_ON`, off. dbt and the database have not been run on it.

- **Accrued, always written:** `trade_allowance`, the last column of `raw.retailer_orders` and `raw.distributor_orders`: A11.29's card on what the order invoiced, "accrued, not taken". A month's orders add up to the card on that month's payment, to the cent. So these two tables hash differently with every switch off, and no other table does.
- **Correction:** ruling 20261223-2024 said the order "already carries the accrual". Only a small account's order did. The reviewer corrected it in 2140.
- **Taken, behind the switch:** one even draw in A4.15's 8 to 15% an account and order month, on what the month accrued, on stream 1206. It raises the payment's `trade_allowance` and lowers its net by the same cents. Nothing in raw names it. No 11.5% is typed.
- **When (session, for owner review):** once, whole, on the account's first payment at least 30 days after the month's own payment. The ruling says 30 to 60 days. Accounts pay once a month, on a day that moves, so for about 14% of account-months no payment falls inside the 30 days between. The next payment takes those. No payment is moved or added to fit. A payment too small to carry the top of the band is passed over.
- **Small accounts, the plain reading (session):** they pay order by order, so a month's own payment is the last of its orders' that owe trade. A month with one still unpaid at the window's end is never taken.
- **What reads what:** A4.14's 14% and A11.29's exact card read the orders. The payments have their own check, 8 to 15% of what each month accrued. `tests/trade_share.py` works out which payment owes which month from raw alone, and prints the built rate beside 11.5%, the late months, and the months never taken in dollars.
- **A claim's room** is what the payment's orders accrued, never the excess. On a floored payment it stays the smaller amount really taken. `check_the_card` runs before the excess is added.
- **Canon and marts:** `trade.structural_allowance.*` stays the card and now reads the orders, by PO date and no longer by the day paid. So it moves with the switch off too: each December's trade is in its own year. New: `trade.allowance_taken_retailer.*`, which is the old key's own reading. In both reconciliation marts `total_trade_allowance` is the card, `total_trade_taken` is new, and the gap reads what was taken. Profit and cash figures read what was taken.
- **Not an error:** the excess is in no truth table and no sum of `financial_impact`.
- **Hold line: "inside A9.02, adds nothing".**
- **Close table:** 2023 is built about $88K under the signed figure, because the world has no 2022 orders (a named gap, not typed in). 2025 is built about $27K over it: both seeders date a payment due after the window on its last day, so December 31 takes about $33K that belongs to 2026. About $114K is never taken. In words: nobody at Cinderhaven questions the excess, $0.4M to $0.8M a year. Every moved key, old against new: `docs/sizing/promo_slice9_plan.md`, section 9.
- **Do not** edit A4.15, A9.02 or the spec's ledger, add the excess to a deduction, or add what was accrued to what was taken.

### 2026-12-24 — Slice 9: every claim is a row, placed by one rule that never reads right or wrong

Owner queue 20261223-2316, **ruled by the reviewer, for owner review.** Written before any world is built with it.

- **Placing:** in the order of the claims' days, each on its account's first payment from its day on that has room for it, else the next. None before the ledger or the account ends: no row, and it is counted by kind in the close table, from rates. The rule never reads whether a claim is right. `check_the_card` stays as it was, as a check that can fail.
- **One row a claim.** A wrong rate is one whole row at the wrong rate. A double-funded event is two rows. A claim that never should have been made and is at the wrong rate too is one row and two errors in truth, whose dollars add up to the row (`seed_trade_claims.parts`).
- **Sized** (`docs/sizing/promo_slice9_plan.md`, section 5): 8 to 25 claims a world wait, about 25 days in the middle. A4.07's blend stays at 17.6%.
- **To bring:** a few claims fail to place with payments left. Most are on the ledger's last payments, all full. One, on run seed 1, is larger than any payment its account has left. The rule leaves both unwritten.
- **Corrected:** ruling 20261223-2245 gave the net hold line's cost as "catalogue x index x tariff". The basis built is the right one: A3.30's cost at A3.01's prices, times A9.16 and A9.17, as the ledger costs a unit.
- **Close table, the lift's hold line:** all six seeds and both lines, earliest hold first, with the count. Seed 0 and the earliest are carried forward, never a mean. A 30-seed run of the net line follows, its seeds listed here first. No line is a pass mark.
- **Close table, A4.02:** seed 0's private reading and the split expected from rates, each labelled: "one world, plus expectation". No login changes.
- **Built, switched off.** `placed` and `claims` in `generation/seed_trade_claims.py`. Its room is the allowance the payment will carry, so the remittances are worked out before the claims are placed, on the same stream as before.
- **`disputed_amount`** is on both dispute tables, always filled: the whole deduction, or a trade claim's wrong part. A right claim never reaches the clerk. The per-tier gate, the blend gate, the canon and the marts read it. So both dispute tables hash differently with every switch off.
- **`truth.deduction_errors`** is keyed by deduction and error type. The ledger costs each error at its own part.
- **Canon:** every deduction total, count and rate leaves claims out, and `deductions.promo_billback.*` gives way to `trade.claims_inside_allowance_*`. Old and new meanings: the plan, section 7. Consumers: section 8, U12's.
- **Do not** place a claim by what is wrong with it, soften `check_the_card`, or add claim rows to the trade allowance.

### 2026-12-23 — Slice 9: A4.02 is read on a world, privately; the old billbacks' retirement; three models that counted a claim twice

- **A4.02's three buckets** (owner queue 20261223-2245, point 2, **ruled by the reviewer, for owner review**): `tests/a402_split.py` reads them by year, both carriers, claims in. No pass mark, because the row prints no tolerance. On the owed list: U11's close.
- **It stays private.** Whose error is behind a deduction is truth. The shares go to the truth-side store under `output/` on this PC, which git ignores. Nothing prints them, no gate or run record carries them, and a GitHub lane does not read them. So only this PC's seed 0 has a built split today. The close's 30 seeds need a private way out of GitHub, or another ruling.
- **How a deduction is sorted:** the partner's own error in truth is the partner's. Any other named error, a fine, and a short-ship deduction on an order that really shipped short are Cinderhaven's. The rest is structural.
- **The old random billbacks' retirement** (point 4) is a correction to the built world, about $88K / $111K / $129K a year. Hold line: "none: the spec's ledger never had them". Never set against a cost.
- **Corrected:** `fct_retailer_payments`, `fct_distributor_payments` and `int_loaded_contribution_by_sku` also add up deductions, and the entry below left them out. With `trade_claims_on` they leave trade claims out too. dbt has not been run on it.
- **Every claim as a row** (point 3) is sized and **not built**: on every run seed some payments' claims come to more than their card. `docs/sizing/promo_slice9_plan.md`, section 5. It waits for a ruling.

### 2026-12-23 — Slice 9: the promo lift's hold line is worked out net (ruled by the reviewer, for owner review)

- **Decided:** the lift moves whole orders between months, so its hold line reads both sides of them. Owner queue 20261223-2245, point 1. Written and committed before its first run; nothing below changes after it.
- **Which orders:** every order the lift moves, earlier or later, over the whole ledger, on run seeds 0 to 5. The direct chains', and UNFI's for its leg of Whole Foods (A7.30). The goods-only line first printed left UNFI out, and is run again with it.
- **Goods out:** units at the ledger's cost: A3.30's cost of the size at A3.01's 2025 prices, times A9.16's index and (1 + A9.17's tariff) for the order's year, as `pnl()` costs a unit. Not the catalogue's `cogs_per_unit`, which is A3.29's manufactured standard at 2023's level: the ledger does not cost on it, and it is lower. Paid on the order day, less A9.12's days for that year, plus A9.11's 32.
- **Cash in:** invoiced dollars less the account's card (A11.29) and A4.01's rate for the year, on the order day plus the account's days to pay (A9.11).
- **Left out:** a larger borrowing base from the earlier receivables.
- **At the edges:** what is paid before the ledger opens is paid on its first day. What falls after its last day is printed, not used.
- **Printed for each seed:** the first hold, and the largest net shortfall with its date, wherever it falls.
- **No hold line is a pass mark.** The goods-only line stays beside it as "goods only, receipts left out". The net method is for items that only move timing, never for a cost.

### 2026-12-23 — Slice 9: the marts take trade from the card; the 14% is named lines and a shortfall

Owner, 2026-12-23: "The rest of the 14% trade is not "unexplained": bring it at the close as named lines (everyday allowances, ad and display fees, slotting, distributor programs), each tied to a registered row or sized against the signed A11.29 rates by retailer. Nothing typed to fill the gap. If the rows cannot carry it, show the shortfall." And on the 9%: "bring it in the close table with the owners' note at each value."

- **Marts, behind the dbt variable `trade_claims_on`** (false; a test holds it equal to `CLAIMS_ON`): `mart_channel_contribution` reads both wholesale channels' trade off the remittances and leaves trade claims out of deductions. Both reconciliation marts leave them out too. Counted beside the card, a claim is counted twice. With the variable false the compiled SQL is today's. dbt has not been run on it.
- **The bridge** is `seed_trade_claims.bridge`: named lines, each with its row, then `shortfall`. Slotting and free-fill (A4.16, A4.17) are beside the 14%, not in it, by A4.14's own words.
- **Expected, by registry rates:** the lines carry about 59 / 60 / 57% of the card. The shortfall is $1.88M / $2.26M / $2.80M. Only Kroger's rests on a signed rate. By account: `docs/sizing/promo_slice9_plan.md`, section 4.
- **`trade.promotional_spend` and `trade.structural_allowance` overlap** once events have costs. Never add them.
- **Owed before the claims' switch:** the bridge read off a built world.

### 2026-12-23 — Slice 9: what a promotion costs, and the wrong trade claims, built, switched off

Owner, 2026-12-23, on what a promotion costs: "A, about $0.76 of the $1.30, the registered allowance rates. A billback is a percentage of wholesale, and the chain carries the rest of the shelf cut. Trade stays 14%." The rest: owner queue 20261223-2020, 2021 and 2022, **ruled by the reviewer, for owner review.** `generation/seed_trade_claims.py`, behind `CLAIMS_ON`. Tested offline. **The seeders' own calls to it have not been run with the switch on.**

- **Cost.** `event_cost` is the one place a rate meets an event: A4.13's middle rates on what the account paid for the units on deal. An MCB window uses its own rate, which raw prints. `raw.promotions.promo_cost` holds each event's own cost.
- **Claims.** One a wrong event, worth its own billback or MCB (A4.18), and A4.33's wrong-rate claims. MCB claims fall on distributors only. Type `promo_billback`. No raw column says a claim is wrong; `truth.deduction_errors` does. The evidence is the five factors.
- **Inside the card.** The remittance's allowance, residual and net are worked out without the claims and do not move by a cent. A payment whose claims come to more than its allowance stops the build.
- **The old random billbacks** stop when the claims start. They sat on top of the card.
- **Monthly for every distributor** (A4.30). **Owed source:** KeHE's cycle. SPS Commerce's page (updated 2026-05-15) says two weeks. KeHE's own document is not read; it is behind a supplier login.
- **This session's readings, for owner review:**
  1. No row gives a retailer's claim lag. The claim comes off the first payment received on or after the event's last day.
  2. Scan-down is in an event's cost and in no claim: it settles on units scanned.
  3. A claim that no payment by 2025-12-31 could carry is not written.
- **A4.31's dollars** are on the expected-red list: $109K / $141K / $152K expected, against $231K / $289K / $332K on the 9% flow. No rate, base or second claim closes it.
- **Do not** put a claim on top of the card, edit A4.31, or re-centre the blend gate.

### 2026-12-23 — Slice 9: what a promotion does to store sales, built, switched off

Owner queue 20261223-2023 and 2022, **ruled by the reviewer, for owner review.** `generation/seed_promo_response.py`, behind `RESPONSE_ON`. Tests and replays offline. No database has been built from it, and with the switch off the scan rows are byte for byte today's.

- **`dollars_sold` holds what was paid.** A1.04 stays store sales at everyday shelf prices (owner, 2026-12-23, spec DECISIONS#u10-a104-name).
- **Ruler change, written before any run uses it:** `a104_scan_revenue` is units at the everyday shelf, no longer `dollars_sold`. A second key, `scan_dollars_paid`, is what was paid. `bridge_problems` closes one to the other to the cent, by store, size and week. While nothing is promoted the two are equal.
- **A7.16's share** has a test and sits on the expected-red list at 36 / 37 / 36% against 25% and 32% (registry rates, 12 run seeds). It closes on the row with no tuning, or the owner restates it.
- **A phantom promotion** shows no promoted price and no lift in raw at any store. Only truth has the mark. Its cost is what it would have cost had it run.
- **Four readings, this session's, for owner review:**
  1. A store that does not run the event sells at the everyday price with no lift. That takes about 8 points off the share on promotion.
  2. The dip is 15% of the last promoted week's lift, over two weeks: the smallest reading of "the promotion-week lift".
  3. The 20% a size takes from the chain's own other sizes comes off each by what it sells.
  4. A4.18's 60-95% is one even draw an event. The built mean prints beside 77.5%.
- **No page prints the two store-sales figures without both names:** `tests/scan_revenue_names.py`, in the fast tier. The spec's sweep and the consumers' canon gate need the same check. The paid row's text is drafted in `docs/sizing/store_sales_paid_row.md`.
- **Do not** turn it on before U10's merge, its own hold line and the 30-seed readings ruling 2023 lists. No hold line is a pass mark. Its two hold lines are in `docs/sizing/promo_slice9_plan.md`, section 2.

### 2026-12-23 — Every deserved deduction is fought on weak evidence (U11 slice 7)

**Owner, 2026-12-23** (owner queue 20261223-2000): "Deserved deductions: option 1, weak evidence on every one, including the types where no paper matters. It is what I answered on December 20, and A4.08 has Cinderhaven winning nothing on deductions it deserved beyond the 15% it settles."

- **Decision.** A valid deduction with no claim factor is now weak, like every other valid one: `other`, the old promo billbacks, and a distributor's miscounts, overage and labels. One clause in `seed_disputes.plan`. The first build left these their papers' tier. That reading is refused.
- **A partner's own mistake is as it was.** With no claim factor it keeps its papers' tier.
- **Close table, A4.07** (ruling 20261223-2022, from registry rates, `promo_claims.py` on slice 9's branch: one claim a wrong promotion, at that promotion's own cost). Final after slice 9, one figure to sign at the close:

| | The owner was told | Expected |
|---|---|---|
| Valid deductions recover | 12% (11.7) | 11.7% |
| Invalid deductions recover | about 36% | 35.6% |
| The partners' own errors, share of disputed dollars | 20% | about 25% |
| Blend | about 17% (16.6) | 17.6% |

- **Until slice 9 a world reads lower:** about 14% blended (`docs/sizing/dispute_validity.py`), because the old promo billbacks are valid and the invalid trade claims are not written yet.
- **Close table, this slice's hold line stays "none", with a new reason.** The build no longer recovers at least what the rows assume. Before slice 9 it recovers less:

| Recovered on disputes, from rates | 2023 | 2024 | In hand by 2024-11-30 |
|---|---|---|---|
| A4.08's current recovery on A4.01's pool, signed | $77K | $93K | $151K to $152K |
| This build, on what is built so far | $66K | $80K | $129K |
| The same with the old promo billbacks | $72K | $88K | $142K |
| With slice 9's claims (ruling 2022) | $98K | $128K | not sized |

  The hold is computed on A4.08's rate, not on built disputes, and it did not move at any recovery from nothing to twice the signed rate (ruling 2022). Hold 2024-11-28 unchanged. The signed years are timed as this build's disputes are, so their figure in hand differs by a line.
- **What moves:** `raw.retailer_disputes` and `raw.distributor_disputes`, in the tier, outcome, dollars, closing day and hours. **Not `raw.retailer_dispute_evidence`:** the papers on file never followed the tier, and every dispute takes the same number of draws. Who is disputed, when and
  how does not move.
- **Do not** give a deserved deduction any other tier, whatever its type, or re-centre the blend gate before the row is restated and signed.

### 2026-12-23 — Slices 6a and 7 on seed 0: the baseline is re-recorded

One build by `tests/seed_runs.py --seeds 1` at 1297801, every switch off. Every acceptance test came out as expected, and 134 database tests passed. The run's one complaint was the 16 tables below.

- **Added:** `raw.deduction_type_changes` (slice 7, A11.11).
- **Orders and receipts:** `raw.retailer_orders`, `raw.retailer_order_lines` (the PO's own price, wrong tiers), `raw.retailer_pack_records`, `raw.retailer_receipt_lines` (damage, miscounts).
- **Charges:** `raw.retailer_deductions`, `raw.distributor_deductions`, `raw.retailer_chargebacks`, `raw.distributor_chargebacks`. They follow real events, partners' own mistakes and the structural rows that keep off both.
- **What is drawn on those or carries their ids:** both remittance tables, `raw.placement_costs`, `raw.retailer_post_audit_claims`.
- **Disputes (slice 7):** `raw.retailer_disputes`, `raw.retailer_dispute_evidence`, `raw.distributor_disputes`.
- **Costing did not move.**
- **A4.01's entry on the expected-red list now quotes the expected figures from rates,** 3.37 / 4.07 / 4.62%, and not seed 0's. The structural dollars are fixed, so a drawn total would give away the drawn errors' dollars.
- **Moved again** with the owner's answer to owner queue 20261223-2000, weak on all: `raw.retailer_disputes` and `raw.distributor_disputes` only. Built at 5be6f36: those two and no other, every acceptance test as expected; re-recorded.

### 2026-12-23 — No structural deduction beside a real event of its type (U11 slice 6a)

Owner queue 20261223-2015, **ruled by the reviewer, for owner review.** No STOP. Built and tested offline. No database has been built from it.

- **One rule.** Bucket 3 and the partners' own errors keep off every (order, type) where that really happened, charged or not. `seed_assessment.happened` computes the set once a channel, from what the streams drew: short lines, late loads,
  failed notices, damage and refused goods, miscounts, over-shipped lines, wrong tiers, the retailer's stale file. Both draws are given that one set. A6.22's chance of a charge is then the only one an event has.
- **It replaces three hand lists that disagreed:** `seed_deductions.EVENT_TYPES` and `tests/bucket3.EVENT_TYPES` are gone. `event_types()` reads the types off the writers' own maps (`TYPE`, `DEDUCTED_AS`).
- **The ruling's suspicion was right:** a bucket-3 damage or pricing row could land on a PO whose damage or overbill WAS charged. Confirmed on made-up sales before the change.
- **How many, from rates** (`docs/sizing/structural_beside_events.py`): about 57 of the 484 uncharged events shared a PO with a bucket-3 row of their type (38 miscounts, 13 notices, 7 late loads), and about 14 of the 36 charged damages and
  overbills. The first count, about 60, took in lines the plant never shipped.
- **No dollar moves.** On made-up sales every year's dollars and count by type are the same to the cent, for both buckets and both channels. What moves is the order, day and size of single rows. **Tables:** `raw.retailer_deductions`,
  `raw.distributor_deductions` and `truth.deduction_errors`, and by the deduction ids `raw.placement_costs` and `raw.retailer_post_audit_claims`. The disputes are drawn on the deductions afterwards, so they move too. The baseline is to be
  re-recorded once.
- **Enough orders are left.** Each draw is by channel, and every type found an order for every row. The tightest is a distributor's short or late claim, where the thinnest month keeps a handful of orders. An account can have a month with none
  free for a type; it had before, and no row is owed to an account's month.
- **The calendar.** A refused order draws its day again, so a type leans toward the months with fewer real events. The whole spike still passes on made-up sales. The largest lean is the retailers' pricing rows in 2024, a small type.
- **A charge the set does not name stops the seeder.** A new event writer cannot be left out in silence.
- **Not in the set:** a line Cinderhaven's own old file priced. It is under the PO's price, so nobody deducts for it.
- **The seed runs' spike gate** drops the same types, because of what writes them: raw mixes rows on an event's own day with rows on A7.19's calendar, and the gate's login cannot tell which is which. Centre and tolerance did not move. `overage`
  leaves by the same rule once its fee is on. `label_pallet_asn` leaves too. **Was the gate red before the drop? Not known:** it is judged on the mean of a multi-seed run, and I found no such run with these rows in the world. What it reads now is bucket
  3 **with** the partners' own errors on spoilage, post-audit, overage and `other`.
- ~~**Owed, U11** (`OWED_BY_U11`): the spike across seeds on bucket 3 alone, and on the dropped types, as a truth-side check in the 30-seed run. Seed 0's acceptance test does both.~~ Built 2026-12-24, above.
- **Do not** let the seed runs' reader login read truth to close that: it changes a login's privileges. **Do not** type a list of event types anywhere.

### 2026-12-23 — A wrong price tier sits on top of the revenue ladder (U11 slice 6a)

Owner queue 20261223-1930, **ruled by the reviewer, for owner review.** **PROVISIONAL: changed check on A1.01, A5.38 and A9.11, for the owner's signature at U11's close.** Tests only: no generator and no built row moved.

- **Two names.** "Gross invoiced" is what raw holds, overbills included. It stays A1.03's figure and the denominator of A4.01 and A4.14. "Gross at the right price" is the ladder's.
- **The identity, both signs, to the cent by account and year:** gross invoiced = gross at the right price + the sum over wrong-tier lines of (keyed - right) x units. The four exact checks (gross by account, A5.38's table, 2023's band
  top, DSO on the built mix) hold on gross at the right price, each at the tolerance it had. Both sides are read at the order's units, as those four always were: the ladder is on order dollars.
- **No other line differs.** Every retailer's and distributor's line is at its ladder price or at the tier `seed_assessment.wrong_tiers` keyed, and every order is its lines' sum (`tests/right_price.py`). The list comes from the generator, never
  from "above list": a line under list may be U9's.
- **Why U9's old price file is inside the ladder and this is not:** U9's own-file stale price is a state of the price file. It exists before the order is placed, so the order solve reads it and A1.01 is met at the price actually charged.
  A wrong tier is a slip on one line after its order exists, so it moves what is invoiced and leaves the orders alone.
- **An underbill** is the same identity with the other sign. Its switch stays off.
- **`pre_injection` on the four tests is a label today:** acceptance runs them on the final world. If it ever builds that world, the four run there unchanged.
- **For U11's close table, to sign:** the changed check, the sentence on U9, and "wrong tiers overbill about **$224 / $310 / $323** in 2023 / 2024 / 2025; partners take back $202 / $279 / $291 and Cinderhaven keeps about **$22 / $31 / $32**"
  (A6.22's 0.90; from rates). What it keeps is cash in its favour and is **not counted toward the hold**.
- **Messages:** none of the four prints a gap. It would be the world's drawn overbills, and the logs are public. They name the account and the year; `cent_evidence` keeps the price list's divisor and drops the gap.
- **Do not** widen a tolerance here, or ship less so that a mistaken invoice fits.

### 2026-12-23 — Bucket 3 is held to its mix with the errors' deductions taken out (U11 slice 6a)

- **What was wrong:** `test_each_types_dollars_sit_on_the_mix` read every deduction of a type as bucket 3's. In a world with errors the partners' own mistakes, miscounts, damage, overbills and the stale price file carry the same types.
  It passed only in the world with none.
- **Now** `bucket3.structural_rows` takes out each deduction `truth.deduction_errors` names. What is left is held to the mix, the amounts and the spike. The types held grew: late and miscount deductions are bucket 3's alone once the
  errors are out. Only `short_ship` is shared, with the plant.
- **The amounts test, `test_amounts_sit_at_a10_17s_means_and_widths[retailer]`, had the same cause,** checked on made-up sales: with the stale price file's rows alone taken out it passes; with every other error out and those in, it
  fails on `pricing_error`. A PO caps them under A10.17's mean. No tolerance moved. Each stream's own amounts are checked row by row at the real difference: the stale file already, an overbill now.
- **The suite reads truth through `tests/bucket3.py`,** so its failure messages stay off the public record (`public_failures`).
- **No problem prints a dollar, a count or a ratio:** what is left of raw less the errors is truth's. The fixture hides its rows from pytest's own report.
- **The seed runs' spike gate:** see the entry above.
- **Do not** put a type in `SHARED` to make the mix pass.

### 2026-12-23 — Events that went wrong and drew no charge are listed in truth, beside the ledger (U11 slice 6a)

Owner queue 20261223-1900, **ruled by the reviewer, for owner review.** No STOP. Built and tested offline. No database has been built from it. **It replaces ruling 20261223-1700's sentence that these events must be named in the
ledger before `LEDGER_ON`.** Figures are registry expectations.

- **Not ledger rows.** A late load, a failed ship notice, a miscounted line or an overbilled line that drew no charge cost nothing, and nobody caught it. A ledger row is an error that cost something, or was caught and cost the
  catching. It is ruling 20261223-0040's part 4 (setup errors), applied to these. None is A6.09's `corrected`. A6.07, A6.09, A6.11, A6.17 and A6.30 read the ledger alone; the frame's solve and `check_error` are untouched.
- **`truth.uncharged_events`:** type, actor, day, the raw row that shows it, cost 0.00. It has no column for a ledger id or a found date, and `raw.error_events` gets no row. **A table of its own:** `truth.setup_errors` holds an account, a
  size, a go-live day and wrong attributes, all required, so these do not fit it. Written by `populate_truth`, and in the import ban and the role checks from the same commit.
- **What is on it:** by the day it went wrong, to 2025-12-31, and not charged by then. A load that arrives later is late in raw only. A notice that failed on a load still out on the last day is listed. A claim whose deduction would
  fall in 2026 is listed at 0.00: the cost is the window's, as a 2022 setup's is.
- **A distributor's miscount** is keyed to its shipment line. It sends no receipt, so raw shows nothing wrong there and no tool can find it.
- **The scorer** (`tests/r7_ledger_check.judged`, on `scored`'s errors): a finding on a listed event is true with no cost, never false, and in neither side of the ledger's found share. A finding names its error type as well as its row,
  because one load can be late and badly announced and be charged for one of them. An event in both places stops it.
- **Damage nobody charged for is not listed.** It waits for A6.12's caught cost, with the charged damage. That cost, and the one solve with U11's last stream in, are what still hold `LEDGER_ON` off. An event caught in time leaves no
  failure in raw and no row registers how many: still owed.
- **Close table, wording for the owner:** "A6.07 and A6.09 count errors that cost something or were caught. Events that went wrong and drew no charge are listed in truth beside them: about 484 over three years against about 2,370."
- **`po_unit_price` is accepted.** The schema says what each of a line's two prices is, both ways round. On a line Cinderhaven's own old file priced, it holds the list in effect, above the price invoiced; a test says so. ~~**Owed, owner U11:**
  dbt's staging does not carry it, so the marts cannot show why a stale-file deduction was taken.~~ Staging carries it since 2026-12-24. For the consumer pass: the column is new.
- **The stale file's 30 days are A6.10's own pricing class,** not borrowed.
- ~~Open, for a ruling: bucket 3 on an order whose event drew no charge.~~ Ruled and built, 20261223-2015: the entry at the top.
- **Do not** give a listed event a ledger row, count one in A6.07 or A6.09, or print how many a built world has.

### 2026-12-23 — A lost proof stays lost, one proof a load, and what the close table says of disputes (U11 slice 7)

Owner queue 20261223-1945, **ruled by the reviewer, for owner review.** Built and tested offline. It replaces the line on false claims' proof in the entry below. Sizes are from `docs/sizing/dispute_validity.py`, from rates.

- **A lost paper stays lost.** The claim factor is strong only when the claim is false and its paper exists. By factor:
  - *Proof of delivery:* missing stays missing, and the dispute is weak. A partial proof exists, so it beats a false claim. A load that has not arrived has no proof on file, whoever was wrong.
  - *Ship notice:* never sent is weak. One sent late exists, so it counts.
  - *Pack check:* no pack record is weak. Every shipped order has one today, so nothing changes. A count by hand exists, so it counts.
  - *Product data:* always there, however poor its score, so a false price claim is always beaten on it.
- **That a partial proof, a late notice and a hand count are enough is my reading of "the paper exists", for review.** The dbt evidence test's partial-proof arm therefore skips the four types that turn on that proof.
- **One proof of delivery a load,** drawn by shipment on its own stream (`PROOF_SEED`). Two disputes about one load now show the same one. Only `seed_disputes` read the old draw. The old draw's place in its stream is kept, so no filing, day or method moves. What
  moves: the proof rows in `raw.retailer_dispute_evidence`, and the tier, outcome, dollars, closing day and hours of both dispute tables.
- **Invalid deductions recover 36.7%** on A4.01's pool (37.0% before) and 34.1% with the trade claims in, inside the owner's 34 to 38%, at its lower edge.

- **WITHDRAWN: "two errors cancel" and "about 10% of disputed dollars, not 20%".** Ruling 1945 and this entry said both. They read A4.01's pool alone, which leaves the trade claims out. With them in, the partners' share is 20.4%, as the owner was told.
- **Settled by the owner, 2026-12-23** (the entry on deserved deductions, above, which also has the four close-table rows). The blend is not final before slice 9. The gate is not re-centred.
- **What slice 9 starts from: a trade claim's size, and its evidence.** A4.31's invalid trade claims are $231K / $289K / $332K for 2023 / 2024 / 2025, all the partner's error. Two rows size them differently. A4.31 counts its dollars by event: phantom and
  double-funded promotions are 7.5% of events (A4.18), so about 70 / 50 / 50 wrong events a year on the promo calendar's 918 / 669 / 660, at $3K to $6K each. A10.17 and A9.06 count the pool at about $350 a deduction. The choice moves the blend about 4 points, because
  the clerk files the largest first; it also raises disputed dollars from $1.98M to $2.54M over the window. The wrong-rate billbacks (A4.33), about 5% of A4.31's dollars, are never event-sized. A trade claim has no claim factor today. The paper that bears on it is the promotion agreement,
  which none of A4.34's five factors is; a sixth would need its own rates, new numbers on a first-order chain. Both are slice 9's own sized question. **Do not** choose either by where the blend lands. Sizes: `docs/sizing/dispute_validity.py`, from rates.
- **Close table, one sentence:** "Among disputed deductions, raw's evidence rating tells a deserved deduction from an undeserved one for most types. That is option 1 at work." No test, mart or consumer may use the rating as a validity label. Checked, none
  does. The platform groups by it in `query_canonical.py` and passes it through staging and `int_all_disputes`. `retailer-deduction-recovery` is the one consumer found that reads it, as paperwork quality: it words weak as handwritten or paper, which will be
  wrong for a clean proof that confirms the claim. That is for the consumer pass.
- **Close table, this slice's hold line:** "Slice 7, validity in dispute outcomes: **none.** The hold is computed on A4.08's current recovery, not on built disputes. Hold 2024-11-28 unchanged."

  The recovery table is in the entry on deserved deductions, above.
- **Do not** write a proof on file because a claim was false, draw a proof by deduction, or use the evidence rating as a label.

### 2026-12-23 — Deductions typed after they arrived: A11.11's first family (U11 slice 7)

Owner queue 20261223-1848 and 20261223-1927 (disputes before the type is known), **ruled by the reviewer, for owner review.** Built and tested offline. No database has been built from it. Sizes are from `docs/sizing/dispute_validity.py`, from rates.

- **Decision.** `generation/seed_deduction_types.py` writes `raw.deduction_type_changes`, one row a change: the deduction, the day, `unitemized`, the type after. The change day is the day the partner's own backup named the type. The deduction tables always show
  the final type, and nothing else moves. No ledger row: a change of type costs nothing.
- **Which.** Either wholesale channel's deductions of A4.01's ten types, at $250 or more. `other` stays unclassified, so it never changes. A change due after 2025-12-31 has no row. The day is a month's end that is 60 to 120 days on.
- **How many: A4.22 by account, scaled to A4.21.** A4.22's backup rates on A5.38's shares leave 23.6% of deduction dollars without backup, beside A4.21's 20%. One factor (0.847) brings them to 20% and nothing is typed. As planted: Walmart 4.2%, Kroger 12.7, Whole Foods 33.9,
  Sprouts 38.1, Regional 50.8, distributors 25.4.
- **Costco, my call, for review.** A4.22 names no rate for it. It takes A4.21's 20% as it is.
- **For the close: A4.22 and A4.21 do not agree on level.** 23.6% against 20%. The pattern is A4.22's and the level A4.21's. No row says a deduction with no backup is the same as one that arrives unitemized; the ruling reads them so.
- **Validity.** The draw is keyed by deduction id on its own stream and reads the deduction's own columns only. Valid and invalid deductions of one account and type have the same chance.
- **Text for A11.11 at the close:** "Deductions reclassified after arrival are built; the other two families are not. 20% of deduction dollars arrive unitemized (A4.21), by account as A4.22's backup rates run. 91% of those dollars are not `other` and can be named later; the $250 floor leaves out
  about a fifth more. The change day is the day the partner's backup named the type. Cinderhaven may have worked the type out from its own papers, and disputed, before it: about 91% of the disputes on such deductions, 15% of all disputes, are filed before that day.
  A known simplification: the clerk's early reading always matches the backup, because no rate of wrong guesses is registered. A deduction whose change falls after the window shows its final type, about $74K of 2025's dollars. `deduction_type` and `code_id` are as of latest."
- **Why 91%, 15% and $74K, where the rulings say 94%, 16% and $109K.** Those took a flat 20% and the month's end after the 60 to 120 days, so up to 150. The build keeps the day inside A11.11's 60 to 120 and follows A4.22 by account.
- **Still to do from a build:** `tests/fixtures/world_hashes_u11.json` has no line for the table. In the change that re-records it, `test_u11s_baseline_adds_three_tables_and_moves_only_the_tables_it_names` takes `raw.deduction_type_changes` into its set.
- **Do not** steer the draw by truth or by what was disputed, put `unitemized` in a deduction table, or add a reason or source column.

### 2026-12-23 — A dispute's outcome depends on whether the deduction was valid (U11 slice 7)

The owner chose Option 1 (2026-12-20; spec DECISIONS#u11-validity-ruled). Built and tested offline. No database has been built from it. Everything marked *my call* is for owner review.

- **Validity.** A deduction is invalid when `truth.deduction_errors` names the partner, a retailer or a distributor, as the one who made the mistake. Every other deduction is valid: one with a Cinderhaven or carrier event behind it, a
  plant short, or a structural term. That is A4.02's own map, so there is no second classifier and no new number.
- **Outcome.** A4.34's five factors stand, and the tier is still the weakest. The factor the deduction's own claim turns on is strong when the claim is false and weak when it is true. A4.07's weights are unchanged. The clerk still
  files the largest first and never sees validity, so who is disputed, when and how does not change.
- **The mapping is provisional** (`seed_disputes.CLAIM_FACTOR`), owed to A4.34 as a new key and signed at U11's close. Pricing and post-audit turn on product data; miscounts and overage on the pack check; shorts, late loads,
  damage and spoilage on proof of delivery; labels on the ship notice.
- **What the mapping leaves alone.** (For valid deductions **replaced by the owner, 2026-12-23**: they are weak, the entry above.) `other` has no factor. A distributor's dispute has no pack check and no ship notice (A4.34). The old promo billbacks have none until slice 9 writes trade claims. A partner's mistake there keeps the tier
  its papers give it.
- **raw does not say which is which, my call.** ~~The proof of delivery that beats a false claim is on file, so its evidence row says so.~~ (Replaced by the entry above: a lost proof stays lost.) A true claim keeps the papers it really has: the tier is weak, and the proof may be clean, because
  a clean proof can be what confirms the claim. Writing it as missing would mark validity in raw on every such dispute, and invent lost proofs. The tier is never stronger than a paper shows. The dbt evidence test holds
  that. Its manual-count arm now skips a dispute over the count itself.
- **Lost proof of delivery: nothing planted, and not a ledger stream yet.** A retailer's dispute shows it in raw: a POD row not submitted, on a load that arrived. No row gives it a cost, a caught cost, a control or a day it is found,
  and the dollars belong to whatever is behind the deduction. It is on the owed list (`r7_ledger_check.OWED_BY_U11`). A distributor's dispute has no evidence rows, so it shows none.

**Sized from rates, for the first build, which the owner has since replaced** (`docs/sizing/dispute_validity.py`; made-up deductions, nothing drawn is read). Recovered per disputed dollar, %:

| | Blended 2023 / 24 / 25 | On invalid | On valid |
|---|---|---|---|
| A4.07 as signed | 32.8 | 51 | |
| The design note | 16.6 | 36.3 | 11.7 |
| This build, on A4.01's whole pool | 17.3 / 17.1 / 17.1 | 37.0 | 15.0 |
| This build, on what is built so far | 17.5 / 17.4 / 17.8 | 36.6 | 15.1 |
| The same with the old promo billbacks, as a world would read now | 20.2 / 20.2 / 20.3 | 36.3 | 18.5 |

- **Why valid ones recover 15% and not 11.7%.** The note took every valid claim as weak. `other` and a distributor's miscounts, overage and labels have no factor to make weak. Taking them all as weak gives 11.7%, and a blend of 14.2%.
- **Why a world will read about 20% before slice 9.** The old promo billbacks are few and large, so the clerk files them first. They are about 16% of disputed dollars, with no claim factor.
- ~~For the close table: the partner's own errors are about 10% of disputed dollars, not A4.02's 20% that the note assumed.~~ **Withdrawn:** that left the trade claims out. With them in it is 20.4% (the entry above).
- **Cash.** Disputes return about $130K less by 2024-11-30 than before this slice ($62K less in 2023, $68K in 2024 to that date). The signed rows already carry it: the hold is computed on A4.08's recovery, $77K and $93K for 2023 and 2024,
  and the first build expected $78K and $97K on disputes filed those years. The figures now are in the entry above.

**What goes red, and why. None is re-centred here.**
- The cross-seed gate `dispute_recovery_blended`: its centre is A4.07's 32.8%. It moves when the row is restated and signed, never to a world's reading. It is not on the red list, because an entry needs 30 seeds' figures and the owner's word.
- `assert_dispute_recovery_rates_in_band` (warns only): the tiers' centres stand, but strong disputes fall from about 288 to 104 and moderate from 616 to 189 over the window. One seed's spread widens, so U13's bands are too narrow. They are re-measured at the next 30 seeds.
- **Do not** put validity, or a hint of it, in a raw table, a note or a print. **Do not** give `other` or the promo billbacks a factor to bring the blend down. **Do not** edit the vendored rows for this.

### 2026-12-23 — Slice 6a's charges to the hold date, and the events nobody charged for (U11)

Owner queue 20261223-1700, **ruled by the reviewer, for owner review.** Sized offline from registry rates on made-up sales (`docs/sizing/assessment.py` and `assessment_close.py`). Nothing drawn is read. No code moved.

- **Close table, slice 6a's hold line. It replaces the $8.6K line of the earlier entry.** "Slice 6a, assessment (late fines, short-case fines, Regional's late fee, ship notices, miscounts, damage, partners' own errors, the
  overbilled tier, the retailers' stale price file): **none.** All inside A4.01's pool, which the hold charges in full: $3.37M by 2024-11-30 against $2.57M built, so the built world pays out less than the rows assume. Hold
  2024-11-28 unchanged. Against the built world before this slice these charges take about $74K more cash by that date, net of the typed charges they replace. The hold is not read from built cash."
  - *Both sides count what shipped by 2024-11-30.* Counting the pool only on invoices paid by then (A9.11's days by account), it is $3.11M, still above.
  - *The $74K:* $206K of fines, damage, miscounts and overbilled lines, $202K of partners' own errors and $34K of stale-price deductions, less $359K of typed late charges, $5K of typed carrier-damage chargebacks and $4K of old
    miscounts. The $55K printed before took off the typed late charges only, and had no stale price file.
- **Built charges stay under the pool every year:** $1.10M / $1.65M / $2.16M against $1.46M / $2.13M / $2.80M for 2023 / 2024 / 2025. **A4.01 would read 3.37 / 4.07 / 4.62%** against 4.50 / 5.25 / 6.00. "None" holds only while that is so;
  a slice that takes them past it is a STOP (A10.19).
- **The retired carrier-damage chargebacks:** $2.5K / $3.1K / $3.1K.
- **The stale price file, beside A10.17's $263.56.** A deduction covers 4.9 lines in 2024 and 4.2 in 2025, and averages **$208 / $216** once a PO can hold no more. $38K / $52K. With the overbilled tier's deductions the type averages
  **$216 / $207 / $216**. Under A10.17, because many POs cannot hold its draw; the draw is not raised. For the owner's table, beside A10.17's restated sentence: "a stale file covers part of a PO; the number of lines is a
  result, not registered."
- **For the owner's table: a caught cost for a carrier's damage, and for spoilage.** A6.12 has none. Recommended: the full cost, marked "goods are lost either way; no carrier claim is registered".
- ~~Before `LEDGER_ON`: the events nobody charged for. Naming them would add about 484 rows at $0 (306 late loads, 118 miscounted lines, 60 ship notices, under 1 price slip) to about 2,370 errors the streams name, over-shipped lines included: 17% of the~~
  ~~whole. The carrier's uncharged damage, 3 or 4, waits for its caught cost.~~
  - ~~*The frame today:* `check_error` refuses an error that costs nothing, and `hidden_chances` divides by its cheapest error's cost, so a $0 error in the solve stops it with a division by zero.~~
  - ~~*A6.07's 30% of the count:* added after the solve as found, they bring it to 24.9%; added as never found, to 41.9%, past the row, and the solve refuses the batch. Counted as found inside the solve, it still~~
    ~~holds on a made-up ledger of this size: a charged error's chance of hiding then averages 33%, against 26% without them.~~
  - ~~*Not chosen here,* and none is named yet. An event nobody charged for is not the same as one caught in time (ruling 20261223-1700).~~ Ruled the same day: the entry "Events that went wrong and drew no charge", above.
- **Do not** read the hold off built cash, or raise a deduction to fill the pool.

### 2026-12-23 — The retailer's stale price file is built (U11 slice 6a)

Owner queue 20261223-1700, **ruled by the reviewer, for owner review.** Built and tested offline. No database has been built from it. **It corrects ruling 20261223-1456's "outside the band: stop that part and
bring it":** that rule assumed one reading. One line is $55 / $81 and a whole PO $466 / $619, on either side of $150 to $400, so A3.21 and A10.17 do not disagree with A3.22. No row says how much of the file is old.

- **What happens** (`seed_assessment.stale_files`): some of a PO's lines are still at last year's list in the retailer's own file. The PO shows the old price, the invoice the new one, and the retailer pays the difference short.
- **How many POs:** the middle of A3.21's 2 to 4% (the owner's band), read from the band, of the year's expected deductions: 0 / 183 / 240 for 2023 / 2024 / 2025, by the PO's year. No list went up in 2023. Any retailer PO
  after an increase is as likely as another, whatever its size, if its deduction falls by 2025-12-31.
- **How many lines: not registered, a result.** A10.17's `pricing_error` draw is the goal. The PO's lines are put in an order of their own, and taken from the front until nearest the goal: at least one, at most the
  whole PO. The deduction is the real difference on those lines, at what they were invoiced. The draw is written nowhere and never raised.
- **Lines left alone:** one already at a wrong tier, one the brand's own stale file priced, one with no list the year before, one that shipped nothing.
- **Nothing after 2025-12-31,** as every stream: neither the PO's load nor the deduction. The new stream has its planted January event.
- **Two prices on a line, my call, for review.** `raw.retailer_order_lines` had one price, read everywhere as the price invoiced. The old price cannot go there without moving invoiced dollars, so the table gains
  `po_unit_price`, the price on the retailer's own PO. It is the list in effect on every line but a stale one. So a wrong tier and the brand's own stale file also show in raw, as a PO price beside another invoice price.
- **Every reader of a line's price, and what it does with a stale one.** All read `unit_price`, `line_total` or `total_value`, which do not move:
  - *generation:* the shipped value, A4.01's base, the remittance's gross, every fine's base (the short-case fine's too), the units of a miscount or damage, the largest line a dispute is filed on;
  - *dbt:* `int_invoiced_lines` and so every invoiced value, `assert_order_line_total_consistent`, `assert_trade_leakage_rate_in_band`;
  - *sql and scripts:* `canonical_gather.sql`, `query_canonical.py`, `generate_distressed_scenario.py`, `verify-production-figures.yml`, the two sizing scripts on invoiced value;
  - *tests:* invariant 10, `band_measures`, `company_character`, `trade_share`, the generator-parity and gate queries. The new column's readers are the last ledger step and this slice's tests.
  - A test builds the world with and without the stale file: orders, shipments, receipts, chargebacks, remittance gross and both invoice columns are the same.
- **The error unit is one PO,** its own stream, `stale_price_retailer_file`. A3.21 counts deductions and the retailer takes one a PO; the lines are drawn PO by PO, so no file entry spans two. One ledger row a PO, `error_key` empty, so
  `coalesce(error_key, injection_id)` counts it once; the deduction and each old line are its consequences. The retailer's own error, so it is never `corrected`. **My reading:** its lag is A6.10's pricing class, 30 days.
- **U10 has not built this.** Neither main nor any u10 branch writes it; they hold only U7's checker, which this fills.
- **Still owed:** the ledger row, with every other stream's (`LEDGER_ON`).
- **For the consumer pass:** the new raw column, which production gains at go-live. dbt's staging model does not carry it.
- **Do not** put the PO's price in `unit_price`, raise a draw to reach $263.56, or steer these deductions to large POs.

### 2026-12-23 — The assessment's errors are handed to the last ledger step, still off (U11, slice 5 and slice 6a merged)

- **Four streams join `STREAMS`:** `late_load`, `ship_notice`, `partner_deduction` and `wrong_tier`, named in `seed_assessment` as `over_ship` is. `LEDGER_ON` stays False. Each has a planted January event in
  `tests/test_error_ledger.py`. An overage fee is not a stream: `seed_over_ship.slips` adds it to its load's cost.
- **The shared check:** both seeders call `check_charge_days` with the day each charge's error carries, before they write. The generators still skip a load that arrives after 2025-12-31, so nothing is refused in a sound run.
- **None of them is ever `corrected`,** my reading, for review: these streams name charged events only, and the partner's charge is already in raw. An event caught in time has no charge, and it is **owed** as a `corrected` row
  (`r7_ledger_check.OWED_BY_U11`), with A6.09's 25%. So is a carrier's damage, for which A6.12 has no caught cost.
- **Compared offline, every switch off, on made-up sales:** the merged tree and the assessment branch before it write the same 31 tables, except `error_key` on U9's stale-price rows, the column slice 6a's first half added.
- ~~**Do not** turn the ledger on before those rows are named.~~ An uncharged event is listed beside the ledger instead: "Events that went wrong and drew no charge", above.

### 2026-12-23 — The overage fee is built and switched off (U11 slice 6a)

- **Decision (owner, 2026-12-23):** "Overage fee: every over-shipped line is charged. Mark it "from A5.12's wording, are charged back", not as a new owner number. Its switch stays off until its line is in the
  hold table. If a source for a real rate turns up later, bring it as a restatement."
- **Built:** one `overage` deduction for each retailer's and distributor's line that ships over, at A10.17's $156.37 mean, 20 to 45 days after it ships. No probability is typed. **A real rate, if found, comes as a restatement.**
- **The switch** is `seed_assessment.OVERAGE_FEE_ON`, off. It acts only when `seed_over_ship.ON` is on too. Nothing after 2025-12-31.
- **No unit is charged twice.** A4.05 reads the type as "unauthorized overage handling", so this is a fee and not the goods' price. The extra units are never invoiced, so there is nothing to take back for them.
  The other two costs are Cinderhaven's own: the freight on a load that comes back (A5.40), and the case a partner keeps. So a partner keeps a free case and also charges the fee: that is the owner's "every".
- **Expected dollars:** $5.7K / $8.5K / $11.6K for 2023 / 2024 / 2025, on 90% of A5.13's lines, because its "other 10%" has no size and is not drawn. With it: $6.3K / $9.5K / $12.9K. The coordinator's table has $5.9K / $9.1K / $12.7K.
  They leave evenly over the year, except 2023's first quarter, about half of the others.
- **My reading, for review:** a small shop's line draws no fee. Small accounts carry no deductions (ruling 20261223-0015) and raw has no table for one.
- **Inside A4.01's pool:** overage is one of A4.05's ten types.
- **In the ledger** the fee is one more cost of the load that shipped over, not an error of its own.
- **Do not** type a rate, or turn this on before its line is in the hold table.

### 2026-12-23 — Slice 6a: the short-case fines, damage, the wrong price tier, and nothing after 31 December (U11)

Owner queue 20261223-1456 and 20261223-1530, **ruled by the reviewer, for owner review.** Built and tested offline. No database has been built from it. Figures are 2023 / 2024 / 2025, expected, on
made-up sales (`docs/sizing/assessment.py`, which now prints each table as it is ready). **Nothing was moved to reach A4.01.**

**Accepted by the owner, 2026-12-31:** short-ship chargebacks are booked as `short_case_fine` at the four partners: Walmart, Costco, UNFI and KeHE. This signs no row.

- **A short line** draws one `short_ship` deduction at A6.22's 0.65, lifted, and nothing else on that table. `seed_deductions.in_pool` rescales these rows to the plant's share of A4.01, as before.
  One load is never short-paid past what it was invoiced. The short-ship chargeback and the twelve typed short-ship constants are retired.
- **The fines, in the same commit.** `short_case_fine`: 3% at Walmart, Costco and KeHE, 2% at UNFI, of the value that did not ship. $13K / $24K / $43K. `late_fee`: Regional's $100 to $250 a late load.
  $2K / $3K / $3K. Both map to `late_otif`. No fine is rescaled or counted to the short-ship budget. A Walmart load both late and short is fined on two bases that share no case.
  **Marked, a reading:** both are charged every time, because A6.22 names no chance for them and A10.11 computes them at every event.
- **Damage:** 0.8% of shipments (A6.04), one line picked by its share of the units, 0.80 lifted, A10.17's $350. The units are whole and capped at what came. $3K / $4K / $4K. The receipt says `carrier_damage`.
  Recorded in truth and **not handed to the ledger step:** A6.12 has no caught cost for goods lost either way, and the frame refuses it. Owed.
- **The wrong tier, overbilled half:** 0.28% of hand-keyed lines (A6.02 x A6.19) carry the list price of the tier next door, and the PO is invoiced at it. **Marked, not registered:** up or down at even
  chance; at an end of the list it goes the one way there is. A line up is $216 / $171 / $191, inside A3.21's $150 to $400, so it is built: a `pricing_error` deduction at 0.90, at the real difference. $202 / $279 / $291.
- **The wrong tier, underbilled half, is switched off** (`seed_assessment.UNDERBILL_ON`). It is lost revenue, outside A4.01's pool, with its own hold test: $443 / $609 / $661. Cash is short when the invoice is paid.
- ~~**NOT BUILT, for the owner: the retailer's stale price file.** A PO at last year's list differs by $466 (2024) and $619 (2025), outside $150 to $400. A3.21 and A10.17 disagree with A3.22.~~ Built the same day; see the entry above.
- **Quality rejections** keep their typed rate, fee and clamp, on the owed list. No row registers one.
- **The last day.** No injected error has an error day after 2025-12-31, and no charge is written for an event after it. **The window's last two days, 1 and 2 January 2026, carry no injected error and no
  charge.** A load that arrives then stays late in raw.
- **Provisional:** a late fine's 45-day lag is borrowed from A6.10's ASN/label class; A6.10 names none.
- **Printed side by side, never closed:** a miscount after the unit cap averages $141 / $143 / $144 against A10.17's $150, and the draw is not raised for it; bucket 1 is 16.9% of the count against A6.04's 25%.
- **A4.01 would read about 3.37 / 3.98 / 4.51%** against 4.50 / 5.25 / 6.00. It stays an expected red.
- **Truth:** `truth.partner_errors` is now `truth.deduction_errors`, with the carrier and Cinderhaven's own staff among the actors.
- ~~**Close table, this slice's line,** with $8.6K more cash by end November 2024, then about $55K.~~ Replaced the same day: the entry "Slice 6a's charges to the hold date", above.
- **Close table, for the owner:**
  1. A6.22 has no starting chance for the overage fee. Answered by the owner the same day: every over-shipped line, from A5.12's wording.
  2. A10.17's "pricing_error is tier confusion alone" has to admit the retailer's stale file. Its split, 0 / 243 / 318, restates with the reason.
  3. Quality rejections have no row.
  4. A6.04's 25% against 16.9%.
  5. A6.22 names no chance for a short-case fine, or for a late fee at an account that keys its payables; A6.10 names no lag for a late fine.
  6. A6.19 gives no direction for a wrong tier.
- **For the consumer pass:** chargeback reasons `short_case_fine` and `late_fee` are new and `short_ship` is gone from both chargeback tables; `damaged_unsaleables` and `pricing_error` deductions now follow events too.
- **Do not** rescale a fine, type a chance for one, raise a draw to make up the unit cap, or switch the underbill on before its hold test.

### 2026-12-23 — Slice 6a: the assessment, what follows from late loads, ship notices and miscounts (U11)

Built and tested offline. No database has been built from it. Owner's pricing rules (2026-12-22) and rulings 20261222-2300, 20261223-0015, -0030, -0130 apply. What no row or ruling settles is
in owner queue 20261223-1456 and is not built. Figures are 2023 / 2024 / 2025, expected, on made-up sales (`docs/sizing/assessment.py`). **Nothing was moved to reach A4.01.**

- **`generation/seed_assessment.py`.** An event is charged at A6.22's starting value, each on its own stream (seed 1105). A load that has not arrived, or a line that shipped nothing, is not charged.
  - *Late loads,* Walmart and Kroger: one `late_delivery` chargeback on A10.11's schedule (3% of the load's value; $500 a day past due), at 0.95. $42K / $70K / $85K. The 1.4 lift is not applied: the row's 0.95 is
    already the "auto-deduct retailer"'s. **The schedules average $609 / $645 / $479 a fine beside A10.17's $1,291**; A10.17 restates at the close, by the owner's word.
  - *Ship notices,* retailer shipments (provisional unit): one `asn_fine` chargeback for a notice that never came or came late, 0.50, lifted. $7K / $9K / $12K.
  - *Miscounts,* by line: 1.0% at retailers, 1.5% at distributors (raw has no distributor receipt to show it on), 0.70, lifted. A `receiving_miscount` deduction, no longer typed `short_ship`. $20K / $22K / $24K.
    **My reading, for review:** A10.17's dollars set the units (whole, one to what came), and the deduction is those units at the line's price, so the receipt and the money agree.
  - *The partners' own errors,* A4.32's bucket 1 less miscounts and pricing: $88K / $128K / $168K, 182 / 265 / 348 rows. No chance is drawn. None falls on an order where the thing charged for really happened.
- **Retired:** the ten typed late constants. A late load could draw both a deduction and a chargeback, $149K / $232K / $332K in all, at every account. An account with no schedule now charges nothing for one.
- **A4.01 would read about 3.31 / 3.90 / 4.40%** against 4.50 / 5.25 / 6.00. It stays an expected red.
- **Two rows disagree on bucket 1's share of the count:** A6.04 says 25%; A4.05 x A4.32 over A10.17 gives 16.9% before trade claims (ruling 20261222-2300). The solved label and
  ship-notice split beside A6.26's 60 / 40 is printed at the last solve, when misprints exist.
- **Truth.** `truth.partner_errors` is the ninth truth table: raw cannot tell a partner's mistake from a valid deduction. The seeders no longer print deductions by source, because what was left over would count the errors.
- **The ledger.** `seed_assessment.errors` names each charged event for the last ledger step, in the frame's form, and draws no fate. The carrier is behind 30% of late loads (A6.04). A late load's lag is read as A6.10's
  "ASN/label fine 45", since the row names none for it: **my reading, for review.** A6.12's dispute-labor ratio now covers late and miscount (ruling 0130). The three streams are not in `STREAMS` yet: slice 6a's first half owns that step.
- **Held, unchanged until the queue rules:** short-ships, damage and quality rejections keep their typed constants. No overage fee is written. A line shipped over is received over, with no reason given.
- **Cash (owner, 2026-12-23: each U11 cost gets its own hold test before its switch goes on).** Every type here is a deduction or chargeback inside A4.01's pool, so none needs a switch: late loads, ship notices,
  miscounts, the partners' own errors. The overage fee is not written at all, so it has no switch until its chance is ruled; it then gets its own, off. No cost outside a registered row is planted.
- **For the consumer pass:** a new chargeback reason, `asn_fine`; no `late_delivery` at a distributor or at any retailer but two; `receiving_miscount` deductions where `short_ship` rows were.

### 2026-12-23 — Over-shipped loads are built and switched off (U11 slice 5)

- **Decision:** `generation/seed_over_ship.py` draws which wholesale lines ship over, on a stream of its own (seed 1104). `ON = False`, so no table moves. Never on in the pre-injection world.
- **The draw:** A5.13's share of lines (0.3 / 0.4 / 0.5%), 60% one case too many, 30% cases keyed as eaches at the size's own pack. The second kind is spread by the line error rate of each account's
  entry channel (A6.02 keyed, A6.32 EDI), the year's count unchanged. "Other 10%" is not drawn: no row sizes it.
- **The invoice** is the smaller of shipped and the PO's current quantity, in the three writers and `int_invoiced_lines`. Nothing ships above a PO today, so no figure changes.
- **Stock:** a load takes no more than the shelf holds at its week's end and is received again, into its own lots, the week after it is back. Orders the shelf cannot fill meanwhile go short, the week's last
  first, and count as fill failures (owner). The calendar settles the loads; costing walks them again and stops if it gets another answer. The stockout rate and the drawn weeks do not change.
- **The day a load is found** (ruled by the reviewer, for owner review, 20261223-1415 and 20261223-1500): the later of the day it arrives and 3 days after it ships. Fixed, never drawn, and every such load is
  found. `found_on` is the one place it is worked out.
- **The error frame gained `Error.always_found`,** the day an error is found when that is no draw. It stays in A6.07's two totals with a hidden chance of zero, and the rest are solved around it.
  A batch it carries too much of is refused. `STREAMS` is still empty: A6.12 gives no caught ratio for overage. When a load is planted, print only the EXPECTED share of its batch, never the drawn one.
- **Two numbers are refused until they are vendored:** `group10_floors.RETURN_WAIT_DAYS` (A5.41, one figure for small shops and one for retailers and distributors) and `RETURN_CWT` (A5.40).
- **The empty-week test** (owner's condition): a week passes only when the units out on over-shipped loads of that size are exactly the units missing from the shelf, read from raw and costing.
- **Before it is switched on:**
  - questions 20261223-1345, first of all what becomes of an online order at an empty shelf: the run stops there today;
  - a raw table for the return and its freight. The freight is computed and lands nowhere;
  - the readers of gross that still price every shipped unit: `tests/company_character.py`, `tests/trade_share.py`, `tests/band_measures.py`, `docs/sizing/plant_fill.py`,
    `docs/sizing/po_lifecycle.py`, `scripts/generate_distressed_scenario.py`;
  - at the close, with EBITDA: `scripts/query_canonical.py` (gross and fill), A9.01's freight line and A9.02, and the fill in `mart_retailer_reconciliation` and `mart_distributor_reconciliation`,
    where units over would hide units short. `units_short` in the shipment-line marts goes negative on a line shipped over.
- **Owed, owner U11:** every such load returns whole; it is found on the median day with no spread.
- **Do not** type a wait or a freight rate in generation code, name a carrier, or print a count or a share of what was drawn. Do not re-solve the stockout rate for this before the owner answers.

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

### 2026-12-24 — Replaced the same day, never drawn: flat's January on the next confirmation block, seeds 3060 to 3089 (ruled by the reviewer, for owner review)

**Replaced by "flat's January is read on seeds 2750 to 2779" above. Do not draw 3060 to 3089 for it.**

Owner queue 20261224-1200, item 5. The promotion calendar is accepted as built and red on promoted weeks (owner, 2026-12-24). This is a watch on one figure. It is not a gate and not a third run.

- **What is read:** flat's promoted weeks in January without 2023: January's promoted share of flat's store-weeks over its year's, less one, the mean over the seeds. It is the "January without the window's first year, recorded and not judged" line of `docs/sizing/promo_months.py` (branch `u11-build`), unchanged since it ran on 2600 to 2719.
- **On:** seeds 3060 to 3089, the next confirmation block, at the commit the close run builds. `python docs/sizing/promo_months.py output/by_hand/flat 3060-3089`, once, on GitHub. No other block is drawn for it.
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
- **Seeds:** offline sets go from 1870 upward afterwards. 3100 to 3163 are spent: they were drawn offline on 2026-12-24 without being registered, and no gate had read a built world with them. The next confirmation block is 3060 to 3089, then 3164 upward.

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

### 2026-12-23 — Slice 6a: the product file corrected, and the item-setup errors planted (U11)

Owner queue 20261223-0040, 20261223-1230, 20261223-1245, ruled by the reviewer, for owner review; the 60% by the owner. Built and tested offline. No database has been built from it.

- **The product file.** 10 of 50 sizes are wrong (20%, A2.14's low end): 6 with blank dimensions, 4 with no `gtin14` (a missing hierarchy level, a provisional reading), 1 with a wrong check digit. Exact
  counts, on their own stream, drawn without a look at setups, sales or age; that independence keeps the dollars level on average. `raw.product_master`, `raw.product_master_history` and
  `truth.defect_ledger` are written from the one list. Blanks in weight, brand owner, country and subcategory are gone: A2.14 names none.
  - *History:* the four typed rates, the fix windows and the two fixed sizes are gone. A size blank in the file is blank in every snapshot: the file is not corrected inside the window. UPC and case weight
    have no A2.14 class, so both are present throughout. Its 0-to-4 score counts the four flags and is not A4.34's.
  - *Owed, U11:* wrong case pack (5%) and wrong net content (4%) are not planted (`r7_ledger_check.OWED_BY_U11`). Later they fall inside the 10 sizes already wrong.
- **What moves in costing, and why.** `costing.fct_product_costs` (freight a unit, class, density, `dims_complete`, the penalty) and the stock value in `costing.fct_inventory_snapshot`; the canon keys
  `cost.freight_in`, `cogs.loaded_actual`, `margin.loaded_actual_pct`, the per-size margin ends, average inventory value and days of stock; and the gather's count and sales of sizes with a file
  defect. The freight total is fixed over the window at standard, not by year. **Corrected:** the prints of A3.02 and A9.02 hold because their generators never read the file, not because the total is fixed.
- **Worst-kept is computed** (`seed_config.worst_kept`): the 10 lowest scores. Equal scores are placed by a draw of each size's own. A setup goes live wrong at 75% on those and 12.5% on the rest, both
  solved from A6.16 and A6.01. Each setup keeps its draw; only the rate it is held to changed.
  - **Finding: the 10 lowest scores are not always the 10 wrong files.** The score's own noise (-3 to +5) is as wide as its lightest penalty (6), so a clean size can score under a wrong one. Over 4,000 made-up files 0.69 of the
    10 have a clean file on average, and none does in 46%. So the worst-kept sizes carry 60% of the errors and the wrong files 56.6%. Built as the owner said. A6.16's provisional text should say which it means.
  - The pooled 30-seed bar, written before any run: 60% within 10 points. A right world fails it on counting alone under once in 10,000 runs; errors placed without a look at the file never pass.
- **The charges.** Each line shipped while its size is wrong at that account draws A6.22's start (0.40, lifted 1.4 times at Walmart and Kroger) for one `label_fine` chargeback of A10.17's size, on its own
  stream, in the month its load arrived, with its order and shipment. No line is charged twice.
  - *Expected, 2023 / 2024 / 2025:* $27K / $54K / $57K, against $39K / $57K / $75K for A6.26's 40% of A4.01's label dollars. **The gap is an undercount:** the 112 undated setups get no error.
  - *Retired:* the old random chargebacks weighted by the score (retailers' label, damage and pricing rows; distributors' damage and pricing rows), $84K / $81K / $92K expected on the old file.
  - *Cash:* the new charges sit inside A4.01's pool, so nothing falls outside a registered row. Built chargebacks fall by about $57K / $28K / $35K, and A4.01, an expected red, reads further under its row.
- **The record.** `truth.setup_errors` holds every drawn error of the 75 dated setups (18.75 expected), charged or not, with `file_corrected_date`, which may fall past the window. A charged error also gets a ledger row
  (when the last step is switched on: see the next entry), its charges and revisions as consequences, and a `raw.error_events` row if found. An uncharged one has no ledger id, no found date and no event, even where somebody found it.
  A 2022 setup's cost is the window's charges only, and its found date may be its true day in 2022; no other stream may do that.
- **`data_defect` revisions** are now written: on the wrong size's line, at $0, and only if that error was charged. The rest take another reason. A row that now stays on its PO takes its date and depth
  draws, so the later draws of that PO move.
- **A6.09 `corrected`:** no item-setup row and no partner's own error is ever `corrected`; the draw is still made. Provisional text for the close: "25% holds on errors Cinderhaven could catch first; partner errors and
  item setup have none; the whole-ledger share is an output". Its red is a line of `OWED_BY_U11`, inside a test already on the expected-red list, because `test_expected_red.py` lets a new test join only by the owner's word.
  The well-run 60 / 30 / 10 has the same fault: Phase 4's list. For each later stream: a corrected row is an event with no written charge, its cost the charge it would have drawn, with no event added and no chance raised.
- **Dispute recovery, sized before anything moved.** The corrected file's scores put sizes at 87.4 / 12.1 / 0.5% strong / moderate / weak; A4.34 is signed at 63.7 / 34.6 / 1.7. By the spec's function A4.07 would read 36.4% blended, 32.8 as signed.
  Neither print reads the file, so neither moves before the close. The setup errors themselves move recovery by nothing: `seed_disputes.py` files on deductions only, and these are chargebacks. The ruling's rough 0.4 of a point does not arise.
- **Correction to the note the owner was shown:** 82.6 / 16.8 / 0.6 and 35.7% came from a file with 27.6% of sizes wrong. Inside 20% the reviewer's run gives 84.8 / 13.6 / 1.6 with five classes, 87.4 / 12.0 / 0.6 with the three planted.
- **Open.** A6.17's repeats of a setup error are drawn and not planted: each would add an error beyond A6.01's 25% (with the owner queue since 2026-12-24). A late load is still charged on both paths, carrier damage's unit is unchanged, and miscounts still read `short_ship`.
- **For U12's Depends-on:** nothing reads the built world's cost over gross by channel against A3.02.
- **For U12's Depends-on, from slice 6a:** the truth gate's table list and its vendored copies, the new raw column and the 30-seed run are in `docs/sizing/u12_from_slice_6a.md`.
- **For U12's and the consumer pass's Depends-on:** `product-data-health-audit` loses its weight, brand-owner and country blanks, its "damaged" and "pricing" links find nothing, and its $92,617 and 2,873 chargebacks restate.
  `chargeback-prediction-model`'s data state no longer changes over time, its two test sizes' flip dates are gone, and it reads `gtin14` and dimensions that are blank on other sizes. `price-point-architecture` reads `unit_weight_lbs`, 8% blank before and never now.
  `retailer-deduction-recovery` pins dispute figures and reads `evidence_quality`, which follows the score. `production-demand-forecast` and `dimension-weight-integrity` wait on wrong case pack.
- **Do not** type the 10 sizes, raise a chance to close the undercount, add a score penalty, or print, log or commit a count of drawn errors, charged errors or renamed rows.

### 2026-12-23 — The injection ledger is written once, by one last step, and that step is off (U11)

Owner queue 20261223-1700, ruled by the reviewer, for owner review. Designed here before it was built.

- **Why once.** A6.07's 30% of errors and 20% of dollars never found are shares of the whole ledger. An error's chance of staying hidden depends on every other error's cost, so a stream cannot draw alone.
- **The step** (`generation/seed_error_ledger.py`, after every raw writer and before the staging build), in one transaction:
  1. Each stream names its errors: what each is, what it would cost, and its rows in raw.
  2. One solve over all of them (`seed_error_injection.draw`).
  3. Each stream settles. One whose raw rows do not depend on a fate hands over the rows it already wrote. One whose fate decides what raw holds writes them now.
  4. One write of `truth.injection_ledger`, `truth.injection_consequences` and `raw.error_events`.
  5. Each stream records its ledger ids. `truth.setup_errors` gets its `injection_id` here.
- **Who names first and is already written:** `item_setup` (slice 6a) and `over_ship` (slice 5). **Who writes after the solve:** any later stream whose `corrected` errors cost nothing in raw. None is built; the seam is `Stream.settle`.
  Such a stream's dollars reach remittances and disputes, which run earlier today. Its slice must move those steps after this one.
- **What moves for slice 6a when its fates are redrawn with later streams:** `truth.injection_ledger`, `truth.injection_consequences`, `raw.error_events`, and `injection_id` in `truth.setup_errors`. Each error keeps its own draws, so
  only errors near their threshold change. The label charges, `data_defect` revisions, product file and the rest of `truth.setup_errors` do not read a fate and do not move.
- **The switch:** `seed_error_injection.LEDGER_ON`, off until U11's last stream is in. While off, no stream of the frame has a ledger row (slice U9's stale-price rows stay, see below), `raw.error_events` is empty and allowed to be, and `injection_id` is empty throughout
  `truth.setup_errors`. Owed list, U11 (`r7_ledger_check.OWED_BY_U11`), with the exact failure. No expected-red entry was added.
- **Slice 6a's own refusal rate:** the frame refuses its batch alone in 1 of 20,000 made-up worlds (`docs/sizing/setup_error_plant.py`'s own draw, on made-up run seeds; its shipped 1,000 worlds show none).
  The question had taken it for a share of seeds. The solve waits for the whole ledger all the same, because A6.07 is a share of the whole ledger.
- **Goods already shipped over (`over_ship`) are never `corrected`,** both kinds, by the same rule as item setup (`can_be_caught_first`). The draw is still made. They join A6.09's provisional text for the close.
- **A dollar not yet in raw.** `truth.injection_consequences.not_in_raw` says why a consequence's amount is in no raw row, such as a load still out on 2025-12-31 whose return freight is 2026's, at 2025's rate. The row it names must still
  exist. Any test or mart that ties consequence dollars to raw leaves these out by the mark. Phase 4 is told: the ledger dates such an error in 2025 and its dollar falls in 2026.
- **The stale-price rows: ruled, see the next entry.** U9's rows stay, a row for each underbilled line, so the ledger is not empty in the pre-corruption world while the step is off and
  `test_the_ledger_has_injected_rows_and_every_one_carries_r10s_columns` needs no expected-red entry.
- **Do not** turn the switch on for a partial ledger, call `draw` or `write` from a stream, or move A6.07, a rate, a cost or the batch to make a solve pass.

### 2026-12-23 — One stale price-file entry is one error, however many lines it underbills (U11)

Owner queue 20261223-1730, ruled by the reviewer, for owner review. Amends 20261223-1700.

- **The rows stay as they are:** one `truth.injection_ledger` row for each underbilled line, the owner's words of 2026-12-02. Price invariant 10 is unchanged.
- **Every count on the ledger counts distinct errors; dollars are summed over every row.** The lines of one entry (a size and a quarter) share the new `truth.injection_ledger.error_key`, NULL where a row is its own error.
  `r7_ledger_check.scored` is the one place that merges them. A6.07 by count, A6.08 by count, A6.09, A6.16 and A6.17 all read it. Checks on a single row (orphans, R10's columns, 06:162) read `injected`, so no line can hide behind another.
  A6.09's and A6.17's measures did not exist; both are added, and like the others they wait for U11's world run.
- **The solve sees them as a stream of its own,** `stale_price_own_file`: one error an entry, costing the sum of its lines, always hidden (`Error.always_hidden`). It counts in both of A6.07's totals, and the rest is solved around it.
  A batch whose always-hidden errors pass either share is refused. Nothing is written for them: their rows are in the ledger already (`Stream.in_ledger`).
- **Expected, from registry rates (the reviewer's sizing, no entry drawn):** 9 entries, 553 lines (255 / 298 in 2024 / 2025), $36.1K underbilled ($14.1K / $22.0K).
- **Ruling 1700, amended twice.** The whole ledger includes U9's stale-price rows, so the always-found share of today's three streams is 21.5% of dollars, not 25.6%. And slice 6a's batch alone is refused in 1 of 20,000 worlds, not "in some worlds".
- **Item setup and the stale entries alone cannot be solved:** 9 always hidden among some 25 errors is past A6.07's 30%. That is why the switch waits for the other streams. The database tests of the last step run item setup by itself.
- **For U11's close table:**
  - A6.07's wording. Its denominator says "ledger rows". Provisional text: "by count of distinct errors; the lines one stale file entry underbills are one error". The 30% and 20% do not move.
  - The alternative form, option (a): one ledger row an entry, its lines as consequences. Tidier, with nothing to merge, but it changes the owner's words of 2026-12-02, so it is the owner's to choose.
  - A stated reading, U9's and no row's: an own-file underbill is never found. For: no partner reports being undercharged. Against: each entry is stale for one quarter and right the next, so somebody fixed the file.
- **For U10:** `stale_price_retailer_file` names its error unit before it writes a row.
- **For Phase 4:** a ledger row is not always an error. Count by `coalesce(error_key, injection_id::text)`.
- **Do not** count lines in the solve, merge rows anywhere but `scored`, or loosen invariant 10.

### 2026-12-23 — Slice 6a on seed 0: 31 tables moved, from the product file and the setup errors (U11)

- **What changed in the world:** `raw.product_master` and its history hold A2.14's share of sizes wrong, no longer about half. Item-setup errors are planted, with their label charges and the `data_defect` revisions they cause.
- **What follows, and why:**
  - *Orders, shipments and receipts:* a revision with a cause now cuts, cancels or moves its line.
  - *Chargebacks:* label charges fall where a setup is wrong, and no longer on every size with a poor file.
  - *Pack records, deductions, disputes and their evidence, post-audit claims, remittances, placement costs:* drawn or numbered from those, or scored on the product file.
  - *Costing and `copack.sku_inventory`:* the plant makes and ships what is ordered. `costing_world_u9.json` is re-recorded; `seed_costing.py` has not changed.
- **What did not move:** stores, scans, the shelf log, promotions, the own site, Amazon and the small accounts.
- **A4.01 at seed 0** fell a little. The charges that follow a real error are fewer than the ones they replace. (Its figures were taken out on 2026-12-23: the structural dollars are fixed, so a drawn total gives away the errors' dollars.) Still an expected red, and nothing was moved for it.
- **Cinderhaven's own cuts at seed 0** rose a little against A5.12's 2.00 / 2.75 / 3.50. Still an expected red.
- The ledger step is off, so `raw.error_events` is empty.

### 2026-12-23 — Slice 8 on seed 0, switched on: one table moved (U11)

- Built at aa44b19: the pre-corruption world, then the final one. Of 126 tables compared, two differ: `costing.dim_inventory_lots`, as ruled, and `truth.corruption_ledger`, which says so. The canonical gather and every mart
  answer the same on both.
- **Taking the ledger back gives the pre-corruption world, table for table** (`three_worlds.py reversal`).
- **Seed 0's baseline is re-recorded once,** for that one table's hash; its row count is unchanged.
- The three `truth_populated` failures below stand and are not slice 8's.

### 2026-12-23 — Slice 8 on seed 0, switched off: no table moved (U11)

- Seed 0 at b217905 equals the baseline; every gate and acceptance test comes out as expected, and slice 8's own database tests pass.
- **Three failures that are not slice 8's:** `tests/test_truth_roles.py`'s `truth_populated` tests fail on a world restored from the cache, because `tests/world_cache.py` recreates `public` without Postgres's
  default access. Main has the same line. Routed with main's other unseen database-tier failures; not fixed here.

### 2026-12-23 — Slice 3 on seed 0: 36 tables moved, all from the revisions now written (U11)

- **What changed in the world:** `raw.po_revisions` gains Cinderhaven's rows that drew `data_defect` with no setup error behind them, each under another of A5.10's reasons.
- **What follows, and why:**
  - *Orders, shipments and receipts* (retailers, distributors, small accounts): a cut or cancel ships less, a cancelled line's units go to another PO, and a new date moves the ship day.
  - *Pack records, chargebacks, deductions, disputes and their evidence, post-audit claims, remittances, placement costs:* drawn or numbered from those orders.
  - *Costing and `copack.sku_inventory`:* the plant makes and ships what is ordered. Cost of goods moves by $1,250 or less in any year.
- **`costing_world_u9.json` re-recorded.** Its test holds costing to the last orders it saw. `seed_costing.py` has not changed, and the test passed on slice 4's world, so the orders alone moved it.
- **A4.01 at seed 0:** 3.50 / 4.04 / 4.62% of gross, was 3.49 / 4.06 / 4.60. Still an expected red.
- **Cinderhaven's own cuts at seed 0:** 0.95 / 0.96 / 1.48% of units first ordered, against A5.12's 2.00 / 2.75 / 3.50. The red list's figures are 30-seed means from before slice 3. A 30-seed run on
  GitHub restates them before U11 merges.
- 98 of 98 gates pass. Rebuilt at e24a62c: the world equals this baseline, and every test comes out as expected.

### 2026-12-22 — The promo calendar on seed 0: one table moved, one added (U11 slice 4)

- **Moved:** `raw.promotions`, 56 random rows to 874 events. **Added:** `raw.distributor_mcb_windows`, 1,635 windows. No other table moved.
- **Trade spend reads zero on this branch until slice 9.** `promo_cost` is empty, and `mart_channel_contribution`, `int_loaded_contribution_by_sku` and `int_shelf_space_cost_by_sku` sum it, so
  contribution after trade reads high by that much. The canon is production's and does not move. Slice 9 fills the cost before U11 merges.
- **The first build of this world stopped at its acceptance run:** two test files were both named `test_promo_calendar.py`, and pytest cannot collect both in one run. The fast tier runs its files in
  parts and missed it. The one on the built world is now `test_promo_calendar_in_the_world.py`, and `tests/test_fast_tier.py` fails on any repeated name under `tests/`.

### 2026-12-23 — U11 before slice 6a: setup-error clocks, standing defects, and what the product file moves (ruled by the reviewer, for owner review)

Owner queue 20261223-0040. Slice 6a is not built.

- **The quality score (owner, 2026-12-23):** it follows the corrected product file. The defect share goes to A2.14's 20 to 25% first. A4.34 and A4.07 are restated once, at U11's
  close, with the valid / invalid change in. Neither row is edited before then, and the score is computed as today until 6a moves the file.
  **For 6a:** sizes below strong fall from about 35% to 17%. `seed_distributor._shortfall_reason` has no guard for a share at or under its 5% `data_defect` weight, as the retailer's has; about 1 run seed in 50
  would reach it. Whole Foods' 25% and Regional's 20% `data_defect` weights would sit above the share most seeds leave.
- **Ruled.** (1) A6.09's 25% reads the whole ledger. No item-setup row and no partner's own error (miscounts included) is ever `corrected`, so 6a changes `fate` and `hidden_chances` and keeps
  the draw. The other streams are not ruled: each brings its count when it is planted. (2) An error found in 2022 keeps its true day, this stream only. (3) A2.14 counts sizes wrong in
  Cinderhaven's own file; A6.01 counts setups wrong at one partner. (4) An error that costs nothing goes to `truth.setup_errors`, not the ledger; a `data_defect` row keeps its reason only
  if its error has a ledger row. (5) The correction date lives there, under a name other than `corrected`. Every check on drawn errors is pass or fail.
- **The question's errors, corrected here:** "13 to 17%" is withdrawn (it counted uncharged events as ledger rows; the ceiling is 20 to 22.5%). A receiving miscount is the retailer's error.
  "Every other stream keeps the frame's draw" cannot hold for late shipments or damage. The frame does change. A6.01's 25% needs all 18.75 expected errors of the 75 dated setups, or the window's
  17.25 on 69: on 17.65 it reads 23.5%. A4.07's mix would be 30.8 / 44.6 / 24.6. The question missed `seed_costing.py`, `seed_product_master_history.py`, `price-point-architecture` and
  `retailer-deduction-recovery`.
- **Two ceilings, two definitions.** Found and corrected in time is at most 0.02 by the size's next PO with every error findable (`data_defect_count.py`), and at most 0.01 before the first
  line ships with A6.07's 30% never found (`setup_error_clocks.py`). Each script now says which it prints.
- **The product file and costing** (`docs/sizing/product_file_costing.py`, expectations). A3.02 and A9.02 as printed do not move: their generators never read `raw.product_master`. What moves is the
  built world's freight by size, because `seed_costing.py` treats a wrong file as a wrong case. Its total for the window is fixed at A3.01's share. Loaded cost over gross in 2025 moves by
  0.3 of a point or less at any channel on average for A2.14's blank dimensions, but one file in ten moves some channels by over a point, and Costco, with two sizes, by up to 5. Wrong case pack: 0.04 or less on average.
  Net content: nothing. Nothing is chosen here.
- **Corrected 2026-12-23 (queue 20261223-1245):** "about 1 run seed in 50 would reach it" is wrong on this branch. No seeder calls either `_shortfall_reason`; no guard is added.
- **Answered by the owner, 2026-12-23 (was open):** the 10 worst-kept of 50 sizes carry 60% of the setup errors, 75% against 12.5%. Worst-kept is computed from the product file's own score, never a hand list.
- **Do not** plant a wrong case pack or net content, or move `product_master`, before that question and the readers' list are ruled.
  **Superseded 2026-12-23 for `product_master`:** both were ruled, and slice 6a moved it. Wrong case pack and net content stay off.

### 2026-12-22 — An MCB window runs one calendar month (ruled by the reviewer, for owner review)

Owner queue 20261222-2345. Corrects the entry below, which left the length empty, said not to type one, and gave A4.30 as the reason for a month.

- **Decision:** a window's `end_date` is the last day of its opening month. No spread and no draw.
- **Why:** a published source, not A4.30, whose monthly claim is a billing cycle and not a window's length. Crisp's listing of UNFI's chargeback codes (accurate as of 2020-06-19, read
  2026-12-22 by the reviewer through a fetch that returns extracts) says "Monthly promotions" and "They run for about a month". It is a vendor's page, so the tier stays B. UNFI's
  supplier agreement and KeHE's promotion calendar sit behind supplier logins and were not read.
- **Size:** at A4.13's middle rate and no lift, $417K / $564K / $697K of MCB, 1.28 / 1.39 / 1.49% of all gross. Offline.
- **Kept, checked by the reviewer:** the rate is A4.13's (that row is pinned but unsigned), and "feature week 1" is a one-week feature. A7.18's wording for both goes to the close table.
- **For slice 9, each a sized question first:** what the built trade adds up to against A4.14's 14%; and KeHE's bi-weekly chargeback, as SPS Commerce quotes it, against A4.30's monthly claim.
- **Do not** change the length, the six windows or the rate so that A4.14's sum or the 9% flow comes out.

### 2026-12-22 — The promo calendar is A7.18's; an MCB window has no length yet (U11 slice 4)

- **Decision:** `raw.promotions` holds A7.18's events at A3.10's depths and A3.24's funding. The distributors' windows sit in a new table, `raw.distributor_mcb_windows`
  (the 2026-12-20 ruling). Both come from `generation/seed_promo_calendar.py`; seed 0 has 874 events and 1,635 windows. The old random draw is gone.
- **What an event is:** a type, a depth, dates in whole scan weeks and a funding route. `promo_cost` is empty until slice 9 prices the units an event sells. The kept
  `promo_billback` deductions do not read this table and do not move; slice 9 replaces them.
- **Readings of A7.18, each reversible:** "feature week 1" is a one-week feature. The naturals' TPRs run grocery's 2 to 4 weeks. The 12-20 and 8-12 promoted weeks hold for each place on the
  shelf. Walmart has no weekly total, since its own count times its own length runs 12 to 32. Two sizes that share a place in a year share its events. Kroger's events open with
  its 4-week cycle and Whole Foods' with the month.
- **Types:** Walmart's are rollbacks at any depth, a deep cut elsewhere is a TPR (start ruling 2).
- **The mixes are dealt, not drawn:** 60/30/10 and 70/30 hold to within one event in every retailer-year.
- **A window's rate is A4.13's MCB rate, 10-15%, not a shelf depth.** A3.11 puts distributors outside the shelf series that A3.10's depths belong to.
- **Not built: a window's length.** No row gives it, so `end_date` is empty. `docs/sizing/promo_calendar.py` sizes four lengths. A calendar month is the recommendation: A4.30 claims
  MCBs by the month, and six months of twelve leave a size off deal half the year.
- **Why a chain's list counts only from its first doors:** Sprouts' list is planned from 2023 and its doors open in 2024. Without that rule most run seeds wrote an event in the week of
  2023-12-31, before a door existed. The listing check caught it.
- **Streams:** each account, year and draw has its own, so only `raw.promotions` moves in the shared step.
- **Do not** type a window's length, put MCB windows in `raw.promotions`, or fill `promo_cost` before slice 9.

### 2026-12-22 — U11 slice 3: a data_defect revision needs an item-setup error on its PO, else it takes another reason (ruled by the reviewer, for owner review)

Owner queue `20261222-2300-U11-data-defect-cuts-and-setup-errors`. Sized offline by `docs/sizing/data_defect_count.py`.

- **What each row counts.** A6.01 the errors: 25% of the setups with a registered day. A5.01, A5.03 and A5.08 the revision rows. A5.10's 20 is the weight a Cinderhaven row
  draws, not a count to reach; its text is provisional until U11's close.
- **The rule.** A row that draws `data_defect` keeps it only where its own PO carries a size under an uncorrected setup error at that partner that day; a whole-order row, where the PO
  carries any such line. Any other takes another of A5.10's reasons at their weights, on its own stream keyed by the PO and the row. It keeps its units and dates. No row changes PO.
- **What is written.** The rows that take another reason. Those that keep `data_defect` are held until slice 6a plants them with their errors and chargebacks in one commit. `STREAMS` and
  `raw.error_events` stay empty. A size at another line of the PO may be the cause: slice 6a puts the row on that line.
- **No count from the drawn errors is printed or written:** not the rows held, not the rows renamed, not the errors with no row. An aggregate of truth is truth (2026-11-09), which outranks the ruling's
  "print them". They stay in memory on each `Order`, for tests; no seeder has a truth-side route, and `tests/truth_store.py` is the validator's.
- **The rows A5.10's 20 draws, before any cause is looked for, on made-up shelves:** 253 of Cinderhaven's 1,160 (21.8%), 69 / 76 / 108 by year, 62 for the whole order. 125 are at an account and year
  where some line is expected in error: a ceiling, not the count.
- **Cinderhaven's own cuts, % of units first ordered, offline, off the rows as written:** 0.700 / 0.701 / 0.891 before, 0.801 / 0.858 / 1.106 now. A5.12 says 2.00 / 2.75 / 3.50 and stays an expected
  red. Rows waiting for slice 6a are not in it.
- **Setups with a day:** the window's, off each account's shelf log, while the account orders at all (so DPI's only in 2023); and the six 2022 launch setups the pinned trial dates, on their
  true day. The frame takes a date before the window from the `item_setup` stream alone. The rest standing on day one get none. A yearly reading takes the six by their consequences' dates.
- **Two clocks.** `SetupError.corrected` is the day the partner's file is right (A6.01). A `Fate`'s `detected` is the day Cinderhaven finds it (A6.10). Either may come first. An error triggers until
  corrected, found or not. `corrected` belongs in `truth`, which has no column for it yet: slice 6a adds one.
- **A6.09's "corrected before any financial consequence" does not fit the two clocks on this stream (open, for a ruling before 6a).** It needs the error found, then corrected, then the first line shipped.
  The next PO for the size comes at a median of about 10 days. Of 17.2 errors expected in the window, at most 1.3 (7%) can be both found and corrected by then; 3.4 are corrected by then, found or not. A6.09
  says 25%, 4.3. A6.07's 30% never found (5.2) can hold: finding is its own clock.
  **Corrected 2026-12-23** (the wait counted an account's door-groups as sizes; the figures above are kept as first written): the next PO comes at a median of about 4 days. Of the
  17.2 errors, 0.62 are corrected by then, found or not, and at most 0.02 (0.1%) are both found and corrected. Ruled 2026-12-23: see that entry.
- **A detection before the window (open, same ruling).** It would put a 2022 day in `raw.error_events`. The frame refuses it. 0.40 of the six setups' errors are expected still wrong on the window's
  first day, 0.25 of them found before it.
- **For slice 6a, not fixed here:** a held row takes no date or depth draw, so planting it will move the later draws of its own PO.
- **No data-defect short is built** and none is relabelled. **`MISSING_RATES` and the defect profile stay** until 6a: with the check digits they expect 52% of sizes defective, A2.14 says 20 to 25%, the dated
  setups give 2 to 6%. The owed list (`COVERAGE_KEYS`) names 6a.
- **Lines expected under a setup error:** 154 / 400 / 432 from the window's setups and 48 / 23 / 17 from 2022's six, 202 / 423 / 450 in all. `a622_feasibility.py`'s 262 / 482 / 701 for the window's is a
  ceiling, now labelled. The ruling's 10 / 6 / 4 for the six is low: it came from that script's made-up shelves, where every account carries every size and an account's lines are spread over all of
  them. The shelf log gives Walmart 6 sizes to share its lines, so each takes far more.
- **Do not** name `item_setup` in `STREAMS`, or write a `data_defect` row, before slice 6a (done 2026-12-23). Do not print, log or commit a count of the rows held or renamed, or cuts with the held rows added back.

### 2026-12-22 — A4.01's base on seed 0: 3.49 / 4.06 / 4.60%, twelve tables moved, the baseline fixture follows

- **Built:** seed 0 at 58d5d1f by `tests/seed_runs.py --seeds 1`. All 98 gates pass; 660 acceptance tests pass and 21 are red as listed, none unexpected. The bucket-3 checks owed
  by the entry below pass (mix, amounts, spike, no order deducted past its value), and no remittance is negative.
- **A4.01 reads 3.49 / 4.06 / 4.60%** against 4.50 / 5.25 / 6.00%. The expected-red entry carries it. It stays red until U11 writes buckets 1 and 2.
- **Twelve of 81 tables moved, each from the larger base.** Both deduction tables gain structural rows (+730, +232). Both chargeback tables keep their rows; short-ship
  chargebacks sit in the pool and rescale with it. Disputes and evidence are assembled from the deductions. Remittances net them off. `placement_costs` holds a slotting deduction's id,
  and ids are numbered by date. Post-audit claims follow their deductions (+4) and draw on the main stream just before `pack_records`, which shift with it.
- **`world_hashes_u11.json` is this one build's.** Its `platform` and `proof` say so.
- **Do not** read the fixture as a repeat run: that is `--repeat`'s, owed before U11 merges.

### 2026-12-22 — A4.01's pool is taken on gross invoiced of every channel; its check reads deductions and chargebacks (ruled by the reviewer, for owner review)

Owner queue 20261223-0015. Written before any run that reads the new check.

- **The base (a).** A year's operational pool is A4.01's rate on that year's gross invoiced on every channel (A1.03): $1.4625M / $2.1328M / $2.8031M on the
  registered curve. Retailers and distributors carry all of it, in proportion to what they are invoiced: 5.10 / 5.92 / 6.77% of it. Small accounts, own site
  and Amazon carry none. Main builds toward A4.01's rate on the carriers' own dollars, which is $173K / $242K / $318K short.
- **Why:** three signed rows read A1.03 with own site and Amazon inside (A8.01, A9.02, A10.11). Taking the pool on wholesale alone moves A9.02's EBITDA and the
  first supplier hold's year: the owner's alone, refused here. No signed row's value or text is edited.
- **What is built when the seeders run (condition 3, checked in `seed_all.py` and `seed_dtc.py`).** Own-site and Amazon orders are: `seed_dtc` commits both before
  the retailers' step starts. Small accounts are not (`seed_retailer` writes them after its deductions), and neither are the distributors when the
  retailers' step runs. So `seed_deductions.pool_base` reads the built online dollars and takes the rest from A5.38: a channel's own invoiced dollars grossed up
  for the small tier's registered share, plus the built online dollars split between the two channels at their registered shares. A8.01's share is not used.
  No factor is typed. An online table with no dollars in a window year stops the seeder.
- **The cost of that:** the split between the channels, and the small tier, are the registered ones, not the built ones. The checks divide by built dollars.
- **The check** (`tests/rate_queries.py`): the numerator is both deduction tables, by the day taken, and both chargeback tables, by their month. Each chargeback reason is
  one of A4.05's types: `short_ship` is short_ship, `late_delivery` late_otif, `receiving_discrepancy` and `damaged` damaged_unsaleables, `label_fine`
  label_pallet_asn, `pricing_error` pricing_error. A reason outside the table fails the check. The denominator is gross invoiced on all five channels, by year, each read as
  `company_character.CHANNELS` reads it (the level check had read ordered value). `ROOM` stays an eighth of a point.
- **A ruler correction, not a tuning:** two errors of definition. No rate, clamp, share, seed or tolerance moves.
- **Provisional, for U11's close table:** A1.03's clarifying sentence and A4.01's changed check.
- **Owed at the next seed-0 build, before this merges:** the expected-red entry's exact figures; U10's bucket-3 gates (mix, amounts, spike), no order deducted past its value,
  remittances not negative.
- **For slice 6a, not fixed here:** a late delivery draws a `late_otif` deduction and a `late_delivery` chargeback independently, one event fined twice; a shorted shipment draws both
  rows, but `in_pool` holds their dollars to one budget; the legacy product-data chargebacks are sized against nothing; a miscount's deduction is typed
  `short_ship`. One event writes at most one row of one type.
- **Do not** type 1.13, 6.77 or any other gross-up; leave a chargeback reason out of the table to help the check; or take the expected-red entry off before the close run.

### 2026-12-22 — A6.22's trigger events, one definition each, before the re-solve (ruled by the reviewer, for owner review)

Owner queue 20261222-2300. The spec's DECISIONS carries the full text; this is what `docs/sizing/a622_feasibility.py` reads. Written before the re-run on the base above.

- **Units.** Carrier damage: a shipment. Ship-notice error: a shipment that sends an 856, so EDI partners. Retailer miscount: a receipt line (this overrules the script's ROW mark on one a
  shipment). Distributor receipt discrepancy: a distributor shipment line, bucket 1, typed `receiving_miscount`; the thinnest of these, because no row names its type. Label
  misprint: a lot, read as 0.5% of lines until lots link to lines. Price-file entry: a SKU-quarter, not a deduction trigger. The 810 rejection: not a trigger in the window.
- **Item setup:** each shipment line of a SKU to a partner while A6.01's curve leaves the defect uncorrected, all four attribute classes. A2.14's standing defects are not a second trigger;
  the three "standing" readings are refused.
- **Setups made before the window.** Dates are registered for 2022's launches at their launch accounts only (the pinned trial's listings), so their survivors are counted. For the other 36
  sizes A7.24 says no more than "at least one pre-window quarter", and A7.25 gives a partner's tenure, not a setup's day: **no date, not counted, so label/ASN's events are a
  floor.** Distributors' setups of the 2022 launches have no date either.
- **No draw without a ledger row.** Bucket 1 outside the miscount is the partner's own error, no probability. Spoilage waits for slice 6b's lot expiry. Overage's event is A5.13's over-ship line, with no
  starting value in A6.22. Bucket 2's miscount, post-audit and other have no event in any row.
- **Open, for the owner, nothing chosen:** what prices a late deduction (A10.17's mean or A10.11's schedules); the rate of the retailer's stale price file; the rate of lines keyed at the
  wrong price tier. Pricing therefore has no countable event today.
- **Read on the base above (offline world, and scaled to seed 0's volumes; same verdicts).** Under the ruled readings no solved type is inside its bound in any year: late 0.44 / 0.41 / 0.33 against 0.80 to
  1.00; damaged 14 to 19; miscount 1.8 to 3.0; label/ASN 1.06 / 0.98 / 0.95 for ship notices against 0.35 to 0.65. The refused "standing defects, each line" would now pass all three years offline: it stays
  refused, its ground was never the fit. **Late priced by A10.11's schedules at Walmart and Kroger is 0.85 / 0.85 / 0.91, inside in all three years;** on the old base it was 0.76 / 0.77 / 0.82, and
  the ruling told the owner two years stay outside. The owner's question needs that corrected. The choice stays theirs.
- **Do not** mark a refused reading as anything but NO, or solve pricing on a rate no row gives.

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
  (2026-12-30: judged on the average of the datasets and off the list; see "A4.01 is judged on the average of the datasets".)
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
  (Correction, 2026-12-23: seed 0's drawn count and dollars were removed from this line. An aggregate of truth is truth,
  DECISIONS 2026-11-09. Ruling 20261223-1730 gives the registry's expectation.) Its entry leaves `price_invariants.OWED`; R7's "the ledger has injected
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

## 2026-12-22 — U11 slice 2: the injection frame and the three worlds

`generation/seed_error_injection.py` is the one way an injected error becomes a record. It plants none yet: `STREAMS` is empty.

- **Decision: `--skip-r7a` keeps the stale-price lines and their ledger rows, in all three worlds.** They are U9's price waterfall
  mechanism (2026-12-09), written by `seed_retailer`, not one of R7a's streams. Pre-injection is the same run with R7a's steps skipped,
  alike on every table those steps do not write. Taking the lines out would move the invoiced dollars that signed bands and the
  pre-injection checks read. So `truth.injection_ledger` is not empty before injection: it holds those rows and no other.
- **Switches:** pre-injection is `--skip-r7a --skip-r7b`, pre-corruption `--skip-r7b`, final neither. `--skip-r7a` alone is refused before
  anything is dropped. `--skip-r7b` has nothing to skip until the corruption pass lands.
- **Which A6.12 ratio a control reads** (`CAUGHT_BY`): price-book governance, pricing at order; three-way match, pricing at invoice; EDI
  reconciliation, ASN pre-ship; item-setup preflight, item setup pre-launch; deduction validation, duplicate deduction; PO
  acknowledgment, short ship at allocation or UOM at acknowledgment by the error; `none`, 1.0, since nothing is saved.
- **Six pairs of A6.26's map have no ratio in A6.12**, and are refused, not guessed: late_otif and overage with PO acknowledgment;
  damaged, spoilage, receiving miscount and overage with the receiving audit. Owner's to register before a stream plants them.
- **A6.07's two shares are solved, not tuned:** an error's chance of never being found is min(1, a x cost^-b), and a and b are the pair
  that expects 30% of a batch's errors and 20% of its dollars. An error not found yet at 2025-12-31 is in neither share (u7-start
  15(c)). A batch whose costs are too alike for both is refused.
- **An error corrected in time** costs A6.12's share, carried by its `raw.error_events` row; its other consequences are $0. The ledger's
  `expected_cost` is then the caught cost already, so Phase 4's mart must not multiply it by `cost_if_caught` again.
- **Read, not registered:** A6.10 gives no spread, so the lag takes the one A6.01 implies (median 90 days, 20% past a year). A6.17's
  day is even over the 90 days. A6.19 does not say which way a decimal or an adjacent key slips: an even chance each.
- **Schema:** `raw.error_events`; `truth.injection_consequences`; `never_detected`, `cost_borne_by` and `recurrence_of` on the ledger, NULL
  on the stale-price rows. `recurrence_of` is this slice's addition, so A6.17 can be tested. The CHECK that `preventable_by` is
  present (u7-start 16(a)) is not in the DDL yet: `write` refuses without it, and slice 12 adds the constraint.
- **Do not:** write an injected error past `write`, or add `raw.error_events` to `AWAITING_WRITER`.
- Session calls, for owner review.

## 2026-12-23 — U11 slice 8: the corruption pass, built and switched off

*Superseded in part the same day: the lot seam is on, and the gather test is ruled (the entry "the lot seam switched on").*

`generation/seed_corruption_pass.py` is the one way a record is damaged in transit. `DAMAGES` is empty, so it damages none yet.

- **Why off:** no row or ruling says which field of a co-packer's lot record is damaged, or what it then says. Asked in the owner queue,
  `20261223-1300-U11-corruption-lot-fields`. Until it is ruled, the final world equals pre-corruption.
- **Seams:** co-packer to ERP lot data only, at A6.25's 2%. The ERP to EDI translator is named and refused: it waits on U10's 855 and 856
  documents. No other seam is in the pass (start rulings 10 and 11).
- **What the code refuses:** a table's key, `lot_code` in any table, any field that holds a number (money and units), a seam with no ruling,
  and a world other than final.
- **The share is of all records crossing the seam.** Where only some can be damaged in the ruled way, those carry the whole share, each at a
  higher chance. If too few can, the pass refuses.
- **Where it runs:** after `seed_costing` and before the full dbt build, so the marts and the canonical gather read the damaged records.
- **Schema:** `truth.corruption_ledger` takes the plan's columns: `seam`, `defect_type`, `dama_dimension`, `target_pk` and `mutation` added;
  `row_key`, `cascade_parent_id` and `applied_order` gone (nothing read them). It holds no cost.
- **The reversal test:** `tests/three_worlds.py reversal pre_corruption` takes every recorded change back on the built final world, compares
  it with the noted one, and rolls back. The marts are left out, since dbt built them from the damaged records.
- **What a lot's damage would move:** no model beyond its staging view, no canonical key and no first-order figure. Cost of goods reaches
  runs through `lot_code`, which the code refuses, and `run_id`, so no ruling may name `run_id`.
- **Open:** the plan's test that the canonical gather differs between pre-corruption and final cannot hold on this seam, because the gather
  never reads the lot table. The run order is tested instead; the rest is in the same question.
- **Do not:** print, log or commit a count or share of what was damaged, or name a seam in `DAMAGES` before its damage is ruled.
- Session calls, for owner review.

## 2026-12-23 — U11 slice 8: the lot seam switched on (ruling 20261223-1300, by the reviewer, for owner review)

- **The damage:** a co-packer's `produced_date` arrives with its day and month swapped. Only a date that can be swapped is damaged, and
  only where the swapped date falls before the lot expires. Ledger values: `rc1`, `date_auto_format`, `consistency`.
- **The share** is A6.25's 2% of all lots, in expectation. The swappable lots carry all of it.
- **Closed on this seam:** `expiry_date`, `sku`, `run_id` and `units_produced`. The code refuses `run_id` by name, in any table, beside `lot_code`.
- **It can be found:** a clean lot's `produced_date` is its run's `completed_date`. An acceptance test holds, pass or fail, that the lots
  that disagree are exactly the ledger's, and that none does once the ledger is taken back.
- **The gather test, restated:** `sql/canonical_gather.sql` answers the same on pre-corruption and final while the ledger names no table it
  reads, itself or through a dbt model. Its tables come from the SQL text. A ledger that names one fails until a ruling says what must differ.
- **Owed by U11, on that condition only:** the plan's old "the gather must differ" test, for the first seam whose table the gather reads.
- **The costing characterization test** (`test_seed_costing_moves_nothing_but_due_and_paid_dates`) is marked pre-corruption, and its fixture is
  not re-recorded. No seed run selects tests by the `world` marker: both runs build the final world and run every acceptance test on it. So the
  test takes the recorded damage back first, in its own transaction, and still runs at seed 0 in both.
- **All three world tests are in `tests/acceptance/test_r7_ledger.py`,** the costing one moved from `test_generator_parity.py`, which never reads
  truth. `TRUTH_READING` is unchanged.
- **Seed 0's baseline** is re-recorded once for this: one table, `costing.dim_inventory_lots`, its hash only, the same rows.
- **`tests/three_worlds.py`** notes and compares what the gather answers on each world, beside the tables.
- **Do not:** print, log, gather, commit or report a count of lots whose produced date disagrees with their run: it is the ledger's count. Do not
  re-record `costing_world_u9.json` to pass that test.

## 2026-12-23 — The ledger's last day is every stream's, and a cost not known yet is empty in raw (U11)

Owner queue 20261223-1530, ruled by the reviewer, for owner review. Amends 20261223-1700, point 2. Both switches stay off and no table moves.

- **One end for every stream, `seed_error_injection.LEDGER_END` (2025-12-31).** No injected error has a later error day, and no charge is written in the window for an event after it. An error on or before it that is
  not found by it is "not found yet". This is not the refusal in ruling 1700: it reads the error's own day, known before any draw, and never where its cost falls.
- **`check_error` refuses the error; `check_charge_days(stream, event_days)` refuses the charge.** Every stream that writes a charge calls it with the day its error carries, not the day the charge is posted.
  `test_no_stream_plants_an_error_or_a_charge_after_the_ledgers_last_day` runs over `STREAMS`, so a new stream fails until it adds its own planted January event.
- **Over-ship:** no line that leaves after that day ships over (`candidates`). **Reading of A5.13:** its base is the lines that leave in the calendar year. The registry row does not change. The rate and
  the entry channel are still those of the PO's year, so a December PO that leaves in January 2024 or 2025 takes the older year's.
- **For the close table:** "The window's last two days (1 and 2 January 2026) carry no injected error and no charge. About half a slip a world is not drawn." The charge meant is one for an event on those days: a label
  charge can still fall on a load that arrives then, for a setup that has been wrong since 2025.
- **`raw.error_events.financial_impact` may be empty,** only while `resolution` is (a check in `sql/raw_schema.sql`). 0.00 says "cost nothing"; empty says "not known yet". Where raw holds part of the cost, the row carries that
  part and stays open. Truth keeps the whole cost, its resolution and `not_in_raw`. `r7_ledger_check.unreconciled` takes the marked dollars as `to_come`, and an empty amount with no mark still fails.
- **The consumer pass is told** the column may be empty.
- **Do not** write 0.00 for a cost still to come, or give a stream an end of its own.

## 2026-12-23 — U11 slice 5, round 2: over-shipped loads made ready, still switched off (ruling 20261223-1345, by the reviewer, for owner review)

**The switch is one line:** `ON` in `generation/seed_over_ship.py`. It covers everything here; the slips' ledger rows also wait for the last ledger step's own switch (below). It stays off on
main until the owner signs U11's close table, and the seeders refuse to run with it on until `RETURN_WAIT_DAYS` and `RETURN_CWT` are vendored.

- **An online order at a shelf a load emptied waits,** and ships before anything else from the first stock received after it. Whole orders wait where
  the count allows, the last ordered first. No sale is lost: a run in which one would be stops.
- **What `costing.fct_lot_shipments` says of it:** the lot is the later one it left from; `sold_on` stays the order's day, so its revenue and cost stay in
  that month; `ship_date` is the first day of the week it left in. No other online row has a `ship_date`. No raw online table shows the wait.
- **Not slice 8's damaged date:** that mark is a lot whose `produced_date` is not its run's `completed_date`. A unit that waited is one sold before its
  *run* completed. Every test here asks the run, never `produced_date`.
- **Sized in expectation, 2023 / 2024 / 2025** (`docs/sizing/over_ship_return.py --walk`, A5.41's 3 and 7 days, found 3 days after shipping, one slip at a
  time times its chance): 228 / 599 / 1,007 online units wait, of about 320K / 422K / 482K; the longest wait is 3 weeks. Shipped in the next calendar year:
  1.1 / 6.1 / 4.5 units. Effect on cost of goods: $0.00 / $1.91 / $0.62. Not simulated: a wait a one-case slip causes, and two loads of a size out at once.
- **For the close table, same basis:** kept cases at manufactured cost $716 / $1,038 / $1,398; gross lost on orders left short $7,300 / $18,348 / $32,227;
  return freight at A5.40 $9,496 / $17,304 / $21,805.
- **`raw.wholesale_returns`** is the warehouse's log of goods sent back: shipment, size, units, day, weight, freight. It names no reason. Empty while the
  switch is off, and seed 0's baseline gains it so, by hand: no other hash in it changes. The empty-week rule now reads the day goods were back from it, and no registered wait.
- **Readers price what a line ordered, never what a load sent:** `least(units_shipped, units_current)` in A1.01's, A4.14's and the leakage band's
  readers and in the two fill readings, so one line's extra no longer hides another's short. `units_short` stops at 0 in both shipment-line marts. With the
  switch off nothing ships above its order, so none of these moves.
- **The integrity suite's "lot balance increased"** allows a rise only up to what raw shows sent back in the week before.
- **`OVER_SHIP_SEED` is 1104.** 1102 is the corruption pass's seed and 1103 the setup charges'. Nothing had been drawn with it. `test_no_two_seed_constants_share_a_number`
  (`tests/test_u9_streams.py`) now holds every seed constant apart: the test beside it reads `init_rng` calls only and never saw a `keyed_rng` stream.
- **With slice 6a merged:** a line a load cut to nothing draws no label charge, since nothing of it shipped. The returns step (4.2) and the setup-error step (4.4) read and write no
  table in common.
- **A6.12 for a caught overage** is one dispute's labor over the mean deduction (ruling 20261223-0130), computed from A4.12, A9.05 and A10.17, and refused
  outside A6.12's floor and 1. Units keyed as cases and caught at acknowledgment keep A6.12's registered ratio. A late or miscount row takes the same
  labor when its slice writes one; not built here.
- **The slips' ledger rows are named here (`seed_over_ship.named`) and written by the last ledger step** (rulings 20261223-1700 and -1730, by the reviewer, for owner review).
  The stream `over_ship` is in `seed_error_injection.STREAMS` and `seed_error_ledger.STREAMS`. It names nothing while the loads' switch is off, and the step writes
  nothing while its own (`LEDGER_ON`) is. A slip that shipped is never `corrected`, and A6.09's text for the close takes in the slips.
- **A load still out on 2025-12-31** gets its row, dated the day it shipped, at A5.40's freight for 2025. `not_in_raw` gives the reason, on its shipment line. Raw holds no dollar of it:
  no row in `raw.wholesale_returns`, and if it was found by then its `raw.error_events` row is open, with no amount and no resolution (next entry).
- **Always hidden beside always found:** `hidden_chances` leaves both out of its solve, at chances 1 and 0, and both count in A6.07's two totals. An error marked as both is refused.

**Owed by U11:**
- The last ledger step's switch, `seed_error_injection.LEDGER_ON`, off until A6.07 is solved over the whole ledger. Until then no over-shipped line has a ledger row, and
  `test_every_line_shipped_over_is_a_row_in_the_ledger` is red in a world with loads.
- No row gives the stock a third-party warehouse or Amazon holds. An online order is never late for a plant shortage in any raw table.
- Done 2026-12-24: A9.01's freight line reads `raw.wholesale_returns` (`tests/freight_line.py`).
- A load is last in its week. No row orders the shipments inside a week.
- The cost of the cases partners keep is in the built cost of goods and in no row.
- Slice 6a: a receipt with units over carries no `discrepancy_reason`. The overage fee is built and off (`OVERAGE_FEE_ON`). A6.21 counts these receipts among its discrepancies.
- Every over-shipped load returns whole. Each 10% not returned would be about $6K / $12K / $14K a year at cost.
- A case-pack load is found on the median day. No row gives the spread of a dock's count.
- `sql/canonical_gather.sql`'s fulfilment keys and `scripts/query_canonical.py`'s "SHIPPED WHOLESALE $": two questions of 2026-12-24, "Over-ship: the freight line".
  The rest of both is done. `fct_retailer_receipt_lines` compares received with shipped, which is right.
- PO-date ties in who goes short break by channel name, then order.
- **Do not:** price a line on `units_shipped` alone, or read `produced_date` to ask whether a unit was sold before it was made.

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
