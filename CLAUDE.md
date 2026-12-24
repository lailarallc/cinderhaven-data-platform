## Design System

Read `../../reference/lailara-design-system/LAILARA_DESIGN_SYSTEM.md` (`C:\Users\mssha\projects\reference\lailara-design-system\LAILARA_DESIGN_SYSTEM.md`) before any visual work — colors, typography, layout, components, charts, voice, interactions. It is the single source of truth.

---
# Cinderhaven Data Platform — Project Context for Claude

## What this project is

Modern data platform for a fictional $25M specialty food brand — the
warehouse substrate that powers every downstream analytical portfolio
piece. Demonstrates source-to-mart pipelines, data quality testing,
orchestration, and lineage for CPG data shapes (product master, EDI,
retailer transactions, deductions, POS). Primary audience is technical
reviewers (client CTO/data lead, fractional CTO, hiring manager).

**Business question this project answers:** Can the practice build
real data infrastructure, not just analytical scripts on bundled files?

Tier: Heavy

## Stack and tools

- Python 3.13 (CI's version): the seeders in `generation/` (`seed_all.py` runs them; step 0 is
  `scripts/check_anchor_coverage.py`), operational scripts in `scripts/`, tests under `tests/` (pytest).
  Dependencies: `requirements.txt`.
- PostgreSQL 17: production on Fly.io (app `cinderhaven-db`). Locally, a native PostgreSQL 17 for a restored dump
  (README, Quick start; port 5432 stays free for a manual flyctl proxy to production). The test harness's own (`tests/local_db.py`,
  127.0.0.1:55432) starts on GitHub's runners, and here only with a logged reason. Every writer runs `prod_guard` first.
- Docker is not installed on this PC (owner, 2026-12-23): never start, require or suggest it.
- Heavy work runs on GitHub, for every unit, current and future (owner rulebook, principle 17; owner, 2026-12-24): see
  "Where work runs". The repository is public: no truth-derived value may reach a log, a file or a commit, only pass or fail
  (`tests/ci_seeds.py`).
- dbt (dbt-core, dbt-postgres): the project in `cinderhaven/`, staging, intermediate and mart layers.
- Dagster: `orchestration/` (`cinderhaven_orchestration`), wrapping the dbt models as assets; its dependencies
  are in `orchestration/pyproject.toml`, not `requirements.txt`.
- GitHub Actions: `ci.yml` (fast tier: `python -m pytest -m "not db and not windows and not pages"`),
  `canonical-drift.yml`, `deploy-costing.yml`, `producers.yml` (daily and on push: every `producers:` key against
  its export on GitHub), `seed-runs.yml`, `verify-production-figures.yml`.
- Canon: `reference/canonical_values.yml` is the source of truth (human view
  `reference/CINDERHAVEN_CANONICAL.md`, which `scripts/check_canonical.py` parses). Vendored: the realism spec bundle in `vendor/realism/`; do not edit it here.

## Where work runs

Owner, 2026-12-24, for every unit: U10, U11, U12, U22 and any later one.

**On GitHub, started by hand, side by side where independent:** world builds (seed 0 included), database tests, fixtures,
sizings, calibrations and multi-seed runs.

- A world: `gh workflow run seed-runs.yml --ref <branch> -f tier=seed0|mid|close|probe|bias|plant|states`
- Database tests, a fixture, a sizing, a calibration:
  `gh workflow run by-hand.yml --ref <branch> -f jobs="database; docs/sizing/NAME.py ARGS; tests/NAME.py ARGS"`
- The spec's gate and vendoring (`scripts/vendor_realism.py`): the private spec repo's `spec-checks.yml`; its CLAUDE.md has the commands.

**On this PC:** editing, git, and unit tests that need no database (`python scripts/fast_tier.py`).

**The guard:** `generation/pc_guard.py`. Off GitHub, every script that builds a world, starts the local database, or works out a
fixture, sizing or calibration refuses to start, and so does a pytest run that holds a `db` test. `--on-this-pc "the reason"` lets
one through and logs the reason to `~/.cinderhaven/on-this-pc.log`. Use it only for a step on the list below, after telling the
owner which step and why. `seed_runs.py` refuses more than one seed even with a reason. A new heavy script calls `pc_guard.require()` first;
`tests/test_pc_guard.py` fails until it does.

### What stays on this PC

This is the whole list. A step that is not here runs on GitHub. Add a step only with the owner's word.

| What | Who runs it | Why not GitHub |
|---|---|---|
| `scripts/backup_production.ps1` | Owner | The backup holds all the live data and is kept here; it uses the administrator login in `.env` |
| `scripts/create_consumer_logins.ps1`, `create_writer_logins.ps1`, `create_platform_logins.ps1`, `rotate_and_place.ps1` | Owner | They make or change logins and write them to the `.env` files here |
| `scripts/move_writer_tables.ps1`, `scripts/apply_truth_roles.py` | Owner | They change production with the administrator login in `.env` |
| `scripts/check_consumer_credentials.ps1`, `scripts/check_no_postgres_login.py` | Owner | They read every project's `.env` and Fly secrets |
| `rotation/rotate_db_superuser.py`, in `fleet-ops` | Owner, or a session when the owner asks | It changes the `postgres` password in the `.env` files here |
| `scripts/export_revenue_truth.py`, `scripts/query_canonical.py` | Owner | They read production with their own logins from `.env` |
| The two Test A tests marked `pc_only` in `tests/acceptance/test_pre_registered_gates.py` | A session, after telling the owner | They run code from `price-point-architecture`, a private repository a public runner can't read. They need the local database, so the flag; the first needs seed 0 built too |
| `test_no_public_seed_run_file_carries_a_truth_side_value` | A session, after telling the owner | It searches this PC's own run files, and needs the local database, so the flag. GitHub's runs are searched there, by `tests/ci_seeds.py` |
| `scripts/check_read_map.py`, `check_gate_presence.py`, `check_export_allowlist.py`, `build_competitor_blocklist.py` | A session | They read the other projects' folders. Light, and no database |

