"""Generate the warehouse: the one entry point (plan U2).

0. The coverage gate (plan U5), scripts/check_anchor_coverage.py: exit 1
   stops the run before anything is dropped.
1. DDL, every schema this run owns, in one place: drop the three public_*
   dbt schemas; raw (drops with CASCADE); truth (U4); costing; copack's five
   tables (table-scoped: the schema and that repo's snapshot tables stay).
2. The raw generators: shared, retailer, distributor, DTC, scan data, void
   patterns (voidfinder.store_addresses), product master history. The
   plant's calendar (seed_plant_calendar) is settled after the scans and the
   online orders and before the wholesale writers, which short from it.
3. copack's rows.
4. dbt staging build: seed_costing reads public_staging's views.
5. seed_costing, then the corruption pass (plan U11, R7b), in the final world
   only: the last rows any generator writes, so the marts and the canonical
   gather read the damaged records.
6. The full dbt build, so every run is a complete world, marts included.
7. verify_counts: raw, costing, copack's five, voidfinder; truth as a
   boolean only, never a count.

dbt runs through orchestration/profiles.yml with the connection this run
seeded, taken from DATABASE_URL. A run that seeds one instance and builds
another is the half-world this unit exists to prevent, so dbt connection
values in the environment that name another instance are refused, and the
staging build must show up on this run's own connection.

Usage (plan U11: three worlds from one run seed, alike on every table the skipped steps do not write):
    python generation/seed_all.py                             the final world
    python generation/seed_all.py --skip-r7b                  pre-corruption: no records damaged in transit
    python generation/seed_all.py --skip-r7a --skip-r7b       pre-injection: no operational errors either
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import psycopg2
from psycopg2.extensions import parse_dsn

import seed_case_pack
import seed_error_injection as injection
import seed_lot_errors
import seed_over_ship
import seed_price_inversion
from seed_config import DATABASE_URL

ROOT = Path(__file__).resolve().parent.parent
SQL = ROOT / "sql"
DBT_PROJECT = ROOT / "cinderhaven"
DBT_PROFILES = ROOT / "orchestration"  # every value from CINDERHAVEN_PG_*; nothing machine-local

# (schema, table) the run seeds outside raw, for verify_counts
COPACK_TABLES = ("co_packers", "production_lines", "sku_production_config", "production_schedule",
                 "sku_inventory")

# Plan U8: write targets whose schema lands before their writer. Each may be empty
# after a full run until the unit named here writes it; that unit takes its rows
# off this list in the same change. Any other empty table still fails the run.
# The list only shrinks (owner, 2026-11-15): tests/test_awaiting_writer.py fails on
# a table added or a writer changed, and on a DONE writer's table still empty.
AWAITING_WRITER = {
    "raw.invoices": "U11",
    "raw.store_week_oos": "U11",
}


class SeedError(RuntimeError):
    pass


def world_from(argv: list[str]) -> str:
    """The world the switches name. R7b damages the records R7a's errors left, so skipping R7a alone is no world."""
    parser = argparse.ArgumentParser(description="Generate the warehouse.", allow_abbrev=False)
    parser.add_argument("--skip-r7a", action="store_true", help="plant no operational error; needs --skip-r7b too")
    parser.add_argument("--skip-r7b", action="store_true", help="damage no record in transit")
    args = parser.parse_args(argv)
    if args.skip_r7a and not args.skip_r7b:
        parser.error("--skip-r7a alone is none of the three worlds: the corruption pass would damage records in a world "
                     "with no errors in it. Add --skip-r7b for the pre-injection world.")
    return "pre_injection" if args.skip_r7a else "pre_corruption" if args.skip_r7b else "final"


class DbtTestsFailed(SeedError):
    """The full dbt build built every model it could, and tests refused the world
    (a band test missed at this run seed). Like a generator guard, it is that run
    seed's result in a multi-seed run (owner, 2026-11-14); a model error is not."""

    def __init__(self, tests: list[str]):
        self.tests = tests
        super().__init__(f"dbt build: {len(tests)} test(s) failed: {', '.join(tests)}")


