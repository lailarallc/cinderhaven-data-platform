"""Rebuild the harness's off-host instance, and run the harness's tiers.

The Makefile's targets call this; it is also the entry point on a machine with
no `make`. Every step that connects runs scripts/prod_guard.py first, against
the harness instance's host and port, so no step reaches production through a
fly tunnel.

    python tests/harness.py seed      # generation/seed_all.py, the one entry point (dbt build included)
    python tests/harness.py seed pre_injection    # or pre_corruption: plan U11's other two worlds
    python tests/harness.py build     # dbt build again (all models and tests)
    python tests/harness.py rebuild   # seed; seed_all.py builds every model since U2
    python tests/harness.py characterize  # U2: seed, then sql/world_hashes.sql
    python tests/harness.py test      # fast tier: no database connection
    python tests/harness.py test-db   # database tier: needs the harness instance

Credentials come from tests/harness.env (python tests/make_harness_env.py),
a separate local test set. The platform .env is never read: children get
DATABASE_URL from the harness values and POSTGRES_PASSWORD is removed.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
HARNESS_ENV = ROOT / "tests" / "harness.env"
DBT_PROFILES = ROOT / "tests" / "harness_dbt"
KEYS = ("HARNESS_PG_HOST", "HARNESS_PG_PORT", "HARNESS_PG_DB", "HARNESS_PG_USER", "HARNESS_PG_PASSWORD")


class HarnessError(RuntimeError):
    pass


class GuardTripped(HarnessError):
    """seed_all.py stopped on a generator's guard (exit 3), with what tripped it."""

    def __init__(self, label: str, detail: dict):
        self.detail = detail
        super().__init__(f"{label} stopped by a guard: {detail}")


GUARD_TRIP_EXIT = 3  # generation/seed_all.py's
#: generation/seed_case_pack.py's OFF and GUARD: the variable that holds disaster 1 off in one world, and what seed_all.py calls a world it came back from
DISASTER_1_OFF, DISASTER_1 = "CINDERHAVEN_DISASTER_1_OFF", "disaster_1"
#: What a public log may say of a world where the orders the lost weeks move change the plant's stockout weeks (ruling 20261225-1400): not how many, which
#: size or which week. Over WEEKS_IT_MAY_CHANGE it goes back to the reviewer before anything is recorded.
WEEKS_IT_MAY_CHANGE = 2
CALENDAR_WORDS = ("the lost weeks changed the plant's calendar", "the lost weeks changed the plant's calendar by more than two weeks: back to the reviewer")
CALENDAR: dict[int, str] = {}            # run seed -> which of the words, for a world where they did
#: {run seed: seed_case_pack.record()'s} for each world this process built with disaster 1's switch on
LEGS: dict[int, dict] = {}


def harness_values() -> dict[str, str]:
    """The harness instance's connection values: the environment, then tests/harness.env."""
    file_vals = dotenv_values(HARNESS_ENV) if HARNESS_ENV.exists() else {}
    vals = {k: os.environ.get(k) or file_vals.get(k) for k in KEYS}
    missing = [k for k, v in vals.items() if not v]
    if missing:
        raise HarnessError(
            f"harness credentials missing ({', '.join(missing)}); run python tests/make_harness_env.py "
            "and start the instance: python tests/local_db.py start")
    return vals


def dsn(vals: dict[str, str]) -> str:
    return (f"host={vals['HARNESS_PG_HOST']} port={vals['HARNESS_PG_PORT']} dbname={vals['HARNESS_PG_DB']} "
            f"user={vals['HARNESS_PG_USER']} password={vals['HARNESS_PG_PASSWORD']}")


def child_env(vals: dict[str, str], run_seed: int = 0) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("POSTGRES_PASSWORD", "ALLOW_PROD_DB", "PGPASSWORD", DISASTER_1_OFF)}
    env.update(vals)
    env["CINDERHAVEN_RUN_SEED"] = str(run_seed)  # always set: a stray value in the shell never picks the world
    env["DATABASE_URL"] = dsn(vals)
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"  # step logs land as they happen when redirected to a file
    return env


def guard(vals: dict[str, str]) -> None:
    """scripts/prod_guard.py's CLI against the harness host:port; non-zero aborts."""
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "prod_guard.py"),
                        f"{vals['HARNESS_PG_HOST']}:{vals['HARNESS_PG_PORT']}"],
                       env=child_env(vals))
    if r.returncode != 0:
        raise HarnessError("prod_guard refused the harness target; nothing connected")


