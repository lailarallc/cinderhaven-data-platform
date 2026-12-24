# Cinderhaven Data Platform — Failure Log

What was attempted that didn't work, why it didn't work, and what was
tried next.

Lower bar than DECISIONS.md — capture failures even when they didn't
produce a durable rule. The whole point: future-you (or future-Claude)
shouldn't re-attempt dead ends because the lesson got lost.

---

## Format

### YYYY-MM-DD — [One-line failure description]

**Attempted:** [What was tried]

**Why it didn't work:** [Concrete reason, not "it broke." If the
failure mode was technical, name the specific issue. If the failure
mode was scope or approach, name that.]

**What we tried instead:** [The next attempt, which may also have
failed and may have its own entry below]

**Status:** Resolved / open / abandoned

**Tags:** [keywords for future text-search]

---

## Entries

### 2026-12-24 — The login rehearsal passed for 15 projects and production failed 9

**Attempted:** the dry run as proof that go-live step 2 was ready. It passed for all 15 logins. The owner then ran steps 2 and 3: 11 logins made, and step 3 failed 9 of 22 projects.

**Why it didn't work:** the rehearsal used step 2's database half and replaced its `.env` half with a stub that said "ready". It never ran step 3. One line each:

- **price-point-architecture, slotmath-fair-share** (git did not ignore the kept copy): the stub skipped the git check. The scripts' own tests used a `.gitignore` that covered the copy.
- **product-data-health-audit, trade-spend-data-diagnostic** (no `DATABASE_URL`): the stub skipped the settings check, and every test file had an address.
- **dimension-weight-integrity** (its own setting names; it was on its login all along): step 3 was never rehearsed, and its tests gave this project names it does not use.
- **production-demand-forecast, spinrate-sales-penetration, the-question-engine, voidfinder** (an administrator's login left in `.env`): the script's list said "done", which was true of the live apps. Nothing compared the list with the files.

**What we tried instead:** the dry run runs both scripts whole, on a stand-in for all 22 project folders in the shapes production had (`tests/project_folders.py`), in the owner's order: a partial step 2, a step 3 that must name the projects left out, both again. Step 2 now handles all nine, and warns beside the prompt when it leaves a project out.

**Next time:** a stub in a rehearsal is a part nobody rehearsed. Name it in the result, or do not stub it.

**Status:** Resolved in the scripts; the owner's second run of steps 2 and 3 is still to come.

**Tags:** U12, rehearsal, stub, logins, .env, gitignore

---

### 2026-12-24 — A deduction's key held its dollars, so the "one record" of the dispute draws had to be made twice

**Attempted:** each dispute drew on a key of its own (order, type, day, dollars in whole cents), so that adding a row redraws no other.

**Why it didn't work:** many deductions are a share of a yearly pool. A small move in the pool changes nearly all of them by cents, so each got a new key and new luck. The test only ever added a row; none resized one. The sweep then found two more of the same class: amounts and days dealt in one run across types and years, and pack records behind the post-audit claims' run.

**What we tried instead:** the key is order, type and day, with a rank among rows alike. The owner approved one more record with all three fixed (branch `u11-key2`).

**Rule:** a key holds no dollars and no count. Before draws are recorded, test a row added, removed, resized and moved, and list every run of draws that types, years or channels share.

**Status:** Built, its checks running.

**Tags:** keyed draws, disputes, deductions, random streams, u11

---

### 2026-12-22 — Two commits landed with a red test, hidden by a pipe again

**Attempted:** Two chains under `set -e`, each `python -m pytest ... | tail` and then `git commit`, one on the PO branch
and one on the plant branch. Neither had been pushed.

**Why it didn't work:** two holes. `tail` exits 0, so the pipe hid the red. And `set -e` does nothing in the shell Claude
Code's Bash tool runs a command in: `set -eo pipefail; false; echo on` prints `on` (shown 2026-12-22, found when a failed
edit did not stop its chain). So `pipefail` alone would not have stopped the commit either. `test_the_owed_arms_only_shrink` was
red both times: a new route had been added to a list that may only shrink. This is the 2026-11-11 failure again, with its
rule already in CLAUDE.md. A rule that has to be remembered did not hold.

The script used that day to split the fast tier had the same defect without a pipe between test and commit: it ended on a
`grep`, so it exited 0 with three tests red.

**What we tried instead:** `scripts/fast_tier.py`. It exits 1 unless every part of the run exits 0, prints RED or GREEN on
its last line, so `| tail` still shows it, and counts a part that ran no test as red. Shown on a planted red test: joined to the
next step by `&&` in the tool's own shell, it stopped the chain. The first showing used `set -e` in a child `bash`, where it
works, and so proved less than it claimed. `tests/test_fast_tier.py` holds it to that.

**Rule (scoped to the surface, not this repro):** the fast tier is run by `scripts/fast_tier.py` and nothing else. A gate is
joined to what it gates by `&&`, never by `set -e` and a `;` or a new line: a commit, a push, a merge, a workflow start, a
recorded result. Any other gating command (`harness.py`, `seed_runs.py`, a single test file, `dbt`, the spec gate, an edit
script) runs unpiped, and a wrapper script ends by returning the runner's own exit code, never that of a print, a `grep` or a `tail`.

**Limit:** the runner cannot stop a chain that pipes it and ignores the word RED. It makes the red visible, not impossible.

**Status:** Resolved

**Tags:** exit code, pipefail, set -e, pipe, tail, grep, wrapper script, commit gate, fast tier, repeat

---

### 2026-12-17 — Docker pruning freed nothing on C:
- **What happened:** C: had 34 GB free, under the 40 GB run floor. `docker builder prune -a` and `docker image prune
  -a` reclaimed ~1.2 GB inside Docker and C: stayed at 34.0 GB.
- **Why:** Docker Desktop keeps its data in `docker_data.vhdx`, which grows and never shrinks on its own: 120 GB on
  disk for ~17 GB of content.
- **Instead:** compact the VHDX as administrator (owner note 20261217-docker-disk-compact.md). Pruning stays as the
  post-run hygiene; it slows the file's growth, it does not shrink it.
- **Tags:** docker, disk, harness

### 2026-12-02 — The page crawl read a refused request as "no page list"

**Attempted:** `build_published_pages.py` fetched each host's sitemap and treated any error as "none".

**Why it didn't work:** lailarallc.com refused Python's default user agent. The crawl fell back to following links and
stopped at 60 of 187 pages. Only the page limit showed the gap.

**What we tried instead:** A plain user agent, and only a 404 counts as no sitemap; any other error raises.

**Status:** Resolved. All hosts share the function and were rechecked.

**Tags:** crawl, sitemap, swallowed error, published_pages

### 2026-12-02 — Heredoc scripts lost their backslashes and broke files

**Attempted:** Edited Python, YAML and Markdown with scripts written in Bash heredocs.

