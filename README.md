# Cinderhaven Data Platform

[![CI](https://github.com/MsShawnP/cinderhaven-data-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/MsShawnP/cinderhaven-data-platform/actions/workflows/ci.yml)

The complete source-to-mart data platform behind every published Lailara LLC engagement — a synthetic $25M specialty food brand with real data shapes, real volume, and real retailer complexity, so analytical methodology can be shown in full without exposing client data.

## What it does

Cinderhaven Provisions is an invented brand: ~$25M annual manufacturer revenue, 50 SKUs across 5 product lines, 6 contracted retailers (Walmart, Costco, Whole Foods, Sprouts, Kroger, a regional group), 3 distributors (UNFI, KeHE, DPI Northwest), and a Shopify DTC channel, across a 36-month data window.

This repo builds and maintains the warehouse that models it end to end:

- **Generate** — Python seed scripts create three years of transactional data (orders, shipments, deductions, payments, scan data, promotions) and load it into Postgres via chunked, resumable COPY.
- **Transform** — dbt models the raw data through staging, intermediate, and mart layers:

| Layer | Count | Materialization | Purpose |
|-------|-------|-----------------|---------|
| Raw | 62 tables | table | Faithful copy of source data |
| Staging | 52 models | view | Type casting, cleaning, null handling |
| Intermediate | 14 models | view | Crosswalks, entity resolution, economics |
| Marts | 35 models | table | 7 dimensions, 19 facts, 9 analysis marts |

- **Test** — 440 dbt tests enforce unique keys, not-null business columns, accepted values, and referential integrity between facts and dimensions.
- **Orchestrate** — a Dagster project wraps the dbt models as assets on a daily schedule.

## Why it matters

Seven published projects read from these marts — none generates its own sample data, so every figure across the portfolio traces back to one warehouse:

| Project | What it does | Live |
|---------|-------------|------|
| [product-data-health-audit](https://github.com/MsShawnP/product-data-health-audit) | Data readiness audit — traces ~$93K/yr in chargebacks to specific product data defects | [audit.lailarallc.com](https://audit.lailarallc.com) |
| [retailer-deduction-recovery](https://github.com/MsShawnP/retailer-deduction-recovery) | Deduction recovery — $1.35M backlog, five compounding operational failures, recovery simulation | [deductions.lailarallc.com](https://deductions.lailarallc.com) |
| [short-ship-cost](https://github.com/MsShawnP/short-ship-cost) | Short-ship cost — $888K over three years across four cost dimensions ($296K/yr) | [shortships.lailarallc.com](https://shortships.lailarallc.com) |
| [trade-spend-leakage](https://github.com/MsShawnP/trade-spend-leakage) | Trade spend forensics — double-funded promotions, phantom promos, rate discrepancies | [trade-spend.lailarallc.com](https://trade-spend.lailarallc.com) |
| [otif-blind-spot](https://github.com/MsShawnP/otif-blind-spot) | OTIF diagnostic — 99.2% internal fill vs 84.5% of Walmart shipments on time and complete, $57K/yr exposure | [otif.lailarallc.com](https://otif.lailarallc.com) |
| [contract-to-cash](https://github.com/MsShawnP/contract-to-cash) | Revenue lifecycle — traces every invoiced dollar to cash receipt (87¢ per dollar) | [cash.lailarallc.com](https://cash.lailarallc.com) |
| [where-the-money-comes-from](https://github.com/MsShawnP/where-the-money-comes-from) | Channel profitability — ~$54K more contribution per $1M deployed to retail vs distribution | [capital.lailarallc.com](https://capital.lailarallc.com) |

**Canonical integrity.** `reference/canonical_values.yml` (human view: `reference/CINDERHAVEN_CANONICAL.md`) locks the headline numbers (revenue, trade rates, chargeback counts, OTIF gaps) so no downstream project re-derives them and drifts. `scripts/check_canonical.py` validates the live database against the figures in the human view on every regen and fails if any figure drifts beyond tolerance (2% for dollar amounts, 0.5 percentage points for rates).

## Notes on the data

Six things you may notice in the data, and what they are:

- **Shelf outages step up on 1 January.** New outages caused by the supplier start 45% more often from 1 January 2024 than the day before, and 31% more often from 1 January 2025. The rate is set once a year with no ramp between years, so the step is how the data is made. Nothing happened at the company that day.
- **A co-packer's bill is not dated the day a run finished.** Its date is a day the cash plan buys from that co-packer. Over a year, a co-packer's bills add up to what its own runs cost. The materials supplier bills the rest of that year's supplier spend.
- **Shelf lists change on the first day of a quarter.** Real chains change their lists at review dates that differ by retailer. Here, every change falls on the first day of a quarter, and each year's added sizes arrive on 1 January.
- **Orders ship once.** Split shipments are not modelled.
- **Plant stockouts are drawn, not caused.** Each year, sizes run out at the plant at a set rate, and production runs are held back so the shelf empties in those weeks. The brand's own forecast error would explain about a tenth of the units missed. The rest has no cause behind it. The reason code on a short line is drawn from a fixed mix. Holding runs back also means the plant holds less stock than it plans, most of all before the holidays.
- **The co-pack demo's stock and booked runs** (schema `copack`, 1 November 2025) were written for the production-demand-forecast demo. They are not measured from the rest of the data.

## Quick start

```bash
# Install Python dependencies (dbt-core, dbt-postgres, psycopg2, dotenv)
pip install -r requirements.txt

# Write data/cinderhaven_dump.sql from the Fly.io database (requires flyctl auth and pg_dump on PATH).
# It runs as a cinderhaven_reader login; its password comes from PGPASSWORD or ~/.pgpass.
DUMP_USER=<reader login> ./scripts/dump_flyio.sh

# Make a local PostgreSQL 17 and start it: an ordinary program on port 55440, this machine only.
# PostgreSQL's bin folder must be on PATH (initdb, pg_ctl, createdb, psql). Never use port 5432:
# by convention it is a flyctl proxy to production.
initdb -D ~/pgdata/cinderhaven-local -U postgres --auth=trust -E UTF8 --locale=C
pg_ctl -D ~/pgdata/cinderhaven-local -o "-p 55440" -l ~/pgdata/cinderhaven-local.log -w start

# Restore the dump. init-db.sh refuses a dump that holds the truth schema.
# To restore a newer dump, run `dropdb -h localhost -p 55440 -U postgres cinderhaven` first.
createdb -h localhost -p 55440 -U postgres cinderhaven
PGHOST=localhost PGPORT=55440 DUMP_FILE=data/cinderhaven_dump.sql bash scripts/init-db.sh

# Validate the local warehouse against the canonical locked figures.
# Always set DATABASE_URL here: without it, check_canonical.py uses its own login from .env, on port 5432 (production).
DATABASE_URL="host=localhost port=55440 dbname=cinderhaven user=postgres" make check-canonical

# Stop it when done.
pg_ctl -D ~/pgdata/cinderhaven-local stop
```

The local database answers this machine only and asks for no password.

## Canonical enforcement (single-canonical program)

`reference/canonical_values.yml` is the one canon. `scripts/verify_canonical.py`
emits two derived artifacts on every run — `reference/canonical_values.json`
(machine-readable) and `reference/supersedes.txt` (retired figures). Consuming
repos vendor these plus the drift gate and stay in sync via
`scripts/refresh_canonical.py`, which copies **four** synced artifacts from this
platform: `canonical_values.json`, `supersedes.txt`, `check_canonical_drift.py`
(the gate itself), and `refresh_canonical.py` (self-updating). A CI drift gate
(`check_canonical_drift.py` + `.github/workflows/canonical-drift.yml`) fails any
build that lets a retired figure reach a live surface. To change a figure: edit
the yml → run `verify_canonical.py` → run `refresh_canonical.py` in each repo →
commit.

> **Gate-sync note (2026-08-01):** the gate script became a synced artifact on
> this date (case-insensitive matching, portable Windows/Linux). Tool repos pull
> the hardened gate automatically on their next `refresh_canonical.py` run;
> until a given repo has refreshed, it carries the earlier gate. That earlier
> gate matches allowlist/exclusion patterns **case-sensitively on Linux CI**, so
> **do not add a mixed-case `.canonical-allowlist` pattern in a repo before it
> has been refreshed** — write allowlist globs in the exact case of the path, or
> refresh the repo first.

## Tech stack

| Component | Tool | Version |
|-----------|------|---------|
| Warehouse | Postgres on Fly.io | 17 |
| Transformation | dbt-core + dbt-postgres | 1.11 |
| Orchestration | Dagster + dagster-dbt | 1.13 |
| Ingestion | Python (psycopg2 COPY) | 3.13 |

## Project structure

```
cinderhaven/                # dbt project (staging / intermediate / marts + tests)
orchestration/              # Dagster project (assets, jobs, schedules)
scripts/                    # seeders, COPY-based loader, canonical validator
sql/raw_schema.sql          # 62 CREATE TABLE statements
docs/                       # architecture, walkthrough, data-gap assessment, dbt docs
CINDERHAVEN_CANONICAL.md    # pointer only; the canon is reference/canonical_values.yml
```

Note: the `copack` schema's five co-packer tables are generated here, by `seed_all.py`
(`generation/seed_copack.py`, `sql/copack_schema.sql`), from the one catalog. The schema itself
and the forecast snapshot tables the
[production-demand-forecast](https://github.com/MsShawnP/production-demand-forecast) project writes
into it survive platform reseeds.

Further reading: [Architecture](docs/architecture.md) · [Walkthrough](docs/walkthrough.md) · [Data gap assessment](docs/data-gap-assessment.md) · [dbt docs](docs/dbt-docs/index.html)

## License

MIT

---

Built by [Lailara LLC](https://lailarallc.com): data operations, data and process hygiene, and business intelligence.
