# Runbook: the rebuild and the relock (U12)

For the session that runs go-live beside the owner. The owner's own steps are in `owner/U12-go-live-checklist.md` in the owner queue; "checklist step" below means
that list, and "Step" with a capital means a step of `.github/workflows/deploy-costing.yml`.

This repository is public. Put no figure, truth value, password or connection string in this file.

## The short version

1. Before the day: everything under "Before the dispatch" is done.
2. The rebuild runs once and passes all its Steps.
3. In the same sitting: `-Retire`, the preserved-table follow-ups, the producers' extracts, the relock.
4. The owner signs the table of changed figures. Only then does the consumer refresh start.
5. If the rebuild fails, fix the cause and run it again. Do not restore, and do not write a rollback.

## Why the rollback is a rerun

**The production rebuild and the relock are the only irreversible steps in this plan.** Everything before them happens off production or can be undone by a commit.

- `generation/seed_all.py` makes the whole generated world from the DDL and fixed seeds. The same commit gives the same world, so a second run repairs a failed first one.
- Step 3 proves it: every generated table's row count and hash must equal the tested world's manifest. Until Step 3 passes, production is not the new world, whatever the pages show.
- `seed_all.py` commits as it goes. A run that dies halfway leaves a mixed world on live pages. That is expected; the answer is still a rerun.
- The consumer-written tables (`edi_*`, `production_demand_forecast`) are not dropped. They are hashed before and after, and a difference is a stop.

**So build no rollback mechanism:** no shadow schema, no swap, no down-migration. The design does not need one.

The `pg_dump` backup is for something else: getting back data that a rerun cannot make, such as a consumer's own table. It is also the only route to the old world.
Restoring one to production has never been rehearsed, so treat it as a last resort and an owner decision.

## Before the dispatch

Every line must be true. The first dispatch is the wrong place to find out.

- [ ] U10 and U11 are finished and merged, and the acceptance suites are green on the off-host world. Only the refresh clauses and the rendered-page name scan may still wait.
- [ ] Checklist steps 1 to 4 are done.
- [ ] `scripts\check_consumer_credentials.ps1` ends with "Step 3 is done". It cannot until sku-rationalization-framework reads its user from `.env`.
- [ ] Only `postgres`, `flypgadmin` and `repmgr` are superusers on the host. The truth writer refuses otherwise, and it does so after the old tables are dropped.
- [ ] `check_read_map.py` passes.
- [ ] `verify-production-figures.yml` has been run again, and no consumer view or foreign key depends on what the rebuild drops. The last read, run 51228069442 on 2026-12-22, was clean.
- [ ] `tests/rehearse_u12.py` has been run on the final commit. Only the relock's own lines, Dagster before `-Retire` and the old pin on the rebuilt world may fail.
- [ ] The two open items below are closed.
- [ ] The owner has run `scripts\backup_production.ps1` the same day and it ended with "The backup is good".

### Still open

| What | What happens if it is missed | What closes it |
|---|---|---|
| `deploy-costing.yml` calls `flyctl`, but nothing installs it since commit 2232264 | The run stops at "Open proxy to production". Nothing is changed | The pinned step below, in the dispatch commit |
| `reference/offhost_world_manifest.json` is not committed | Step 3 fails after production has already been rebuilt | `python tests/offhost_manifest.py`, once U10 and U11 are done. It refuses before that |

The job runs on a GitHub runner, a new Linux machine for each run. The `flyctl` on the owner's PC is a Windows program on another computer, so the runner cannot use it. The
owner installs nothing. The step is the one `verify-production-figures.yml` already runs:

```yaml
- name: Install flyctl
  uses: superfly/flyctl-actions/setup-flyctl@ed8efb33836e8b2096c7fd3ba1c8afe303ebbff1 # 1.6
```

## The dispatch commit

One reviewed commit to `deploy-costing.yml` opens the job. It contains:

1. The "Refuse" step removed, and `test_deploy_costing_refuses_before_any_step_runs` in `tests/test_generation_paths.py` changed with it. That test fails without the step.
2. The `flyctl` install step, above.
3. A login for each Step, in place of `postgres`. See "Who holds which credential".
4. New steps that run `sql/preserved_hashes.sql` before Step 2 and after it, and fail on any difference.
5. `reference/offhost_world_manifest.json`, from `python tests/offhost_manifest.py`: it builds seed 0 itself, from committed files, on Python 3.13. And a step before Step 0
   that runs `python tests/offhost_manifest.py --check`, so a stale manifest stops the job while production is still whole.
6. `LEFTOVER`, only if the production read names a relation that needs it.

**It does not move `RAW_REFERENCE_COMMIT`.** See the next section.

## `RAW_REFERENCE_COMMIT`: it moves after the rebuild, not with it

Step 0 compares production's raw columns with the DDL at this commit, before anything is dropped. The pin must describe the tables that are in production at that moment.

Checked on 2026-12-23 with `sql/drop_guard.sql` on a local instance, `force_recreate` on:

| Raw tables in the database | Pin `934785e` | Pin at today's DDL |
|---|---|---|
| Old, as production is now | passes | **16 refusals** |
| New, as after a rebuild | **16 refusals** | passes |