`check_read_map.py --warehouse` also needs a built world in the local database, which starts only with the flag.
The production rebuild is not here: it is `deploy-costing.yml`, on GitHub, and the owner starts it.

## Project files

- CLAUDE.md (this file) — permanent rules and facts
- DECISIONS.md — durable choices and reasoning
- HANDOFF.md — current session state
- PLAN.md — current work arc
- FAILURES.md — things tried that didn't work
- docs/solutions/ — documented solutions to past problems (bugs, integration issues, workflow patterns), organized by category with YAML frontmatter (`module`, `tags`, `problem_type`)

Read PLAN.md and HANDOFF.md at session start. DECISIONS.md and
FAILURES.md as relevant.

## Voice and standards

- Economist style for written deliverables: sober, declarative,
  data-forward
- No marketing voice or consultant filler ("leverage," "synergy,"
  "best-in-class," "unlock," "drive value")
- No hedging that softens a real finding
- Charts must be readable by non-data-scientist, non-researcher
  audiences

## Rules

### Honesty and judgment

- Say "I don't know" or "I can't verify this" instead of guessing.
  This applies to industry context, technical claims, what code did,
  and anything else.
- Tell me what I need to hear, not what I want to hear. If a decision
  looks wrong, say so. If code I wrote has problems, say so. Honest
  assessment, not validation.
- If a rule in this file is too vague to verify whether you're
  following it, flag it for revision rather than guessing at compliance.

### Building and proposing

- No speculative abstractions. If something isn't needed right now,
  don't build it. Helper functions get added when called by real code,
  not in anticipation. Parameters get added when there's a second use
  case, not the first.
- When proposing a tool, library, or approach, present at least two
  alternatives with tradeoffs, even if one is clearly preferred. Do
  not propose a single solution and move on. The default failure mode
  is taking the route with less friction instead of the route that
  best fits the project — challenge yourself before proposing.
- Tie proposals back to the business question this project is
  answering. If you can't connect a proposal to that question, the
  proposal is probably fluff and should be reconsidered.

### How to work the project

- Work in vertical slices, not horizontal phases. Build one section
  end-to-end (data → analysis → visualization → prose) before moving
  to the next. Visualizations should be reviewed and adjusted in their
  own slice, not deferred to a polish phase at the end.
- Do not start tasks outside the current PLAN.md arc without flagging
  it to the user first.
- Do not refactor unrelated code unprompted.
- Do not rename things unless asked.
- A test command that gates a commit, a push or a recorded result runs
  unpiped or under `set -o pipefail`, and the gate reads the test
  runner's own exit code. Never `test | tail && git commit`: `tail`
  exits 0. Trim output only in a separate command (FAILURES.md,
  2026-11-11 and 2026-12-22). The fast tier runs as
  `python scripts/fast_tier.py`: it exits 1 on a red and says RED on
  its last line. Join a gate to the commit with `&&`: `set -e` does
  nothing in the Bash tool's shell.

## Working with PLAN.md

PLAN.md defines the current arc of work. Read it at session start.

- Mark tasks complete as they're finished, in the same commit as the
  work
- If a task is wrong-sized, in the wrong order, or no longer relevant,
  flag it rather than silently restructuring
- "Out of scope" items are decisions, not suggestions — do not pull
  them into the current arc without explicit user approval

## Session reminders

### Reminding the user to /log

Prompt the user to run /log when:

- A meaningful change just landed (file written, bug fixed, feature
  added, decision made)
- A natural pause point is reached (about to switch tasks, finished a
  chunk of work)
- Roughly 30-45 minutes have passed since the last /log and real work
  has happened since then

Format as a clearly separated note. Do not nag — one suggestion per
trigger.

### Reminding the user to /wrap

Prompt the user to run /wrap when:

- Context usage crosses 65%
- The user says anything that suggests they're stopping
- A natural milestone is reached
- 90+ minutes have passed and work is winding down

Format as a clearly separated note. Do not nag.

### Session start protocol

1. Read CLAUDE.md, PLAN.md, and HANDOFF.md
2. If HANDOFF.md's most recent entry is more than 24 hours old AND
   there are uncommitted changes, flag this — the previous session
   may have ended without /wrap
3. Briefly state the starting point from HANDOFF.md so the user
   confirms you're caught up
4. Confirm the current PLAN.md arc is still active

## Defaults

- Default to flagging gaps rather than filling with plausible-sounding
  but unverified content
- Default to short responses unless the task is substantive
- Default to asking before promoting a log entry to a DECISIONS.md
  entry
- Default to answering, not offering to answer
