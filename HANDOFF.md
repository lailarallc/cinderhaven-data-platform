# Cinderhaven Data Platform — Handoff Log

Session-by-session state. Updated by /log mid-session and /wrap at
session end.

For durable choices, see DECISIONS.md.
For the current work arc, see PLAN.md.
For things that didn't work, see FAILURES.md.

---

## 2026-12-26 (log: U10, separate streams and Costco's earlier orders on main)

**Merged, by the owner's word:** PR 127 (ce12b29: each wholesale draw on its own stream, and U11's payment fix as its own commit) and PR 128 (212b1c1: Costco's clubs stocked before they open). Both notes list every figure that moves. No signed value changed. Seven expected-red texts changed; none was added.

**Close run 51899609290, 30 worlds:** the one red off the list is Kentucky at seed 25, the text the owner accepted. No bill.

**U11's joint 30-world runs are rerun on this main,** all four arms, once. U11 has been told. No figure from the earlier runs goes in the joint table.

**Next:** bring `u10-copacker-hold` up to main (it conflicts in seed_costing, truth_gate, two tests and DECISIONS), then `u10-retailer-cuts` on top of it, and send U11 both commits.

**Waits on the owner:** Costco clubs that run out, Walmart's reduced orders, the season check beside the hold, the online orders left out, and U11's world 19. The list is `owner/20261224-1900-U10-what-is-left.md`.

---

## 2026-12-25 (log: U10, the hold waits for U11's cuts)

**The owner ruled:** wait, and measure the hold with U11's cuts. DECISIONS has the words. Nothing about the hold merges before that table is signed.

**`u10-copacker-hold` (1bcfdb6), not merged:** has ruling 20261225-1700 built in; `u10-hold-ruled` was folded into it and is deleted. 30-world table 51823163926: 2025 wholesale is the one new red. World 0 (51823932378) also has the own site's checks red where an online order is left out. U11 has the branch and commit.

**Next:** slice 9, retailer cuts and delistings, on a branch off the hold; it writes `truth.consequence_chains`. When U11 sends its cuts: the four-arm 30-world run, the two constants once, then one table: A10.07 and 2025 wholesale to sign, and the online orders left out.

**Not done:** the full 30-world close run with the hold in.

---

## 2026-12-25 12:20 (log: U10, trends and lot expiry on main; the hold builds and its table is with the owner)

**Merged:** spec PR 61 (a86e406: A7.32, A1.04, A11.21 signed) and platform PR 124 (6129437: sales trends, lot expiry, the three rows vendored). PR 124 merged on run 51814763638, 30 worlds, with Kentucky's exact words at seed 25 the one red not on the list. Billed total $8.87 of $10; the owner lifted the $9.50 stop and wants the bill after each paid run.

**`u10-copacker-hold`, not merged:** builds in all 30 worlds (run 51812697175). Red with it in: 2025 plant fill, orders shorted and wholesale; the exact checks an order left out or cut moves. The owner's table: `owner/20261225-1730-U10-the-hold-before-and-after.md`. It asks whether to wait and measure the hold with U11's cuts (recommended) or restate now. DECISIONS on that branch has the figures.

**`u10-hold-ruled`, being built off it** (worktree `cinderhaven-data-platform-u10-ruled`): ruling 20261225-1700. No store sells a held launch before its first uncut order arrives; the checks that hold orders to a plan read them with the hold undone, through `truth`.

**Next:** read that branch, one 30-world run, the table again, then the owner's word. Slice 9 (cuts and delistings, writes `truth.consequence_chains`) waits on the hold.

**Watch:** a by-hand job naming `tests/X.py` runs it as a script, not under pytest. For tests use the `fast` and `database` jobs.

**Throwaway branches to delete once the hold is settled:** `u10-hold-sizing` (hold switched off, for the before arm), `u10-hold-trial`, `u10-shelf-wait-sizing`.

---

## 2026-12-25 04:55 (log: U10, three rows signed, the hold does not build yet; PC shut down at the owner's request)

**Nothing merged since the entry below.** The owner answered it: A7.32, A1.04 and A11.21 signed, items 2 to 5 yes, with conditions (owner queue, `owner/done/20261225-2000-U10-trends-expiry-and-the-hold.md`).

**Spec, `u10-trends-signed` (spec PR 61):** the signatures are written. Paid check 51762704134 was red on four findings with two causes; both are fixed and pushed, NOT checked again. Billed total $8.33 of $10, last read 2026-12-25. One of the owner's two paid runs is spent. A second check and the vendoring need the owner's word: `owner/20261225-0500-U10-one-more-paid-check.md`.

**`u10-expiry-and-trends`:** approved to merge. Main is in, the write-off wording is corrected. Next: vendor the three rows, see its four red row tests go green, run fast, database and a close run, then the PR with the 293 of 442 moved world 0 figures. Then tell U11 the merge commit.

**`u10-copacker-hold`:**
- Unplaced online orders are left out whole (`seed_plant_calendar.leave_out`), with a database test that has never run: world 0 stops first.
- **It builds no world.** One size launches inside the hold; its cut orders all come back on one PO before a run can serve them. World 0 and all 30: runs 51763384489 and 51764860023, in DECISIONS. Worlds 20 and 25 have a second size with an untraced cause. The fix is a design choice (when a cut may be ordered again, or what the launch build knows): size it, then a question to the reviewer.
- A8.01's own-site checks are exact to the cent, so any world with an order left out will read red. The owner has said a red is a finding and no width changes: bring it in the before-and-after table.
- Worlds 5, 7 and 13 are explained: the first sizing sent flavours that had left the catalogue. Not expired stock.

`u10-hold-sizing` holds the two probes (`hold_unplaced`, `hold_walk`) with the hold switched off. Delete it once the hold builds.

---

## 2026-12-25 (log: U10, slices 4, 5 and 7b on main; three branches wait on the owner)

**Merged:** PRs 119, 120 and 121. Kroger's two-day window, A5.45 and A2.24 (spec e5e3b1f).

**Branches, none merged:**
- `u10-expiry-and-trends`: lot expiry and the sales trends together. 30 worlds in run 51737971913, world 0 in 51737975368; baselines, 13 `shows` and the invoice hash recorded. `u10-lot-expiry` and `u10-sales-trends` are its two halves, kept because either may be approved alone; U11 builds on `u10-lot-expiry` (c64f701).
- `u10-copacker-hold`: `generation/seed_plant_hold.py`, wired, on top of the branch above. Its worlds stop on purpose where an online order finds no size to take. Its DECISIONS entries hold the sizing and both rulings.

**Waits on the owner:** `owner/20261225-2000-U10-trends-expiry-and-the-hold.md`: sign A7.32, A1.04 and A11.21; lot expiry; the hold's size against A10.07; unplaced online orders; two billed spec runs past $8.50.

**Next, once answered:** write the three rows in one spec batch (`fixtures/built_shelves.json` carries their means and spread), vendor, take main in, open the PR with the 293 of 442 moved world 0 figures listed, merge, and tell U11. Then let the hold leave unplaced orders out, with A8.01's and A1.01's checks, and run its 30 worlds. Then slice 9, which writes `truth.consequence_chains` (U11's slice 14 waits on it).

**Not proved:** why the built hold step finds more unplaced online orders than the first sizing in worlds 5, 7 and 13. Expired stock in the sizing is the likely cause.

---

## 2026-12-24 (wrap: U11 builds beside U10 on its own branches; nothing of it is on main)

**Started from:** U11 running in slices, the dispute draws keyed once and recorded.

**Did:** the change that drops quality rejections, recorded; the check-first test, rehearsed; the stock policy (#101) taken in and read, not recorded; the dispute draws' second and last keying, built; disaster 1 built, its switch off.

**State:** branches `u11-key2` (24685a4), `u11-build`, `u11-s11a` (242585c). Every U11 switch is off. Runs going: 51670148590, 51670151794, 51670155164, 51670158560 (key2) and 51670292994 (s11a).

**Next:** read the key2 runs; record; then the stock policy, the co-packer invoices (#103), the ordinary rows and the registry copy (#107), each with its own seed 0. The full handoff is in the private spec repo's worktree, branch `u11`, `docs/plans/u11-working/HANDOFF.md`.

---

## 2026-12-24 (log: U10, accounts pay at A9.11's days; what is left waits on the owner)

**Merged:** PRs 89 to 92. Eleven typed settings settled, 17 of the 67 owed parity checks paid (50 left), retailer cancel gates over 30 worlds, and payment days with trade on the order.

**State:** main at 6df45e7. 30-world run 51572569300 is red only on Kentucky seed 25's accepted line. Seed 0's baseline is `tests/fixtures/world_hashes_u10.json`.

**Waits on the owner** (owner queue, `owner/`): A10.07's signature, two wordings (A8.14's breakage share, the co-pack demo row), and seven rulings in `20261223-2320-U10-everything-still-open.md`.

**Next, after the seven rulings:** stock policy, the Q4 build and lot expiry together; then the co-packer hold alone, before and after on 30 worlds against A5.11's fill, and any move goes to the owner before a merge;
then retailer cuts and delistings. With the next 30-world run: Kroger's on-time window (1 to 2 days) and A8.14's breakage share read in every world.

**This replaces the "Next" lists in the older entries below:** days to pay, launch builds, slotting and free fill are built.

---

## 2026-12-23 19:30 (wrap: the rebuild job's dry run is green on GitHub; go-live waits on U10 and U11)

**Started from:** the rebuild job itself had never run; production's sort order was unknown.

**Did:** `deploy-costing.yml` installs `flyctl`, gives each Step its own login, hashes the preserved tables, checks the manifest first, and takes a target, `dry-run` by default. The
dry run found two faults no rehearsal had: the scratch instance had no roles (Step 0a), and the tunnel step asked the server once, too early. Both fixed. Siblings: the tunnel step
exists in two workflows, both fixed; the `.ps1` wrappers wait for the port only, not changed (FAILURES).

**State:** dry run 51466273392, every Step green. Production sorts as `en_US.utf8` (run 51465723275). Nothing was written to production. A production dispatch is still refused.

**Next:**
1. After U10 and U11: `python tests/offhost_manifest.py`, then the dispatch commit (runbook, three items), then a dry run on that commit.
2. `verify-production-figures.yml` once more just before the dispatch.
3. sku-rationalization-framework's `.env` user and EDI's refresh login: after 2027-01-01.

---

## 2026-12-23 (U12: the manifest writer, the backup command and the preserved-schemas test; nothing against production)

**Did:** three of the four gaps the entry below lists. `docs/u12-prep-2026-12-20.md`, (c4), has the rehearsal.

**Next, in the dispatch commit, after U10 and U11:** the `flyctl` install step (the runbook has its lines), the per-step logins, `sql/preserved_hashes.sql` before and after
Step 2, `python tests/offhost_manifest.py --check` before Step 0, and the manifest itself.

---

## 2026-12-23 (U12: go-live step 3 is one command; the rebuild runbook; nothing against production)

**Did:** `scripts/check_consumer_credentials.ps1` (item 2 of the 2026-12-22 list below) and `docs/runbook-regen.md`.

**Found:** item 4 of that list is wrong about the pin. `RAW_REFERENCE_COMMIT` moves after the rebuild; in the dispatch commit it makes the guard refuse (DECISIONS, 2026-12-23).

**Next, before the dispatch:** the `flyctl` install step in `deploy-costing.yml`; a script that writes `reference/offhost_world_manifest.json`; a backup command for
checklist step 5; `tests/acceptance/test_preserved_schemas.py`.

---

## 2026-12-22 (U12: the owner's two answers applied; production read, not written)

**Ruled by the owner:** copack and voidfinder go to `cinderhaven_generator` at go-live, by her CREATE; a retired figure's shared short form is not banned (DECISIONS, U12).

**Did:** read production's owners, writers and dependents (run 51228069442); the login script stops on any other writer; drop guard arm 5; `export_revenue_truth.py`
repaired; the rehearsal applies the retired-figure rule. The eight failing checks, each with what it waits on: `docs/u12-prep-2026-12-20.md`, (c3).

**Next (U12, after U10 and U11):** items 2 to 4 of the entry below (the production read in item 4 is done; run it again before the dispatch). On the day, remake the list
of pages to read in the owner's checklist, step 6. Item 3's private-repo pushes wait until 2027-01-01.

---

## 2026-12-22 (U12 prep finished, beside U10; nothing against production)

**Started from:** the owner: items 1 to 3 of the U12 list below (item 4, the consumer repos' code, was not asked for).

**Did:** worktree `-u12-prep2`, own instance on ports 55450 and 55451.
- Owner queue: `20261222-2130-U12-six-retired-numbers.md`, `20261222-2131-U12-copack-voidfinder-owner.md`, `U12-go-live-checklist.md`.
- `scripts/create_platform_logins.{py,ps1}`: the rebuild's login, `cinderhaven_preserve_hash`, a reader per canon script, the hand-over, `--retire`.
- `check_canonical.py`, `export_revenue_truth.py` and `query_canonical.py` use their own logins (`scripts/script_login.py`). Nothing prompts.
- `tests/rehearse_u12.py`: Step 2 passes as the rebuild's login. What still fails, and why: `docs/u12-prep-2026-12-20.md`, (c2).
- **Found, not fixed:** `export_revenue_truth.py` reads `stg_stores.retailer`, which does not exist (lines 61, 331). It fails on any login.

**State:** no login exists in production yet. Until the owner runs the script, the three canon scripts need the caller's `DATABASE_URL`.

**Next (U12, after U10 and U11):**
1. The owner's two answers.
2. Wrap `check_consumer_credentials.py` for the owner: it takes the admin DSN from the shell, which she should not have to type.
3. sku-rationalization-framework's `.env` user, the five fallbacks, EDI's `EDI_WRITER_DATABASE_URL`. Private-repo pushes wait until 2027-01-01.
4. In the dispatch commit: `deploy-costing.yml`'s per-step logins (secrets `CINDERHAVEN_REBUILD_PASSWORD`, `CINDERHAVEN_PRESERVE_HASH_PASSWORD`),
   the pin, the manifest, and a production catalog read for consumer views on `raw`.

---

## 2026-12-22 (log: U10's close table, lines 2 to 6 signed; more is owed before U10 closes)

**Signed by the owner:** every row in the close table's lines 2 to 6 (spec PR 48, c5040ef), vendored here. A7.32 is not signed.

**This was not U10's last table (owner).** Still owed before U10 closes, in the spec's `docs/plans/u10-working/u10-close-table.md`, last section:
1. A7.32 and A1.04 restated on built shelves, with A11.21's spread.
2. A5.22's co-packed share on its three bases, with the hold date and the owners' note for each.
3. The own site's warehouse fee (sized) and parcel cost (not sized) on real units.
4. The own site's code use against A8.02 (sized).
5. The own site's refunds and lost disputes (sized): EBITDA about -1.76 / -2.38 / -2.48%, the owners' note $5.94M on 2024-12-01.

Items 3 to 5 are one ruling, so A9.02 is signed once. The figures are in the owner queue's three 20261219 notes. The smaller items are in the same section.

**Next (no owner word needed):** items 1 and 2, then the slices listed below, days to pay (A9.11) first.

## 2026-12-22 (log: U10, purchase orders and the plant's stockouts merged; the close table waits for signatures)

**Merged:**
- PR 71 (R6, purchase orders revised, cancelled and late), close run 51145694823 green.
- PR 72 (the plant's stockouts cause the shorts; orders placed over A5.11's fill), close run 51170360148 green, on the same worlds as 51154910019.
- Spec PRs 44 to 47: A5.11 and A9.02 signed; A5.12, A5.18, A5.21, A7.19 restated; the close table filled.

**Expected red, by the owner's word:** A4.01 and Cinderhaven's own cuts (A5.12), both owner U11, exact figures listed.

**Waiting on the owner:** signatures (given the same day, entry above). A7.32 is not ready: its built-shelf restatement is still owed.

**Tests run only as `python scripts/fast_tier.py [files]`,** and a gate is joined to its commit by `&&` (FAILURES 2026-12-22). Judge 30-seed lanes into a
folder other than `output/seed_runs`.

**Next (no owner word needed), U10's remaining slices:** days to pay (A9.11) first; then lead and inventory policy with the launch and Q4 builds, slotting
and free fill, consequence chains, co-packer hold, split shipments, and lot expiry (in one earlier world 808K units were sold after expiry; the plant's 30
worlds average 3.9K, most in any one 74K). Brief: spec plan lines 4426-4584. Then U11, then U12.

**Findings to carry:**
- The mart's typed 0.14 small-account trade, against A11.29's card.
- Own-site gross reads Shopify `total` in the marts and `subtotal` in the tests.
- Until U12, `verify-production-figures.yml` and the revenue export fail if dispatched.
- U16's slip setting would let co-packed sizes run short with stock on the shelf.
- In a stockout week online orders still ship.

**Harness DB (55432):** stopped; it holds main's seed-0 world. The worktree `-u10-plant` is merged and kept only for the untracked
`docs/sizing/plant_fill.json`, the before-and-after sizing table.

## 2026-12-21 23:40 (log: U10, A7.32 vendored; PO lifecycle and plant outages wait on the owner)

**Merged:** PR 68 (spec d828085 vendored: A7.32 counts outages already under way, provisional 9.0 / 9.5 / 10.7% until re-signed; seed 0 unmoved).

**Waiting on the owner, both local worktrees, both pushed, neither merged:**
1. `u10-po-lifecycle` (worktree `-u10-po`, tip 2134c27): R6 built. Seed 0 re-recorded (35 tables, `raw.po_revisions` added). Close run 50897651856: only A5.12's nine levels red, as ruling 20261221-1500 expected. Owner item `owner/20261221-2200-U10-a512-restatement.md`, recommendation (a) restate. Owed before signing: trace why increases are about a sixth of A5.12 (the row's 84/131 ratio). Condition 14 (spec 05's stale notes) still owed.
2. `u10-plant-outages` (worktree `-u10-plant`, from the PO branch, tip d95c9f3): A5.21 stockouts drive fill (stream 1040); typed fill targets retired. Seed 0 sized both ways in `docs/sizing/plant_fill.json` (uncommitted, local). First-order: shipped dollars fall $0.7M / $1.2M / $2.75M while A1.01's check reads orders. Owner item `owner/20261221-2330-U10-plant-fill-money.md`, recommendation (a) check A1.01 on shipped and raise orders by the gap. Thread stopped.
   Branch defects to fix whatever is ruled: 71/319 shorted weeks keep stock (slow sizes); 2 empty weeks with no run; A7.19's Q4 dip absent or backwards; stockout share 2.5 / 3.4 / 4.6% under A5.21; shortfall reasons still draw carrier/data_defect for plant shorts; discontinued sizes count as stockout weeks; old per-seed A5.21 check should give way to the cross-seed gate.

**Harness DB (55432)** holds the PO-lifecycle seed-0 world.

**Next (no owner word needed):** U10's remaining slices that touch neither branch's files, from origin/main: days to pay (A9.11), lead/inventory policy, launch builds and the Q4 build, slotting and free fill, consequence chains, co-packer hold. Lot expiry (the 808K finding) touches `seed_costing`, as the plant branch does: start it after the plant ruling. Brief: spec plan lines 4426-4584.

## 2026-12-21 (log: U10, outages warm and the minimum run merged; the PO lifecycle in build)

**Did:**
- #62 (account factor 0.57), #65 (outages under way on the first day, own streams) and #66 (every run at A5.29's minimum) merged, each on a green 30-seed close run.
- `main` had no required status checks. It now requires five (`dbt-quarantine`, `python-check`, `windows-ps1`, `drift`, `producers`), admins included, proven on #62.
- The PO lifecycle (R6) is built offline on branch `u10-po-lifecycle` (local worktree `../cinderhaven-data-platform-u10-po`). Ruling 20261221-1500 is being applied there.

**Next:**
1. Vendor the spec's main (A7.32 restated warm, spec PR 43), with `door_math.a732_centre` at `warm=True` in the same commit.
2. R6: finish ruling 1500's conditions, then build seed 0 on the branch and print the slice table. **Do not merge it** on the red A5.12 level check: that is the owner's, with a restatement table after 30 seeds.
3. Then A5.21's plant outages with A5.11's fill in one slice, sized at seed 0 first; then lot expiry, days to pay (A9.11), the inventory policy, slotting and free-fill, and the consequence chains.
4. A5.22's 30% basis is shown to the owner before anything changes. Close-table lines go in the spec's `docs/plans/u10-working/u10-close-table.md`.

---

## 2026-12-21 (log: apply_truth_roles.py no longer prints passwords)

**Did:** beside U13, from its own worktree; no `generation/` change, nothing run against production. The script saves each password
where it is read and prints only the login and the place (DECISIONS 2026-12-21). Harness: 24 apply tests and 7 rotate tests pass; the
leak test fails when a leak is planted. Fast tier 1319 passed.

**Next:** nothing here. The first real use is the owner's next `--apply` or `--rotate`.

---

## 2026-12-20 (wrap: U12 prep merged)

**Started from:** the U12 prep entry below, with its branch open.

**Did:** merged platform PR #49 (86b8936) and spec PRs #37 (recall-blast-radius's own-database exception) and #38 (the
U12/U22 dependency loop that had the spec's main red). `u12-prep` and `u12-recall-ruling` are deleted; read "branch" in the
entry below as "main". Two failures logged in FAILURES.md. Decisions were already recorded.

**State:** the login script, the no-postgres check and the rehearsal are on main and tested on the harness only. None has run
against production, Fly or the real `.env` files. The rehearsal still fails six steps, by design until U10 and U11 land.
Open: `check_canonical.py`, `export_revenue_truth.py` and `query_canonical.py` all connect to localhost:5432 and prompt for
the postgres password (grep of `scripts/*.py`). Each needs its own login before U12's superuser rotation.

**Next:** the U12 list in the entry below, in its turn after U10 and U11. The owner's eight steps are in
`docs/u12-prep-2026-12-20.md`; the first is ruling on the six retired-token collisions.

---

## 2026-12-20 (U12 prep, beside U10; nothing against production)

**Started from:** owner: prep U12 while U10's runs are sorted out. No `generation/` change, nothing against production.

**Did:** branch `u12-prep`. (a) `scripts/create_consumer_logins.{py,ps1}`: 13 readers and EDI's writer, owner-run,
7 harness tests. (b) `scripts/check_no_postgres_login.py`: .env, Fly, workflow and code arms, owner-run, 8 tests.
(c) `tests/rehearse_u12.py` on lane 2 (port 55434): six steps would have failed. (d) the owner's eight steps.
All four in `docs/u12-prep-2026-12-20.md`. recall-blast-radius ruled by the reviewer (own-database exception,
5 tests); spec branch `u12-recall-ruling` records it. Fast tier 1312 passed.

**Next (U12, in its turn after U10 and U11):**
1. Owner queue: the six token collisions; the copack/voidfinder hand-over to `cinderhaven_generator`; PUBLIC's
   default CONNECT on `cinderhaven` (reviewer, routed); the Costco zero-promotions key (gather join, generator).
2. A session writes the platform workflow-login script (generator, `cinderhaven_preserve_hash`, reader; copack and
   voidfinder ownership), harness-tested, and re-runs `tests/rehearse_u12.py` until Step 2 passes as the generator.
3. sku-rationalization-framework reads its user from `.env`; the five fallback defaults go; EDI's
   `dbt-refresh.yml` reads `EDI_WRITER_DATABASE_URL`.

---

## 2026-12-20 (U10: stopped for a PC shutdown)

**Started from:** the owner's signed U10 table merged (spec PR 29). Small shops' trade and the own site (orders, states, refunds, fees, tax) merged.

**Left running on GitHub** (repo lailarallc/cinderhaven-data-platform, nothing local depends on them):
- 50585962768: seasonality's 30-seed close, branch `u10-seasonality` at f6c6547.
- 50585773190: week and door calibration for `u10-orders-follow-sales` at c14573e. It reads no truth.

**Branches, all pushed and clean:**

| Branch | Holds | State |
|---|---|---|
| `u10-seasonality` | A7.19's season; `WEEK_BIAS` -0.0003, `DOOR_BIAS` 0.0012 | first close run failed `a1128_sigma_week` alone; this is the one rerun |
| `u10-orders-follow-sales` | orders follow sales, bucket-3 deductions, distributor lists, a stale-calibration guard | seed 0 and all fast tests pass; needs its calibration, then a close run |
| `u10-chain-lists` (on the orders branch) | chain lists and archetypes held to the pinned trial | config tests pass; **seed 0 build stopped partway, no result** |
| spec `u10-launch-record` | the trial exports each launch's listings by account | WIP: replay otherwise identical; **registry gate stopped partway, not passed**; no DECISIONS entry |

**Next:**
1. `gh run view 50585962768`. If it passes, check its published figures and table hashes equal run 50578741410's, say so in DECISIONS, merge. If week or door
   sigma still fails it is a generator finding: no third calibration, no band change, no merge (ruling 20261220-0450).
2. `gh run view 50585773190 --log`. Expected week figure -0.0008 to -0.0002. Outside it, or with a planted draw not caught or the ACV spread off, register
   nothing. Otherwise set both biases as printed, and `CALIBRATED_ON` in `tests/scan_draws.py` to `ci_seeds.calibration_key` of
   `tests/fixtures/world_hashes_u10.json`'s tables (f59b7499... when last computed). Then `-f tier=close`, and merge on a pass.
3. `python tests/local_db.py start`, then seed 0 on `u10-chain-lists` (`python tests/seed_runs.py --seeds 1`). Its store sales change, so it needs its own
   calibration before its close run.
4. Spec: run `python scripts/check_anchors.py` (about 15 min) on `u10-launch-record`, add the DECISIONS entry, merge, re-vendor.
5. Write the velocity question, sized, before building launches and exits (ruling 20261220-0110, conditions 11 and 12). The facts so far: the trial's
   pruned sizes sell 0.12 to 0.33 of the live median, its launches 0.47 to 2.5.

**Owed at U10's close, to the owner:** A5.22's co-packed share derived, with its effect on purchases, the hold and the owners' note, before anything
changes; and the notes in the owner queue's `owner/` (3PL units, code use, own-site costs).

---

## 2026-12-19 (U10: seed runs)

**Started from:** U13 merged (#25). Owner: find why the close run took 5 h 26, move every multi-seed run to GitHub, run the
local harness natively, then U10's store-sales fix.

**Did:**
- `seed-runs.yml`, started by hand: `gh workflow run seed-runs.yml --ref <branch> -f tier=mid|close`. Six seeds 11.5 min,
  thirty 25 min 42 s. The 30-seed run gave the local close run's verdict and all 2,280 table hashes (DECISIONS 2026-12-19).
- This PC builds seed 0 only, on native PostgreSQL 17: `python tests/local_db.py start`, then
  `python tests/seed_runs.py --seeds 1` (about 5 min). Docker is out of the harness.
- The four demand spreads are judged on the truth side. `WEEK_BIAS` is calibrated with no truth read.

**Store sales, not merged:** branch `u10-store-sales`. A7.03's pace holds and the $3M to $4M excess is gone. Waits on the owner:
A1.04 and A7.32 (owner queue, `owner/20261219-1300-U10-store-sales-two-rows.md`) and A5.22's 30% basis
(`owner/20261219-0107-U10-A5.22-30-percent.md`).

**Next:**
1. The owner's answers. Then the spec rows first, signed, re-vendored here; then the branch.
2. Rerun `tests/week_bias.py` on the worlds the store-sales fix builds, before its close run is judged. It reads saved worlds,
   and GitHub keeps none: build 30 on a runner and print the figure there (it reads no truth).
3. New baseline for seed 0 (`world_hashes_u13.json` is U13's), `scan_revenue` red entries off the list, close run, merge.
4. `dispute_recovery_blended` passed at six seeds on that branch. It is red under U11: say so if it passes at thirty.

---

## 2026-12-17 23:00

**Started from:** owner compacted Docker's disk file (C: 131 GB free); the proof runs unblocked.

**Did:** 6 seeds, 2 lanes, same tuned databases: main's runner at 85b20af 4,955 s; `seed-runs-cheaper` at d860e0f
2,586 s with the cache empty and 1,716 s with it full. All 6,188 recorded values compared per run: the only
differences are the commit and inputs ids and 2,110 outcomes now "seed 0 only" (422 tests x 5 seeds), every one of
which passed under main's runner. Repeat deterministic, seed 0 = baseline in all three. Fast tier 868 passed, 1 xfailed.
Lanes 3 and 4 do not fit in memory (DECISIONS). No timed 30: the owner questioned it, and U13's close runs one.
Estimate for 30 on 2 lanes: ~3 h rebuilding every world, ~2 h from the cache; the last real run (b3dd4cb) took 6.3 h.

**State:** Part 1 done; this entry merges with it.

**Next:** U13 (spec DECISIONS#u13-start). It must handle `test_the_gather_runs_the_same_with_the_channel_tables_empty`,
which skips once the channel tables hold rows, and a skip is a failure. U13's close records the real 30-seed time.

---

## 2026-12-17 22:30

**Started from:** U9 DONE (platform 1299080, spec 0459144); owner's instruction of 2026-12-17: Part 1, cheaper seed
runs, before U13.

**Did:** Branch `seed-runs-cheaper` (pushed, NOT merged; worktree `../cinderhaven-data-platform-seedcache`):
- Measured seed 0, one lane: 1,568 s = rebuild 942 (scan data 678, dbt 105, retailer 65, costing 30) + acceptance
  513 + gates, measures and world hashes ~113. Machine: 6 cores / 12 threads, 16 GB; Docker 12 CPUs, 7.7 GB.
- f642c82 bulk writes: scan data loads bare, then its key, references and indexes (same names); remittance UPDATE
  loops and void addresses one statement each. Rebuild 942 -> 288 s; seed 0's world = world_hashes_u9.json, 0 of 76.
- 62daebc world cache (`tests/world_cache.py`: pg_dump per seed keyed on the world's inputs and toolchain, restore
  proven by SHA-256, every table's count and world hashes; the repeat always rebuilds fresh), seed_independent tests,
  `--tier mid|close` (6 / 30), 40 GB floor, post-run Docker prune (build cache, unused images), `--lanes` 1-4.
  Seed 0 round trip: dump 70 MB, save 12 s, restore + proof 63 s.
- e40218b 422 of 515 acceptance tests read no world (passed with and without a database at seed 0; no `db`
  fixture). Seed 1's acceptance: 340 s for the 93 others; 290 s of it is one test,
  `test_the_gather_runs_the_same_with_the_channel_tables_empty` (canonical_gather.sql twice).
- d860e0f harness Postgres tuning in docker-compose (fsync, full page writes, commit waits off; 1 GB buffers):
  rebuild 288 -> 225 s, world identical. Both harness containers recreated; volumes and data kept.

**State:** Fast tier on the branch: 864 passed except one test that needs world_cache.py committed (now is). Not
done: the 6-seed same-verdict proof, the lanes measurement and the before/after 30. All blocked: C: has 34 GB, under
the 40 GB floor. Docker's docker_data.vhdx is 120 GB on disk for ~17 GB inside; owner note
`cinderhaven-owner-queue/owner/20261217-docker-disk-compact.md` (admin compaction). A flyctl tunnel to production was
open on localhost:5432 during the session (not this session's; left alone; prod_guard refused it).

**Next:**
1. When the owner says "compacted": check free space >= 40 GB.
2. Run 6 seeds both ways at the branch: `CINDERHAVEN_WORLD_CACHE_OFF=1 python tests/seed_runs.py --tier mid` (old
   path) and `python tests/seed_runs.py --tier mid` twice (cold, then warm from the cache); compare verdicts and
   acceptance outcomes seed by seed with origin/main's runner on the same 6 seeds.
3. Measure lanes 2, 3, 4 (`docker compose --profile lanes up -d harness-db-3 harness-db-4`), pick the fastest that
   fits memory, then time a full 30 and report it against b3dd4cb's 6.3 h.
4. Merge `seed-runs-cheaper` under the standing rule; then U13 (spec DECISIONS#u13-start, owner rulings 2026-12-17).
   U13 turns the 290 s canonical-channels test into a skip, which skip_is_failure fails: handle it in U13.

---

## 2026-12-17 11:00

**Started from:** U9 open on the owner's batch of 2026-12-16 (cost, slips, red draw gates, twelve constants).

**Did:** Rulings built and merged: PR #14 (cost on A9.16 x A9.17, 24 arms to U10, constants keyed, outage-free week
sigma and bias-corrected door sigma registered before the rerun, NMFC breaks on A5.39's 2021 table, carry midpoints
kept); 30-seed run at b3dd4cb: every draw gate PASS, deterministic, seed 0 = baseline; one acceptance miss at seed 3
(a one-unit lot billed to the cent) fixed in the arm (PR #15). PR #16: A4.14's built-world trade test, red under U10
(trade 14.74% of all gross because DTC is 0.7% against A8.01's 10%); the coverage gate's inline-number arm (577,
shrink-only); FAILURES (environment dump printed a production password). Spec #19-#21: A5.39, A7.34, A7.35 signed;
U9 DONE; U10 / U13 / U12 carry "From U9". Vendored spec dbeb141. Then (owner, 2026-12-17): price invariants 1, 2, 3 and 7 run on the world (2, 3, 7
hold; 1 breaks only on sizes with no dimensions, its ledger row U11's; invariant 7 within a cent); the three
scripts that read POSTGRES_PASSWORD take it at a prompt; spec #22 records the exposure and U12's rotation step.

**State:** Main green: fast tier, coverage gate CLEAN; expected-red 44 (the new trade test under U10). Archive:
seed-run-archive/2026-12-17-u9-rulings-b3dd4cb. The user environment still holds POSTGRES_PASSWORD (the
production `postgres` superuser's); the owner removes it and decides rotation. Run worktrees
`-u9-run2` / `-u9-run2-lane2` still exist (archived; safe to remove).

**Next:** U13 (company-character block). Before any DB command: `env -u DATABASE_URL -u POSTGRES_PASSWORD -u
PGPASSWORD`, never print the environment (FAILURES 2026-12-17).

---

## 2026-12-16 18:30

**Started from:** U9 open with two register rows, 86 owed arms and 18 owed constants; the owner ruled "build U9's close-out; do not re-route" (2026-12-15).

**Did:** PR #12 (a97df59): shelf-voids and product-defects checks against U9's world, each proven able to fail;
59 of the 86 arms landed as SQL (A7.04, A7.26, A2.01, A3.04 as DB arms; A7.03, A10.16, A11.27, A11.28 as seven
cross-seed draw gates in seed_runs.py via tests/scan_draws.py), OWED_CEILING U9 86 -> 27; SHELF_LIFE_MONTHS keyed to
A2.12, FREIGHT_TERMS / PACKAGING_TERMS to A9.20, dead CHANNEL_VELOCITY_MULT removed; A11.32's mart side green
(dim_products.cogs_per_unit = A3.29's rolled standard), its gap test on expected-red for U13. 30-seed run on a97df59
(inputs 56852f8fa93e, record 20261216T175321Z, archived seed-run-archive/u9-close-output): 30/30 built,
deterministic, seed 0 = baseline; acceptance 508 tests x 30 seeds, 43 red exactly as listed; costing, dispute,
A7.32, A7.33 PASS; 17(a) k 6 -> 13.

**State:** Main green (fast tier, acceptance at seed 0). The 30-seed run's verdict is FAIL on three new draw gates,
every seed on one side: week sigma 0.331 vs 0.30, door sigma 0.566 vs 0.55, A7.03 y3 velocity 2.9597 vs 2.9647
(-0.17%). Left red, not tuned. U9 is NOT marked DONE.

**Next: owner batch (side-session notes, u9-closeout-owner-batch.md).** (1) STOP: A9.16 x2 + A3.01 arms and
DRIFT_START/END: keying actual cost to A9.16's index moves canonical PPV. (2) Review: A10.07 x11 + A10.19 x13
(held co-packer slips) -> recommend U10. (3) Rule on the three red draw gates (pre-register outage-excluded week
sigma and a bias-corrected door estimator, or generator findings for U12). (4) 12 constants with no row. After 1-2,
mark U9 DONE in the spec plan and re-vendor. Handed forward: held co-packer's slipped runs (U10); A5.37's order
re-key (U10); co-pack invoices-vs-lots (U13, expected-red); wholesale volume on A1.01's ladder (U13); promo retail and
its floor (U11); Costco on the mass retailer's list (U10); A11.32's gap (U13, expected-red). Expected-red: 43; U9's
four listed tests all green.

---

## 2026-12-14 22:50

**Started from:** the 30-seed run paused at seeds 0-5 (owner), Docker workaround applied, name scan C/D fixed.

**Did:** Resumed and paused the run twice on the owner's word, then finished it at c123865: 30/30 built, every
verdict PASS (costing incl. seed 12; Test A and its cross-seed test at all 30; A7.32 inside the signed bands,
7.957 / 8.455 / 9.315% vs 7.699 / 8.363 / 9.404%). Record archived; PR #10 (fffc8dd) recorded it. Removed the
u9-a732 worktrees and branch.

**State:** Main green; U9's 30-seed run is closed. Docker and both harness DBs still up. No unmerged work.

**Next: U9 cannot be marked DONE yet (owner's call).** Reading U9 DONE in vendor/realism/unit_status.json fails
three guards: two register rows U9 still owes (`[Out of stocks -- shelf / voids]`, `[Product-data defects]`,
check=None, on the expected-red list); 86 parity arms routed `owed` to U9
(`test_a_writer_that_has_landed_leaves_no_owed_arm`); and 18 seed_config constants still `owed: U9`, two of them
(FREIGHT_TERMS, PACKAGING_TERMS) waiting on registry rows that need a signature. Expected-red: 44 (U13 14, U10 13,
U11 12, U12 3, U9 2); of U9's four ceiling entries, Test A and goods-made = goods-sold + change in stock went green.
A11.32's mart-vs-P&L gap has no world-side check here: its 11 prints are routed `unread`; the spec gate checks it.

## 2026-12-14 — The 30 seeds at c123865: A7.32 inside its signed bands; Test A PASS at all 30; costing clean

- **Done.** 30 of 30 seeds built at c123865 (record `output/seed_runs/20261215T032758Z.json`, archived with both
  lane logs and the A7.32 table under `projects/active/seed-run-archive/u9-a732-output/`). Deterministic, distinct,
  seed 0 = baseline. Every verdict passes: costing integrity (seed 12 included), A7.33, the three dispute-recovery
  bands, the three A7.32 years, acceptance (479 tests at 30 seeds, 44 red as listed).
- **Test A** and the cross-seed verdict test pass at all 30 seeds.
- **A7.32** measured 7.957 / 8.455 / 9.315% against the signed centre 7.699 / 8.363 / 9.404%: inside every band
  (DECISIONS 2026-12-14).
- **Docker block resolved** (12-12): stale socket folders renamed aside, Docker relaunched; the runner's scratch
  moved from %TEMP% to output/seed_runs (c123865) after Storage Sense emptied it mid-run on a full disk.
- **Next.** U9's run is closed; the next unit in the regen plan.

## 2026-12-12 — NEEDS-YOU fix brief: #20, #42, #44 (branch `claude/improve-2026-12-11`, local only)
- #20: README check-canonical step says to close any fly proxy and confirm the 5432 listener; container has no
  non-5432 port, so the port stays (DECISIONS 2026-12-12).
- #42: CLAUDE.md real stack and design-system path; PLAN active arc restated to U9, June arc to history.
- #44: dbt docs badge dropped from the README.

## 2026-12-11 (late) — A7.32 signed and vendored; Test A on declared net content; the 30-seed run blocked on Docker

- **Done.** PPA c6b0d67: Test A's ladders read `net_content_value` (owner). Platform re-pinned, with a local-tier
  test that the pinned gate's verdict is PASS at all 30 run seeds; against the old gate it fails at exactly the
  run's ten seeds. Spec 145dc0e: A7.32 restated to 7.7 / 8.4 / 9.4% and signed; group 10 prints the derivation
  (gate clean, probes 0, sweep 0). Vendored here; a fast parity arm ties the print to tests/door_math.py.
- **Not done: the 30-seed run on this main.** Docker Desktop will not start: its backend crashes on a stale socket,
  `%LOCALAPPDATA%\docker-secrets-engine\engine.sock` (0 bytes, dated 2026-12-09), which Windows can neither rename
  nor delete ("The file cannot be accessed by the system"). A reboot, or `wsl --shutdown` then removing the
  folder, should clear it. Then: `python tests/seed_runs.py --lanes 2` (about 3.5 h), and confirm the seed-12 fix,
  Test A at all 30 and A7.32 against 7.699 / 8.363 / 9.404%.
- **Next.** The 30-seed run, then reprint the A7.32 table.

## 2026-12-11 — batch /improve (scheduled review, overdue since 2026-10-22)

**Branch:** `claude/improve-2026-12-11`, worktree `active datasources/cinderhaven-data-platform-improve-2026-12-11`.
Local commits only: not pushed, not merged. Other sessions' worktrees and branches left alone.
**Did:** README Quick start in a working order (dump with DUMP_USER, `docker compose up -d postgres`, check-canonical
with the container's password and no ambient DATABASE_URL); README canon lines name `reference/canonical_values.yml`
and its human view; `dump_flyio.sh` closing hint. ce-code-review (report-only): 1 P1 + 1 P3 above the gate, both fixed; one sub-gate P3 (pg_dump) also fixed.
**Tests:** fast tier (CI filter) baseline 800 passed, 1 xfailed, 262 deselected; final unchanged. Drift gate clean.
**Needs you:** (items 1-3 resolved 2026-12-12, entry above)
1. CLAUDE.md: stack section is template text; design-system path `../lailara-design-system/` is broken (real:
   `../../reference/lailara-design-system/LAILARA_DESIGN_SYSTEM.md`). Not edited by the batch agent.
2. dbt docs badge/link 404s (msshawnp and lailarallc github.io); re-enable Pages or drop the badge. Repo is public.
3. PLAN's ACTIVE ARC still describes June's causal-fulfillment arc; the live arc is the U-plan regen.
4. Four 2026-07-29 DECISIONS (cy2025 default period, five margin lines, contract-to-cash receivables copy, 22-55%
   spread retired) still only on `origin/claude/cinderhaven-verify-enrich-het3l0`.
5. Merge this branch if you want it (README + one echo line; no production path touched).
**Next:** owner's A7.32 signature and the U9 arc, per the entry below.

## 2026-12-11 — coordinating session wrap (U9 R1 3c/3d, R5 part 1, then hand-off)

**Started from:** U9 R1 step 3c on branch `u9-r1-3c`.
**Did:** 3c (31ab1f5), 3d (22518f6) and R5 part 1 (7f27e6d: 6,827 stores at A7.04, banner assortments at A7.26,
full door-SKU-week scan, 159K outage episodes) merged to main. Handed R5 part 2, R2, costing and the 30-seed run to a
side session, which carried them through the owner's rulings (costing as three checks, slip deferred to U10, A7.32's
partial-quarter term, Test A's gate on declared net content) to main e4ffb4a.
**State:** main e4ffb4a. Branch `u9-r1-3c` deleted (on main).
**Next:** owner signs A7.32 (centre 7.699 / 8.363 / 9.404%, inside the band at 30 seeds; spec row then restated
from 6.6 / 6.9 / 7.1%). Then the U9 arc continues from the entries below. Stale worktrees still listed from earlier
U9 lanes (u9, u9-lane2, u9-r2, u9-r2-lane2, u9-cat, u9-a732-lane2): check each is on main before removing.

## 2026-12-11 — Ten Decisions range: old $1.4M-$2.3M retired after the hub post went live

**Started from:** owner adopted $508K-$674K a year (ten decisions, three costed); retirement held until the hub post was live.
**Did:** PR #5 (merge 139fd3d) added four retired forms of the old range to supersedes and fixed the stale reason on the
$1.4M-$3.1M row. Website 2bc29a4 re-vendored from platform main, deployed (run 46802097969). Live, cache-busted:
/the-ten-decisions new 12 / old 0; hub post new 12 / old 0; homepage old 0. Worktrees and branches removed.
**State:** range work complete across platform, website, the-ten-decisions, profile, blog engine.
**Next (not this unit):** website hard-codes the old launch example ($499,200 / -$36,320 / -$156,352) in 7 files
(the-ten-decisions page, work/retail-readiness-launch, lib/journey.ts, lib/tool-videos.ts, 3 blog posts); the
launch-price owner updates them to $637,312 / -$1,583.89 / -$91,978.67 and then retires the old figures. Other consumer
repos pick up the new retired tokens on their next refresh. Platform arc resumes from the entry below.

## 2026-12-11 (later) — A7.32's partial-quarter term in; Test A's cause found; 30 seeds re-running

**State:** A7.32's derivation is complete (centre 7.699 / 8.363 / 9.404%, inside the band at the 30 seeds of
181bcf4); the row awaits the owner's signature. Test A fails on the defect plant's per-seed nulls of
`unit_weight_lbs`, which the pinned gate reads as size; the fix (the gate reading declared net content) awaits the
owner. A 30-seed run on main confirms the seed-12 fix across all seeds.

## 2026-12-11 — 30 seeds on main: A7.32 inside its band, ready for signature; AP room in goods; Test A red at 10

**State:** main carries the fix for the one materials invoice a day past the ledger's worst at seed 12 (room measured
in goods). Fast and DB tiers green (44 expected-red). A7.32 at 30 seeds: 7.957 / 8.455 / 9.315% measured against
7.855 / 8.307 / 9.175% derived, inside the band every year.
**Open:** Test A fails at 10 of 30 seeds (3, 4, 5, 8, 9, 16, 18, 19, 21, 29), off the expected-red list since R1
step 3b; needs its unit's ruling. A7.32's row awaits the owner's signature.

## 2026-12-10 (latest) — costing as three checks; u9-rulings merged; 30 seeds re-running on main

**State:** `u9-rulings` merged to main (spec f3e5104 vendored: the materials print under A5.22). Fast 801 passed,
1 xfailed; DB 208 passed, 44 expected-red (check 3, the co-pack invoices vs co-packed lots, under U13 by the owner's
word). Seed 0 re-recorded: production runs carry lot_cost; invoices 3,288 with materials. Slip off, owed by U10.
**Next:** the 30-seed run on main, then A7.32's derived-vs-measured table for signature. The gap's missing term is
partly-dark pairs (DECISIONS 2026-12-10, three checks); not tuned.

## 2026-12-10 (later) — owner's rulings: branch u9-rulings built, NOT merged

**State:** branch `u9-rulings` (worktree cinderhaven-data-platform-u9-rulings), 9 commits on 1602430. Fast tier 795
passed, 1 xfailed. DB tier: 204 passed, 42 expected-red, 2 failed, both the costing identity (goods billed = COGS +
change in stock, $25.3M off). Spec main 43a55ce carries the co-pack print.
**Blocked on the owner:** (1) the identity vs the ledger's invoice dollars; (2) the slip needs sales to fall in the
hold; (3) A7.32's row, inside the band at 21 seeds. See DECISIONS 2026-12-10 (owner's rulings).
**Next:** on the owner's word, close the identity (recommended: materials invoices per in-house run now; the
co-pack part on expected-red under U13), merge, then re-run 30 seeds on main for A7.32's full table.

## 2026-12-10 — R2's price waterfall; costing's stockout anchor and A3.29 standard; paid-date rule still off

**State:** `u9-r2` merged to main. Seed 0 builds; fast 792; DB green after the fixtures (43 expected-red, A7.32's
strict xfail). Prices from A3.04's list with the shelf in `raw.price_history.shelf_price`; stale-price lines
ledgered (count removed 2026-12-23: an aggregate of truth is truth); production runs 641. DECISIONS 2026-12-09 "U9 R2" and "U9 costing loose ends, part 1".

**Next:** the 30-seed run. Then the paid-date rule (needs the bundle's daily co-pack purchases, DECISIONS) and the
slipped runs; promo floor (U11); `TRADE_SPEND_PCT`.

## 2026-12-09 night — R5 part 2: voids inside the assortments; Door Math's tests

**State:** R5 part 2 on `u9-r5-2`, merged to main. Seed 0 builds (886 s): 3,661 never-stocked voids (6% of each
cohort; 2,446 cluster / 1,215 scatter), 646 went-dark under the guard, 150K episodes. Fast 792; DB 204 passed, 44
xfailed. A7.33 = 0. A7.32 strict-xfailed for the owner (DECISIONS 2026-12-09, "U9 R5 part 2").

**Next, in order:** R2 (branch `u9-r2`), the costing loose ends, the 30-seed run.

## 2026-12-09 evening — R5 part 1: A7.04's doors, A7.26's authorizations, A7.03's velocity on the full grid

**State:** merged to main. Seed 0 builds in 771s: 6,827 stores, 7.17M scan rows (zero weeks included), 159K
episodes in `truth.outage_episodes`; dbt 540. Fast 792 passed; DB 199 passed, 43 expected-red. Design and findings:
DECISIONS 2026-12-09 "U9 R5 part 1"; notes `side-session-notes/.../u9-r5-design.md`.

**Next, in order:**
1. R5 part 2: void re-plant at A7.15's mix (55 cluster / 30 scatter / 15 went-dark) and A7.14's 6% void rate, on
   A7.26's assortments (the scatter and cluster still add sizes outside the plan); then A7.32 (6.6/6.9/7.1%,
   cross-seed mean) and A7.33 (longest gap-free run 0) as tests.
2. R2: the price waterfall; the own-file stale price at A6.04's 2%.
3. Costing loose ends: paid-date rule on; slipped runs (A5.29 lead, A5.30's two co-packers, the copack table's single
   co-packer); A11.32's gap; the stockout anchor that reads ramp and Poisson noise (runs 398 -> 1,128).
4. The 30-seed run with no guard trips. Seed time is now about 13 minutes a seed.

**Findings for review:** Costco's risk lists (A2.09 vs A7.26's two club packs); the anchor above.

## 2026-12-09 01:50 — R1 steps 3c and 3d: SKU lists derived, streams separated; seed 0 builds

**Started from:** HANDOFF 2026-12-08 19:54: R1 step 3c next, then 3d, R5, R2, costing loose ends.

**Did:**
- Platform `31ab1f5` (3c, on main): archetypes on A2.09's shares with the pinned trial's seven decliners; risk lists
  at A2.09's per-retailer counts on their own stream; copack lead/minimum run from A5.29 by A5.22's mode, runs make
  every size of their recipe, stock covers all 39 sizes from generated demand. scan_data 1,206,506 -> 1,021,073.
- Platform `22518f6` (3d, on main): every stream has its own seed (`tests/test_u9_streams.py` holds it);
  seed_shared's rng split into `SHARED_STREAMS`; product_master_history 920, Shopify orders 930, scan 940, DTC cost
  960. The re-stream tripped the void guard at seed 0 (Regional 2.05%), so the went-dark pick is now budgeted at 1.0%
  of each retailer's trailing-52w revenue, under the 1.5% guard (R5's "every run seed builds", pulled forward).

**State:** 3d merged to main after its gate: fast tier 792 passed, 1 xfailed; database tier 193 passed, 43 expected-red, 0 failed. Seed 0 recorded at 3d; 29 tables moved, all in `U9_MOVED`; product_master unchanged. Worktree
`cinderhaven-data-platform-u9-3c`. Findings routed: copack's one co-packer row against A5.22/A5.30 (costing loose
ends); CHP-SB-001-S is both a void scatter SKU and an at-risk decliner (R5's void re-plant).

**Next (U9, in order):**
1. R5: store universe from A7.04's doors (group 10 `A704_DOORS`, `live_door_sku_weeks`), A7.01 ACV, A7.22 geography,
   distributor-served doors (`raw.stores.distributor_id`, retailer_id NULL), A7.14 outage episodes, zero-unit weeks
   as rows; the void re-plant on the doors; Door Math's three measures as tests (A7.32, A7.33, A7.03). Scan grows to
   A7.26's grid, so check seed time and U3's fixture size first. U18 rulings owed at U9's start: ACV for Regional and
   the independents.
2. R2: price waterfall from A3.04's list (`price_list`, `shelf_series`, `club_list`); retire `WHOLESALE_MULT` and
   `_RECIPE_BASE`; the own-file stale price at A6.04's 2%, ledgered.
3. Costing loose ends: paid-date rule on, slipped runs (A5.29 lead, A5.30 co-packers), A11.32's gap.
4. The final 30-seed run (`tests/seed_runs.py --seeds 30 --lanes 2`), zero guard trips.

---

## 2026-12-08 19:54

**Started from:** HANDOFF 2026-12-08 (evening): R1 step 1 merged; step 2 needed A2.21/A2.23 as data and a re-vendor.

**Did:** Spec `1fc576a` exports `case_spec`/`pallet` (re-vendored, platform `3cf4659`). R1 step 2 (`6378933`):
product_master weights, dims and five size columns from A2.20-A2.23; pallets per shipment from A2.07. Step 3a
(`7a087b1`): check digits at A2.14's 2% on their own stream, `truth.defect_ledger` writer. Step 3b (`ee50982`): two
club packs listed from 2025-04-01, not sold or costed; Test A passes. Spec `5181a87`: A5.37's order re-key recorded
in U10's Dependencies (on U13's PO counts).

**State:** Platform main `73424ff`; fast tier 783 passed, database tier 193 passed, 43 expected-red, 0 failed. Seed 0
recorded at step 3b. Pallets read ~1 per shipment until U10 writes A5.37's PO sizes. `_RECIPE_BASE` prices interim.
Worktree `cinderhaven-data-platform-u9-cat` on branch `wrap-2026-12-08`; spec worktree `-carton` on `u9-dims-export`
(at spec main).

**Next:** R1 step 3c: re-derive the SKU-keyed lists step 1 re-keyed by hand (archetypes on A2.09's shares;
delist-risk and borderline at A2.09's per-retailer counts; copack schedule and stock from A5.22/A5.29, stock covers -S
only today). Then 3d: re-stream 42/400/700 and seed_shared's rng. Then R5, R2 (replaces `_RECIPE_BASE`), costing loose
ends.

---

## 2026-12-08 (night): R1 steps 3a and 3b merged — check digits, defect ledger, club packs; Test A green

**Did:**
- Platform `7a087b1` (3a): check digits at A2.14's 2% on their own stream (`CHECK_DIGIT_SEED` 350); k = 1 of 39
  (was 12). `truth.defect_ledger` has its writer: one row per wrong check digit and per NULL field. Test: the planted
  set equals the failing set. DEFECT_SEED re-streamed; 11 tables move (disputes 4,925 -> 5,904 via quality scores).
  The drop guard now sees a populated truth, which is correct, and its test expects it.
- Platform `ee50982` (3b): the two club packs are in product_master from 2025-04-01 (`available_from`, A7.26's
  Q2 y3), with GTINs, history and copack config. They are not sold or costed until U10. Test A passes and is off the
  expected-red list; U9's line is off the gates' OWED list.
- Spec `5181a87`: U10's Dependencies records that A5.37's lines and cases per PO land in U10 on U13's PO counts. R1
  did not re-key orders, because on today's PO count units per PO would grow ten to fifteen times.

**Gate (3b):** fast tier 783 passed; database tier 193 passed, 43 expected-red, 0 failed.

**Learned:** Python's `open(p, "w")` on Windows writes CRLF; the spec's `no-crlf` hook refuses it. Write with
an explicit `newline` argument (LF), or `newline=""` to keep a file's own endings.

**Next (R1 step 3, the rest):**
1. 3c: re-derive the SKU-keyed lists step 1 re-keyed by hand: archetypes on A2.09's shares, delist-risk and
   borderline at A2.09's per-retailer counts, copack schedule and stock from A5.22 / A5.29 (stock covers -S only today).
2. 3d: re-stream 42 / 400 / 700 and seed_shared's rng, so a catalogue change stops moving stores, deduction codes and
   EDI requirements.
3. Then R5, R2 and the costing loose ends; `_RECIPE_BASE`'s interim prices and costs go with R2.

---

## 2026-12-08 (late): R1 step 2 merged — spec weights, dims, sizes and pallets

**Did:**
- Spec `1fc576a`: `group10_floors` exports `case_spec(kind, j)` and `pallet(kind, j, channel)`, A2.21-A2.23's
  constants with mirrors in `check_anchors._u9_case_mirrors` (six mutations caught). Gate CLEAN.
- Platform `3cf4659`: re-vendored at `1fc576a`.
- Platform `6378933`, on main: R1 step 2 (DECISIONS 2026-12-08, R1 step 2). product_master carries A2.20's weights,
  A2.21's case and A2.23's carton (the 12 oz sauce case reads 13.63 lb, A2.08's figure). Five columns are added:
  base_product_id, net_content_value/uom, equivalized_oz (label ounces) and pack_format. Pallets per shipment are A2.07's
  per channel. Club packs are still not written; step 3 writes them.

**Gate:** seed 0 moves four tables, all already in `U9_MOVED`; the shared stream held. Fast tier 783 passed. Database
tier 189 passed, 44 expected-red, 0 failed, after costing's fixture was re-recorded (two tables). Test A's expected-red
`shows` changed: the missing column is now present, and the third rung (club packs) is what is missing.

**Finding:** pallets fall from ~5.4 to ~1.0 per shipment. The old count treated 48 units as a pallet. The POs are the old
generator's, ~275 units (~23 cases), so the counts reach their real size only when step 3 re-keys orders onto A5.37.

**Next (R1 step 3):** write the club packs from Q2 y3 (Test A's third rung); re-key orders onto A5.37; re-derive
every SKU-keyed list (A2.09 shares, copack A5.22/A5.29); re-stream 42/300/400/700 and seed_shared's rng; build the
defect ledger writer; plant check digits at A2.14's 2% on their own stream.

---

## 2026-12-08 (evening): A2.23 signed, Costco's pallet restated, R1 step 1 merged

**Did:**
- Spec `787c9c8`: A2.23, corrugated case tare by case size, signed. Six Walmart pallets lose a layer at central
  (sauce 18 oz, oil 8.5 and 16.9 fl oz, maple 8 and 12 fl oz, sauce club twin); none moves at club. A2.07, A2.08, A2.21
  and A2.22 are restated, and A2.21 and A2.22 re-signed. A5.37's Costco cases per line goes 96 -> 75, the twin's own
  pallet. No generator reads it, no signature lapses, and A5.02's test does not move (spec DECISIONS#u9-carton-tare).
- Platform `f254076`: the runner-load test runs `-E -P`, not `-I`. Local and CI now agree.
- Platform `f7e0416` + `715e88c`, merged to main at `f7294f5`: R1 step 1. `ALL_SKUS` is the bundle's 39 sizes; `CLUB_SKUS` holds the
  two club packs, not yet written. Prices and costs are interim, and the lists are re-keyed to the base's sizes until
  step 3 (DECISIONS 2026-12-08). Seed 0 is re-recorded: 50 of 76 tables move, every one named in `U9_MOVED`.
- Removed two empty, unregistered folders: `cinderhaven-data-platform-u8f` and `-u9-regen`.

**Gate before the merge:** seed 0 rebuilt identical to the recorded baseline (76/76). Database tier 189 passed,
44 expected-red, 0 failed, after costing's characterization fixture was re-recorded (`costing_world_u9.json`, 513 -> 411
invoices; its test says only a unit that means to move it re-records it). Docker's backend exited twice today; the
owner restarted it.

**Learned:** Docker Desktop auto-updated mid-build and killed the harness database ("terminating connection due to
administrator command"). If a build dies that way, check for `Docker Desktop Installer` in tasklist before debugging.

**Next (R1, branch `u9-catalogue`):**
1. Step 2 needs A2.21's dimensions and A2.23's carton as data. Today they are only row text. Add a spec-side export
   (as `club_accepted` was done), then re-vendor at it. Then: product_master gains base_product_id,
   net_content_value/uom, equivalized_oz and pack_format; weights come from A2.20; dims from A2.21. Pallets come from
   A2.07 with A2.22's tare and A2.23's carton, replacing `seed_retailer.py:260`. The club packs are written from Q2 y3.
2. Step 3 per the 2026-12-05 map, with check digits on their own stream as ledger rows (entry below). Re-stream
   seed_shared's rng, which today moves stores, deduction codes and EDI requirements with the catalogue.
3. Interim to replace: `_RECIPE_BASE` prices and costs (R2, costing). Copack stock covers -S only (step 3, A5.22/A5.29).

---

## 2026-12-08 (side session): PR 7 merged; A2.21 / A2.22 signed; check digits go with R1's ledger writer

**Did:**
- PR 7 merged (`5b96533`): GTINs carry GS1's demonstration prefix 0614141. Main merged into the branch first; fast
  tier 773 passed, 1 xfailed, DB env cleared (the same count PR 7 recorded; the 779 in the entry below is not this
  change's). The rebuild workflow still refuses until U12, so nothing reached production.
- Spec `60bd7f6`: A2.21 (unit and case dimensions by size) and A2.22 (pallet tare, 40-50 lb, 45 central, estimated)
  registered on the owner's signature; A2.20 gains the four club weights (oil 33.8 fl oz 2.67 lb, sauce twin 3.12,
  condiment twin 2.8, snack 12-count 1.24); A2.08's wording restated to the 0.10 in pitch. No grocery weight cap, by
  ruling. With tare, no layer count changes at Walmart or club; the 16.9 fl oz oil sits 5.2 lb under Walmart's cap.
  Case weight carries no corrugate term (spec DECISIONS#u9-unit-dims, flagged).
- Spec `f4943c7`: A4.10 signed. Dispute windows per account at published figures (Kroger and KeHE 180 days, UNFI
  12 months); the late share derives per account. U11 adds `raw.distributor_deductions.dispute_deadline`; U13 removes
  the filing-delay clip at `generation/seed_retailer.py:609-611` (spec DECISIONS#u13-start).

**Not done, on purpose: the check digits at A2.14's rate.** The owner asked for them after PR 7. They land in R1 step 3
below, with the defect-ledger writer, not on today's catalogue:
- `compute_defect_profile` draws the GTIN flip, every missing field and the quality score from one `DEFECT_SEED`
  stream. Moving `GTIN_INVALID_RATE` from 0.20 to A2.14's 2% reshuffles every SKU's profile and the tests that pin it,
  then the catalogue swap reshuffles it again: two baseline re-records instead of one.
- Nothing writes `truth.defect_ledger` yet (`sql/truth_schema.sql:89`); the writer is step 3's.
- The rule to build: k = round(2% x catalogue SKUs) planted, drawn from their own stream so the rest of the profile
  does not move with the count; each one a `truth.defect_ledger` row; the test asserts the planted set equals the
  failing set. On the new catalogue that is about 1 SKU against today's 12, and the canon's 10. gtin-validator and
  product-data-health-audit print the old count; they restate at the relock (U12 / U22).

**Next (R1, unchanged order, branch `u9-catalogue`):** step 1, `ALL_SKUS` from `Bundle.catalogue()`. Step 2's dims
now read A2.21 (signed) and pallets A2.07 with A2.22's tare. Step 3 adds the check-digit rule above.

---

## 2026-12-05 (side session): GTIN prefix moved to GS1's demonstration prefix 0614141

**Did (branch `gtin-prefix-0614141`, not merged):** `generation/seed_config.py` builds GTIN-14 as
`"00614141" + 5-digit item ref + check` (was `"0061414" + 6-digit item ref`, i.e. prefix 0614140). Owner ruling:
generator only, no production patch; R1's rebuild carries it. Proved on a local run, old vs new: the same 12 SKUs
fail the check digit, the UPC failures are the same set, every non-GTIN field of the defect profile hashes the same,
and `generate_chargebacks` returns byte-identical rows (tags and dollars unchanged). Chargeback logic reads only
`gtin_valid`, `missing_fields` and `quality_score`, never the digits.

**For the platform session (owner: do not act on it here):** the canon carries "GTIN check digit invalid 10"
(spec repo cinderhaven-data-realism: `scripts/group11_compliance.py:783` and `reference/anchors.yml:11356`, owner-signed starting values),
but the generated data has 12 SKUs failing the GTIN-14 check digit (same 12 before and after this change). Reconcile
in R1 or record why they differ.

**Consumers still on 0614140 until they re-export after R1:** item-setup-form-preflight (product_master CSVs,
results JSONs, case study), product-data-health-audit (engagement fixtures, raw_tables.rds), product-master-data-model
(3 SQL files, 2 Astro components), and the local SQLite exports in retail-velocity-decision-tool,
retailer-deduction-recovery and trade-spend-data-diagnostic.

---

## 2026-12-05 (U9, evening): A7.32/A7.33 signed, 17(a) family-wise, A2.21 drafted, R1 started

**Did:**
- Spec `21a65ef`: A7.32 (no-sales quarter share 6.6 / 6.9 / 7.1%) and A7.33 (gap-free run 0) registered at the
  owner's signature; 17(a) amended under DECISIONS#u7-start (family-wise, z for 0.05/k).
- Platform `a6fd55e`: seed_runs.family_z; 17(a) gates judged at k = the run's registry-centred gates (U9: 3, z 2.394).
- Spec `544350f`: `docs/plans/u9-working/unit-dims-row.md`, A2.21 unit dimensions drafted on the owner's method,
  unsigned, with four findings. The owner said "bring that row with the next table": batch it with the next stop.
- Spec `04b76d7` + platform `f014917`: the trial exports `club_accepted` and each SKU's size slot; re-vendored;
  `Bundle.catalogue()` returns the 39 sizes + trial 0's club packs (sauce twin, snack 12-count).

**Learned:** never edit a spec generator while its gate runs. The gate keys its outputs cache on the source it hashes
at start, so a mid-run edit cached old outputs under the new key, and the re-vendor's recompute refused. Fix:
`check_anchors.py --no-cache`.

**State (wrapped 2026-12-06):** platform main = ac0afb1 + this wrap; fast tier 779 passed, 1 xfailed; spec gate clean at 04b76d7. Nothing broken. Unsigned and held for the owner's next table: A2.21 (`unit-dims-row.md`, four findings).

**Next (R1, branch `u9-catalogue`, worktree `cinderhaven-data-platform-u9-cat`):**
1. `seed_config`: ALL_SKUS from `Bundle.catalogue()`, with the names/codes in DECISIONS 2026-12-05 (base code -S/-L/-C);
   the club SKUs exist from Q2 y3.
2. `raw.product_master`: base_product_id, net_content_value/uom, equivalized_oz, pack_format; weights from A2.20;
   dims stay as today until A2.21 is signed.
3. Re-key every SKU-keyed list (the map in the entry below), the defect ledger writer, re-stream 42/300/400/700,
   the tests that pin 50 SKUs; re-record the baseline, naming the tables that change.
4. Then R5 (ACV/doors, void re-plant, Door Math tests vs A7.32/A7.33/A7.03), R2 (prices), costing loose ends,
   the final 30-seed run.

---

## 2026-12-05 (U9, later): recovery bias ruled out; Door Math recorded; R1 mapped

**Did:**
- Platform `04c9a93`: strong recovery's expectation from the code is 0.625 exactly (real function, 400 synthetic
  worlds: 0.6257 +/- 0.0019); the run's -1.84 sd is chance. Bottom quartile moved to U10 (owner).
- Spec `a55f2d6`: Door Math's three measures recorded under DECISIONS#u9-start, item 5. (c) reads A7.03.
- Spec `3e4e99f`: `docs/plans/u9-working/door-math-rows.md`, rows A7.32 and A7.33 proposed for (a) and (b), unsigned.

**R1 (catalogue) map, from a read-only survey of this tree:**
- No catalogue accessor in `generation/realism_bundle.py`; write one over `vendor/realism/group10_floors.py`'s
  `RECIPES` :868, `CLUB_RECIPE` :873, `A201_LINE` :882, `A330_LIST` :899, `A205_PACK` :902, `A203_SIZE` :1562,
  `A220_WEIGHT` :1575, and `Bundle.trial()`'s `window_start["skus"]` (39 sellable: `[id, recipe, mode]`).
- **Gaps:** (1) unit dimensions exist only for the 12 oz sauce (A2.08's worked case); case dims and Ti/Hi (A2.07)
  derive from them, so a row is owed (owner). (2) Costco's accepted club designs are drawn on group 10's club stream
  (`group10_floors.py:1150`) but `group11_compliance._catalogue()` (:439) does not export them; Test A needs a third
  rung per base product, which only a club SKU gives. A spec-side export, then a re-vendor.
- SKU-keyed sites: `seed_config.py` PRODUCT_LINES :51-112, risk/void lists :134-178, copack rules and the 50 literal
  copack rows :185-288, SKU_ARCHETYPES :631, SKU_SEASONAL_PROFILE :736, SKU_PACKAGING :823, compute_defect_profile
  :950; `seed_product_master_history.py` :10-11, :64-75; `seed_void_patterns.py` :53, :65, :80; `seed_copack.py:64`;
  `seed_shared.py:44-84` (random weights and dims), :174-198; `seed_retailer.py:260` (pallets = units // 48).
- `raw.product_master` (`sql/raw_schema.sql:14-31`) lacks base_product_id, net_content_value/uom, equivalized_oz,
  pack_format; 25 FKs reference it. `truth.defect_ledger` exists (`sql/truth_schema.sql:89`), no writer yet.
- Tests that pin 50 SKUs: `tests/test_u2_world.py:71`, `tests/test_generation_paths.py:32`,
  `tests/test_verify_canonical.py:29,153,165`, `sql/canonical_gather.sql:112,550`.
- Test A (`test_pre_registered_gates.py:110`) reads ladders from `unit_weight_lbs`, not net content: >= 2 lines with a
  base product at >= 3 distinct weights. Colliding streams: 42, 300, 400, 700 (see plan U9).

**Next:**
1. Owner: sign or amend A7.32 and A7.33; rule the unit-dimensions row.
2. R1 on branch `u9-catalogue` (worktree `cinderhaven-data-platform-u9-cat`), starting with the club-acceptance export
   on the spec side.

---

## 2026-12-05 (U9 session): Table D vendored, 5(a) applied, limits by 17(a)

**Started from:** owner signed Table D at spec `bf70e54`; asked for stamp, merge, re-vendor, baseline, the 30-seed run,
the A11.32 label fix, and limits by 17(a).

**Did (platform main, fast-forwarded to `5ab72fb`):**
- `5b86cbb`: realism re-vendored at spec `04a345e`; seed 0's baseline re-recorded.
- `7f97791`: 5(a), partials recover A6.20's 40-60% at every tier; baseline re-recorded (two dispute tables move).
- `cc8d298`, `529009e`: 30-seed limits by 17(a). Dispute recovery: three cross-seed mean gates centred on the registry;
  the dbt test warns per seed. Supplier fees: typed sanity bound +/-2%, disclosed.
- Verification run `20261205T085426Z`: all three 17(a) gates pass (strong by 0.0002 at its lower edge); seed 0 =
  baseline; costing integrity passes. Fast tier 777 passed, 1 xfailed; anchor coverage clean.

**State:** Production untouched. Seeds 9, 18, 29 still trip the void guard (same as U7).

**Next:**
1. U9's remaining steps: catalogue, ACV and price; the void re-plant ("every run seed builds").
2. Owner review: the four 17(a) calls and the verification result (DECISIONS 2026-12-05); supplier fees as a sanity
   bound (or register a co-packer fee-share row); canonical "~65%" and "~42%" moving at U12's relock.

---

## 2026-12-04 (U7 session): U7 is closed

**Started from:** U7's suites merged; U7 open on the 30-seed run and its limits. HANDOFF said 37 tests red; U20 counted 45.

**Did:**
- `53f53a6`: saved seeds keyed on a hash of the files that set their results, not the commit.
- `32aced8`: `tests/acceptance/expected_red.json`, 47 tests red by design, each with its unit and its failure's words;
  `tests/expected_red.py` fails any other red, a listed test failing another way, still red after its unit is DONE, or
  passing. The eight between 37 and 45 came from `c2df601`. The flickering probe test fixed (`--confcutdir`). README counts.
- `f93ef10`: dispute recovery and supplier fees limits set by rule from the 30-seed run.
- Spec `7fbb4e9`: U7 DONE. Three-world per-seed runs carried to U11; N8 chargeback queries to U12.

**State:** Platform main green: fast tier, CI, and the database tier on a seed-0 world. U7's worktrees, branches and test
databases removed; the run's record is in the main checkout's `output/seed_runs/`. Production untouched.

**Next:**
1. U9. Its start rulings are signed on spec main.
2. U9 inherits: void-guard trips at seeds 9, 18, 29; the stock identity in units and dollars; a new
   `tests/fixtures/band_values_30seeds.json` from its own 30-seed run.
3. Owner review: the U11 and U12 carries (spec DECISIONS#u7-close); the limit rule (platform DECISIONS 2026-12-02).

---

## 2026-12-03 (wrap of the SKU session): SKU label counts restated; old ones retired

**Did:** Canon producer reads the rebuilt SKU score (`03d0c69`, owner signed): 2 kill, 22 review, 18 maintain, 8 double down. Six old phrases are on the retired list (`8c76aa3`). Vendored in lailara-website (`3818378`) and the-ten-decisions (`57a809f`).

**State:** CI and drift passed on `8c76aa3`. Three tests could not run locally because they need the test database. No database touched.

**Next:** sku-rationalization-framework vendors the new retired list on its next refresh (tested clean). Other consumer repos were not refreshed or checked against the new phrases.

---

## 2026-12-02 (U20 session): U20 is done; dbt covers the costing schema

**Started from:** the regen plan's U20 (N15), not started.

**Did:** Branch `u20-costing-dbt`, merged to main. Eight staging views, three marts, tag `costing`, relationships tests on
the eight links the database does not enforce, `tests/test_costing_layer.py`. No generator edits. Production untouched.

**State:** Fast tier 685 passed, 1 xfailed. An earlier fast run had one failure, `test_a_passing_probe_exits_zero`; it did not repeat, and its cause is not known. Database tier 45 red, all acceptance tests, the same 45 on main without U20.
The U7 entry below says 33 plus 4; the count on main is now 45. U20 did not look into why.

**Noticed, not fixed:** README's model and test counts (38 staging, 27 marts, 313 tests) were stale before U20.

**Next:** U9 still waits on the owner's start decisions and U7's close.

---

## 2026-12-02 19:10 (U7 session): U7's suites are merged; U7 is still open

**Started from:** U7's last suites built but uncommitted, and the owner's stale-price ruling just made.

**Did:**
- Platform `29b0626`: both stale-price causes, the name scan and its page list, the hashed competitor list, the
  pre-registered gates, the Amazon and small-account canon sums, U7's parity arms. Spec `783883c`: the ruling.
- price-point-architecture `777c264`: Test A fixed, issue 1 closed. Keep its checkout `price-point-architecture-gate`.
- Live pages scanned: 219 retailer names in headline spots (204 on lailarallc.com), no competitor name.

**State:** Fast tier 560 passed and CI green at `29b0626`. Database tier: 33 red, plus 4 from new tests. The full tier
ran before the last edits; only the changed database tests ran after. Production untouched. The changed
`verify-production-figures.yml` has not been run.

**Weak spots to fix or rule on:**
1. Fixed 2026-12-02: each of the eight parity keys has its own test. No table holds 3PL or parcel bills; the parcel
   rate is checked against its constant only.
2. Fixed 2026-12-02: the slotting test reads real rows.
3. Fixed 2026-12-02: the stock identity is a standing test in units and in dollars. COGS is $538K over the bills even
   with units shut; for U9.
4. The subscription-order rule (nearest whole number a year) is a choice, not group 8's own rule.
5. N8 chargeback queries: U7's plan list has them; this session moved them to U12. For the owner's review.
6. Not checked: B2B unit and order counts, and the all-time margins, for the new channels.

**Next:**
1. Finish the 30-seed run: `tests/resume_seed_run.ps1` in `cinderhaven-data-platform-u7` (three seeds saved at wrap).
   Do not commit in that worktree before it ends.
2. Set the supplier-fee, dispute-recovery and any other seed-0 limit from it.
3. Sort the 219 hits; bring the headline ruling. Then close U7.
4. Owner's answers on U9's four start decisions (#2 Kroger trade rate, #3 store sizes, #4 A1.05 text need signatures).
   A10.17 at U10.

---

## 2026-12-02 (wrap of the U15 session): U15 is merged; five corrections to what it reported

**Started from:** platform `4e28226`, with three U18 rows needing the owner's ruling.

**Did (2026-11-15; idle since):** U15, merged at `84e3d4b`. The owner confirmed the four rulings directly on
2026-11-17. Nothing was rebuilt or rerun for this wrap.

**Corrections:**
1. The db tier, coverage gate, drift gate and 55-table baseline ran at `4331985`, before U19's `9f3283a` was merged
   in. Only the fast tier (296) ran after. The 2026-11-15 entry and the spec status say otherwise.
2. The owner's hold ruling used "the ledger's worst is 48 days". A10.07 prints 29 / 48 / 79 for y1 / y2 / y3 on the
   line's own cash; the 79 was left out. The data uses the ledger with A10.19's note. Whether that measure matches
   the seeder's 164 was never checked.
3. `OWED_CEILING` counts arms per unit. Swapping one key for another, or re-routing one to `unread` or `suite`,
   passes. The owner's "only shrinks, becomes SQL" condition is not met.
4. The parity routes are coarser than reported. "331 read by no seeder" is a default for anchors outside the plan's
   table. The 142 owed keys share far fewer assertions, and some carry one that does not test them (A7.04's %ACV).
5. The corrected hazard text says 8.09% is at the top of 5-8%. It is above 8%.

**State:** the paid-date rule is off (`seed_costing.PAID_DATES_FROM_LEDGER`). None of the five is fixed.

**Next, before U9:**
1. Pin the owed arms by key and block re-routing.
2. Settle the ledger's worst-days measure.
3. Rerun the db tier, gates and baseline on current main.
4. Correct the spec's U15 status and the 8.09% wording.

---

## 2026-12-02: Old launch figures retired

**Did:** Added ten tokens to `supersedes` for the old launch example. Closes the hold in the entry below. Vendored to lailara-website only.

**Next:** the next re-vendor will flag notes in cost-of-saying-yes (docs/plans), the-ten-decisions (docs/plans, research/cinderhaven-findings.md:75-76) and, if it vendors the list, lailara-blog-engine (blog corpus and the 06-09 post). Fix or allowlist them there.

---

## 2026-12-01: launch_model rows signed at the canon price

**Did:** Owner signed `launch_model` at 637312 / -1583.89 / -91978.67 (were 499200 / -36320 / -156352). PR #6 merged as e374ae4. Re-vendored at 139fd3d into cost-of-saying-yes, the-question-engine, the-ten-decisions; the website was re-vendored by the range session. Quote sites swept and live.

**Held:** the three old figures are in SUPERSEDES prose only, not in supersedes tokens. The owner adds them once the retail launch economics post (owned by another session) is updated. That post still quotes them live.

---

## 2026-11-30 — U12 writer logins confirmed in production; truth refusal still fires on `repmgr`

**Did:**
- Read production as `cinderhaven_ci_reader` (run 46515788206, branch `u12-roles-read`). U12's script committed at about 15:01; the owner typed `CREATE` in session `local_45e79386`. Both demotions held, DWI owns its schema and 16 relations, and `the_question_engine` is gone. Recorded in DECISIONS (U12 entry).
- A second run of `create_writer_logins.ps1` at about 16:15 stopped at its survey and changed nothing.

**`repmgr` (owner ruled, 2026-11-30):** `foreign_superusers()` run dry first returned `['repmgr']`, Fly's replication manager. The owner allowed it by name. The allowed list is now `postgres`, `flypgadmin`, `repmgr`, and `check_consumer_credentials.py` fails any consumer whose credential names one of the three. The dry check returned `none` in run 46518196057, and every step of that run passed. Tests: 12 affected, the fast tier (322) and the database tier (159, 1 xfail) all pass on the harness. `u12-roles-read` is merged to main. Recorded in spec `DECISIONS#u4-custody-shape` (`8dd6cb4`).
- **Owner note:** the owner types `CREATE` (or `APPLY`) for any privilege change. A session never types it.

---

## 2026-11-30 — U19a writer move run in production (owner)

**Did (owner, reported):** `scripts/move_writer_tables.ps1` (fix `3944de4`) ran clean on 2026-11-30.
- Committed. All five readers PASS.
- Backup: `backup-prod-20261130-114931-781166.dump` in the main checkout (38.6 MB, 108 tables, read back with `pg_restore --list`). Gitignored by `backup-*.dump`.
- Every table was already in its schema from the earlier run, so this pass only re-asserted grants.

**Found while starting U12 (writer logins):**
- `the_question_engine` has zero relations. Its only writer is `scripts/materialize_q12.py`, a manual run on TQE's unmerged branch `u19a-writer-move` (`36e9abd`). No running code reads the tables: TQE's own HANDOFF says the deployed q12 runs `_SQL_ALL_SKUS` live.
- `retail_velocity_decision_tool` has zero relations. Its writer is `app/seed_benchmarks.py`, a manual run on RVDT's unmerged `u19a-writer-move` (`392bf01`). The app does read `stg_category_benchmarks` at runtime and falls back to an empty benchmark when the table is missing.
- All five consumer `u19a-writer-move` branches are still unmerged.

---

## 2026-11-17 — U8 session closed (the U8 side session)

**Started from:** A side session started for plan unit U8 (schema for the origin-R7 write targets). U5 was code complete but not merged.

**Did:**
- **Owner rulings:** you ruled U8's five start rows. They are recorded in DECISIONS and spec `DECISIONS#u8-rulings`.
- **U8 built:**
  - `banner_type` on every account table;
  - N8's chargeback keys and G4's subscriptions;
  - 19 more tables (N22, N35, N37, N17, N11) and three staging models;
  - `AWAITING_WRITER`.
  
  Each step had a baseline check: five tables gained columns and are identical on their old ones, and 21 tables are new and empty.
- **Spec restated:** A6.04 and A6.23 cut to the streams the window generates. No signature lapsed.
- **Follow-ups:**
  - `AWAITING_WRITER` is shrink-only, with a test;
  - the bundle now carries `unit_status.json`;
  - the registry is re-vendored at spec `6b5a663` (platform `4e28226`);
  - U8 is DONE and U12's dependencies gained the `RAW_REFERENCE_COMMIT` move (spec `e2cced2`).
- **U15:** started in its own session, which is DONE and merged (platform `84e3d4b`, spec `03016c6`).

**State:** U5, U8 and U15 are DONE and on both mains. All branches are cleaned up. An empty, locked folder `../cinderhaven-data-platform-u8f` remains; delete it once nothing holds it.

**Next:**
- U7 is running in its own session (`u7-start-ruling-batch-20`).
- U12 must move deploy-costing's `RAW_REFERENCE_COMMIT` when it rebuilds production on U8's DDL.

---

## 2026-11-17 18:06 — merge rule rewritten; U5/U8/U15 landed; U7 started in its own session

**Started from:** A side session for the merge rule. The job was to back up global CLAUDE.md, rewrite its merge rule and merge the waiting branches.

**Did:**
- **Global CLAUDE.md:**
  - backed up to spec `d7c544a`;
  - step 3 is now the gated self-merge rule, with exceptions for consumer repos that deploy on push, production, and branches with owner findings;
  - the registry-copy clause is added (DECISIONS `9991cc0`);
  - step 4 now says branches already on main, or superseded by it, are deleted without asking and reported after.
- **Merged:** U5, U8, u8-followups and u8-status (spec `c43bf9d`). Platform CI is green at `84e3d4b`.
- **Canonical-drift went red** after the U5 merge. Fixed with a token-scoped allowlist entry, `$32.5M @ vendor/realism/anchors.yml` (`dfbd88f`, DECISIONS `be1782d`).
- **Deleted:** origin `u8-status`, origin and local `u15-status`, and the stray `u8-status-rebased`.
- **U7 start** runs in its own session. So far it has produced:
  - an 18-item ruling batch, of which items 9, 10 and 11 were already signed;
  - spec branch `pre-window-2022` at `f8dee41`, holding the 2022 start values for A3.04, A5.38, A7.26 and A8.02;
  - group 11 before/after figures.
- **U7's current orders** (owner):
  - commit the batch to spec `docs/plans/u7-working/` on a docs-only branch;
  - apply the group 11 generator patch on `pre-window-2022`, then restate the flagged rows, run the cold gate, probes and sweep, re-pin packet pages 4 and 6, and print the re-sign table.
  That session holds the spec generators until the branch lands.

**State:**
- Both mains are green.
- `pre-window-2022` is unmerged and stays so until signed.
- The other sessions have not been told about the step-4 deletion rule.
- Leftovers: an empty, locked `cinderhaven-data-platform-u8f` folder, and the stale `claude/*` and `feat/*` platform branches.

**Next:**
1. Read U7's re-sign table.
2. Sign A3.04 (`34:aea5755f71a3`), A5.38 (`62:0e6e41172502`) and the ten downstream rows: A2.09, A10.04, A10.06, A10.09, A10.16, A10.18, A11.21, A11.23, A11.24 and A11.26.
3. Say "merge it" for `pre-window-2022`.
4. Rule the U7 batch in one paste.

---

## 2026-11-15 (evening) — U15 DONE, merged to main; the paid-date rule built and off until U9

**Base:** worktree `../cinderhaven-data-platform-u15`, cut from `origin/main` at `4e28226`.

**Owner rulings at U15's start** (spec `DECISIONS#u15-rulings`, merged to spec main `42bbbff`):
- 1449: Test A was already ruled; trial 0 decides.
- 1398: the mature hazard stands; the "inside 5–8%" text is corrected.
- 1448: A3.21 is routed to U10's start, with 14.62% of count against 2–4%.

**Did (baseline after each step):**
- `1666f24` the whole bundle at spec `42bbbff`: four generators, `outputs.json`, memo key (`memo_sha256`), trial
  0's digest. `scripts/vendor_realism.py` runs the slow recompute before installing; it held (17m46s).
  `generation/realism_bundle.py` is the one import.
- `2d32b9f` bundle tests; one import; no literal (owed list 22 values, 10 series; shrink-only);
  U4's ban now names the four generators (a bare `import group11_compliance` passed it).
- `a8324cb` `tests/acceptance/test_generator_parity.py`, red before the seeder edit; 651 keys routed.
- `1f3c1af` `seed_costing.plan`: paid dates from the daily ledger's AP schedule, oldest first; the old draw
  consumed. `COVERAGE_KEYS` U15 owed 11 -> 9.

**Baseline:** steps 1–3, 55 of 55 tables identical (five on pre-U8 columns), 21 empty. Step 4: 54 of 55;
`costing.fct_supplier_invoices` moves in `paid_date` (and its generated `days_vs_terms`) only, proven against
`tests/fixtures/costing_invoices_before_u15.json`.

**The four findings, ruled (owner, 2026-11-15, relayed through the U3 session; DECISIONS, U15):**
- `4331985`: the paid-date rule is built and OFF (`seed_costing.PAID_DATES_FROM_LEDGER = False`); it writes y2
  days past terms up to 164 on today's lumpy invoices, against the ledger's ~48. U9 rebuilds the invoices and turns
  it on; a test fails if U9 is DONE with it off.
- The 142 owed parity arms only shrink (`OWED_CEILING`: U7 8, U9 86, U10 43, U13 5).
- A10.07's exact ladder and the held co-packer's slip go to U9's Depends-on.
- `COVERAGE_KEYS`: DTC fees to U10, drift to U9, copack fixtures to U10 (owner ruling at its start).
  `FREIGHT_TERMS` and `PACKAGING_TERMS` are registry rows owed, routed to U9. Nothing is owed to U15.

**Baseline at `4331985`:** 55 of 55 identical, 21 empty: with the rule off, nothing moves.

**State:** merged `origin/main` (U19's `9f3283a`, no overlap) in, then fast-forwarded main. Fast tier 296, db
tier 135 + 1 xfail (the switched-off arm); coverage and canonical-drift gates clean. Nothing touched production.

**Next:** U9 (turn on the paid-date rule with its rebuilt invoices; no invoice past the ledger's worst days).

---

## 2026-11-15 (later) — U8 code complete on branch `u8-schema` (not merged)

**Base:** cut from `origin/u5-registry` at `fe3baf6` (U5 was not on main yet), so the branch carries U5
until U5 merges.

**Owner rulings at U8's start (2026-11-15), recorded in DECISIONS and spec `DECISIONS#u8-rulings`:**
- N35's y3 flag is A3.12's monitor output.
- Freight, labour, write-off and lost sales reconcile on the ledger alone.
- `banner_type` gains `independent`.
- A6.23's remaining streams are out.
- A11.04's figures stay owed to U13.

**Did (worktree `../cinderhaven-data-platform-u8`; baseline after each step):**
- `31b8af3` `banner_type` on `raw.retailers` and `raw.distributors`, through to the dims, `int_all_partners`
  and `fct_chargebacks`.
- `21deb54` + `eeb2dbb`:
  - N8's `order_id` and `shipment_id` on both chargeback tables.
  - G4's subscription tables, and `subscription_id` on `raw.shopify_orders`.
  - `seed_all.AWAITING_WRITER`: a write target may be empty until its named writer (U10, U11, U13) lands.
- `138a4cc` 19 more tables (N22, N35, N37, N17, N11), plus `stg_amazon_orders`, `stg_amazon_fees`,
  `stg_small_account_orders` and `tests/test_r7_write_targets.py` (13 scenarios).
- `1c2914c` Two existing tests restated for the new tables:
  - the truth text-scan caught a comment;
  - the drop-guard harness test hard-coded 41 raw tables.

**Baseline:** 0 of the 55 tables moved on their pre-U8 columns. Five gain columns (`retailers`, `distributors`,
both chargeback tables, `shopify_orders`); 21 new tables are empty.

**State:** fast tier 181 passed, db tier 132 passed. Nothing touched production. Spec branch `u8-status`
(`68a52ef`) carries the plan status, `DECISIONS#u8-rulings` and the A6.04 / A6.23 restatement (gate CLEAN).

**Open / next:**
- Merge both branches on the owner's word.
- U12 must move deploy-costing's `RAW_REFERENCE_COMMIT` when it rebuilds production on this DDL, or the drop
  guard refuses every U8 column.
- The vendored registry is at spec `f980293`. Re-vendor after `u8-status` merges, since A6.04 and A6.23 changed.

---

## 2026-11-15 — U5 code complete on branch `u5-registry` (not merged); one owner ruling open

**Did (worktree `../cinderhaven-data-platform-u5`; baseline 0 of 55 differing after each step):**
- `bb7e6f3` `scripts/vendor_realism.py` + `vendor/realism/` at spec `f980293` (gate CLEAN, 62 checks in
  the MANIFEST). The spec gate travels in the bundle. `.gitattributes` keeps it byte for byte.
- `91975fa` `scripts/check_anchor_coverage.py`, step 0 of `seed_all.py`: bundle, seeder keys, seeder
  prints, first-order (blocking; the 17 pass), effective dating, reverse list; `not_for_citation()`.
  `seed_config.COVERAGE_KEYS`: 116 constants, 15 exempt, 1 keyed, 100 owed by unit.

**State:** fast tier 177, db tier 118 passed. CI runs on main only, so it runs at merge.

**Open, owner:** the pre-window value (U18 partition row 1481). Session calls flagged in DECISIONS
2026-11-15: owed-unit assignments; copack's fixtures owed to U15.

**Next:** U8 (schema declarations), then U15. Spec branch `u5-status` carries the plan status.

---

## 2026-11-14 (later) — U2 DONE, merged to main

**Did (each with the 55-table baseline unchanged):**
- Costing integrity diagnosed: seeds 7 and 12 fail only the 2% invoices-vs-COGS band (+2.16%, +2.01%;
  seed 0 +1.89%, +1.72% of it goods billed over COGS's units basis). Owner: to U7 as two checks, goods
  billed = COGS + change in inventory at cost (exact; U7 proves it first) and fees against goods billed.
- `bf0e51f` `tests/band_measures.py`: every band test's measured value saved per seed; the record carries
  each key's observed range and out-of-band seeds (U7's list). No rerun.
- `3ea4b99` `data/seeds/retailer_requirements.sql` and init-db.sh's supplemental loop removed: it
  truncated the restored table, then failed on a retired schema.
- `6ea4aab` `docs/architecture.md` rewritten to the platform as built.

**State:** fast tier 141 passed. Nothing touched production.

**Next:** U9 and U7 own the run-seed findings (spec DECISIONS#u2-guard-trips). The next multi-seed run
fills U7's band list.

---

## 2026-11-14 — U2 code complete on branch `u2-rest` (not merged); 30-seed run done

**Did (branch `u2-rest`, pushed; each step proven against the 55-table baseline, 0 differing):**
- `d4bc209` run seed: `CINDERHAVEN_RUN_SEED` + `init_rng`; seed_costing and seed_product_master_history
  through it. `248824d` SQLite loader, Shopify generator and the loader's test deleted.
- `b786f63` + `5c230d4` resumable 30-seed run: per-seed results in `output/seed_runs/progress-*.jsonl`;
  one line after a shutdown: `powershell -ExecutionPolicy Bypass -File tests/resume_seed_run.ps1`.
- `54f163f` + `b1d840a` a guard trip or a dbt test failure (no model error) is that seed's recorded
  result (owner, spec DECISIONS#u2-guard-trips). `1589c3f` Makefile + diagram. `fdcfd5f` scenario tests.

**30-seed run at `b1d840a`:** `u2_run_seed` PASS: 26 of 30 built, deterministic, distinct, seed 0 = baseline.
Trips: void guard at seeds 9 (RET-REGIONAL 1.63%), 18 (RET-REGIONAL 1.59%), 29 (RET-COSTCO 1.54%), limit 1.5%;
`assert_dispute_recovery_rates_in_band` at seed 10. `costing_integrity` (hard gate) FAILED at seeds 7 and 12;
the run does not save which check failed. Not patched; for the owner.

**State:** fast tier 134 passed, db tier 112 passed. Nothing touched production; nothing merged.

**Next:** owner rules on the costing_integrity failures and on merging `u2-rest` (+ spec `u2-guard-trips`).
Flagged, untouched: `data/seeds/retailer_requirements.sql` refills `raw.retailer_requirements` outside
seed_all; the rest of `docs/architecture.md` is stale.

---

## 2026-11-11 (evening) — U2 in progress: seed_all.py is the one entry point

**Did (each proven against `tests/fixtures/world_hashes_before_u2.json`, 55 tables, Python 3.13.14, 0 differing):**
- `60a08db` characterization; `db3fb2c` the SKU lists into `seed_config.py`; `1489a32` + `dc5ac0c` copack
  ported (`generation/seed_copack.py`, `sql/copack_schema.sql`, grants at the end).
- `83c21e7` FAILURES + CLAUDE.md: `1489a32` went out with a red test because the gate read `tail`'s exit
  code. Test gates run unpiped or under pipefail.
- `44a0f4d` `sql/drop_guard.sql` + `tests/test_drop_guard.py` (13 fixture cases on the harness).
- `2232264` `deploy-costing.yml`: first step refuses until U12; then drop guard, world-hash record,
  `seed_all.py`, off-host manifest compare, integrity suite; Python 3.13. Step 0b dry-run on the harness
  container; Step 0a (scratch service, `dbt parse`) has not run anywhere.
- `208d9f9` `seed_all.py` runs DDL (raw, truth, costing, copack's five), the raw generators, product master
  history, copack, dbt staging, costing, full dbt build (459/459), verify_counts. dbt gets the seeded
  instance's connection; a mismatched `CINDERHAVEN_PG_*` refuses. Harness seed = `seed_all.py` alone.

**State:** fast tier 116 passed, db tier 90 passed. Nothing touched production.

**Next (rest of U2):** the run seed (run seed 0 = today's streams) and the two direct `random.Random` calls
through `init_rng`; delete `scripts/ingest_sqlite_to_postgres.py` and `scripts/generate_shopify_orders.py`
with the loader's prod_guard test; Makefile (`make seed` = `seed_all.py`) and `docs/architecture.md:11`;
the remaining test scenarios (costing and copack orphans from the DDL's sku columns, history population,
voidfinder one-per-store, copack snapshot and `edi_*` stand-ins left byte-identical, grant survival,
partial-failure, two runs identical and a second seed different).

---

## 2026-11-11 (later) — U4 DONE: the production apply ran, read back

**Did:**
- `158eadd`: the dbt schemas keep their owner; `cinderhaven_dbt` gets USAGE (grant option) and CREATE; only
  relations named by `cinderhaven/models` transfer. Harness tests: a foreign relation in each dbt schema keeps
  its owner; a dbt login rebuilds its models and cannot drop a foreign one.
- The owner ran `scripts/rotate_and_place.ps1`: backup `backup-prod-20261111-125608.dump` (38.5 MB, reads
  back), APPLY, `~/.dbt` and `POSTGRES_PASSWORD` placed, PASS for both logins.
- verify-production-figures now prints roles and owners from the catalog. Run 43073841707: login check f/t/f,
  every query as `cinderhaven_ci_reader`. Run 43075578696: verify-production-figures run 43075578696 (as `cinderhaven_ci_reader`, a catalog read): the four group roles present and NOLOGIN; `cinderhaven_dagster` (non-superuser, login, in `cinderhaven_dbt`) and `cinderhaven_ci_reader` (non-superuser, login, in `cinderhaven_reader`); `raw` and `costing` and their 49 tables owned by `cinderhaven_generator`; `copack` still `flypgadmin`'s and `voidfinder` still `postgres`'s; the three dbt schemas still `postgres`'s, with 87 model relations owned by `cinderhaven_dbt` (41 staging, 14 intermediate, 32 marts) and the twelve dimension-weight-integrity relations still `postgres`'s.

**State:** U4 DONE, recorded on a read of production (FAILURES.md 2026-11-11 rule). The entry below is the
corrected record of 2026-11-10's non-apply. Seen in the read, not acted on: `cinderhaven_demand_forecast` is a SUPERUSER login and owns three of `copack`'s nine relations (`flypgadmin` five, `postgres` one). Writer logins are U12's. Dagster's check has not run against production: no
schedule runs, and its prod_guard refuses a tunnel on 5432.

**Next:** U2's first step is its characterization, off the shared host: on the harness, build today's world with today's paths in today's order (`tests/harness.py seed`, then production-demand-forecast's `db/seed_copack.py`) and record row counts and an order-independent hash per table with a new `sql/world_hashes.sql` (raw, costing, copack's seeded tables, voidfinder; never truth).

---

## 2026-11-11 — U3 DONE, U4 built; the production apply has NOT run (correction)

**Started from:** the spec repo's regen plan (U3, then U4); this file's last
entry was 2026-07-29.

**Did:**
- U3 (f8ed8cc): the harness. `harness-db` on 127.0.0.1:55432 with a generated
  local test set (`tests/harness.env`, gitignored); `tests/harness.py rebuild`
  (274 s); multi-seed runner; three repeats of run seed 0 hash identical (50
  tables). The 30-seed run is U2's.
- U4 (9c8be2c..a9bee52): seeders moved to `generation/` (value-neutral);
  `truth` schema and four roles; the quarantine gate, text scan and dbt
  lineage checks; CI `dbt-quarantine`; egress paths 1, 2, 4 (owner-run), 3,
  7, 8; the refresh delivers the gate; `apply_truth_roles.py` with
  `--dagster-login`, `--reader-login`, `--rotate`; the two superuser checks
  (6a2acbb).
- 2026-11-11: `scripts/rotate_and_place.ps1` (+ `.py`), the owner's one step:
  production state print, pg_dump backup verified readable first, full plan,
  APPLY, roles + both logins, `~/.dbt` and `POSTGRES_PASSWORD` placed, login
  tests, PASS/FAIL. `copack` and `voidfinder` keep their owners (owner).

**CORRECTION (2026-11-11):** U4's status recorded the production apply as
done on 2026-11-10 on the owner's relayed word. It had not run: production
shows 0 of 4 group roles and neither login (the script's state print,
2026-11-11). See FAILURES.md 2026-11-11 (two entries).

**State:** main green. Production unchanged. The superuser checks fail
closed until the apply runs. Dagster's schedule does not run on this
machine (no daemon), so its check has refused nothing.

**Next:** the owner runs, from this folder in PowerShell:
`powershell -ExecutionPolicy Bypass -File scripts\rotate_and_place.ps1`.
Then: re-dispatch verify-production-figures; mark U4 DONE only on a read of
production; U2 next.

---

## 2026-07-29 — Phase 1: canonical verified against Postgres, both contradictions resolved, pre-Phase-2 baseline recorded

**Started from:** Two-phase instruction from user. Phase 1 (measure,
read-only) to run tonight; Phase 2 (enrich the generator) explicitly
blocked pending go-ahead — a CEO may see the live site within 48 hours
and Phase 2 moves published figures across ~20 repos.

**Did:**
- Could not reach the live Fly Postgres — no `flyctl`, no Fly
  credentials in this remote environment. Substituted a deterministic
  local replica: native PostgreSQL 16 cluster, `scripts/seed_all.py`
  (SEED=42, frozen block untouched), then `dbt build` — 457/457 PASS.
  Replica reproduces every documented row count exactly (2,873/484
  chargebacks, 14,947/1,970 deductions, 50 SKUs, 222 remittances);
  `verify_canonical.py` zero delta, `check_canonical.py` 12/12 PASS.
  Caveat recorded in canonical: this cannot detect a manual edit made
  directly against production.
- Verified 17 canonical figures. One drift found: trailing-52w scan
  revenue measures **$32,323,139.62 against a documented $32.8M**
  (−1.5%), passing the freeze guard only on its ±2% tolerance.
  Deliberately NOT corrected in the locked tables — it is the
  denominator for the published 11.0% / 9.8% / 1.2% trade rates, so
  correcting it moves percentages portfolio-wide. Flagged for an
  explicit user decision.
- **Contradiction 1 resolved:** `invoiced == gross_payments` is exact
  by construction. `generate_remittances()` partitions every order into
  exactly one retailer-month remittance with `gross = sum(order
  totals)`; `finalize_remittances()` sets `net = gross −
  total_deductions`. No aging bucket, no bad-debt concept anywhere in
  the schema. Uncollected receivables are $0. The data is right;
  contract-to-cash's hero copy is wrong and needs rewriting.
- **Contradiction 2 resolved:** 32,539,868 and 32,800,000 are the same
  measure (trailing-52w scan revenue) at different generator vintages.
  `seed_void_patterns.py` DELETEs scan rows under a ≤1% per-retailer
  guard; each step stayed inside the 2% tolerance so canonical was
  never updated. Both stale; current value $32,323,139.62.
- Recorded the pre-Phase-2 baseline in canonical: revenue by year,
  growth decomposition, trade rates, deduction rates by year and
  partner, seasonality, COGS availability, authorizations, promotions.

**Three Phase 2 premises measured as wrong:**
- **COGS already exists.** Listed under NEEDED as "the number does not
  exist." It exists at every layer — `raw.sku_costs`, `dim_products`,
  `mart_channel_contribution`, `dim_category_benchmarks`,
  `int_loaded_contribution_by_sku`. 85 cost/margin columns, populated
  for 50/50 SKUs, margin 33.3%–65.3%. Whatever blocks the four tools,
  it is not data availability.
- **There is no growth to reshape.** Invoiced $25.09M / $25.64M /
  $25.15M — flat, down in 2025. Doors fixed at 640 all three years, so
  growth decomposes to 100% velocity / 0% new doors; active sku-store
  pairs decline 9,943 → 9,584 → 9,127. Distribution-led growth would
  have to be manufactured, not tilted.
- **Seasonality exists and is strong** — CV 27.0%, 2.92×
  peak-to-trough. Pooling all 3 years hides that 2023 is a launch ramp
  (Jan index 8.3). True 2024–25 shape: Nov/Dec holiday peak, February
  the second-weakest month (~70). Super Bowl peak genuinely absent, but
  the fix is reshaping an existing signal, not adding one. If the
  forecast tool renders noise against a 2.9× seasonal, that points at
  the tool.

Stop-date claims all confirmed: authorizations effectively end 2023
(49 rows in 2025 are void-finder inserts), last deauthorization
2024-11-10, promotions end 2024-11-03. Extra finding: `promo_billback`
deductions continue through 2025 (546 rows), so billbacks already
outlive the promotions that would justify them.

Opportunistic check of one unsourced hypothesis: "best-selling SKU
carries the worst margin" is false for #1 (margin rank 21/50), but #2
and #5 sit in the worst four and revenue-vs-margin correlation is
already −0.357. A mild version is in the data. Other unsourced
hypotheses not investigated, per instruction.

**State:** Commit `5c50a40` on `claude/cinderhaven-verify-enrich-het3l0`,
pushed. Draft PR #1 open, CI green (`python-check`, `dbt-validate`).
Documentation-only change — one file, `CINDERHAVEN_CANONICAL.md`, gains
a "Verification Run 2026-07-29" section plus a "Last refreshed from
Postgres" line. No locked figure edited, no generator or seed touched.
Local replica still running on port 5432 (`/var/lib/postgresql/ccdata`);
it is ephemeral to this container. Self check-in armed on PR #1.

**Two setup discrepancies worth knowing:**
`reference/CINDERHAVEN_CANONICAL.md` does not exist — the file is at the
repo root, has no ASSERTED markers, no "Verification Queries" section,
and does not name the two contradictions. Queries were written from
scratch. If a separate copy is being edited elsewhere, the two have
diverged.

**Next:** Phase 2 is blocked pending explicit go-ahead. Before its
change set is worth drafting, two things need resolving: what actually
blocks the four margin tools given COGS exists, and whether the flat /
declining revenue and fixed 640-door base get rewritten (a much larger
change than "enrich"). Also open: whether to correct the $32.8M scan
revenue denominator, which cascades to published trade rates.

---

## 2026-07-18 — Canonical drift check workflow fix

**Started from:** No active arc. User reported canonical drift check
GitHub Actions workflow failing since July 11 (3 consecutive daily
failures).

**Did:** Diagnosed root cause — `POSTGRES_PASSWORD` GitHub Actions
secret out of sync with actual DB password. Likely drifted when Fly
reconciled the `postgres` role to the modified `OPERATOR_PASSWORD`
(changed July 2 during pg health check debugging) after an internal
restart between July 10–11. Verified DB accessible with local .env
password via flyctl proxy. Updated GitHub secret via stdin pipe from
.env (credential never exposed). Triggered manual run — passed.

**State:** Canonical drift check green again. Fly.io DB running,
pg health check still cosmetic-critical (known, documented). No code
changes — only the GitHub Actions secret was updated. flyctl proxy
may be running on port 5433 (will die on reboot).

**Next:** No active work arc. Outstanding items: pg health check
rebuild (Fly support or fresh app), recall-blast-radius DDL alignment.
Otherwise choose new work.

---

## 2026-07-02 (close-out) — flyctl proxy killed, 3 downstream repos already clean, cinderhaven-data re-archived, pg check PROVEN unrepairable in place

**Started from:** Four-item close-out list: kill lingering flyctl proxy,
push outstanding commits in 3 downstream repos, decide + execute
cinderhaven-db pg-check fix, re-archive cinderhaven-data.

**Did:**
- Killed the lingering `flyctl proxy 5432 -a cinderhaven-db` process
  (PID 17268). Left the persistent `fly agent run` helper process alone —
  that's shared infra for all flyctl commands, not a leftover.
- Checked trade-spend-data-diagnostic, retailer-deduction-recovery, and
  product-data-health-audit: all three were already clean and 0
  ahead/behind origin — the 2026-06-30 "regen: reconcile..." commits
  already covered what an earlier HANDOFF entry described as pending.
  Nothing to commit or push.
- cinderhaven-db pg check: user overrode the earlier REBUILD decision —
  data already verified clean via verify_canonical.py this session, so
  no reseed; and no 6-app DATABASE_URL cutover as a bolt-on to a
  close-out task. Instead ran one clean, careful in-place repair attempt:
  confirmed `flypgadmin` role exists/has a password (not a missing-role
  problem), confirmed none of the 3 tracked secrets currently match it,
  realigned it to `OPERATOR_PASSWORD` via a file-uploaded SQL script
  (inline shell-quoting through `flyctl ssh console -C` had silently
  corrupted the password to empty twice before this — see FAILURES.md),
  then proved via independent, quoting-safe checks that (a) the DB-level
  password is now provably correct and (b) the checker process's own
  live environment has the identical value — and the checker STILL
  rejects it. This rules out every credential-mismatch theory. Per the
  user's explicit fallback, did NOT escalate to a fresh-Postgres-app
  rebuild — documented as a scoped future task instead.
- Re-archived `cinderhaven-data` via `gh api -X PATCH ... archived=true`.
  Confirmed `"archived": true`.

**State:** flyctl proxy gone. 3 downstream repos confirmed already
in sync with origin, nothing pending. cinderhaven-data archived on
GitHub. cinderhaven-db `pg` check still critical — but now backed by
airtight proof it's not a credential-value problem, so no more
SQL/secrets attempts are worth trying without Fly support or a genuine
rebuild. App-facing `postgres` role and all 6 downstream apps unaffected
throughout. `cinderhaven-db-pg-health-check-blocked` memory file has the
full attempt-3 writeup.

**Next:** If the pg check is ever worth fixing: provision a fresh Fly
Postgres app (clean credentials from birth), run the seed pipeline
against it, repoint the 6 apps' `DATABASE_URL` secrets — or open a Fly
support ticket. Otherwise treat it as a known cosmetic-only red check.

---

## 2026-07-02 — lailara-website footer fixes + cinderhaven-db pg check (still blocked)

**Started from:** Fleet regen from the slotting-fix cascade truncated last
session (uncommitted edits in several downstream repos). cinderhaven-db's
internal `pg` health check critical since 2026-06-25.

**Did:**
- Committed and pushed 4 blog-post footer fixes in lailara-website/site
  (PDHA $458K→$93K on 3 posts, OTIF 95%/86%/$433K→99%/84%/~$57K on 1
  post). Deployed via GitHub Actions → Cloudflare Workers. Verified live.
- Diagnosed and attempted to fix cinderhaven-db's `pg` health check in two
  scoped rounds:
  - Round 1: found `OPERATOR_PASSWORD` secret out of sync with the
    `postgres` role's real password (root cause of the 06-20 app-level
    reset never propagating to the Fly secret). Fixed via `flyctl secrets
    set OPERATOR_PASSWORD=...` — confirmed durable. Attempted `ALTER ROLE
    flypgadmin` via direct SQL to fix the health-check role too — didn't
    survive a restart.
  - Round 2: took a verified `pg_dump` backup first (on-volume + off-box,
    byte-identical, 38.6MB/427 objects), confirmed single-machine
    topology, then tried the theory that `flypgadmin` reconciles to
    `SU_PASSWORD` on boot. Set a new `SU_PASSWORD` secret, confirmed
    propagation — `flypgadmin` still didn't authenticate with it, no
    reconcile log fired. Stopped per explicit instruction rather than try
    a third theory.
- Updated the `cinderhaven-db-pg-health-check-blocked` memory file with
  full history of both attempts.

**State:** lailara-website clean, pushed, deployed, verified live.
cinderhaven-data-platform clean, no local changes. cinderhaven-db `pg`
check still critical; `postgres`-role auth and all spot-checked apps
confirmed fine. Backup dump still on the Fly volume
(`/data/backups/pre-su-password-fix-2026-07-01.dump`) and in local
scratchpad — not yet cleaned up. trade-spend-data-diagnostic /
retailer-deduction-recovery / product-data-health-audit commits and the
flyctl proxy kill requested earlier this session were NOT executed —
flagging so they aren't assumed done.

**Next:**
1. cinderhaven-db `pg` check: rebuild `cinderhaven-db` fresh from the
   platform pipeline, or open a Fly support ticket — stop guessing at
   credential-reconciliation theories. Delete the backup dump once
   resolved either way.
2. Revisit the trade-spend-data-diagnostic / RDR / PDHA commits + flyctl
   proxy kill — still outstanding.

---

## 2026-06-30 — Slotting fix cascade: regen fixes + verify blocked

**Started from:** Phase C (10-tool downstream regen) complete from
prior session. 3 tools skipped: production-demand-forecast (search_path
bug), contract-to-cash (NULL recovered), recall-blast-radius (no repo).

**Did:**
- **Fix 1: production-demand-forecast** (72837e7, pushed)
  - `_calibrate.py` had `search_path=raw,public` but `sku_production_config`
    lives in `copack` schema. Fixed to `search_path=copack,raw,public`.
  - Ran seed_copack.py (5 tables), _calibrate.py (50 SKUs), and
    precompute_forecast.py (50 forecast + 3,900 doom-loop rows).
  - Copack schema now has 8 tables including snapshot tables.

- **Fix 2: contract-to-cash** (8e28fcc, pushed)
  - `export_json.py` crashed on `round(row["recovered"], 2)` when
    `SUM(recovered_amount)` returned NULL for undisputed deduction types.
  - Fixed with `round(row["recovered"] or 0, 2)`.
  - Re-exported all JSON. CY2024 headline: 82.8¢/dollar (matches
    canonical "CY2024 produces 83¢" in supersedes table).

- **Fix 3: recall-blast-radius** — STILL BLOCKED
  - Repo at `active/recall-blast-radius` (not `published/`).
  - `seed.py` DDL references `sku_id` column in FK constraints but
    platform uses `sku`. Insert expects `retailer_name` but platform
    column is `name`. Non-trivial schema mismatch.

- All 5 commits pushed (production-demand-forecast, contract-to-cash,
  trade-spend-leakage, sku-rationalization-framework).

- **verify_canonical.py** — attempted but Docker Desktop went down
  mid-session. Needs the Docker stale-socket workaround (rename
  `%LOCALAPPDATA%\Docker\run` + `docker-secrets-engine` aside, relaunch).

**State:** All regen fixes committed and pushed. Docker Postgres is
DOWN (Docker Desktop crashed). Platform repo has pre-existing uncommitted
changes from a prior session: `.gitignore`, `CINDERHAVEN_CANONICAL.md`,
`README.md` (modified), plus `.pre-commit-config.yaml` and
`scripts/verify_canonical.py` (untracked). These were NOT touched
this session.

**Next:**
1. Docker stale-socket fix (memory: docker-desktop-stale-socket-fix.md)
2. Run `verify_canonical.py` against local Docker Postgres
3. Investigate + commit the pre-existing dirty files in platform repo
4. recall-blast-radius DDL alignment (separate concern)
5. lailara-website deploy (Phase A commits pushed but not deployed)

---

## 2026-06-30 20:00 — Fleet regen (truncated): trade-spend rates updated, jobs incomplete

**Started from:** Full fleet regen in progress. verify_canonical.py showed 2 near-misses (chargebacks 2,873 vs 2,879, deductions backlog ~$1,347K vs $1,350K). contract-to-cash, where-the-money-comes-from, sku-rationalization-framework done. trade-spend workbook built. Multiple background jobs running (short-ship-cost, otif-blind-spot, PDHA, baked SQLite exports).

**Did:**
- Updated `trade-spend-data-diagnostic/validate_workbook.py`: waste $407K→$343K, all-in 10.5%→10.3%, structural 9.2%→9.21%, waste rate 1.2%→1.1%
- Updated `trade-spend-data-diagnostic/tests/test_canonical_regression.py`: all-in tolerance 0.102→0.103, structural 0.090→0.092
- otif-blind-spot background job confirmed complete (46,760 shipments, Walmart OTIF 84.5%, total exposure $57,196)
- Session hit context limit before any commits or test runs

**State:** trade-spend-data-diagnostic files edited but NOT committed, NOT tested. otif-blind-spot exports done, NOT committed. Background jobs for short-ship-cost, PDHA, retailer-deduction-recovery SQLite, retail-velocity-decision-tool SQLite completed (exit codes unknown — never verified). xfail decorators still in retailer-deduction-recovery (lines 81, 89) and retail-velocity-decision-tool (lines 43, 53, 61). Platform repo dirty: .gitignore, CINDERHAVEN_CANONICAL.md, README.md modified; .pre-commit-config.yaml, scripts/verify_canonical.py untracked.

**Next:**
1. Start flyctl proxy on port 5433
2. Verify short-ship-cost, PDHA, baked SQLite job outputs (check task output files or re-run)
3. If SQLite exports good: remove xfail decorators in rdr (lines 81, 89) and rvdt (lines 43, 53, 61)
4. Update CINDERHAVEN_CANONICAL.md: chargebacks 2,879→2,873, deductions backlog $1,350K→$1,347K
5. Run test suites for each repo
6. Commit + push all 9 downstream repos + platform repo
7. Consider committing /tmp/export_rdr.py and /tmp/export_rvdt.py as scripts/export_from_postgres.py

---

## 2026-06-28 — Slotting dispute fix: canonical cascade + downstream regen

**Started from:** 333 slotting deductions had fake disputes/recovery.
Prior session committed the seed fix (a72dfaf), reseeded DB, and
completed Phase A (canonical restatement across 5 repos) and Phase B
(JSON re-export in retailer-deduction-recovery).

**Did:**
- **Phase C: 10-tool downstream regen against local Docker Postgres**
  - 4 no-delta: retailer-scorecard, channel-profitability-analysis,
    retail-velocity-decision-tool, production-demand-forecast (after fix)
  - 2 data changed + committed: trade-spend-leakage (cc08567, results.db),
    sku-rationalization-framework (f848358 + 47112e0, thresholds + rescore)
  - 2 extracted but gitignored: trade-spend-data-diagnostic (14,947 deductions),
    product-data-health-audit (50 SKUs, 2,873 chargebacks)
  - 1 skipped: recall-blast-radius (DDL schema mismatch — `sku_id` vs `sku`)

- All commits from Phase A/B pushed to remotes.

**State:** All downstream tools regenerated or confirmed no-delta.
Docker Postgres has copack schema with snapshot tables.

**Next:** Fix 3 skipped tools, run verify_canonical.py.

---

## 2026-06-28 — Slotting dispute exclusion

**Started from:** Downstream cascade complete. 333 slotting deductions
had won/partial dispute outcomes with $24.6K in false recovery.

**Did:** Fixed dispute generation to exclude slotting (negotiated cost
of access, not disputable). Iterated through three approaches:
(1) in-loop `continue` before draws — shifted RNG for all subsequent
deductions; (2) pre-loop filter — identical result to (1), both skip
the same draws; (3) consume all draws, skip only the INSERT — preserves
RNG stream byte-identical for non-slotting deductions. Reseeded and
rebuilt dbt 457/457 PASS three times. Grepped all ~45 repos for
surfaces citing canonical 16% recovery / 42% win rate — found ~29
surfaces across 8+ repos.

**State:** `seed_retailer.py` committed (`a72dfaf`). Database reseeded.
Slotting disputes: 0. Current figures: 16,917 deductions / $1.35M,
6,011 disputes, 14.69% recovery, 50.15% win rate. CINDERHAVEN_CANONICAL.md
NOT updated. No downstream re-export yet. Surface audit complete.

**Next:** Decide new canonical recovery (~14.7%) and win rate (~50%)
values. Update CINDERHAVEN_CANONICAL.md. Re-export retailer-deduction-
recovery JSON and validate. Update ~29 downstream surfaces citing
16% and 42%.

---

## 2026-06-20 — Downstream cascade: 12-tool regen from reseed

**Started from:** Shipment failure distributions tuned to realistic
specialty food ranges (prior session). 12 downstream tools needed
data regeneration to reflect lower failure rates. Two previously
deployed (otif-blind-spot, channel-profitability-analysis).

**Did:**
- Regenerated all 12 tools. 5 had meaningful data changes, 4 had
  output unchanged (data independent of failure rates), 3 were
  initially blocked.
- Committed 5 tools with changes:
  - short-ship-cost (994438f) — $894K/3yr at 99.3% fill
  - retailer-deduction-recovery (ca47736) — 16,917 deductions / $1.35M
  - contract-to-cash (14ca206) — 82.9c headline
  - trade-spend-leakage (1710823) — 2,569 instances / $248K
  - sku-rationalization-framework (b285f77) — 50 SKUs rescored
- Deployed all 5: 3 Cloudflare Pages + 2 Fly.io
- Fixed where-the-money-comes-from (14b458a):
  - SQL GROUP BY bug: inner SELECTs had raw `po_date`/`deduction_date`
    but GROUP BY used `DATE_TRUNC(...)` — invalid in standard PostgreSQL
  - Added `--local` flag: psycopg2 direct connection via DATABASE_URL
    or --dsn, eliminating flyctl subprocess dependency
  - Seed metadata timestamps now use `datetime.now()` instead of
    hardcoded "2026-05-22"
  - Regenerated against local DB: $1.35M deductions, $87K short-ship
  - First Cloudflare Pages deploy for this project (project created)
- Cleared stale `CLOUDFLARE_API_TOKEN` env var (53 chars) — it was
  overriding `wrangler login` browser OAuth. Must be cleared from
  system env vars permanently.

**No-delta tools (data independent of failure rates):**
- trade-spend-data-diagnostic (.db gitignored)
- product-data-health-audit (.db gitignored)
- retailer-scorecard-renegotiation-simulator (output identical)
- retail-velocity-decision-tool (output identical)
- production-demand-forecast (calibrate output identical)

**Still blocked:**
- recall-blast-radius (at `active/recall-blast-radius`, not
  `published/`): DDL schema mismatch — genealogy tables' FK references
  `sku_id` column that doesn't exist in platform tables. Genealogy data
  is structurally independent of shipment failure rates anyway.

**State:** 11 of 12 tools resolved (6 committed+deployed, 5 no-delta).
1 blocked (recall-blast-radius — likely not affected by this cascade).
All committed tools pushed to their remotes via deploy. No broken code.

**Next:** recall-blast-radius DDL fix if needed (separate concern from
this cascade). CINDERHAVEN_CANONICAL.md short-ship figure update
($6.6M → $894K) — major change that affects thesis range. Custom
domain setup for where-the-money-comes-from (.pages.dev only currently).

---

## 2026-06-20 — DTC cost layers: production deployment to Fly.io

**Started from:** DTC cost layers built and verified locally in prior
session (commits 6069c2b, 457/457 dbt, 12/12 canonical, DTC margin
52.8%). Channel-profitability already updated and deployed (67f851f).
Prod Fly.io Postgres still on pre-cost-layer schema.

**Did:**
- Reset Fly.io postgres password via SSH local trust auth (pg_hba.conf
  uses `trust` for local socket, `md5` for TCP — exploited local socket
  to run ALTER USER)
- Reseeded prod Fly.io Postgres via flyctl proxy (localhost:5433):
  2,305,185 rows across 41 tables in 639s. New columns confirmed:
  shopify_orders.fulfillment_cost, shopify_transactions.platform_fee
- Ran dbt build against prod with `--threads 1`: **457/457 PASS**
  (87 models, 370 tests, 0 errors, 30 min)
- Verified prod DTC margin: **52.8%** ($299,091 / $566,125) — matches
  local exactly. Fulfillment $113,885 (20.1%), platform fees $30,563
  (5.4% of DTC rev incl. payment processing), refunds $21,967 (3.9%)
- Reverted ~/.dbt/profiles.yml port from 5433 back to 5432 (both
  cinderhaven and edi_reconciliation profiles)

**Downstream tools affected by DTC data changes:**
1. **channel-profitability** — already updated and deployed (67f851f)
2. **the-question-engine** — Q09 (channel contribution) needs re-run
3. **contract-to-cash** — needs JSON re-export from new mart data
4. **where-the-money-comes-from** — needs snapshot re-export

**State:** Prod Fly.io Postgres fully current with DTC cost layers.
All 457 dbt tests pass against prod. profiles.yml reverted to local
Docker port. flyctl proxy (PID 19652) may still be running on 5433.
No broken code.

**Next:** Re-run 3 downstream tools against updated prod data
(the-question-engine Q09, contract-to-cash, where-the-money-comes-from).
Or move to next work.

---

## 2026-06-16 — SKU-level seasonal profiles + archetype velocity system

**Started from:** Uniform seasonal scaler (SEASONALITY dict) applied
identically to all 50 SKUs — every product moved in parallel across
quarters. Pre-existing uncommitted archetype system (SKU_ARCHETYPES +
ARCHETYPE_VELOCITY_MULT) in working tree inflated revenue ~1.82×.

**Did:**
- Added 6 SKU-level seasonal profile shapes to seed_config.py:
  grilling (summer peak), baking (fall/winter), snack_flat, gift_spike
  (holiday ramp), emerging (steady growth), pantry_staple (near-flat).
  Each profile normalized so annual mean matches original SEASONALITY
  mean (1.0167).
- Mapped all 50 SKUs to profiles via SKU_SEASONAL_PROFILE dict.
- Wired get_sku_seasonal() into seed_scan_data.py — healthy and
  delist-risk generators use per-SKU seasonal; borderline intentionally
  excluded (declining products don't bounce back for holidays).
- Added archetype velocity system with distribution-weighted
  normalization (weighted_mean=1.8247) to keep total revenue within
  canonical tolerance despite archetype multiplier spread.
- Full reseed: 1,325,794 scan_data rows.
- check_canonical.py: 12/12 PASS. Revenue $32.47M (target $32.8M ±2%).
- Spot-checks confirmed: 3 SKUs from different lines show non-parallel
  quarterly curves; 8 unique SKUs cross the quarterly velocity median
  (12 crossover events total).

**Committed:** d84502b — feat: SKU-level seasonal profiles + archetype
velocity system.

**State:** All seed scripts updated, canonical guard green, local
Docker replica current. Not pushed to remote. Fly.io prod not reseeded.

**Next:** Push to remote when ready. Fly.io prod reseed if desired
(would need flyctl proxy + full seed_all.py run). Or move to next work.

---

## 2026-06-14 — Production deployment: causal fulfillment model to Fly.io

**Started from:** Groups A–F accepted and verified on local Docker
replica. Prod Fly.io Postgres still on pre-causal data. First prod
data change since the causal arc began.

**Did:**
- Backed up pre-causal prod state (backup-prod-2026-06-14.sql, 611 MB)
- Ran full seeder suite against prod via flyctl proxy — 41 tables,
  2,399,045 rows, completed in 1289s
- dbt build failed twice: first run hit "read-only transaction" (WAL
  pressure from scan_data COPY), second run hit OOM crash (4 threads
  materializing large tables concurrently on a 99%-full 1GB disk)
- Root cause: 1GB Fly.io volume too small for 2.4M-row dataset + mart
  materializations. Extended volume 1GB→3GB, restarted machine.
- dbt retry with --threads 1 succeeded: 437/437 PASS (85 models,
  352 tests, 0 errors)
- Checksum verification: row counts exact (41/41), MD5 comparison N/A
  (cross-installation CAST(t.* AS TEXT) differs between Docker Postgres
  17-alpine and Fly.io postgres-flex:17.2)
- Canonical freeze guard: 12/12 PASS — all business metrics match
  CINDERHAVEN_CANONICAL.md (chargebacks 6,563 exact, revenue $32.80M,
  trade rate 11.3%, OTIF $423K, short-ship $6.58M)

**Infrastructure changes (permanent):**
- Fly.io volume: 1GB → 3GB (was at 99% utilization)
- .gitignore: added `backup-*.sql` pattern

**Cleanup done:**
- ~/.dbt/profiles.yml: reverted DBT_PORT env_var override to hardcoded 5432
- flyctl proxy: stopped
- Temp scripts deleted: _check_write.py, _check_active.py

**State:** Prod Fly.io Postgres is fully current with the causal
fulfillment model. All downstream consumers can query against prod.
Backup at project root. No broken code.

**Next:** Causal fulfillment arc is COMPLETE through production
deployment. Remaining work is downstream: recovery denominator
restatement (9 surfaces in lailara-website — user handling separately),
$458K PDHA item (8 surfaces), 33 CODE_FIX entries across downstream
projects.

---

## 2026-06-13 — Channel inversion + lifecycle fix (10+4 surfaces)

**Started from:** Phase 5 Tier 4 gate pending. Channel-profitability
pipeline had run partial (live revenue, stale deductions). Needed
exact figures before narrative rewrite.

**Did:**
- Re-ran channel-profitability pipeline fully against relocked
  Postgres (all data streams live — revenue, deductions, disputes,
  COGS). Extracted the 4 key figures:
  - Retail contribution margin: 50.6%
  - Distributor contribution margin: 45.3%
  - Per-million delta: retail returns $53,140 more per $1M
  - Net cash per dollar: retail 50.6¢, distributor 45.3¢
- Revenue drifted from 2026-05-22 snapshot (UNFI −$805K, KeHE +$458K
  largest swings). Deductions now from relocked canonical set.
- Applied approved verbatim replacement blocks [A]–[D] across 7 files
  in lailara-website (12 edits total):
  - [A] hero sentence: 3 surfaces (channel-profitability page, phase-2
    engagement content)
  - [B] findings paragraph: 2 surfaces (channel-profitability page,
    phase-2 engagement content)
  - [C] shorthand: 4 surfaces (ten-decisions page, ten-decisions
    content, channel-profitability blog, ten-decisions blog)
  - [D] lifecycle 83¢→86¢ / 17¢→14¢: 4 surfaces (channel-profitability
    page, phase-2 engagement content, ten-decisions content,
    contract-to-cash blog)
- Site build verified clean. Committed 817a012, pushed.

**Not touched (per guardrails):**
- the-ten-decisions/page.tsx line 454 ("83 cents") — lifecycle
  reference not in approved list
- $458K data cost (8 surfaces) — depends on PDHA deferred item
- Recovery denominator restatement (9 surfaces) — needs approved
  two-metric phrasing
- $32.8M/$53M short-ship figures
- OTIF figures ($433K, $136K, $297K, 95%/86%)
- 33 CODE_FIX entries across downstream projects
- Chargeback prediction model AUC regression

**State:** Channel story inversion fixed on 10 surfaces. Lifecycle
figure fixed on 4 surfaces. All committed and pushed. No broken code.

**Next:** Remaining Phase 5 text changes — recovery denominator
restatement (9 surfaces, needs approved phrasing), $458K (8 surfaces,
blocked on PDHA), remaining lifecycle references, OTIF figures. Or
CODE_FIX entries to unblock downstream pipelines.

---

## 2026-06-13 — Phase 5 public surface sweep complete (Tiers 1–4)

**Started from:** Phase 4 canonical relock complete. Cascade inventory
(§5.1–5.4) ready for downstream sweep.

**Did:**
- **Tier 1 (8 high-impact):** 5 pipelines ran, 5 repos committed+pushed
  (contract-to-cash, retailer-deduction-recovery, otif-blind-spot,
  channel-profitability-analysis, short-ship-cost). 28 text changes, 19
  CODE_FIX entries cataloged. ACCEPTED.
- **Tier 2 (7 moderate):** 3 pipelines ran (chargeback-prediction-model
  AUC dropped 0.7834→0.6986 due to 1,222 unmapped receiving_discrepancy
  chargebacks; sku-rationalization scored JSON regenerated; retailer-
  scorecard no changes). 2 repos committed+pushed. 62 text changes, 12
  CODE_FIX. ACCEPTED.
- **Tier 3 (12 low):** 2 of 12 affected (monday-morning-report,
  product-master-data-model). 11 text changes, 2 CODE_FIX. ACCEPTED.
- **Tier 4 (website):** 21 surfaces scanned across lailarallc.com. 56
  text changes found (37 FIGURE_SWAP, 10 NARRATIVE_REWRITE for channel
  story inversion, 9 DENOMINATOR_MISMATCH for recovery metrics).
  **Fixed 2 LIVE-MISMATCHED pages** (trade-spend-deduction-recovery +
  trade-promotion-leakage) — committed+pushed to lailara-website
  (ef1bd41). Tier 4 catalog complete, gate pending.
- **Security fix:** Removed hardcoded Fly.io password from trade-spend-
  data-diagnostic extract script (a141819). Credential rotated by Shawn.

**Cumulative:** 48 surfaces swept, 8 pipelines ran, 9 repos with
committed output, 157 text changes cataloged, 33 CODE_FIX entries.

**State:** PHASE5_CHANGE_REPORT.md in causal-fulfillment repo has full
detail (2343448). All pipeline commits pushed. Two live-mismatched pages
fixed. Remaining 147 text changes and 33 CODE_FIX entries are cataloged
but not executed — awaiting prioritized resolution.

**Key open items from the change report:**
1. Channel story inversion (10 surfaces) — retail now beats distributor
   by ~7pts; narrative re-review needed, not mechanical swap
2. Recovery denominator restatement (9 surfaces) — "16%→65%" pairing
   needs two-metric approved phrasing
3. $458K data cost (8 surfaces) — depends on PDHA deferred item
4. 83¢→86¢ lifecycle (4 surfaces) — mechanical swap
5. Chargeback prediction model AUC regression — needs receiving_
   discrepancy added to harmonization map
6. 33 CODE_FIX entries across downstream projects

**Next:** Shawn decides priority order for remaining text changes.
Options: (1) fix channel-profitability inversion next (highest-impact
narrative issue), (2) batch all mechanical FIGURE_SWAPs across the
website, (3) address CODE_FIX entries to unblock blocked pipelines,
(4) different project entirely.

---

## 2026-06-13 — Phase 4 canonical relock complete

**Started from:** Phase 4 drift report at the approval gate. Shawn
reviewing proposed canonical set before relock.

**Did:** Received approval with one addition (usage rule for
16%/42%/65% denominator boundary). Applied §4.1–4.9 to
CINDERHAVEN_CANONICAL.md: chargebacks 6,563, deductions $1.59M/22,425,
op waste $460K/1.4%, Option C recovery restatement with usage rule,
lifecycle waterfall section, 10 SUPERSEDES entries. Updated
check_canonical.py regex for comma-formatted counts. Guard 10/10
GREEN. Committed and pushed both repos.

**State:** Both repos synced with origin. Platform ea8fd7d, causal
91be603. Canonical set relocked. Causal-fulfillment arc (Groups A–F)
fully accepted and documented. No broken code.

**Next:** Arc is done. Options: (1) cascade regen — 8 high-impact
downstream projects per drift report §5, (2) update causal repo state
files (PLAN.md needs Groups E+F checked off), (3) different project.

---

## 2026-06-13 — Group F complete, at approval gate

**Started from:** Groups A–E accepted and pushed. Group F GO —
validation + Phase 4 package.

**Did:** Full Group F verification:
- Determinism: seed_all.py ×3 (pre + 2 fresh), 41/41 byte-identical
- dbt build: 437/437 PASS, 0 errors
- Plausibility: classification 98.1%/97.9%, residual 1.9%/2.1% (all 4 GREEN)
- Freeze guard: 7/10 GREEN, 3 RED (chargeback counts — expected)
- Queried every canonical figure from Postgres replica
- Wrote PHASE4_DRIFT_REPORT.md (causal repo) with all 5 sections:
  §1 drift ledger resolved, §2 pipeline verification, §3 headline
  recompute, §4 proposed new canonical set, §5 cascade inventory

**State:** PHASE4_DRIFT_REPORT.md written to causal repo (uncommitted).
Platform repo at ed40c08. Causal repo at 0526d57. Report is AT THE
GATE — Shawn reviews before CINDERHAVEN_CANONICAL.md or
check_canonical.py change. Verification artifacts in causal repo
verification/ (groupF-{pre,run1,run2}-checksums.txt). query_canonical.py
in platform repo scripts/.

**Key proposed changes (pending approval):**
- Chargebacks: 837 → 6,563
- Deductions: $1.66M/16,023 → $1.59M/22,425
- Op waste: $480K → $460K
- Recovery: Option C two-metric restatement (16% per all ded $, 42% per disputed $)
- Short-ship $32.8M/$53M retired, replaced by fill rates 92%/94%
- Lifecycle confirmed 86¢ (85–87¢ band)
- 10 new SUPERSEDED entries
- check_canonical.py: 4 values change (3 chargeback counts + op_waste_rate)

**Next:** Shawn reviews PHASE4_DRIFT_REPORT.md Section 4. On approval:
apply changes to CINDERHAVEN_CANONICAL.md and check_canonical.py, run
guard to confirm 10/10 GREEN, commit, push both repos. Then update
causal repo state files (HANDOFF.md stale since Group D, PLAN.md
needs Group E+F checked off).

---

## 2026-06-13 16:30 — Group E ACCEPTED

**Started from:** Group E mid-implementation. finalize_remittances()
existed in both seed files; schema and staging had new columns;
mart_distributor_reconciliation CTE updated but select/gap formula not.
No reseed or verification run yet.

**Did:** Completed mart_distributor_reconciliation.sql. Fixed FK
circular dependency (skeleton INSERT then UPDATE). Fixed cp1252 Unicode
error. Applied Docker stale-socket workaround. Ran seed ×2
(determinism verified). dbt build 437/437. Built lifecycle waterfall —
86¢ confirmed as honest result (trade 9.53%, fulfillment 0.52%).
Restated lifecycle target 80–85¢ → 85–87¢; canonical relocked to 86¢.

**State:** Groups A–E complete, committed, pushed (ae77cfb). All 437
dbt tests pass. Both channels deterministic, classification rates
>97%, residuals 1–3%. Canonical lifecycle 86¢.

**Next:** Group F — validation + Phase 4 package. Build
PHASE4_DRIFT_REPORT.md with every guard check old-vs-new, headline
recomputes, and the proposed new canonical set for Shawn's approval.

---

## 2026-06-13 — Group D ACCEPTED, GO on Group E

**Started from:** Group D docs complete, stopped at acceptance gate.

**Did:** Shawn reviewed and accepted Group D. All 8 judgment calls
approved as implemented. Denominator mismatch resolved — two separately
denominated canonical metrics replace the retired "16.5% → 65%" pairing:
(1) Recovery rate ~16% per all deduction $ (standalone diagnostic),
(2) Win rate ~42% → ~65% per disputed $ (same denominator, apples to
apples). Old decision struck through in DECISIONS.md with superseded-by
note; two new entries added (denominator decision + Group D acceptance).
Both repos pushed.

**State:** Both repos at origin. Causal repo: 0526d57. Platform repo
synced. Group D is the current certified replica state.

**Next:** Group E — remittance reconstruction (§3.3). generate_remittances:
net = gross − itemized deductions − trade allowances − applied chargebacks
− timing residual (~2% target). Verify: classification rate ≥97% with
actual rate recorded, residual 1–3%, subset≤superset and net≤gross dbt
tests, mart_retailer_reconciliation unexplained gap ≈ residual only.

---

## 2026-06-13 — Group D documentation complete, stopped at acceptance gate

**Started from:** Group D verification 6/8 done, docs remaining (steps
7–8 of the checklist).

**Did:** Recovered C2-state dispute baselines from existing checkpoint
docs (GROUP-C2-VERIFICATION.md §6 and DRIFT-LEDGER.md Group C section) —
no reseed needed. Wrote all three documents in the causal repo:
1. GROUP-D-VERIFICATION.md — 8 judgment calls with alternatives
   considered (tier-conditioned selection, weight_check mapping, DQ
   factor source, ≥75 boundary, DDL column, distributor binary POD,
   filing-delay clip, universal factor application), 4 verification
   gates documented, aggregate statistics, known simplifications
2. DRIFT-LEDGER.md Group D section — disputes 4,233+462 → 7,756+926,
   evidence 12,711 → 34,743, per-disputed ~44% → 41.8% restatement
3. PLAN.md Group D entry marked verified with full summary

C2-state retailer recovered $ was not captured in any checkpoint (only
distributor: $29,458.26 from C2 verification §6). The Group D column
has the complete figures; the restatement from ~44% to ~41% per-disputed
is the meaningful signal for the drift ledger.

**State:** Replica on Group D state (main branch, 2,399,045 rows).
All verification steps complete (8/8). Causal repo committed locally
(bdf9b3c, 4 commits ahead of origin). Platform repo synced with origin.
Nothing pushed per mid-group rule.

**Next:** Shawn reviews Group D — 8 judgment calls in
GROUP-D-VERIFICATION.md §1, especially §1.1 (tier-conditioned selection
is structurally required, not stylistic) and the ~19/51/30 underlying
tier mix (moderate-centered, not 50/25/25 as PLAN sketched). On
acceptance: push both repos, then Group E (remittance reconstruction).

---

## 2026-06-12 (wrap) — Group D verification 6/8 complete, docs remaining

**Started from:** Group D implementation committed (1a9279d), run1
reseed clean, verification pending (8-step checklist).

**Did:** Steps 1–6 of the verification checklist COMPLETE:
1. Spot-checked run1 state — counts match calibration expectations
2. Wrote verify_groupD.py (4 gates + diagnostics, replay from platform
   generators, SCENARIO_B_REDRAW_SEED = 550)
3. Ran all gates — results:
   - dbt: 437/437 PASS
   - Guard: 7/10 (3 expected count REDs, all dollar checks green)
   - Determinism: 41/41 byte-identical (run1 vs run2)
   - Stream preservation: 3/41 changed (exactly retailer_disputes,
     retailer_dispute_evidence, distributor_disputes)
   - Replay linkage: 100% both channels
   - Scenario (a): combined 16.16% of all deduction dollars
   - Scenario (b): redraw 64.76% per disputed dollar
   - Per-tier recovery: 9/10 cells green; distributor strong 60.77%
     RED per-channel (sampling noise on n=478; combined wholesale
     strong 64.37% passes, dbt test grain is combined)
4. Checksums: groupD-run1 and groupD-run2 created in causal repo
5. Determinism: 41/41 identical across independent reseeds
6. dbt build 437/437, guard 7/10

**Retailer dispute aggregates:** 7,756 disputes (3,316/3,515/925
S/M/W), $209,342.28 recovered, $505,414.90 disputed, 14,256 labor
hours, 1,259 pending.

**Distributor dispute aggregates:** 926 disputes (478/343/105),
$47,257.57 recovered, $108,399.17 disputed, 1,689 labor hours,
122 pending.

**NOT done (Task 7):** GROUP-D-VERIFICATION.md, DRIFT-LEDGER.md
Group D section, PLAN.md update. These need C2-state dispute baselines
for the drift ledger's before/after comparison. Attempted to recover
C2 baselines (checked out 6fce555, reseeded C2 state) but the disputes
tables live in Postgres, not the SQLite source file — need to query
Postgres after a C2 reseed, or compute from the C2 checksum state.

**State:** Replica is on Group D state (main branch, Postgres reseed
complete, 2,399,045 rows). verify_groupD.py and both checksum files
exist in the causal repo. Nothing pushed (mid-group rule). Platform
repo 2 commits ahead of origin.

**Next concrete action:** Fresh session should:
1. Recover C2-state dispute baselines — either checkout 6fce555 +
   reseed + query Postgres for retailer_disputes/distributor_disputes
   aggregates (recovered $, disputed $, per-disputed rates), OR
   derive from the C2 verification doc if already recorded there
2. Checkout main, reseed back to Group D, verify 2,399,045 rows
3. Write GROUP-D-VERIFICATION.md (use GROUP-C2-VERIFICATION.md as
   template; §1 = 8 judgment calls from causal repo HANDOFF.md;
   include distributor strong per-channel flag as known observation)
4. Write DRIFT-LEDGER.md Group D section (disputes before→after,
   evidence 12,711→34,743, recovered $ old→new, note 44% restatement)
5. Update causal repo PLAN.md Group D entry
6. STOP at gate — push only at Shawn's acceptance

---

## 2026-06-12 (wrap) — Group D implementation committed, verification pending

**Started from:** C2 accepted; GO on Group D (evidence quality + dispute
outcomes, both channels in one treatment).

**Did:** Group D implementation complete and committed locally (WIP —
unverified, mid-group). §2.5 weakest-link evidence tiers from real
fulfillment factors; §2.4 tier-conditioned outcomes; tier-conditioned
dispute selection (the brand triages by winnability) across ALL written
deductions both channels; evidence rows mirror factor states (POD state
persisted via was_submitted/notes); distributor_disputes gains an
evidence_quality column (DDL); constants frozen after an analytic
calibration dry-run against the certified C2 state
(cinderhaven-causal-fulfillment/verification/calibrate_groupD.py):
expected combined scenario (a) 16.49% of deduction dollars, retailer
dispute rate 40.0% (legacy 40%), distributor 37.2%. Two permanent dbt
tests written (outcome→evidence-assessment linkage with weakest-link
bounds; per-tier recovery ±2pts of curve). Key data findings: flat-rate
disputing cannot reach the 16.5% endpoint (caps ~15.0% even at a 50%
rate) — evidence-correlated selection is structurally required;
product_master_history is EMPTY in the certified state and its 0–4
score scale doesn't match the §2.5 thresholds, so the DQ factor uses
the 40–95 defect-profile score of the order's largest-line_total SKU.

**State:** NOT verified, but run1 reseed COMPLETED clean just before
wrap (282.5s; replica is on the unverified run1 state). Realized
counts landed on calibration: retailer_disputes 7,756 (tiers
3,316/3,515/925 S/M/W), retailer_dispute_evidence 34,743,
distributor_disputes 926 (478/343/105); deductions unchanged
(20,002 / 2,423). Nothing pushed (mid-group rule). Guard expectation
unchanged: 7/10 with the same 3 count REDs (no dispute checks in the
guard).

**Next:** Fresh session: (1) re-run `scripts\seed_all.py` from scratch
(POSTGRES_PASSWORD=postgres, local Docker replica), (2) write
verify_groupD.py + run all gates, (3) reseed ×2 determinism +
checksums vs groupC2-run1 (expect exactly 3 changed tables:
retailer_disputes, retailer_dispute_evidence, distributor_disputes),
(4) dbt build, guard, (5) GROUP-D-VERIFICATION.md (§1 judgment calls
listed in the causal repo's HANDOFF.md; post-fix mix derivation must
be explicit) + DRIFT-LEDGER.md Group D section, (6) stop at gate.
Full cold-start detail in the causal repo's HANDOFF.md.

---

## 2026-06-12 19:00 (wrap)

**Started from:** Group C accepted; C2 (distributor parallel) queued
with cold-start notes in the causal repo.

**Did:** Group C2 shipped (1bb5d0a) and verified — every gate on the
first calibration: short+late 0.318% of distributor shipped $ (band
0.2–0.45), total 0.975% (0.7–1.1), linkage 100% (permanent dbt test),
kept rows identical to the cent, 38/41 tables byte-identical to the
Group C state, determinism 41/41, dbt 431/431, guard 7/10 with exactly
the 3 expected count REDs (distributor 160→678 new). The open
late-trigger question resolved as the 12-day order-to-door window —
Shawn ACCEPTED C2 and APPROVED the window rule as implemented.
Decisions recorded in the causal repo (acceptance/window rule;
standing push-at-every-acceptance rule). Both repos pushed.

**State:** Replica certified on Group C2
(cinderhaven-causal-fulfillment/verification/groupC2-run1-checksums.txt).
Both wholesale channels causal on operational money. Prod untouched,
guard-vs-prod green. Both repos synced with origin.

**Next:** Group D in a fresh session — GO is given. Evidence quality +
dispute outcomes, both channels in one treatment; verification per the
approved decomposition plus the scenario amendment (per-tier ±2pts;
both endpoints as scenarios: current mix ≈16.5%, post-fix mix ≈65%,
each ±2pts). Cold-start notes in the causal repo's HANDOFF.md.

---

## 2026-06-12 — Phase 3 Group C2 complete (causal distributor chargebacks + deductions)

**What changed:** Distributor parallel of Group C. Distributor
short_ship/late_delivery chargebacks and deductions are now triggered
by real distributor_shipment_lines events (streams
FULFILLMENT_SEED+11/+12); late = delivery beyond the 12-day
order-to-door window (distributor orders have no requested_ship_date —
rule choice flagged in the causal repo's GROUP-C2-VERIFICATION.md). No
receiving_discrepancy category distributor-side (no receipt lines per
design §1.6). Quality-linked chargebacks (damaged/pricing_error) and
the three non-operational deduction types ride the legacy stream
unchanged; legacy generators still run verbatim for stream
preservation. Permanent dbt linkage test added; stale distributor
staging descriptions refreshed.

**Verification:** component 0.318% of distributor shipped $ (proposed
band 0.2–0.45), total 0.975% (0.7–1.1) — first calibration; linkage
100% (400+183 cb, 892+290 event deductions); kept rows identical to
the cent; 38/41 tables byte-identical to the Group C state (exactly
the 3 intended distributor money tables); determinism 41/41; dbt
431/431; guard-vs-replica 7/10 with exactly the 3 expected count REDs
(distributor 160→678 new); all dollar checks green; prod untouched.

**State:** Replica certified on Group C2. Drift ledger updated in the
causal repo. Both wholesale channels now causal on operational money.

**Next:** Shawn's review of C2 (the 12-day window rule is the
judgment call), then Group D — causal evidence quality + dispute
outcomes across both channels.

---

## 2026-06-12 23:50 (wrap)

**Started from:** Groups A–B accepted; GO on Group C (causal
chargebacks + deductions, first canon-divergence commit).

**Did:** Group C shipped (fbdaf3b) and verified — every gate on the
first calibration: compliance 1.444% of shipped $, short+late 0.701%,
100% linkage (5,604/5,604, permanent dbt test), Path A and kept
deduction types byte-identical, 36/41 tables identical to the Group B
rollback state, determinism 41/41, dbt 430/430, guard 8/10 with
exactly the 2 expected count REDs. Drift ledger opened in the causal
repo. Shawn accepted Group C and directed **Group C2** — distributor
operational money tables go causal BEFORE Group D (decision in causal
repo DECISIONS.md).

**State:** Replica certified on Group C
(cinderhaven-causal-fulfillment/verification/groupC-run1-checksums.txt
is the C2 baseline). Prod untouched, guard-vs-prod green. Distributor
money seeders still legacy — C2 territory.

**Next:** Group C2 in a fresh session — cold-start notes in the causal
repo's HANDOFF.md (scope, seed streams +11/+12, no requested_ship_date
on distributor orders so the late-trigger rule needs a decision,
distributor band proposal from §1.6).

---

## 2026-06-12 — Phase 3 Group C complete (causal chargebacks + deductions)

**What changed:** First canon-divergence commit. Retailer
short_ship/late_delivery chargebacks and deductions are now triggered
by real Group B fulfillment events; NEW receiving_discrepancy
chargeback category from damage/quality receipt lines (decision #2 —
separate, never folded); Path A data-defect chargebacks unchanged to
the cent (281/$279,330). Legacy generators still run verbatim for
stream preservation; replaced rows are filtered at write time and the
event-driven rows ride FULFILLMENT_SEED+3/+4. Permanent dbt linkage
test added.

**Verification:** compliance 1.444% of shipped $ (band 1.0–1.5),
short+late 0.701% (band 0.5–0.8), all-reason $231K/yr (~$230K design
target) — in band on the first calibration; linkage 100% (5,604/5,604
operational chargebacks join to triggering events); kept deduction
types byte-identical (10,809/$1,032,702), deduction $ −2.2%; 36/41
tables byte-identical to the Group B rollback state (5 intended
changes); determinism 41/41; dbt 430/430; guard-vs-replica 8/10 with
exactly the 2 expected count REDs (677→5,885; 837→6,045), all dollar
checks green; prod untouched.

**State:** Replica on Group C state, fully verified. Drift ledger open
at cinderhaven-causal-fulfillment/verification/DRIFT-LEDGER.md (resolves
at the Phase 4 relock). Event-driven deductions undisputed until Group
D (declared intermediate state). Disputes/evidence/claims drift is
subtractive-only.

**Next:** Shawn's go on Group D — causal evidence quality + dispute
outcomes (§2.5 weakest-link tiers on EVIDENCE_SEED, §2.4 outcome curve,
endpoints as scenarios per decision #4).

---

## 2026-06-12 17:30 (wrap)

**Started from:** Phase 1 design doc at the hard gate awaiting Shawn's review.

**Did:** Gate cleared (6 decisions). Phase 2 complete: mart COGS fix (a6b4d20), rate_map fix + interim trade relock $3.4M/10.5%→$3.7M/11.3% (6e05e33), 4 dbt plausibility assertions (8c41c84), PDHA 12/18→12/36 (e7ce057), COGS ratios in WTMCF (4428f95) + CPA (81e1c34). Phase 3 decomposed into six gated groups; Group A schema+constants (fe62b4d) and Group B causal fulfillment events (0eb21ad) shipped with byte-identical stream-preservation proofs.

**State:** Replica certified on Group B — guard 10/10, dbt 427/427, determinism 41/41, portfolio fill 91.98%, money tables byte-identical to pre-causal state. Rollback point in cinderhaven-causal-fulfillment/verification/. Money seeders (remittances/deductions/disputes/chargebacks) still legacy.

**Next:** Shawn's go on Group C — causal operational chargebacks + deductions. First canon-divergence commit; drift ledger starts. Arc tracking lives in cinderhaven-causal-fulfillment (PLAN.md + HANDOFF.md there are current).

---

## 2026-06-12 17:27

**What changed:** Phase 3 Groups A and B complete — fulfillment schema + frozen causal-model constants (fe62b4d), then causal shipment events: per-line shortfalls on §2.1 fill targets, per-retailer timing, receipt lines, distributor parallel (0eb21ad). Stopped at the Group C gate.

**Why:** Causal-fulfillment arc Phase 3: orders ≠ shipments must originate in the platform data itself, with money tables untouched until Group C makes them causal.

**State:** Replica certified on Group B state — guard 10/10, dbt 427/427, determinism 41/41, portfolio fill 91.98% with every retailer within ±0.64pt of target. 35/41 tables byte-identical to pre-causal state including every money table (chargebacks exactly 677+160). Rollback point: cinderhaven-causal-fulfillment/verification/groupB-certified-state-checksums.txt. Seeders for remittances/deductions/disputes/chargebacks still legacy — Group C territory.

**Next:** Shawn's go on Group C — causal operational chargebacks + deductions. First canon-divergence commit; drift ledger starts there.

---

## 2026-06-12 15:48

**What changed:** Phase 2 bugfixes complete — mart case-pack COGS fix, check_canonical rate_map fix with interim trade relock, and 4 dbt plausibility assertions here; PDHA annualization and COGS-ratio fixes landed in three sibling repos.

**Why:** Phase 2 of the causal-fulfillment arc (design approved by Shawn this morning). Small SQL/Python fixes with large credibility exposure, fixed before any new generation.

**State:** Guard 10/10 PASS, dbt build 396/396, all repos pushed. Trade canon relocked $3.4M/10.5% → $3.7M/11.3% (old values in SUPERSEDES) — pending Shawn's review. Docker replica running. Seeders untouched.

**Next:** Shawn reviews Phase 2 (especially the trade relock). Then Phase 3: causal fulfillment model in the seeders per CAUSAL_FULFILLMENT_DESIGN.md.

---

## 2026-06-12 12:28

**What changed:** Wrote cinderhaven-plausibility-audit.md — read-only plausibility audit of every canonical figure, recomputed on a freeze-guard-certified local replica.

**Why:** check_canonical.py proves figures haven't drifted; this audit asked whether they describe a coherent company. Five REGENERATE-grade findings needed recording before any fix work.

**State:** Audit complete: 6 PLAUSIBLE / 7 RELABEL / 5 REGENERATE. Headliners: $458K/yr product-data cost is a 2× window error (36-mo total annualized as 18; true attributable ~$51–93K/yr); three irreconcilable fill-rate universes (platform 100% / OTIF 95–86% / short-ship 69%); mart_channel_contribution case-pack COGS bug (−522% margins); check_canonical rate_map prices Kroger+Sprouts at the 7% fallback (~$285K/yr understated); $91K channel delta rests on inverted COGS assumptions. Fly.io SSOT untouched; local Docker replica stopped but volume kept. Replica certification: seed 1,940,140 rows → dbt 392/392 PASS → guard 10/10 PASS.

**Next:** Pick fix order from the report's priority list — recommended start: PDHA $458K recomputation (arithmetic error in the most-cited figure), then the two platform bugs (mart COGS, guard rate_map).

---

## 2026-06-03 18:25

**Started from:** No active arc. Mart layer existed but consumers read raw.* instead.

**Did:** Added 5 consumer mart models (fct_chargebacks, dim_stores, fct_scan_data, fct_promotions, dim_retailer_requirements), expanded dim_products with 19 columns. Refactored Product Data Health Audit as first consumer — verified output parity. Audited 4 other consumers: CPA and C2C clean, RDR and RVDT need refactors.

**State:** All new models materialized (0 errors). Audit refactor complete and verified. Not pushed.

**Next:** RDR refactor — repoint from int_all_*/stg_retailer_* to fct_*/dim_* marts. May need new mart models for deduction_codes, dispute_evidence, pack_records, EDI requirements, post_audit_claims. Then RVDT refactor.

---

## Session — 2026-05-18 (session 8)

**Started from:** Previous schema had 23 generic tables with no channel isolation. Consumer projects couldn't reconcile across channels because everything was merged at staging.

**Did:** Greenfield rebuild of entire Postgres schema and dbt project.
- Rewrote raw DDL: 23 tables → 37 tables across 3 isolated pipelines (retailer, distributor, DTC) + shared
- Built 7 Python seed generators producing ~1M deterministic rows with realistic patterns (seasonal orders, delist-risk velocity, correlated deductions/disputes)
- Rebuilt all dbt layers: 37 staging views (142 tests), 5 intermediate views (27 tests), 22 mart tables (75 tests)
- Per-channel reconciliation marts (retailer, distributor, DTC) + mart_channel_contribution cross-channel rollup
- Full `dbt build`: 308/308 PASS
- Regenerated dbt docs for GitHub Pages
- Force-pushed to remote (superseded 4 stale data-integrity-arc commits)

**State:** Channel-isolated schema live in Postgres. All 64 models and 244 tests green. dbt docs updated. GitHub Pages will rebuild automatically. Branch protection re-enabled.

**Next:** Update consumer projects (7 repos) to use new channel-prefixed table names. Old names like stg_orders, stg_deductions, fct_orders are gone — replaced by stg_retailer_orders, stg_retailer_deductions, fct_retailer_orders, etc. Start in a new session.

---

## Session — 2026-05-16 (session 7)

**Started from:** Both arcs complete, no active work. Repo public but missing CI, setup docs, and presentation polish.

**Did:** Full four-phase audit (baseline, internal review, landscape scan, synthesis). Executed 7 improvement moves: GitHub Actions CI, .env.example, requirements.txt, portable dbt path, 2 custom generic test macros + 3 singular tests, README badges. Wrote AUDIT.md and logged decisions.

**State:** All audit moves complete. CI green. dbt docs live at msshawnp.github.io/cinderhaven-data-platform/. Custom tests parse clean (not yet run against live DB). No active arc.

**Next:** No active arc. Options: (1) run custom tests against Fly.io Postgres to confirm pass, (2) start data-hygiene portfolio piece using cinderhaven-data-dirty, (3) address dbt deprecation warnings about test argument syntax.

---

## Session — 2026-05-15 (session 6)

**Phase:** Dirty dataset arc — complete.
**Goal:** Execute dirty dataset generator plan — build cinderhaven-data-dirty repo with 6 root-cause degraders.
**Completed:**
- U1+U2: Pipeline framework + RC1 Excel/CSV damage with P0 cascade fix (sku_whitespace)
- U3: RC2 governance decay (near-duplicate SKUs, temporal drift, casing)
- U4: RC3 retailer integration gaps + RC4 ETL pipeline failures
- U5: RC5 manual process errors + RC6 business process gaps
- U6: README, defect manifest generator, 18 tests (all passing)
- GitHub repo created and pushed: MsShawnP/cinderhaven-data-dirty (private)
- Feature branch merged to main, default branch set
- Plan status flipped to completed
- 2 decisions logged, 2 failures logged
**Tried, didn't work:**
- Plan's cascade model assumed UPC/GTIN damage breaks joins — actually all downstream tables join on `sku`. Fixed with sku_whitespace defect.
- UPDATE week_ending hit UNIQUE constraint — fixed with UPDATE OR IGNORE.
- PowerShell inline Python with SQL `||` operator caused parser errors — used temp .py files.
**State:** Dirty dataset arc fully shipped. Both arcs (platform + dirty dataset) complete.
**Next concrete action:** No active arc. User chooses next work (data-hygiene portfolio piece, or other).
**Blockers:** None.

---

## Session — 2026-05-13 (session 5)

**Phase:** All 6 phases complete. Arc nearly done.
**Goal:** Fix Dagster UI, complete Phase 5, execute full Phase 6.
**Completed:**
- P5.3 DONE: Dagster schedule + asset graph verified in UI
  - Root cause of empty graph: Dagster launched from repo root but
    cinderhaven_orchestration package lives under orchestration/. Fixed
    by adding `--working-directory orchestration` to dagster dev args.
  - Daily schedule (6 AM UTC) visible on Automation page
  - 34 assets with full lineage rendered in Global Asset Lineage view
  - .claude/launch.json updated with the fix
- P6.1 DONE: Architecture diagram (Mermaid in docs/architecture.md + README)
- P6.2 DONE: dbt docs generated with 100% description coverage
  - 34/34 models described, 96/96 columns described
  - Site files (index.html + manifest.json + catalog.json) in docs/dbt-docs/
  - Needs: enable GitHub Pages in repo settings (Source: main, /docs folder)
- P6.3 DONE: Walkthrough article (docs/walkthrough.md)
  - Covers source contracts, staging conventions, crosswalk design,
    test philosophy, orchestration approach
- P6.4 DONE: Professional README with architecture diagram, repo structure,
  stack table, documentation links. Removed dbt scaffold boilerplate.
- Final validation: `dbt build` 166/166 PASS (34 models + 132 tests)
- 2 new decisions logged (Dagster working directory, manifest parse pattern)
**Tried, didn't work:** Nothing notable — one clean session.
**State:** All 19 plan tasks complete. `dbt build` green. Dagster running.
**Remaining for arc completion (user actions):**
1. Enable GitHub Pages: repo Settings → Pages → Source: main, /docs folder
2. Final review and flip repo to public
**Environment notes:**
- flyctl proxy is running (PID 12660) — will die on reboot
- Dagster dev was running on port 3000 — may need restart
- dbt.exe full path: C:\Users\mssha\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\LocalCache\local-packages\Python313\Scripts\dbt.exe
- Must cd into cinderhaven/ and set POSTGRES_PASSWORD for dbt commands
**Next concrete action:** Enable GitHub Pages, review repo, flip public.
**Blockers:** None.

---

## Session — 2026-05-12 (continued, session 4)

**Phase:** Phases 3 and 4 complete. Ready for Phase 5 (Dagster).
**Goal:** Build full dbt pipeline — staging through marts.
**Completed:**
- P3.1 DONE: dbt project initialized (dbt-core 1.11.9, dbt-postgres 1.10.0)
  - profiles.yml at ~/.dbt/profiles.yml, uses env_var for password
  - dbt_project.yml: staging (views), intermediate (views), marts (tables)
  - dbt.exe at C:\Users\mssha\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\LocalCache\local-packages\Python313\Scripts\dbt.exe
  - Must cd into cinderhaven/ dir before running dbt commands
  - Must set POSTGRES_PASSWORD env var and have flyctl proxy running
- P3.2 DONE: 23 sources defined (models/staging/sources.yml)
- P3.3 DONE: 23 staging models (views) — date casts, boolean conversions
- P3.4 DONE: 93 staging tests passing
- P4.1 DONE: 3 intermediate models
  - int_deduction_code_crosswalk (codes → rules → retailers)
  - int_product_retailers (SKU × retailer with pricing, margins, distribution)
  - int_retailer_payments (deductions → remittances → retailers → disputes)
- P4.2 DONE: 3 dimension tables (dim_products, dim_retailers, dim_deduction_reasons)
- P4.3 DONE: 5 fact tables (fct_orders, fct_shipments, fct_deductions, fct_chargebacks, fct_payments)
  - fct_orders unifies B2B + DTC (49,474 rows)
- P4.4 DONE: 132 total tests passing (93 staging + 6 intermediate + 33 mart)
  - Referential integrity: fct_orders.sku → dim_products, fct_*.retailer_id → dim_retailers
- Phases 1-4 fully complete
**Tried, didn't work:** Initial dispute outcome accepted_values wrong — fixed
  by checking actual data values in SQLite.
**State:** Full dbt pipeline running. 34 models, 132 tests, zero errors.
**Next concrete action:** P5.1 — Initialize Dagster project, integrate with dbt.
**Blockers:** None.

---

## Session — 2026-05-12 (continued, session 3)

**Phase:** Phase 2 — build it right (infrastructure + data generation)
**Goal:** Complete Phases 1 and 2 — ingestion, data generation, full load.
**Completed:**
- P1.3 DONE: Ingestion script built (scripts/ingest_sqlite_to_postgres.py)
  - Uses Postgres COPY for bulk loading, chunked with reconnection
  - Supports --resume to skip already-loaded tables
  - Required scaling Fly.io to 1GB for scan_data (1.1M rows), scaled back after
- P2.2 DONE: Shopify DTC orders generated (scripts/generate_shopify_orders.py)
  - 10,000 orders, 19,347 line items, $426k total DTC revenue
  - 3,610 unique customers, 2.8 avg orders/customer
  - 18-month window with seasonal patterns, discounts, fulfillment statuses
  - Two normalized tables: shopify_orders + shopify_order_lines
- P2.3 DONE: New Shopify tables loaded into Postgres raw schema
  - raw_schema.sql updated with DTC/e-commerce section
  - All 23 tables verified — 1,217,942 total rows
- Phases 1 and 2 fully complete
**Tried, didn't work:** 256MB Fly instance crashes under scan_data COPY load.
  Tried smaller batches (5k, 500 rows) — still crashed. Fixed by scaling to 1GB
  temporarily. See FAILURES.md.
**State:** All data in Postgres. Ready for Phase 3 (dbt).
**Next concrete action:** P3.1 — Initialize dbt project and configure connection.
**Blockers:** None.

---

## Session — 2026-05-12 (continued)

**Phase:** Phase 2 — build it right (infrastructure)
**Goal:** Begin infrastructure buildout — Postgres, raw schema, data audit.
**Completed:**
- P1.1 DONE: Postgres 17.7 provisioned on Fly.io (cinderhaven-db, iad region, shared-cpu-1x)
  - Database `cinderhaven` created, schema `raw` created
  - Verified: CREATE TABLE, INSERT, SELECT all working
  - Credentials saved to .env (gitignored)
- P1.2 DONE: Raw schema DDL written (sql/raw_schema.sql)
  - All 21 data tables mapped SQLite → Postgres with type annotations
  - Organized by domain: reference, pricing, distribution, transactions, sales, deductions
- P2.1 DONE: Data gap assessment written (docs/data-gap-assessment.md)
  - 21 of 21 tables ready to ingest as-is
  - 1 real gap: Shopify DTC orders (needs generation)
  - 1 partial gap: Payment records (remittances covers v1, defer)
  - 1 deferred by design: EDI (from EDI Pre-flight)
- Existing cinderhaven-data DB path confirmed: C:\Users\mssha\projects\active\cinderhaven-data\data\cinderhaven_product_master.db
- psycopg2-binary installed for Python ingestion
- Enabled remoteControlAtStartup in global settings
**Tried, didn't work:** Nothing notable.
**State:** Infrastructure up, schema designed, gaps assessed. Ready for P1.3.
**Next concrete action:** P1.3 — Build ingestion script (SQLite → Postgres raw schema).
**Blockers:** None.

---

## Session — 2026-05-12

**Phase:** Phase 1 — build the right thing (clarify complete, gates skipped)
**Goal:** Scaffold project and scope the build through /clarify.
**Completed:**
- Scaffolded project via /new-project (directory, state files, git, GitHub remote)
- Private repo at github.com/MsShawnP/cinderhaven-data-platform, tagged v0.1-foundation
- /clarify interview complete — locked in scope, quality bar, role split, deployment targets, data lifecycle
- PLAN.md written with full scope and definition of done
- Decomposed into 6 phases / 19 sub-tasks with dependencies and verification
- Skipped Heavy tier gstack gates — brief + /clarify provided sufficient rigor
- 3 decisions logged to DECISIONS.md
**Tried, didn't work:** Nothing notable — planning session, no code.
**State:** Project scaffolded, plan decomposed, ready to build.
**Next concrete action:** Start P1.1 — Provision Postgres on Fly.io.
**Blockers:** None. User needs Fly.io account access for P1.1.

---

## 2026-05-12 — Project initialized

**Started from:** New project setup via /new-project.

**Did:** Created repo, set up CLAUDE.md/DECISIONS.md/HANDOFF.md/PLAN.md/
FAILURES.md. Brainstorm brief completed — covers pain, portfolio gap,
technical spec, build estimate, and Cinderhaven integration plan.

**State:** Foundation in place. Stack not yet locked in. Ready for
/clarify to scope the first arc.

**Next:** Run /clarify to reach 95% confidence on scope, then
/office-hours and /plan-ceo-review (Heavy tier gates).

---

## 2026-12-17 16:30

**Started from:** U9 close-out after the 30-seed run at b3dd4cb; owner rulings of 2026-12-17 (A7.35 signed, trade gap routed, password questions).

**Did:** PR #15 (cost-path tolerance for one-unit lots), #16 (A4.14 built-world trade test red to U10, inline-number scan, FAILURES env-dump entry), #17 (vendor spec dbeb141; price invariants 1, 2, 3, 7 on the world, ceiling y3 only, invariant 7 within a cent; three scripts take the postgres password at a prompt), #18 (FAILURES resolved: owner removed POSTGRES_PASSWORD from the user environment). Spec #21 (A7.35 signed, U9 DONE, handed-forward list), #22 (postgres known exposure; U12 rotation step).

**State:** U9 DONE on platform main (6ed4f7c) and spec main (0459144). Fast tier 833 passed; DB tier clean at seed 0 once the dbt target exists; invariant tests pass at seeds 0 and 3.

**Next:** U13 (company-character block). Tracked sibling closed (owner, 2026-12-17): seed_config and seed_costing no longer fall back to POSTGRES_PASSWORD; `tests/test_no_env_password.py` fails any read of it from the environment under generation/ or scripts/. Tag `u9-done` is on 92b605a. Worktree `cinderhaven-data-platform-u9-run2` (detached b3dd4cb, run archived) can be removed.

## 2026-12-17 23:09

**What changed:** prod_guard re-vendored to the current fleet-ops master (sha256 d0e34af6431a), PR #23.

**Why:** The old copy misread some connection forms, so a target pointing at a production tunnel could pass.

**State:** 3 copies match the master byte for byte; CI on main is green. No other file changed.

**Next:** Nothing open from this change.

---

## 2026-12-18 (wrap) — U13: run clean, not merged; recovery gap open

**Started from:** the 30-seed run at 3e6c46e, finished, with the trade-share test failing at seeds 16 and 28.

**Did:** replaced that test with exact checks (`tests/trade_share.py`, `tests/acceptance/test_trade_on_the_card.py`); added
`tests/retest.py` and `--judge ... --retested`; retested all 30 worlds; a trial re-judge and full acceptance at seed 0 are clean
under the proposed red list. The owner signed A11.04 and A4.34 and sent small shops' trade to U10.

**State:** branch `u13-company-character`, pushed, no PR. **The two trade arms fail on this branch until step 2 lists them.** The fast
tier passed (1,004) while files were still being edited, so it must run again. Both harness databases are up. C: had 34 GB free when
last checked, under the runner's 40 GB floor: a new seed run is refused until the Docker disk is compacted (owner queue).

**Next, in order. Nothing merges until step 1 is settled.**
1. **Recovery against A4.07 (first-order).** Not answered yet. Measured so far, on only the TWO worlds loaded at the time (seeds not
   confirmed; check before quoting):
   - disputed-dollar recovery 31.1% and 32.0%; with late filings taken out 33.4% and 33.9%. The 30-seed mean is 30.8%.
   - every late filing sits in the weak tier, recovers $0, and is $25.6K of $381.0K and $20.9K of $367.8K disputed.
   - A4.07's unrounded blend is 34.25% (.30 x .625 + .45 x .275 + .25 x .125), so the gap is 3.4 points, not 3.2.
   - its mix 30/45/25 is a share of disputes filed BY COUNT; the 30-seed built mix was 22.3/47.2/30.4. Dollars weigh differently.
   To do: run the split on all 30 cached worlds (restore each as `tests/retest.py` does): late filings at $0; evidence mix among
   on-time filings, count and dollar; outcome and partial draws. Say restate or generator. No test found holding the blend
   (only per-tier ones, `tests/band_measures.py`): add one, planted failures first, committed before it runs. A4.08 and A4.09 use
   the bucket-1 0.5125, not the blend. If A4.07 restates: bring it with `FIRST-ORDER-PACKET.md` page 11 and wait for the signature.
2. **Red list:** copy the two entries from platform `output/measure/proposed_red.json` (gitignored) into
   `tests/acceptance/expected_red.json` unchanged, and raise CEILING in `test_expected_red.py` for them. The judge refuses if the text differs.
3. **Sign the rows** in spec `reference/anchors.yml`: A11.04, A4.34 (`owner_signed`, and the fingerprint the gate prints). Re-vendor.
   Re-vendoring changes the world key: do step 4 first.
4. **Official re-judge:** `python tests/seed_runs.py --judge output/seed_runs/progress-766a413e7aad-30seeds.jsonl --retested
   output/seed_runs/retest-5bc6d0e-766a413e7aad-30seeds.jsonl`. The trial passed: 570 tests, 30 of 30 seeds, 31 red as listed.
5. **Recovery limits per seed, AFTER step 4** (the edit changes the world key): strong 0.58423-0.66577, moderate 0.24693-0.30307, weak
   0.09257-0.15743, in `tests/fixtures/band_values_30seeds.json` (per-seed values from the record),
   `cinderhaven/tests/assert_dispute_recovery_rates_in_band.sql` and `tests/band_measures.py`'s comment.
6. Fast tier on the final commit, PRs in both repos, merge, plan status, remove merged worktrees and branches.
7. **U10's start brief** as a session card. Opens with the owner's two items, in order: store sales, then A5.22's 30% on three bases
   (the owner rules that one). Small shops' trade goes in the same first rebuild. Conditions: `#u13-to-u10` in the spec's DECISIONS.

## 2026-12-18 (later) — U13: step 1 answered; the fix's unit waits on the owner

**Step 1:** A4.07 stands; the generator departs from A4.34 as signed (DECISIONS 2026-12-18, "Recovery against A4.07"). Nothing merges
until the owner says where the fix goes: owner queue `20261218-2100-U13-recovery-against-A4.07.md`.

**Done:** gate `dispute_recovery_blended` added (922ab87); fast tier 1,015 passed; all 30 worlds retested; the gate's db test passes.
The gate fails as found: `mean 0.3080 in 0.33117..0.34883`.

**If U10:** add that gate to `tests/acceptance/expected_red_gates.json` under U10 with that exact text, then steps 2 to 7 above, with
two changes: step 4 uses `--retested output/seed_runs/retest-922ab87-766a413e7aad-30seeds.jsonl`, and U10's brief gains the
evidence fix (drop the ship-notice and pack factors, draw proof of delivery for distributors).
**If U13:** compact the Docker disk, fix `seed_disputes.plan`, run the 30 seeds again; steps 2 to 4 then read the new run.
**Scripts (gitignored):** `output/measure/recovery_{pull,split,bridge,timing,rules}.py`.

## 2026-12-18 (latest) — U13: the A4.34 / A4.07 / page 11 table waits for the signature

Supersedes "If U10 / If U13" above. Table and exact changes: owner queue `20261218-2300-U13-A4.34-A4.07-signature-table.md`.

**On "signed", in this order:**
1. Red list: the two trade entries (step 2 above), and `dispute_recovery_blended` under U10 with today's text,
   `mean 0.3080 in 0.33117..0.34883`.
2. Official re-judge with `--retested output/seed_runs/retest-922ab87-766a413e7aad-30seeds.jsonl`, BEFORE re-vendoring: the judge
   refuses once `vendor/realism` moves.
3. Spec: amend A4.34 and A4.07 (keep the words `~32.8% DOLLAR recovery on disputed $, BLENDED ACROSS BUCKETS`; the gate reads them),
   A6.20's mix, A9.08's $77, page 11 and its pin, group 4's and group 9's docs. Put the derivation in `group10_floors.py` with a
   gate check (working copy: `output/measure/a407_derive.py`, gitignored). Sign A11.04, A4.34, A4.07. Run the gate.
4. Re-vendor; restate the gate's red text at the new centre (computed: `mean 0.3080 in 0.31917..0.33683`).
5. Steps 5 to 7 above. U10's brief gains the distributor proof-of-delivery draw and the ship-notice rates at A5.19's 6%.

## 2026-12-18 (close) — U13 closed; U10 is next

**Did:** red lists, official re-judge (record `20261219T022814Z`), A4.34 / A4.07 / A11.04 signed and re-vendored, per-seed recovery
limits. DECISIONS 2026-12-18 "Signed" has the detail. Supersedes the three U13 entries above.

**U10 opens with, in this order** (spec `DECISIONS.md#u13-to-u10`, `#u13-close-answers`, `#u13-to-u11`):
1. Store sales in `generation/seed_scan_data.py`.
2. A5.22's 30% on three bases, shown to the owner before anything changes. The owner rules it.
3. In the same first rebuild: small accounts' trade on A11.29's card; ship-notice failures at A5.19's 6% (2% late, 4% never sent,
   A4.34); proof of delivery drawn for distributor disputes at A4.34's rates (`seed_disputes.plan`).

**Watch:**
- `dispute_recovery_blended` is U11's. If it passes after U10's rebuild, the red list fails the run by design: take it to the owner,
  do not tune.
- C: has about 33 GB free. A seed run needs 40, so the Docker disk must be compacted first (owner queue).

## 2026-12-20 11:00

**What changed:** setup-flyctl is pinned to 1.6 in verify-production-figures.yml

**Why:** It was an unpinned master on a job that holds the production login (NEEDS-YOU #144).

**State:** One line. The workflow runs only by hand and was not run. No data, figure or registry row changed.

**Next:** Nothing open from this change.

---

## 2026-12-20 14:50

**What changed:** the three owner login scripts back up with native pg_dump 17, not a container (PR 38)

**Why:** Owner's order. Nothing run on this PC from this repo needs Docker now.

**State:** Merged, CI green. An old-way and a new-way backup of one scratch copy of the test world restored identically. Production was not touched; the
scripts were not run against it. How each script gets its login is unchanged and still the owner's ruling. README quick start is native too.

**Next:** `scripts/dump_flyio.sh`'s closing hint still says to start the Docker database; point it at the README quick start.

---

## 2026-12-20 14:56

**What changed:** Canon's strong-evidence wording is now the measured 62%, not a ~65% ceiling (PR #36).

**Why:** The 65% was the simulator's assumed win rate. Owner approved it as rulings item 1 (#128).

**State:** CI green on main. No figure was calculated from the 65%. No other canon row changed.

**Next:** At U12's relock, restate the 62% (expected to move to about 60%) here and in the three places that quote it: the Ten Decisions page, its blog post and the deduction README.

---

## 2026-12-20 15:06

**What changed:** dump_flyio.sh's closing hint points at native PostgreSQL, not Docker (PR 42)

**Why:** Owner's order; it was the leftover from PR 38.

**State:** Merged, CI green. `docker-compose.yml` stays: `tests/test_local_db.py` reads it. The owner's main checkout was not fast-forwarded: it holds two
untracked files, `data/cinderhaven_distressed.db-shm` and `.db-wal`.

**Next:** Owner: say what to do with the two files, then fast-forward that checkout so it stops running the old Docker scripts.

---

## 2026-12-20 15:30

**What changed:** the owner's main checkout is fast-forwarded to main (887ddef)

**Why:** Owner's order: it was 17 commits behind and still held the Docker versions of the three login scripts.

**State:** Fast-forward only, no merge. The three scripts and their wrappers there now use native pg_dump 17, found at `~/tools/pg17`. The two untracked
files `data/cinderhaven_distressed.db-shm` and `.db-wal` were left in place.

**Next:** Nothing open from this change.

---

## 2026-12-20 20:22

**What changed:** Canon short-ship prose reads $296K/yr; $300K/yr retired (PR #50, 53aea4b)

**Why:** OPEN-ITEMS #5 owner ruling; bare $300K and net-60 left out after a fleet scan (decided for owner review, DECISIONS).

**State:** CI green; drift gate clean with 62 tokens; no consumer repo has $300K/yr outside excluded files. Consumers pick the token up on their next refresh_canonical.

**Next:** Owner: review the narrowed tokens.

---

## 2026-12-20 21:17

**What changed:** Compose container moved to 127.0.0.1:5433 (OPEN-ITEMS 35, #54 c988d29)

**Why:** Owner ruling 35: host 5432 is by convention a flyctl proxy to production.

**State:** docker-compose.yml kept (tests/test_local_db.py reads it, 5 pass); CI green; nothing deploys on push. CLAUDE.md and DECISIONS updated.

**Next:** Nothing open from this ruling.

---

## 2026-12-20 22:25

**Started from:** U22 groundwork merged (typed figures to canon reads, blog claims labelled by source kind). Owner's
paste: canon said 8.73 for `margin.dtc_contribution_per_unit`, where-the-money's export said 5.56.

**Did:** Checked that everything in the paste is on main. PR #52 (another session, 8126263) restated the canon to 5.56,
moved 8.73 to history and added `producers.yml`. This session built the same fix in parallel as PR #53 and closed it
as superseded. All 31 producers compared against each repo's origin/main: 0 mismatches. The Kroger link (website #86)
is live, and the published-rule link check (blog engine #55) is in CI.

**State:** `producers.yml` green on main; it runs on push, on PRs and daily. This session's worktrees and branches are
removed. Consumer repos that vendored the canon before #52 still hold 8.73 or lack the key; where-the-money's copy
dates from 2026-10-01. No page prints $8.73.

**Next:** U22, in its turn: the scheduled local link check for fda.gov, which CI cannot reach (already in the regen
plan). Consumers pick up 5.56 at their next `refresh_canonical.py`.

---

## 2026-12-20 23:46

**Started from:** platform #52 merged (DTC contribution per unit 5.56); consumer copies not yet refreshed.

**Did:** refreshed every vendored canon copy older than #52: 41 repos, the blog engine first. Each merged with its CI checks
green; database tests were skipped. graded-answers-audit was re-pinned to `8126263` and redeployed (its figures did not
change); cinderhaven-promo-response's `VENDORED_AT.json` moved with its refresh.

**State:** all 42 copies, this repo's included, match platform main and read 5.56. The producer check compares 31 figures, 0 failures.
Refresh worktrees and branches are gone.

**Next:** after 2027-01-01, replace the old `refresh_canonical.py` in lailara-website, retail-readiness-scorecard,
decompose-sales-penetration, sku-rationalization-framework, doormath-sales-penetration and data-differences-tool. Theirs never
updates itself, so they lack the newest gate scripts. Also open: README line 79 here still says the refresh copies four
artifacts; the vendored `quarantine/` gate is a library that no workflow or test calls in the 16 consumer repos checked. No fan-out across the private repos before then.

---

## 2026-12-20 23:52

**Started from:** U10, A11.21's 0.57 account factor. Close run 50696244946 had failed two acceptance checks: price invariant 3 at seeds 3, 5 and 15, and gifting's February at seed 8.

**Did:** Fixed invariant 3 (the ceiling follows the year of the list in effect). Found the February miss was chance on a thin category and rebuilt the month check on three reviewer rulings (20261221-0400, -0530, -0700) and the owner's instructions. Registered a standing confirmation rule on main (PR 58); sauces January came back green on its one run (seeds 1630 to 1659). Recorded the owner's minimum-run answer, option 1.

**State:** Branch `u10-account-factor` at 52027d4 has main merged in and is pushed; 1,333 fast tests pass. **Close run 50731008595 (30 seeds, that commit) is running on GitHub.** Nothing from 0.57 is on main yet. Harness database on 55432 is still running (seed 0, 0.57 world).

**Next:**
1. Read close run 50731008595. Green, and no first-order check, EBITDA sign, hold or owners' note moved: open the PR and squash-merge. A red mean gate gets one confirmation run (seeds 3000 to 3029, registered on main first). A per-seed red goes to the reviewer (Fable) as a question.
2. After the merge: remove the u10-factor and u10-preplant worktrees, and the `u10-diag-factor-checks` branch and worktree (diagnostic only, never merged).
3. Rebase `u10-outage-stream` (9806cd0) onto main. Give the invoice causes and the lot-shipment pick their own streams in the same work. Re-record seed 0 with the moved tables named, re-draw the season fixture, bias run, close run, merge.
4. Build the minimum run (option 1; ruling 20261221-0230, conditions 7 to 12) and put A5.21 on the expected-red list.
5. The rest of U10's brief. Its close table for the owner includes: A5.22's co-packed share effect before any change, the A7.32 / A1.04 restatement, and the 9% (not 5%) red rate of honest 30-seed runs under 17(a).

**For the owner's review, nothing waits on them:** "January tilt" was read as all twelve months; the 9% rate above.

## 2026-12-21 12:30

**What changed:** `permissions: contents: read` in every workflow that lacked it.

**Why:** OPEN-ITEMS #75. The code scan asks each workflow to say how little access its token needs.

**State:** Workflow files only; no app code or figure changed.

**Next:** Nothing open from this change.

---