def full_build():
    """`dbt build`; a failure where tests failed and nothing errored raises DbtTestsFailed."""
    results = DBT_PROJECT / "target" / "run_results.json"
    results.unlink(missing_ok=True)  # never read a previous build's results
    try:
        run_dbt("build")
    except SeedError:
        if not results.exists():
            raise
        rows = json.loads(results.read_text(encoding="utf-8"))["results"]
        failed = sorted(r["unique_id"] for r in rows if r["status"] == "fail")
        errored = [r for r in rows if r["status"] in ("error", "runtime error")]
        if failed and not errored:
            raise DbtTestsFailed(failed) from None
        raise


def execute_ddl(conn):
    """Drop and recreate every schema the run owns. Schema creation happens here and nowhere else."""
    preamble = """
    DROP SCHEMA IF EXISTS public_staging CASCADE;
    DROP SCHEMA IF EXISTS public_intermediate CASCADE;
    DROP SCHEMA IF EXISTS public_marts CASCADE;
    """
    cur = conn.cursor()
    cur.execute(preamble)
    for name in ("raw_schema.sql", "truth_schema.sql", "costing_schema.sql", "copack_schema.sql"):
        cur.execute((SQL / name).read_text(encoding="utf-8"))
    conn.commit()
    cur.close()
    print("DDL executed: raw, truth and costing recreated; copack's five tables recreated; dbt schemas dropped.")


def detach_foreign_keys(conn) -> list[tuple[str, str, str]]:
    """Drop the freshly made raw and costing foreign keys and return them, so the loads are not checked a row at a time
    (about 130 s of a seed-0 build, 2026-12-18); attach_foreign_keys puts every one back, which checks every row in one
    pass. raw.scan_data's own loader does the same for its keys. Run on empty tables only."""
    cur = conn.cursor()
    cur.execute("""
        SELECT c.conrelid::regclass::text, quote_ident(c.conname), pg_get_constraintdef(c.oid)
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE c.contype = 'f' AND n.nspname IN ('raw', 'costing') AND c.conrelid <> 'raw.scan_data'::regclass
        ORDER BY 1, 2""")
    keys = cur.fetchall()
    for table, name, _ in keys:
        cur.execute(f"ALTER TABLE {table} DROP CONSTRAINT {name}")
    conn.commit()
    cur.close()
    return keys


def attach_foreign_keys(conn, keys: list[tuple[str, str, str]], schema: str) -> None:
    """Put `schema`'s foreign keys back, same names and definitions. A row that breaks one stops the run here."""
    cur = conn.cursor()
    for table, name, definition in keys:
        if table.startswith(schema + "."):
            cur.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} {definition}")
    conn.commit()
    cur.close()


def report_truth(conn):
    """Report truth as populated or not, never as a count (plan U4, path 7: an
    aggregate of truth is truth, and this log is persisted)."""
    cur = conn.cursor()
    cur.execute("SELECT public.truth_populated()")
    print(f"  truth populated: {'yes' if cur.fetchone()[0] else 'no'}")
    cur.close()


def run_generator(module_name: str):
    """Import and run a seed generator module."""
    import importlib
    mod = importlib.import_module(module_name)
    mod.main()


def start_generator(module_name: str):
    """Start a generator in a process of its own; returns a function that waits for it and raises whatever it raised."""
    from concurrent.futures import ProcessPoolExecutor
    pool = ProcessPoolExecutor(max_workers=1)
    started = pool.submit(run_generator, module_name)
    pool.shutdown(wait=False)
    return started.result


def dbt_env() -> dict[str, str]:
    """dbt's connection: the instance DATABASE_URL names, and no other."""
    p = parse_dsn(DATABASE_URL)
    want = {
        "CINDERHAVEN_PG_HOST": p.get("host", "localhost"),
        "CINDERHAVEN_PG_PORT": p.get("port", "5432"),
        "CINDERHAVEN_PG_DB": p.get("dbname", ""),
        "CINDERHAVEN_PG_USER": p.get("user", ""),
    }
    clash = [k for k, v in want.items() if os.environ.get(k) not in (None, "", v)]
    if clash:
        raise SeedError(f"dbt's target is not the instance this run seeds ({', '.join(clash)} name another); "
                        "unset them: seed_all.py hands dbt the connection it seeded")
    env = {k: v for k, v in os.environ.items() if k != "DBT_PROFILES_DIR"}
    env.update(want)
    env["CINDERHAVEN_PG_PASSWORD"] = p.get("password", "")
    return env