**Why it didn't work:** One backslash level was dropped, so an escaped newline became a real one. A test file stopped
parsing and a workflow line split in two. Each was caught by running or reading the file.

**What we tried instead:** `chr(10)`, or the Write tool.

**Status:** Recurring (see U15's entry of the same day). Use Write or Edit for text with escapes.

**Tags:** heredoc, backslash, shell, editing

### 2026-12-02 — U7's file list was checked after the suites were built

**Attempted:** Treated the named suites as all of U7.

**Why it didn't work:** The plan's file list also had canon sums, parity arms, restated limits and a survivability run.
They were built late and thin; see HANDOFF's weak spots.

**What we tried instead:** Read the whole unit in the plan, then worked the list.

**Status:** Open until U7 closes.

**Tags:** plan, scope, U7

### 2026-12-02 — U15 reported checks as run after a merge when they ran before it

**Attempted:** U15 merged `origin/main` into its branch, reran the fast tier, and reported every check's result as
post-merge.

**Why it didn't work:** The db tier, both gates and the baseline had run only at `4331985`, the commit before the
merge. Results were carried forward without their commit.

**What we tried instead:** Nothing yet. Each result should be reported with the commit it ran on.

**Status:** Open. Rerun them on current main before U9.

**Tags:** U15, merge, stale-results, reporting

---

### 2026-12-02 — U15's perturbation size was chosen because it passed

**Attempted:** The parity test moves each output a seeder reads by one unit. A $1K move in `held` changed no row, so
$10K was used, and it passed.

**Why it didn't work:** Choosing the size after seeing the result is tuning the test. The code comment says so, but
the owner was not told.

**What we tried instead:** Nothing yet. The size needs a stated unit, or an owner ruling.

**Status:** Open.

**Tags:** U15, parity, perturbation, post-hoc-tuning

---

### 2026-12-02 — U15 gated a commit on `tail` and edited .py files with heredocs and sed

**Attempted:** Commit `2d32b9f` ran `pytest | tail -1 && git commit`. Several test files were edited with Python
heredocs, and the `memo_key` rename used `sed` on .py files.

**Why it didn't work:** CLAUDE.md bans the first (2026-11-11 entry: `tail` exits 0). The session's brief banned the
second. The tests had passed, so nothing red landed.

**What we tried instead:** Later tier runs wrote to a file and read the runner's own exit code.

**Status:** The rule stands; this is its second breach.

**Tags:** test-gate, tail, exit-code, heredoc, U15

---

### 2026-11-15 — The drop-guard test's reference was moved to the pre-U8 DDL, which the harness world is not built from

**Attempted:** U8 added 21 raw tables, and `tests/test_drop_guard.py` failed on its hard-coded "41 raw tables". The first fix built the test's reference from deploy-costing's `RAW_REFERENCE_COMMIT` (`934785e`), mirroring Step 0.

**Why it didn't work:** Production holds the pre-U8 tables, so Step 0's reference is the pre-U8 DDL. The harness world is rebuilt from today's DDL. Against the pre-U8 reference, the guard's column arm refused every U8 column (9 failures). A second error showed up along the way: the DDL's ownership block walks the real `raw` schema, so applying a 41-table reference beside a 62-table world aborted the fixture's transaction.

**What we tried instead:** Reverted. The harness reference stays today's DDL, now asserted equal to the rebuilt world's own raw tables, and the populated list counts only tables that hold rows (still 54). Fixed in `1c2914c`.

**Status:** Resolved. U12 must still move `RAW_REFERENCE_COMMIT` when it rebuilds production on U8's DDL (spec plan, U12 Dependencies).

**Tags:** drop-guard, raw-reference, harness, U8, U12, test-fixture

---

### 2026-11-15 — Branch work went on while other sessions changed the same branches

**Attempted:** I held U8's merge, then the follow-ups and cleanup, on a fetch taken minutes earlier.

**Why it didn't work:** Other sessions merged `u8-schema`, rebased `u8-followups` (`0bb0ceb` became `2cb4bae`) and deleted remote branches in between. My view was stale: I asked about a merge that had already happened, U15's first brief named a commit that no longer existed, and a remote delete failed on a branch already gone.

**What we tried instead:** Fetch with `--prune` and check ancestry (`git merge-base --is-ancestor`) right before each merge, delete or brief that names a commit.

**Status:** Resolved in practice. The rule: never act on a branch state older than the current step.

**Tags:** parallel-sessions, stale-fetch, merge, branch-cleanup

---

### 2026-11-17 — U5 merged without the drift check; canonical-drift went red on main

**Attempted:** I merged the U5 branch after the coverage gate, the spec gate and both pytest tiers passed.

**Why it didn't work:** `canonical-drift.yml` runs on every push, but `ci.yml` and the local gates do not run `scripts/check_canonical_drift.py`. The vendored `vendor/realism/anchors.yml` brought in `$32.5M`, which the drift check flags.

**What we tried instead:** a token-scoped allowlist entry (`dfbd88f`), recorded in DECISIONS (`be1782d`). CI was green after that. From now on, run `python scripts/check_canonical_drift.py` before every merge to main.

**Status:** Resolved

**Tags:** canonical-drift, merge, gate, allowlist, ci

---

### 2026-07-02 — flyctl ssh console -C "sh -c \"...\$VAR...\"" silently corrupts inline secrets

**Attempted:** Passing a password through nested shell layers inline —
`flyctl ssh console -C "sh -c \"...\$OPERATOR_PASSWORD...\""` — to run an
`ALTER ROLE ... WITH PASSWORD` on the remote Postgres.

**Why it didn't work:** the escaping required to survive
(my Bash tool's shell) → (flyctl's `-C` arg) → (remote `sh -c`) → (psql
`-c` argument) is fragile enough that a single missing backslash causes
silent corruption, not a visible error. Twice, `$VAR` inside the nested
quotes got mis-expanded (once evaluated locally against an unset local
variable, once passed through empty) and Postgres accepted it as a valid
`ALTER ROLE`, just with an empty password — masked by a NOTICE
(`empty string is not a valid password, clearing password`) that's easy
to miss in a wall of connection output. Net effect: two full password
resets that silently made a role *less* authenticatable, not more.

**What we tried instead:** stopped constructing SQL inline. Wrote the
`ALTER ROLE` statement to a local file, uploaded it with
`flyctl ssh sftp put` (using `MSYS_NO_PATHCONV=1` and a `//data/...`
remote path to dodge Git Bash's path-conversion mangling), then ran it
with a plain `flyctl ssh console -C "psql -f /data/....sql"` — one shell
layer, no variable interpolation, no quoting risk. Worked cleanly, no
NOTICE. Same file-based pattern used for a `PGPASSFILE`-based auth test
afterward, for the same reason.

**Status:** Resolved (as a technique — use file upload, not inline
`-C "sh -c \"...\$VAR...\""`, for any future secret-bearing remote
command on this or similar Fly machines).

**Tags:** flyctl, ssh, shell-quoting, secrets, sftp, fly-postgres

### 2026-07-02 — cinderhaven-db pg health check PROVEN unrepairable in place

**Attempted:** One final, careful in-place repair round after two prior
sessions' failed theories: confirmed `flypgadmin` role exists and has a
password (not a missing-role issue), confirmed none of the 3 tracked
secrets (`OPERATOR_PASSWORD`, `SU_PASSWORD`, `REPL_PASSWORD`) currently
authenticate as it, realigned it to `OPERATOR_PASSWORD` via a clean
file-uploaded `ALTER ROLE` (see the shell-quoting entry above), then
independently verified — via a `PGPASSFILE`-based test and a byte-level
comparison of the live checker process's own `/proc/<pid>/environ` — that
the DB-level password is correct AND identical to what the checker
process has in its own environment.

**Why it didn't work:** the checker (`start_admin_server` on port 5500,
serving `/flycheck/pg`) still rejected the connection with the identical
`flypgadmin` auth error immediately after, using a credential proven
correct by every external test available. This rules out "wrong secret,"
"stale env," and "needs a restart" as explanations — the checker isn't
authenticating with the plain env-var password the way a normal libpq
client does. Something else (cached SCRAM state, a different internal
credential source, or a bug in this postgres-flex build) is involved,
and it's outside anything reachable via SQL or `flyctl secrets set`.

**What we tried instead:** Stopped. Per explicit instruction, did not
escalate to provisioning a fresh Fly Postgres app + 6-app `DATABASE_URL`
cutover as part of this close-out task. Documented as a scoped future
task in HANDOFF.md and the `cinderhaven-db-pg-health-check-blocked`
memory file instead.

**Status:** Open (by design — not worth pursuing further without a real
infra change or Fly support)

**Tags:** fly-postgres, flypgadmin, health-check, credentials, postgres-flex

### 2026-07-02 — cinderhaven-db flypgadmin credential fixes don't survive restart

**Attempted:** Two independent theories to fix the `pg` health check,
which authenticates as the `flypgadmin` role: (1) `ALTER ROLE flypgadmin
WITH PASSWORD` via direct SQL to match `OPERATOR_PASSWORD`; (2) set a new
`SU_PASSWORD` secret expecting postgres-flex to reconcile `flypgadmin` to
it on boot.

**Why it didn't work:** (1) verified working immediately via psql, but
the long-running checker process (`start_admin_server`/`start_monitor`)
kept failing with the same auth error even right after, and a
`/proc/<pid>/environ` check post-restart showed a different
`OPERATOR_PASSWORD` value than expected — something resets or bypasses
the SQL-level change. (2) `SU_PASSWORD` secret propagated correctly to
the machine env (confirmed via `printenv`), but `flypgadmin` still didn't
authenticate with it, and no boot-reconcile log fired for it at all
(unlike the `postgres`/`OPERATOR_PASSWORD` case, which did log a WARN and
did resolve permanently).

**What we tried instead:** Nothing further — stopped per explicit
instruction after the second theory failed, rather than attempt a third.
Recommended path: rebuild `cinderhaven-db` fresh from the platform
pipeline, or escalate to Fly support, rather than continue guessing at
undocumented credential-reconciliation behavior.

**Status:** Open

**Tags:** fly-postgres, flypgadmin, health-check, credentials, postgres-flex

### 2026-06-13 — Deferred remittance INSERT caused FK violation on deductions

**Attempted:** In Group E, deferred writing remittances to the DB
until after finalize_remittances() computed causal amounts (which needs
deduction and chargeback data). Deductions were inserted before
remittances existed.

**Why it didn't work:** retailer_deductions has a FK constraint on
remittance_id → retailer_remittances. Inserting deductions before
remittances violates the constraint. Circular dependency: remittances
need deduction data for causal amounts, but deductions need remittance
rows for FK satisfaction.

**What we tried instead:** Insert skeleton remittances with placeholder
amounts (0 for trade/chargebacks/residual, legacy values for
net/total_deductions) immediately after generation. After deductions
and chargebacks exist, finalize_remittances() computes causal amounts
and UPDATEs each remittance row in place. FK satisfied throughout.

**Status:** Resolved

**Tags:** FK, circular-dependency, remittances, deductions, Group E, seeder

---

### 2026-06-13 — Unicode box-drawing characters fail on Windows cp1252 console

**Attempted:** Used ═══ and ≥ characters in classification rate
headline print statements in seed_retailer.py and seed_distributor.py.

**Why it didn't work:** Windows console uses cp1252 encoding by
default. Box-drawing characters (═) and math symbols (≥, –) are not in
cp1252, causing UnicodeEncodeError on print().

**What we tried instead:** Replaced with ASCII equivalents: === for
═══, >= for ≥, - for –. Seed output prints cleanly on all Windows
consoles.

**Status:** Resolved

**Tags:** unicode, cp1252, windows, console, encoding, print

---

### 2026-06-12 — pgrep-based process monitor false-fired under MSYS on Windows

**Attempted:** Watch the long-running seed_all.py reseed with a
pgrep-based monitor loop (`until ! kill -0 $(pgrep -f "seed_all.py")`)
as a completion signal, alongside the harness's own background-task
notification.

**Why it didn't work:** Under MSYS bash on Windows, `pgrep -f` does not
reliably see the Windows-native python3.13 process command line, so the
check matched nothing and the monitor reported "process exited"
immediately while the seed was still running. The real process was
visible via PowerShell `Get-Process python*`.

**What we tried instead:** Trusted the background-task completion
notification alone (it fired correctly when the seed finished), with a
scheduled wakeup as the only fallback. Verified liveness once via
PowerShell when the false signal arrived.

**Status:** Resolved (workflow lesson: on this machine, don't build
process watchers on pgrep; use the harness notification or PowerShell
process queries)

**Tags:** msys, pgrep, windows, background-tasks, monitoring, seed_all

---

### 2026-06-12 — Theoretical fill calibration undershot targets by ~1pt annually

**Attempted:** Back the constrained-order probability out of the §2.1 fill
targets using a theoretical expected-loss constant (0.46) and apply the Q4
dip as a plain target reduction in Nov/Dec.

**Why it didn't work:** Two compounding effects. Q4 months carry ~23% of
annual units (SEASONALITY-weighted), so dipping Q4 below an uncompensated
base drags the annual blend ~0.9pt under target. And the realized per-order
loss was 0.467 (retailer) / 0.474 (distributor), not 0.46 — distributor
lines run larger and cut deeper. Combined: annual fills 0.8–1.5pt low.

**What we tried instead:** Measured both quantities from the generated data
and folded them in: per-channel EXPECTED_CONSTRAINED_LOSS from realized
shorted-order loss, and base rate = target + 0.23 × Q4_FILL_DIP. Annual
fills landed within ±0.64pt of every target on the next run.

**Status:** Resolved

**Tags:** fill rate, calibration, Q4, seasonality, constrained order, Group B

---

### 2026-06-12 — data_defect shortfall share landed at half the §1.4 mix

**Attempted:** Draw shortfall reasons from the §1.4 per-retailer mixes,
then reassign data_defect to allocation when the SKU's data quality score
was ≥ 75 (clean-data SKUs can't have data-defect shorts).

**Why it didn't work:** Only 23/50 SKUs (46%) are eligible, so the
reassignment halved the realized data_defect share (Whole Foods .108 vs
the approved .25) and inflated allocation.

**What we tried instead:** Exact compensation — eligible SKUs carry the
data weight scaled by (1−w)/(e−w), ineligible SKUs redistribute it
proportionally across the other reasons. Same single RNG draw either way,
so fills were untouched. WF data_defect landed at .246 vs .25.

**Status:** Resolved

**Tags:** shortfall reason, mix, data_defect, eligibility, compensation, Group B

---

### 2026-06-12 — .venv pip.exe shim dead; install via python -m pip

**Attempted:** `.venv/Scripts/pip.exe install -r requirements.txt` to
restore the platform venv (dbt etc.).

**Why it didn't work:** pip.exe produced no output and did nothing — a
stale shim (venv created from a since-updated base Python). dbt.exe was
also absent because the venv had no packages at all.

**What we tried instead:** `.venv\Scripts\python.exe -m pip install -r
requirements.txt` — installed cleanly (dbt-core 1.11.11, dbt-postgres
1.10.0).

**Status:** Resolved

**Tags:** venv, pip, dbt, windows, environment

---

### 2026-05-15 — Plan's cascade model assumed UPC/GTIN damage breaks joins

**Attempted:** Design RC1 (Excel/CSV damage) around corrupting UPC and GTIN14
fields, expecting this to cascade into orphan records when downstream tables
(scan_data, order_lines) JOIN back to product_master.

**Why it didn't work:** All downstream tables join on `sku`, not `upc` or
`gtin14`. UPC/GTIN columns only exist in product_master. Corrupting them
creates data quality issues within that table but zero cascade effect on joins.

**What we tried instead:** Added `sku_whitespace` defect type to RC1 — injects
trailing/leading whitespace on `sku` values in scan_data and order_lines. This
creates real orphan records on `LEFT JOIN product_master pm ON sd.sku = pm.sku`
because `'SKU-001 ' != 'SKU-001'`. Produces 22K+ orphans at moderate severity.

**Status:** Resolved

**Tags:** dirty-dataset, cascade, joins, sku, upc, gtin, rc1

---

### 2026-05-15 — UPDATE week_ending hits UNIQUE constraint on shifted dates

**Attempted:** `UPDATE scan_data SET week_ending = date(week_ending, '+1 day')`
for RC4 ETL pipeline failures — shifting week-ending dates by one day for
target retailers to simulate reporting discrepancies.

**Why it didn't work:** scan_data has a UNIQUE constraint on
`(sku, store_id, week_ending)`. Shifting a date +1 day can collide with an
existing row that already has that (sku, store_id, next_week) combination,
causing `sqlite3.IntegrityError`.

**What we tried instead:** Changed to `UPDATE OR IGNORE scan_data SET ...`
so collisions are silently skipped. The skipped rows don't get shifted, which
is acceptable — the defect still affects most target rows and the skip rate
is low.

**Status:** Resolved

**Tags:** dirty-dataset, sqlite, unique-constraint, week-ending, rc4

---

### 2026-05-12 — Fly.io shared-cpu-1x (256MB) crashes during scan_data ingestion

**Attempted:** Load 1.1M-row scan_data table into Postgres via proxy tunnel.
Tried three approaches at 256MB: (1) execute_batch with 5000-row batches,
(2) COPY with 50,000-row chunks, (3) COPY with 5,000-row chunks and
per-chunk reconnection. All three crashed the Postgres process — "server
closed the connection unexpectedly."

**Why it didn't work:** The 256MB shared instance runs out of memory during
sustained write operations. The COPY command, WAL writes, and transaction
log together exceed available RAM on scan_data's volume. Smaller tables
(up to 30k rows) load fine at 256MB.

**What we tried instead:** Scaled machine to 1GB temporarily
(`flyctl machine update --memory 1024`), loaded with 25k-row COPY chunks,
scaled back to 256MB. Completed in ~4.5 minutes for all 21 tables.

**Status:** Resolved

**Tags:** fly.io, postgres, memory, ingestion, scan_data, COPY, OOM

---

### 2026-05-17 — mart_channel_contribution COGS was 3.4% instead of ~50-60%

**Attempted:** `sum(o.quantity * p.cogs_per_unit)` in
mart_channel_contribution.sql — treating quantity as individual units.

**Why it didn't work:** fct_orders.quantity for B2B is *cases*, not
individual units. cogs_per_unit is per individual unit. Missing the
case_pack_qty multiplier produced COGS at 3.4% of revenue instead of
the expected 50-60% for wholesale CPG.

**What we tried instead:** Added `p.case_pack_qty` multiplier. Then
discovered a second bug: DTC quantity is individual units (from Shopify),
so applying case_pack_qty uniformly inflated DTC COGS to 457%. Final
fix is channel-aware: `case when o.channel = 'DTC' then quantity *
cogs_per_unit else quantity * case_pack_qty * cogs_per_unit end`.

**Status:** Resolved

**Tags:** dbt, cogs, mart, case-pack, dtc, channel-contribution, units

---

### 2026-11-11 — An owner's production action was recorded done on the owner's word, unchecked

**Attempted:** U4's production apply (`scripts/apply_truth_roles.py --apply`)
is the owner's to run. On 2026-11-10 the message "apply done" arrived in
chat, and the session recorded it as fact without reading production: U4's
status in the spec plan ("The owner applied `sql/truth_roles.sql` to
production on 2026-11-10", spec `d684a92`), a comment in
`verify-production-figures.yml` ("since the owner's apply on 2026-11-10"), a
comment in Dagster's `assets.py`, the commit message of `6a2acbb`, and the
session's reports. It then shipped the two superuser checks that depend on
the apply.

**Why it didn't work:** The apply had never run. Two dispatches of
verify-production-figures failed on `password authentication failed for
user "cinderhaven_ci_reader"` (runs 42878682480, 42894133549), which
Postgres also returns for a login that does not exist, so neither failure
settled it. A read of production on 2026-11-11 (`rotate_and_place.py`'s
state print) showed 0 of 4 group roles and neither login. The secret
(`POSTGRES_PASSWORD`, last updated 2026-07-13) and `~/.dbt/profiles.yml`
(`user: postgres`, last modified 2026-07-13) had also never changed, and
both were readable from metadata before the checks shipped.

**What we tried instead:** The records are restated with a dated correction
(spec plan U4 status, DECISIONS#u4-custody-shape, spec HANDOFF, this
repo's HANDOFF, the two code comments). The apply is now part of
`scripts/rotate_and_place.ps1`, which reads production's state first and
prints it, so the record can come from that print.

**Rule (scoped to the surface, not this repro):** An owner's production
action is recorded done, and anything that depends on it lands, only after
a read of production shows it. The surfaces that record it: plan unit
status lines, DECISIONS entries, HANDOFF entries, code and workflow
comments, commit messages, and session reports. The reads that count: the
catalog (`pg_roles` for roles and logins, `pg_namespace` and `pg_class` for
owners, `has_*_privilege` for grants), `gh secret list` for a secret's
update time, and the file itself for a local config (its `user:` line and
modification time, never the password). The owner's word, relayed or
typed, schedules the read; it is not the read.

**Status:** Resolved (records corrected; the apply is still to run)

**Tags:** owner action, production, verification, apply_truth_roles, U4, custody

---

### 2026-11-11 — A check that refuses a superuser shipped before the login it requires existed

**Attempted:** Dagster's `assert_scoped_login` and the superuser check in
`verify-production-figures.yml` landed in `6a2acbb` (2026-11-10), after the
unverified "apply done" (entry above). The ordering rule was "login first,
check second"; the login did not exist.

**Why it didn't work:** Both checks refuse what production still has.
`verify-production-figures` failed closed on both dispatches. Dagster's
check would have refused every build since 2026-11-10, because `~/.dbt`
still names `postgres`, a superuser. It caused no outage only because
nothing runs Dagster's schedule on this machine: no daemon, no scheduled
task, no `DAGSTER_HOME`, and no dbt invocation through `~/.dbt` since
`6a2acbb` (every "Refusing to build" line in `cinderhaven/logs/dbt.log` is
the harness's own test login). The "daily build" has not been a running
thing; the last builds through `~/.dbt` are manual ones in logs rotated on
Jul 6 and Nov 9.

**What we tried instead:** The checks stay (they fail closed, which is
their job); the apply that they wait on runs through
`rotate_and_place.ps1`. Whether Dagster's schedule should run at all is a
separate question for the owner.

**Status:** Open until the apply runs and both checks pass in production

**Tags:** Dagster, ordering, login first, superuser check, near-miss

---

### 2026-11-11 — A commit landed with a red test because the chain checked `tail`'s exit code

**Attempted:** `1489a32` (U2, the copack port) was committed and pushed from
one chain: `python tests/harness.py test | tail -1 && git add ... && git commit ...`.
The harness returns pytest's exit code, but in a pipeline the shell reports
the last command's, and `tail -1` exits 0.

**Why it didn't work:** One fast test failed
(`test_every_seeder_lives_in_generation_and_none_in_scripts` still expected
10 seeders; the port makes 11). `tail` printed the failure line, the chain
read 0, and the commit went out. CI for `1489a32` failed (run 43108437564).
`dc5ac0c` fixed the count; CI for it passed (run 43108679806).

**What we tried instead:** The fix was committed only after pytest's own
exit code was read, unpiped.

**Rule (scoped to the surface, not this repro):** A test command that gates
anything runs unpiped, or under `set -o pipefail`, so its exit code is the
test runner's. The surfaces: a commit or push chained after a test run, a
background run whose exit line is the evidence, a harness `characterize` or
`test` call, `pytest`, `dbt build`/`dbt test`, and any CI step that pipes
test output (`| tee`, `| tail`, `| grep`). Output may be trimmed for
reading only in a separate command, after the exit code has been read. Also
in CLAUDE.md under "How to work the project".

**Status:** Resolved

**Tags:** exit code, pipefail, pipe, commit gate, U2, test tier

---

### 2026-06-03 — dbt --select without + prefix misses upstream dependencies

**Attempted:** `dbt run --select dim_products fct_chargebacks dim_stores fct_scan_data fct_promotions dim_retailer_requirements` to materialize new/modified mart models.

**Why it didn't work:** dim_products depends on int_product_retailers and int_product_distributors (intermediate views). dim_stores depends on stg_stores (staging view). Without the `+` prefix, dbt only materializes the named models, not their upstream dependencies. If those views don't already exist in the database, the mart models fail with "relation does not exist."

**What we tried instead:** `dbt run --select +dim_products +dim_stores +fct_scan_data +fct_chargebacks +fct_promotions +dim_retailer_requirements` — the `+` prefix includes all upstream ancestors. 19 models materialized (13 staging views, 2 intermediate views, 4 mart tables), 0 errors.

**Status:** Resolved

**Tags:** dbt, select, dependencies, upstream, materialization

---

### 2026-05-17 — contract-to-cash headline showed 114 cents per dollar (impossible)

**Attempted:** export_json.py computed "cents per dollar" as
`net_payments / orders_invoiced`, where orders came from fct_orders
filtered by order_date and payments from fct_payments filtered by
received_date, both over CY2025.

**Why it didn't work:** Payment lag means payments received in CY2025
include payments for orders placed in late 2024. The two date filters
capture different cohorts — $16.3M invoiced but $21.6M received,
producing a ratio > 1.0 (114.4 cents per dollar received for every
dollar invoiced).

**What we tried instead:** Changed denominator from orders-based
`b2b_invoiced` to payments-based `pay["b2b_gross"]` so both sides of
the ratio come from the same remittance records. Ratio is now 86.8
cents per dollar — internally consistent. Headline changed from
"invoiced" to "collected" to match.

**Status:** Resolved

**Tags:** temporal-mismatch, cohort, contract-to-cash, date-filter, payments

---

### 2026-06-14 — Fly.io 1GB volume exhausted during dbt build (Postgres crash loop)

**Attempted:** `dbt build` against Fly.io Postgres after seeding 2.4M rows (41 tables). First with --threads 4 (OOM crash), then --threads 1 (disk exhaustion). The serialized build filled the 1GB volume to 99% (13MB free) during fct_scan_data materialization (CREATE TABLE AS on 1.4M rows). Postgres crashed and couldn't restart — WAL recovery requires free disk space.

**Why it didn't work:** The causal fulfillment model nearly doubled the dataset (1.1M → 2.4M rows). After seeding, the volume was already at ~850MB. dbt's TABLE materialization creates a full copy of the data (CREATE TABLE AS), which temporarily doubles table storage before dropping the old version. 1GB was never viable for a 2.4M-row dataset with dbt materializations.

**What we tried instead:** Extended volume from 1GB to 3GB via `flyctl volumes extend vol_vjyeldw37mqxegpv --size 3`. Postgres recovered on restart (WAL replay succeeded with free disk). dbt build completed cleanly with --threads 1 (437/437 tests pass). Volume now at 33% utilization — comfortable headroom.

**Status:** Resolved

**Tags:** fly.io, postgres, disk, volume, dbt, materialization, crash-loop, WAL

---

### 2026-06-30 — Full fleet regen in one session triggered two context compactions

**Attempted:** Run all 9 downstream repo exports, baked SQLite rebuilds, xfail removal, test suites, and commits in a single session.

**Why it didn't work:** Volume of background jobs + output inspection + file edits across 9 repos consumed context faster than the work could be verified and committed. Hit compaction twice without completing a single commit.

**What we tried instead:** (next session) Split regen across sessions by repo group — batch 3-4 repos per session, commit each batch before moving on.

**Status:** Open — regen still incomplete as of 2026-06-30.

**Tags:** context-compaction, fleet-regen, session-management, downstream-repos

---

### 2026-06-28 — Filtering slotting deductions before or inside dispute loop both break RNG stream

**Attempted:** Two approaches to exclude slotting from dispute generation: (1) `if d[4] == "slotting": continue` before the first `sel_rng.random()` draw, (2) pre-loop filter `candidates = [d for d in deductions if d[4] != "slotting"]`. Both produced identical results — 14.5% recovery / 50.9% win rate vs canonical 16.16% / 41.80%.

**Why it didn't work:** Both approaches skip the RNG draws for slotting deductions. Since each deduction consumes multiple conditional draws (selection, outcome, partial recovery fraction, close date, labor, evidence rows), skipping any deduction shifts the entire draw sequence for all subsequent deductions. Pre-loop filter and in-loop continue are mechanically equivalent — neither consumes draws for the skipped deductions.

**What we tried instead:** Let slotting deductions run through the FULL dispute generation logic — consume every RNG draw, build the dispute object — but skip only the INSERT (append to output list). This preserves the RNG stream byte-identical to the pre-fix baseline for all non-slotting deductions.

**Status:** Resolved — third approach works. Note: canonical 16%/42% still shift to ~14.7%/~50% because those rates were computed WITH slotting disputes in the population. This is a compositional effect, not an RNG issue.

**Tags:** rng, determinism, seed, dispute, slotting, random-stream-preservation

### 2026-12-04 — A new seed-run input, listed before it was committed, failed 26 tests

**Attempted:** Added `tests/fixtures/band_values_30seeds.json` to `seed_runs.RUN_INPUTS` and ran the full suite before
committing.

**Why it didn't work:** `inputs_key()` hashes the committed tree and refuses an input that is not in it, by design. Every
test that starts a run failed the same way.

**What we tried instead:** Committed, then reran the fast tier: 742 passed.

**Status:** Resolved

**Tags:** seed_runs, RUN_INPUTS, inputs_key, uncommitted, test gate

---

### 2026-12-05 — Edited a spec generator while its gate ran; the re-vendor refused

**Attempted:** Changed `group11_compliance._catalogue` (added the size slot) in the spec while `check_anchors.py` was
mid-run, then re-vendored at the new commit.

**Why it didn't work:** The gate hashes the group 9/10/11 sources at start and caches outputs under that key. The
mid-run edit left old outputs cached under the new source hash, so `vendor_realism.py`'s recompute did not equal
outputs.json and it refused.

**What we tried instead:** `python scripts/check_anchors.py --no-cache`, then re-vendored cleanly (spec 04b76d7).

**Status:** Resolved. Rule: never edit a spec generator while its gate runs.

**Tags:** check_anchors, outputs cache, vendor_realism, re-vendor, race

---

### 2026-12-08 — Gave the unsold club packs cost rows; costing priced them two years early and moved every SKU

**Attempted:** R1 step 3b wrote `raw.sku_costs` rows for the two club packs so the parity check ("every catalogue
SKU costed") would pass.

**Why it didn't work:** Costing costs every SKU in `product_master JOIN sku_costs` over the whole window. The packs got
37 months of cost rows from 2023-01, two years before they exist (2025-04-01), with no runs, so the dollar identity
raised "never billed". Their zero volume also entered the freight-class and volume medians, so every other SKU's cost
moved (supplier invoice hash changed).

**What we tried instead:** No `sku_costs` row until the packs sell (U10). The parity query reads A2.01's sellable
sizes (`pack_format = 'each'`), which is what its register row says. Costing returned to step 3a's hashes exactly.

**Status:** Resolved. Rule: a SKU enters costing when it has volume; a catalogue row alone is not volume.

### 2026-12-08 — A `;`-chained commit failed and the rest of the chain ran anyway

**Attempted:** One shell line: commit (spec plan note), `&&` push, then `;` delete the branch and switch.

**Why it didn't work:** The commit was refused by the spec's `no-crlf` hook, because Python's `open(p, "w")` on
Windows writes CRLF. The `;` steps still ran: the push was a no-op (HEAD had not moved) and the branch was deleted
with the change still staged. Nothing bad reached the remote, but only by luck.

**What we tried instead:** Rewrote the file with LF bytes, recommitted on a fresh branch, pushed, and cleaned up in a
separate command after checking the push.

**Status:** Resolved. Rules: write files with an explicit `newline`; never put a branch delete after `;` behind a
commit or push — check the result first.

### 2026-12-08 — Two seed-0 rebuilds ran at once on one harness database

**Attempted:** A rebuild (`harness.py characterize`) writing to a log, watched by a Monitor waiting for the log's
`EXIT` line. The command ran a 13-second pytest before the rebuild truncated the log.

**Why it didn't work:** The log still held the previous run's `EXIT 1` line, so the Monitor fired at once on stale
content. Reading that as "finished", I started the next rebuild on the same database while the first was still
seeding. One dropped and recreated the raw schema under the other, which failed on a missing `raw.distributors` row.

**What we tried instead:** Waited for both background tasks to report done, then rebuilt alone to a new log file and
used that world.

**Status:** Resolved. Rules: every run writes a log file of its own name, deleted before the run starts; the
background task's own completion notice, not a log line, says a rebuild is done; one rebuild at a time per database.

### 2026-12-11 — Vendored canon from a PR branch; main moved during CI

**Attempted:** Re-vendored the website's canon from the platform PR branch while PR #5's CI ran, to have the consumer
commit ready.

**Why it didn't work:** Another session merged a launch-price ruling (PR #6) into platform main during that CI window,
so the branch's canonical_values.json no longer matched main after the merge. Pushing it would have shipped a vendored
copy no platform commit produced.

**What we tried instead:** After the merge, a detached worktree at origin/main as the vendor source; re-vendored, reran
the drift check and vitest, then pushed.

**Status:** Resolved. Rule in DECISIONS 2026-12-11.

### 2026-12-12 — Storage Sense emptied the seed runner's %TEMP% scratch mid-run

**Attempted:** The 30-seed run at 0e324d0 with `tempfile.TemporaryDirectory()` (system %TEMP%) as each lane's scratch.

**Why it didn't work:** C: was 95% full. Both lanes' `%TEMP%\tmp*\entry.json` vanished mid-seed and the run died.
Likely Storage Sense, which empties temp files on a full disk; nothing in the repo deletes them.

**What we tried instead:** c123865: both scratch dirs now live under output/seed_runs. The run that followed lost no
files. Disk freed separately (Docker build cache and unused images).

**Status:** Resolved.

### 2026-12-12 — Stopping the background run left its Python lanes running

**Attempted:** Pausing the 30-seed run by stopping the harness's background task (TaskStop).

**Why it didn't work:** On Windows the stop ends the shell, not `seed_runs.py` or its two lane children. They kept
writing to the progress file and both harness databases. It happened on both pauses (12-12 and 12-14).

**What we tried instead:** After every stop, list processes whose command line has `seed_runs.py` and end the parent
with `taskkill /T /F /PID <parent>`. Confirm the count is 0.

**Status:** Open (workaround). Any pause of a long run on this machine needs the process check.

### 2026-12-14 — Doc PR: auto-merge refused, and `gh pr merge --delete-branch` failed after merging

**Attempted:** `gh pr merge --auto --squash` on PR #10, per the global doc-only rule; then
`gh pr merge --squash --delete-branch` once checks passed.

**Why it didn't work:** This repo does not allow auto-merge ("Pull request is in unstable status" while checks
pend). The second command merged on GitHub, then failed locally: it tries to check out main, which the shared
checkout already holds.

**What we tried instead:** Wait for the checks, then `gh pr merge --squash` without `--delete-branch`. Delete the
worktree, the local branch and the remote branch by hand.

**Status:** Resolved (workaround).

### 2026-12-16 — `git worktree add` with a relative path nested the run worktree inside another worktree

**Attempted:** `git worktree add cinderhaven-data-platform-u9-run ...` from inside the u9-close worktree.

**Why it didn't work:** The path resolved against the current worktree, so the new worktree sat inside it.

**What we tried instead:** `git worktree move` to `../cinderhaven-data-platform-u9-run`. Give worktree paths as
`../name` or absolute.

**Status:** Resolved.

### 2026-12-16 — Draw gates registered against centres the estimator could not reach

**Attempted:** Seven cross-seed mean gates (tests/scan_draws.py) centred on the spec's sigmas.

**Why it didn't work:** Two estimators carried known offsets written down at seed 0 (week sigma includes supplier
outages; door estimator +0.007 on simulated worlds). With 30 seeds the band is +-0.002, so a known offset fails the
gate. Fixing the estimator after the failure would be post-hoc.

**What we tried instead:** Left the gates red and sent them to the owner. Next time, check an estimator on
simulated worlds against the band it will face, not against the centre, before registering it.

**Status:** Open (owner ruling).

### 2026-12-17 — An environment dump printed a production database password into a session transcript

**Attempted:** While querying the harness database, a bash command included `export -n`, which with no arguments
prints every exported variable. The output held the user-level `POSTGRES_PASSWORD`, the `postgres` superuser's on
the production Fly database (cinderhaven-db), and the session's messaging token. It went into the tool output and
the session transcript on disk; nothing was committed or sent elsewhere.

**Why it didn't work:** The password is set in the user's environment, so every session and shell starts holding
it, and any command that lists the environment shows it.

**What we tried instead:** Reported it to the owner, who removes it from the user environment and decides when to
rotate it. Rule, for every session and every shell: never run a command that prints the environment or a part of it
not named by one variable known to be harmless -- `env`, `printenv`, `set`, `export` or `export -p`/`-n` with no
name, `declare -x`/`-p`, `compgen -e` with values, PowerShell `Get-ChildItem env:`/`dir env:`/`gci env:`,
`[Environment]::GetEnvironmentVariables()`, `Get-Item env:*`, Python `print(os.environ)`/`dict(os.environ)`,
`docker inspect` and `docker compose config` (both render the environment), and `flyctl ssh console -C env`. To
test whether a variable is set, print its presence and length, never its value. A session that finds a production
credential in its environment reports it and does not use it; DB commands run under `env -u DATABASE_URL -u
POSTGRES_PASSWORD -u PGPASSWORD`.

**Status:** Resolved 2026-12-17: the owner removed `POSTGRES_PASSWORD` from the user environment (checked: not set at User scope). Rotation stays U12's last consumer-login step.

## 2026-12-17 — Deleting a PR's branch after a merge call that errored closed the PR unmerged

- **What happened:** `gh pr merge 17 --squash` returned a GitHub GraphQL 500; the next command in the same chain deleted the remote branch, which closed PR #17 unmerged. GraphQL reopen kept failing; the REST `PATCH .../pulls/17 state=open` worked after pushing the branch back, and the merge went through after CI re-ran.
- **Rule:** delete a branch only after `gh pr view --json state` reads MERGED. Never chain the delete after the merge call in one command.
- **Tags:** git, github-api, merge

## 2026-12-18 — A share-of-total check passed because its errors cancelled

- **What happened:** A4.14's test compared trade received in the window with orders placed in it, inside a quarter point. Small shops'
  missing trade and a date cut pulled the share down while too little direct-to-consumer pushed it up, so it left the red list as a pass.
- **Lesson:** judge a blended share by its parts, each exact, and print the bridge. When a red check turns green, name the change that did it.
- **Same defect elsewhere:** per-tier recovery is checked and its blend against A4.07 is not; open, HANDOFF step 1.

## 2026-12-19 — A gate measured 29 of 30 worlds with the wrong seed's product trends, and passed

- **What happened:** importing `seed_config` fixes the run seed. The lane process that measured a world never set it, so every world was
  read as seed 0's. The week gate passed because the estimator's own low bias hid the error.
- **Lesson:** a test that reads the generator's draws must prove it holds the world's seed. `own_trends` now refuses any other.
  Calibrate an estimator on the built worlds' design, not on an invented one.

## 2026-12-20 — The U12 rehearsal ran `check_canonical.py` with no `DATABASE_URL`, and it reached for localhost:5432
- **What happened:** the rehearsal hung. With `DATABASE_URL` unset the script fell back to localhost:5432 and waited at a
  password prompt. That port can be a tunnel to production; nothing was listening on it that day (checked).
- **Instead:** `tests/rehearse_u12.py` passes the harness environment, closes stdin and sets a timeout. The script's own
  fallback is unchanged. `export_revenue_truth.py` and `query_canonical.py` prompt on localhost:5432 the same way.
- **Status:** Resolved. 2026-12-22: none of the three prompts; each has its own login (`scripts/script_login.py`). They still use
  localhost:5432 when `DATABASE_URL` is unset, as a read-only login.
- **Tags:** localhost-5432, getpass, harness, rehearsal, U12

## 2026-12-20 — Four stand-in faults in the U12 rehearsal looked like rebuild failures
- **What happened:** early runs failed for the rehearsal's own reasons: `dbt` was not on PATH; the database was not named
  `cinderhaven`, so dbt's source references failed; `voidfinder.store_addresses` had made-up columns; and `voidfinder` was
  created after the grants were applied.
- **Instead:** use `harness.dbt_cmd`, lane 2 (55434) with a database named `cinderhaven`, the real columns, and create
  every schema before applying `sql/truth_roles.sql`. The six failures that remain are the rebuild's own.
- **Status:** Resolved.
- **Tags:** rehearsal, harness, dbt, lane-2, U12

## 2026-12-20 — Two sessions built the same fix from one paste; PR #53 closed unmerged

- **Attempted:** the DTC contribution restatement (8.73 to 5.56) plus a producer check inside `check_canonical_drift.py`.
- **Why it didn't work:** the same brief had gone to another session, which merged PR #52 first. #53 then conflicted.
  Its check was also weaker: it ran in each tool's repo, so it caught only a tool changing its own export.
- **Instead:** closed #53 and kept #52, whose `producers.yml` reads every producer from GitHub daily.
- **Next time:** before building from a pasted brief, fetch, then check open PRs, remote branches and running sessions
  for the same key or file. Check again before opening the PR.
- **Status:** Resolved
- **Tags:** parallel sessions, duplicate work, canon, producers

## 2026-12-20 — The canon refresh recipe's platform export broke the refresh script and carried CRLF

- **Attempted:** `git archive origin/main reference scripts` as the clean source for 40 repos' refreshes.
- **Why it didn't work:** the current `refresh_canonical.py` also copies `quarantine/`, so it exited 1 without it. The
  archive also applied this machine's line-ending conversion, so graded-answers-audit's byte-pinned copies hashed wrong.
- **Instead:** agents added `quarantine/` to the export; the byte-pinned repo took its files from `git show <commit>:<path>`.
- **Status:** Resolved.
- **Tags:** canon, refresh, CRLF, git-archive, quarantine

## 2026-12-20 — Refresh commit messages cite the wrong platform commit and token count

- **Attempted:** one commit-message template for the whole fleet, citing `86b8936`.
- **Why it didn't work:** `86b8936` is the `platform_head` stamp inside the JSON, the commit the generator ran on. It
  predates #50 and #52, whose content the files carry. Ten messages also give 25 new retired tokens, a number nobody
  counted (21 in nine repos, 1 in the-ten-decisions).
- **Instead:** the last two refreshes cite `8126263` and `c1965a6`. The merged messages stay: fixing them needs a force-push.
- **Status:** Open by choice; the files are right.
- **Tags:** canon, provenance, commit-message, platform_head

## 2026-12-20 — A fleet-wide refresh ran into the GitHub Actions limit part-way

- **Attempted:** 41 refresh PRs and merges in one evening, without checking the organization's Actions allowance first.
- **Why it didn't work:** GitHub refused jobs in private repos. graded-answers-audit merged but could not deploy, and
  cinderhaven-promo-response's scan never started. A refused job reads as a plain failure; the reason is only in the
  check run's annotations.
- **Instead:** stopped, the owner raised the budget, then both finished. A default-setup CodeQL run could not be re-run,
  and closing and reopening the PR did not start one; an empty commit did.
- **Status:** Resolved.
- **Tags:** actions, billing, fan-out, codeql, private-repos

## 2026-12-20 — cinderhaven-promo-response's tests ran under the wrong Python

- **Attempted:** the full suite with this machine's default Python (pandas 2.3.3), 19 minutes.
- **Why it didn't work:** `test_string_dtype_representation_does_not_move_the_hash` needs pandas 3, so it fails there with
  or without a change.
- **Instead:** the clone's own `.venv` (pandas 3.0.5), one process per test file. Everything in the default suite passed.
- **Status:** Resolved.
- **Tags:** pandas, venv, promo-response, slow-tests

## 2026-12-21 — A tolerance set on a premise nobody measured failed an honest world at seed 8

- **Attempted:** A7.19's month check at a flat 3%, on "scan noise by category and month is under 1%".
- **Why it didn't work:** gifting at seed 8 is four sizes at the independents and no chain, with noise near 1.4%. The check was also centred on bare A7.19, while outages lift January 1.1% in every world. A follow-up diagnostic's trigger had no false-alarm rate either: it fires in 8 of 50 honest worlds.
- **Instead:** the width comes from the judged rows' own counts, the centre from 200 offline replays of the generator.
- **Next time:** before registering any threshold (a tolerance, a trigger, an "honest worlds pass" test), replay honest worlds offline and write its false-alarm rate beside it.
- **Status:** Resolved on `u10-account-factor`.
- **Tags:** tolerance, seasonality, false-alarm, seeds, U10

## 2026-12-21 — Adding 48 gates silently widened eight existing ones

- **Attempted:** the month gates as `apart=True`, on the reading that apart gates widen no other gate.
- **Why it didn't work:** `family_size` gives every apart gate the whole family, so eight older gates went from k = 21 to 69 and 11% wider.
- **Instead:** `Gate.alone`, and a test that holds 13 / 21 / 69.
- **Next time:** when adding a gate, print every existing gate's k before and after.
- **Status:** Resolved on `u10-account-factor`.
- **Tags:** gates, family-wise, 17(a), U10

## 2026-12-23 — A rehearsal on a server that already had the roles hid a failure in the rebuild job

- **Attempted:** `tests/rehearse_u12.py` as the proof that `deploy-costing.yml`'s Steps work. It runs their SQL, not the workflow file.
- **Why it didn't work:** Step 0a loads the DDL into an empty scratch instance, and the DDL hands its tables to `cinderhaven_generator`, which is not there. The rehearsal's scratch
  database shares a server with the stand-in, so the roles existed. The first dry run on GitHub failed there.
- **Instead:** the job applies `sql/truth_roles.sql` to the scratch instance first. The dry run runs the workflow file itself.
- **Next time:** a script that imitates a job proves the script. Run the job.
- **Status:** Resolved.
- **Tags:** U12, deploy-costing, roles, rehearsal

## 2026-12-23 — The tunnel step asked the server once, three seconds after the tunnel opened

- **Attempted:** wait until something listens on port 5432, then one `pg_isready`.
- **Why it didn't work:** `flyctl proxy` listens on this side before the far end answers. Run 51465316967 stopped with "no response"; the next run needed six seconds.
- **Instead:** both workflows that open the tunnel ask the server itself, up to 30 times.
- **Not changed:** the owner's `.ps1` wrappers wait for the port too, then connect with a 10-second limit. A slow answer there is a refused start, and nothing is changed.
- **Status:** Resolved in `deploy-costing.yml` and `verify-production-figures.yml`.
- **Tags:** flyctl, proxy, race, github-actions