def dbt_cmd(*args: str) -> list[str]:
    exe = shutil.which("dbt")
    base = [exe] if exe else [sys.executable, "-c", "import sys; from dbt.cli.main import cli; sys.exit(cli())"]
    return [*base, *args, "--profiles-dir", str(DBT_PROFILES)]


def _run(label: str, cmd: list[str], vals: dict[str, str], cwd: Path, timings: list,
         run_seed: int = 0, extra: dict[str, str] | None = None) -> None:
    print(f"\n== {label}", flush=True)
    t0 = time.time()
    env = child_env(vals, run_seed) | (extra or {})
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "guard_trip.json"
        env["CINDERHAVEN_GUARD_REPORT"] = str(report)
        legs = Path(tmp) / "legs.json"
        env["CINDERHAVEN_LEGS_REPORT"] = str(legs)
        weeks = Path(tmp) / "weeks"
        env["CINDERHAVEN_CALENDAR_REPORT"] = str(weeks)
        r = subprocess.run(cmd, cwd=cwd, env=env)
        timings.append((label, time.time() - t0))
        if r.returncode == GUARD_TRIP_EXIT and report.exists():
            raise GuardTripped(label, json.loads(report.read_text()))
        if legs.exists():
            LEGS[run_seed] = json.loads(legs.read_text())
        if weeks.exists():
            CALENDAR[run_seed] = CALENDAR_WORDS[int(weeks.read_text()) > WEEKS_IT_MAY_CHANGE]
            print(CALENDAR[run_seed], flush=True)
    if r.returncode != 0:
        raise HarnessError(f"{label} failed (exit {r.returncode})")


# U2: seed_all.py is the only generation path. It runs the raw generators,
# product master history, copack, a dbt staging build, costing and the full dbt
# build; the baseline (tests/fixtures/world_hashes_before_u2.json) was taken from
# the four separate pre-U2 steps plus production-demand-forecast's own copack seeder.
SEED_STEPS = [
    ("seed_all.py", [sys.executable, "generation/seed_all.py"], ROOT),
]
BUILD_STEPS = [("dbt build: all", dbt_cmd("build"), ROOT / "cinderhaven")]


#: Plan U11's three worlds, by the switches seed_all.py takes. The worlds share the harness database: one at a time.
WORLDS = {"final": [], "pre_corruption": ["--skip-r7b"], "pre_injection": ["--skip-r7a", "--skip-r7b"]}


def run_seed(run_seed: int = 0, world: str = "final") -> list:
    """Rebuild the world at `run_seed` (plan U2: seed_all.py reads CINDERHAVEN_RUN_SEED).
    Run seed 0 is today's world, the one the U2 baseline hashes."""
    if not isinstance(run_seed, int) or run_seed < 0:
        raise HarnessError(f"run seed {run_seed!r}: a whole number >= 0")
    if world not in WORLDS:
        raise HarnessError(f"world {world!r}: one of {', '.join(WORLDS)}")
    vals = harness_values()
    guard(vals)
    timings: list = []
    t0 = time.time()
    apply_roles(vals)
    plant_preserved(vals)
    timings.append(("sql/truth_roles.sql", time.time() - t0))
    LEGS.pop(run_seed, None)
    CALENDAR.pop(run_seed, None)
    for label, cmd, cwd in SEED_STEPS:
        said = f"{label} (run seed {run_seed}, {world})"
        try:
            _run(said, cmd + WORLDS[world], vals, cwd, timings, run_seed)
        except GuardTripped as e:
            # disaster 1 cannot be carried out in this world: it is built again with the disaster wholly off, and says so. Run seed 0 stops
            # (ruling 20261225-0100, section 4)
            if e.detail.get("guard") != DISASTER_1 or not run_seed:
                raise
            _run(f"{said}, disaster 1 wholly off", cmd + WORLDS[world], vals, cwd, timings, run_seed, {DISASTER_1_OFF: e.detail["why"]})
    return timings