def run_dbt(*args: str):
    exe = shutil.which("dbt")
    base = [exe] if exe else [sys.executable, "-c", "import sys; from dbt.cli.main import cli; sys.exit(cli())"]
    r = subprocess.run([*base, *args, "--profiles-dir", str(DBT_PROFILES)], cwd=DBT_PROJECT, env=dbt_env())
    if r.returncode != 0:
        raise SeedError(f"dbt {' '.join(args)} failed (exit {r.returncode})")


def assert_staging_built_here(conn):
    """The staging build must be visible on this run's own connection: public_staging
    was dropped in the DDL step, so finding its views proves dbt built this instance."""
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public_staging' AND c.relkind = 'v'")
    if cur.fetchone()[0] == 0:
        raise SeedError("dbt's staging build is not on the instance this run seeded; refusing to continue")
    cur.close()


def world_leaves_empty(table: str) -> bool:
    """raw.error_events is empty in a world with no errors in it, pre-injection, and in every world until the last ledger step is on.
    raw.wholesale_returns is empty in a world no load ships over in, and raw.map_violations in one where nobody sells under the price policy."""
    return (table == "raw.error_events" and not (injection.LEDGER_ON and injection.injecting())
            or table == "raw.wholesale_returns" and not seed_over_ship.active()
            or table == "raw.map_violations" and not seed_price_inversion.active())


def verify_counts(conn):
    """Print row counts for raw, costing, copack's five and voidfinder; truth as a boolean only."""
    cur = conn.cursor()
    cur.execute("""
        SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
          AND (n.nspname IN ('raw', 'costing', 'voidfinder')
               OR (n.nspname = 'copack' AND c.relname = ANY (%s)))
        ORDER BY 1
    """, (list(COPACK_TABLES),))
    tables = [row[0] for row in cur.fetchall()]

    print("\n" + "=" * 50)
    print("FINAL ROW COUNTS")
    print("=" * 50)
    total = 0
    empty = []
    for table in tables:
        cur.execute(f"SELECT count(*) FROM {table}")
        count = cur.fetchone()[0]
        total += count
        if count == 0 and table not in AWAITING_WRITER and not world_leaves_empty(table):
            empty.append(table)
        owed = f"  (awaiting {AWAITING_WRITER[table]})" if count == 0 and table in AWAITING_WRITER else ""
        print(f"  {table:45s} {count:>10,}{owed}")
    print(f"  {'TOTAL':45s} {total:>10,}")
    cur.close()
    report_truth(conn)
    if empty:
        raise SeedError(f"empty after a full run: {', '.join(empty)}")


def coverage_gate():
    """Plan U5: the realism gate's teeth. It reads the vendored registry and the seeders' source; exit 1 stops
    the run before the DDL drops anything."""
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_anchor_coverage.py")], cwd=ROOT)
    if r.returncode != 0:
        raise SeedError(f"the anchor coverage gate refused (exit {r.returncode}); nothing was dropped")