- **First dispatch:** leave it at `934785e`. Earlier notes put the move in the dispatch commit. That would make Step 0 refuse the rebuild.
- **After raw has been recreated, finished or not:** move it to the last commit that changed `sql/raw_schema.sql`:

```powershell
git log -1 --format=%h -- sql/raw_schema.sql
```

- **Never** get past a column refusal by naming tables in `LEFTOVER`. That switches the check off for them.

## The sitting, steps 2 to 4

These are the plan's steps 2 to 4. They run back to back, because the live pages show the new world from the moment of the rebuild while the canon still describes the old one.

### 2. Rebuild, once

1. The owner dispatches "Rebuild production from DDL (seed_all.py)" on `main` with `force_recreate` ticked.
2. Watch it. On this PC the rebuild took 269 s alone and 807 s beside other work. On a runner through the proxy it has not been measured.
3. All Steps must be green, Step 3 above all, and the preserved-table hashes unchanged.
4. Move `RAW_REFERENCE_COMMIT`, and put the "Refuse" step and its test back in the same commit, so nobody can start a second rebuild by a click.
5. The owner runs `scripts\create_platform_logins.ps1 -Retire`. It hands the dbt schemas to `cinderhaven_dbt` and drops the rebuild's login. The daily Dagster build is refused until then.
   **Run it only when no rerun is needed:** a rerun needs that login.
6. In production-demand-forecast: delete `db/seed_copack.py` and `db/schema_copack.sql`, then run `db/precompute_forecast.py`.
7. In the-question-engine: re-materialize q12.

### 3. Re-run the producers' extracts

Run the extracts the canon reads, each from code that already reads the new world: contract-to-cash, retailer-deduction-recovery, otif-blind-spot, short-ship-cost and
the other producers the read map lists. The relock reads their output, so an old extract here becomes a wrong signed figure.

### 4. Relock the canon

1. `verify_canonical.py` with `--exports`. It writes the new figures and the list of those they replace.
2. Restate `CINDERHAVEN_CANONICAL.md`, with its provenance block, until `check_canonical.py` passes.
3. Run `check_read_map.py`, `tests/acceptance/test_preserved_schemas.py` and `tests/acceptance/test_canonical_provenance.py`.
4. Bring the owner one table of every signed figure that moved, and a fresh list of pages to read (checklist step 6).
5. **Stop until the owner answers "signed".** No session signs a figure.

Afterwards: the consumer refresh, repo by repo, then checklist steps 7 and 8.

## If something fails

| Where | Is production changed? | Do this |
|---|---|---|
| Before Step 2 | No | Read the refusal, fix the cause, dispatch again |
| Step 0, "columns differ" on a first run | No | Stop. Someone changed production's tables. Find out who before anything else |
| Step 0, "columns differ" on a rerun | Yes, by the failed run | Expected: raw is already the new shape. Move the pin, dispatch again |
| Step 2 | Assume yes, and mixed | Fix the cause, dispatch again. Leave `-Retire` alone |
| Step 3, hashes differ | Yes | Do not relock. Check that the manifest and the run used the same commit, seed and Python. Then fix and rerun |
| Step 4 | Yes | Do not relock. Fix the generator, make a new manifest, rerun |
| A preserved table's hash changed | Yes | Stop and tell the owner. A rerun does not bring this back; the backup may |
| `-Retire` | Rolled back by the script | Read its output and run it again. The daily build stays refused meanwhile |
| The relock | Rebuild stands | Production stays as it is. Fix and repeat step 4. Do not start the consumer refresh |

A generator fix changes the world: it needs a new manifest from the fixed commit, and the acceptance suites again.

## Who holds which credential

Names only. No session reads, prints or asks for a value.

| Login | Used for | Where the password is |
|---|---|---|
| `postgres` | Owner-run scripts only: backups, creating logins, `-Retire`, checklist step 3 | The platform's own `.env`. The rebuild workflow stops using it in the dispatch commit |
| `cinderhaven_rebuild` | Step 2 only, with `ALLOW_PROD_DB=1` on that Step alone | Org secret `CINDERHAVEN_REBUILD_PASSWORD`, visible to this repository only. Dropped by `-Retire` |
| `cinderhaven_preserve_hash` | The preserved-table hashes, before and after | Org secret `CINDERHAVEN_PRESERVE_HASH_PASSWORD`, visible to this repository only |
| `cinderhaven_ci_reader` | Steps 0, 1, 3 and 4 | Org secret `POSTGRES_PASSWORD`. Despite the name, it holds this login's password |
| `cinderhaven_dagster`, a member of `cinderhaven_dbt` | The daily Dagster build; refused between the rebuild and `-Retire` | The Dagster app's Fly secret |
| One reader each for `check_canonical.py`, `export_revenue_truth.py`, `query_canonical.py` | The relock | The platform's own `.env` |
| One login per consumer repo | That repo's own reads and writes | That repo's `.env` or its app's Fly secret |

The `postgres` password is changed last, at checklist step 8, once `check_no_postgres_login.py` shows that nothing else uses it.
