# Test harness

Where the regen's pre-registered acceptance suites live and run (spec plan U3).

## Tiers

| Tier | What | Runs where | Command |
|---|---|---|---|
| Fast | No database connection: prod_guard wiring, the harness's own smoke tests | CI on push (`ci.yml` `python-check`) and on the PC | `python tests/harness.py test` |
| Database (`db` marker) | Needs a rebuilt world: the fixture connects, `test_costing_integrity.sql` | GitHub, by hand | `gh workflow run by-hand.yml --ref <branch> -f jobs="database"` |
| Generated world | Every world build; U7's acceptance suites | GitHub, by hand | `gh workflow run seed-runs.yml --ref <branch> -f tier=seed0\|mid\|close` |

Tests that fail today by design are named in `tests/acceptance/expected_red.json`, each with the unit that turns it
green. `tests/expected_red.py` (loaded by `pytest.ini`) fails the run on any other red test, on a listed test that fails
another way or passes, and on a listed test still red once its unit is DONE in `vendor/realism/unit_status.json`.

A skip anywhere fails the run (`tests/skip_is_failure.py`, loaded by `pytest.ini`). A database test fails, never
skips, when the instance is unconfigured or unreachable.

## Where it runs

World builds, database tests, fixtures, sizings and calibrations run on GitHub (owner, 2026-12-24; CLAUDE.md, "Where work
runs"). Off GitHub their scripts refuse to start unless given `--on-this-pc "the reason"`, which is logged
(`generation/pc_guard.py`). The setup below is what the runners do; on the PC, steps 2 and 3 need that flag.

## Setup (once)

1. `python tests/make_harness_env.py` writes `tests/harness.env` (gitignored): a separate local test set, generated,
   never a production credential (U18, 2026-10-20). `tests/harness.env.example` is the template. Nothing here reads
   the platform `.env`.
2. `python tests/local_db.py start` starts PostgreSQL 17, production's major version, on `127.0.0.1:55432`. It is a native
   Windows server (EnterpriseDB's binaries in `~/tools/pg17`), tuned as the GitHub runs are, and it refuses port 5432.
3. `python tests/harness.py rebuild` rebuilds the world from DDL through `seed_all.py` alone: DDL, the raw
   generators, product master history, copack, a dbt staging build, `seed_costing.py`, then a full `dbt build`
   (plan U2; dbt through `orchestration/profiles.yml` with the seeded instance's connection).
   `scripts/prod_guard.py` checks the harness host and port first.

The Makefile wraps each command (`make harness-db`, `make rebuild`, `make test`, `make test-db`, `make test-seeds`).

## Multi-seed runs

`tests/seed_runs.py` rebuilds at each run seed, records one outcome per gate per seed, and judges each gate:
`hard` fails on any seed; `draw` records a single seed's miss and fails only below its registered pass rate;
`mean` checks the across-seed mean against a band computed by rule (`poisson_band`: mean ± 1.96·√(mean/n)), never
a typed number. A gate that reads `truth` records a boolean only. Records go to `output/seed_runs/` (gitignored).

No world is built on the PC (owner, 2026-12-24). Every build runs on GitHub, started by hand:

    gh workflow run seed-runs.yml --ref <branch> -f tier=seed0|mid|close
    gh workflow run seed-runs.yml --ref <branch> -f tier=probe -f probes="<name in tests/probes>"

`seed0` checks seed 0 against the recorded baseline, the hard gates and every acceptance test, and sends its hashes and the
canon's keys (`gh run download`), so a baseline can be re-recorded. `probe` puts a sizing question to 30 worlds.

The repository is public, so those logs and files are too. `tests/ci_seeds.py` says what may leave a runner: no
truth-derived value, only pass or fail. Two tests run code from a private repository and run on this PC alone; the
GitHub record names them.

The fast tier, the database tests and offline scripts run by hand too, side by side:

    gh workflow run by-hand.yml --ref <branch> -f jobs="fast; database; docs/sizing/NAME.py ARGS"

A failed test shows its name, line and exception type, never its message (`tests/ci_by_hand.py`).

At each seed the whole acceptance suite runs on that world, `expected_red.json` applied. Live-page tests are left out,
and a test marked `seed0` runs at seed 0 only. Any other red, at any seed, fails the run.

The ruled seed count is 30 (U18). `--repeat N` rebuilds run seed 0 N times with a hard gate that every rebuild hashes
identical to the first (`tests/table_hashes.py`): a determinism proof, recorded as repeats, never as seeds.

## Cross-repo references

`tests/external_ref.py` resolves a file in another repository as repo, pinned commit and path, verifying the
commit, a clean file and its SHA-256; it fails loudly otherwise. U7 writes the pin for price-point-architecture's
`readiness_gate.py`; U19 changes that gate to take its credentials as parameters before the harness runs it.