def main(world: str = "final"):
    start = time.time()
    os.environ[injection.WORLD_VAR] = world      # always set: a stray value in the shell never picks the world
    if line := seed_case_pack.first_line():
        print(line, flush=True)

    print("=" * 50)
    print(f"CINDERHAVEN SEED: Full rebuild, the {world} world")
    print("=" * 50)
    print("\nStep 0: Anchor coverage gate...")
    coverage_gate()
    dbt_env()  # refuse a mismatched dbt target before anything is dropped

    print("\nStep 1: Executing DDL...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = True
    execute_ddl(conn)
    foreign_keys = detach_foreign_keys(conn)
    conn.close()

    print("\nStep 2: Seeding shared tables...")
    run_generator("seed_shared")

    # The online stores' step reads only step 2's doors, so it runs beside the scans. Its rows are in before the plant's
    # calendar, which reads every channel's orders; the wholesale steps read the scans (seed_orders: an account orders
    # what it sells) and the calendar.
    print("\nStep 5: Seeding DTC/Shopify pipeline beside the scans...")
    online = start_generator("seed_dtc")
    try:
        print("\nStep 6: Seeding scan data (this is the big one)...")
        run_generator("seed_scan_data")
        online()                      # the plant's calendar reads the online orders
        print("\nStep 2.4: Disaster 1's week in the stores...")
        run_generator("seed_case_pack")
        seed_wholesale_and_the_rest()
    finally:
        online()
    conn = psycopg2.connect(DATABASE_URL)
    attach_foreign_keys(conn, foreign_keys, "raw")
    conn.close()

    print("\nStep 9: dbt staging build (seed_costing reads it)...")
    run_dbt("run", "--select", "staging")
    conn = psycopg2.connect(DATABASE_URL)
    assert_staging_built_here(conn)
    conn.close()

    print("\nStep 10: Seeding costing...")
    run_generator("seed_costing")
    conn = psycopg2.connect(DATABASE_URL)
    attach_foreign_keys(conn, foreign_keys, "costing")
    conn.close()

    if world == "final":
        print("\nStep 10.5: Damaging records in transit...")
        run_generator("seed_corruption_pass")

    print("\nStep 11: Full dbt build...")
    full_build()

    print("\nStep 11.5: Writing what the missed targets lead to (truth alone)...")
    run_generator("seed_consequences")

    print("\nStep 12: Verifying...")
    conn = psycopg2.connect(DATABASE_URL)
    verify_counts(conn)
    conn.close()

    if (record := seed_case_pack.record()) and (at := os.environ.get("CINDERHAVEN_LEGS_REPORT")):
        Path(at).write_text(json.dumps(record))
    elapsed = time.time() - start
    print(f"\nDone in {elapsed:.1f}s")


def seed_wholesale_and_the_rest():
    """Steps 3 to 8 but the scans and the online stores, which have their own lines in main()."""
    print("\nStep 2.5: Settling the plant's stockout weeks...")
    run_generator("seed_plant_calendar")

    print("\nStep 3: Seeding retailer pipeline...")
    run_generator("seed_retailer")

    print("\nStep 3.5: Holding Costco's clubs to what has arrived...")
    run_generator("seed_club_stock")

    print("\nStep 4: Seeding distributor pipeline...")
    run_generator("seed_distributor")

    print("\nStep 4.2: Logging the goods wholesale customers sent back...")
    run_generator("seed_over_ship")

    print("\nStep 4.4: Recording the setup errors behind the label charges...")
    run_generator("seed_item_setup")

    print("\nStep 4.5: Filing disputes, both wholesale channels...")
    run_generator("seed_disputes")

    print("\nStep 4.6: Recording the deductions typed after they arrived...")
    run_generator("seed_deduction_types")

    print("\nStep 4.7: The own site's price policy and disaster 2...")
    run_generator("seed_price_inversion")

    if seed_lot_errors.active():
        print("\nStep 4.8: Recording the co-packer's lot errors...")
        run_generator("seed_lot_errors")

    print("\nStep 6.5: Seeding void patterns (Void Finder)...")
    run_generator("seed_void_patterns")

    print("\nStep 7: Seeding product master history...")
    run_generator("seed_product_master_history")

    print("\nStep 8: Seeding copack...")
    run_generator("seed_copack")

    print("\nStep 8.5: What became of the injected errors...")
    run_generator("seed_error_ledger")


#: Exit code for a run stopped by a generator's guard: the world was refused, not broken.
GUARD_TRIP_EXIT = 3

if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    # Ensure generation/ is on the path for imports
    sys.path.insert(0, str(Path(__file__).parent))
    from seed_void_patterns import DeletionGuardTripped
    world = world_from(sys.argv[1:])
    try:
        main(world)
    except (DeletionGuardTripped, DbtTestsFailed, seed_case_pack.ComesBack) as e:
        # The run still stops. The harness passes CINDERHAVEN_GUARD_REPORT so a
        # multi-seed run can record the trip as that seed's result (owner, 2026-11-14).
        if isinstance(e, DeletionGuardTripped):
            detail = {"guard": "void_deletion", "retailer": e.retailer_id, "loss": round(e.share, 6),
                      "limit": e.limit}
        elif isinstance(e, seed_case_pack.ComesBack):      # tests/harness.py builds it again with the disaster off, at any run seed but 0
            detail = {"guard": seed_case_pack.GUARD, "why": e.why}
        else:
            detail = {"guard": "dbt_tests", "tests": e.tests}
        report = os.environ.get("CINDERHAVEN_GUARD_REPORT")
        if report:
            Path(report).write_text(json.dumps(detail))
        print(f"\n{e}", file=sys.stderr)
        sys.exit(GUARD_TRIP_EXIT)