def world_hashes(vals: dict[str, str]) -> list[tuple[str, int, str]]:
    import psycopg2
    with psycopg2.connect(dsn(vals), connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute((ROOT / "sql" / "world_hashes.sql").read_text())
        rows = cur.fetchall()
    conn.close()
    return rows


def characterize() -> list:
    """U2's characterization: the world seed_all.py builds, then sql/world_hashes.sql
    to output/harness/world-hashes-<platform sha>.json."""
    import json
    import platform
    vals = harness_values()
    timings = run_seed()
    sha = lambda d: subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=d,  # noqa: E731
                                   capture_output=True, text=True).stdout.strip()
    rows = world_hashes(vals)
    out = {"platform": sha(ROOT), "entry_point": "generation/seed_all.py",
           "python": platform.python_version(),
           "tables": {t: {"rows": n, "hash": h} for t, n, h in rows}}
    path = ROOT / "output" / "harness" / f"world-hashes-{out['platform']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"\n{len(rows)} tables hashed -> {path.relative_to(ROOT)}")
    return timings


def apply_roles(vals: dict[str, str]) -> None:
    """Apply sql/truth_roles.sql as the harness instance's administrator (its
    bootstrap superuser): the one administrator connection the plan keeps."""
    import psycopg2
    print("\n== sql/truth_roles.sql", flush=True)
    with psycopg2.connect(dsn(vals), connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute((ROOT / "sql" / "truth_roles.sql").read_text())


#: Stand-ins for what the rebuild must leave alone (plan U12; sql/preserved_hashes.sql): EDI's three schemas and
#: production-demand-forecast's four snapshot tables. Every seed starts with them, so every world built here is a
#: rebuild that had something to lose; tests/acceptance/test_preserved_schemas.py checks it lost nothing.
PRESERVED = {"edi_raw": ("x12_850",), "edi_staging": ("stg_850",), "edi_marts": ("fct_match",),
             "production_demand_forecast": ("forecast_snapshot", "forecast_week_snapshot", "doom_loop_snapshot",
                                            "snapshot_meta")}
PRESERVED_ROWS = "(1, 'a|b', DATE '2024-02-29', 1.50), (2, NULL, NULL, NULL), (2, NULL, NULL, NULL), (3, 'É z', NULL, 0)"


def plant_preserved(vals: dict[str, str]) -> None:
    import psycopg2
    with psycopg2.connect(dsn(vals), connect_timeout=5) as conn, conn.cursor() as cur:
        for schema, tables in PRESERVED.items():
            cur.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE; CREATE SCHEMA {schema}")
            for t in tables:
                cur.execute(f"CREATE TABLE {schema}.{t} (k int, v text, d date, n numeric(9,2)); "
                            f"INSERT INTO {schema}.{t} VALUES {PRESERVED_ROWS}")
        cur.execute("CREATE VIEW edi_staging.v_850 AS SELECT * FROM edi_raw.x12_850")
    conn.close()


def run_build() -> list:
    vals = harness_values()
    guard(vals)
    timings: list = []
    for label, cmd, cwd in BUILD_STEPS:
        _run(label, cmd, vals, cwd, timings)
    return timings


def run_models(run_seed: int) -> None:
    """Every dbt model, no test: the models a failed test made `dbt build` skip, so a refused seed can be measured."""
    vals = harness_values()
    guard(vals)
    _run(f"dbt run: all (run seed {run_seed})", dbt_cmd("run"), vals, ROOT / "cinderhaven", [], run_seed)


def _report(timings: list) -> None:
    print("\n== timings")
    for label, secs in timings:
        print(f"  {label:34s} {secs:8.1f}s")
    print(f"  {'TOTAL':34s} {sum(s for _, s in timings):8.1f}s")


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "help"
    try:
        if cmd == "seed":
            _report(run_seed(world=argv[1] if argv[1:] else "final"))
        elif cmd == "build":
            _report(run_build())
        elif cmd == "rebuild":
            _report(run_seed())
        elif cmd == "characterize":
            _report(characterize())
        elif cmd == "test":
            return subprocess.run([sys.executable, "-m", "pytest", "-m", "not db and not pages", "tests"], cwd=ROOT).returncode
        elif cmd == "test-db":
            vals = harness_values()
            guard(vals)
            return subprocess.run([sys.executable, "-m", "pytest", "-m", "db", "tests"], cwd=ROOT,
                                  env=child_env(vals)).returncode
        else:
            print(__doc__)
            return 2
    except HarnessError as e:
        print(f"harness: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    if {"seed", "build", "rebuild", "characterize", "test-db"} & set(sys.argv):
        pc_guard.require("a world build or a database test")
    sys.exit(main(sys.argv[1:]))
