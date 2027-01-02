"""Plan U12's production rebuild, rehearsed on the harness instance: never production.

    python tests/local_db.py start --lanes 2   # the rehearsal rebuilds lane 2's cinderhaven, never lane 1's
    python tests/rehearse_u12.py               # about 10 minutes: one seed-0 build
    python tests/rehearse_u12.py --manifest output/harness/manifest.json   # one tests/offhost_manifest.py wrote on lane 1
    python tests/rehearse_u12.py --keep        # leave lane 2's database for inspection
    python tests/rehearse_u12.py --relock-only # the relock steps alone, on a kept database

It builds a stand-in for production as the records describe it (the pre-regen raw, costing and copack DDL,
populated; consumer schemas beside them; a consumer object that depends on raw), makes the projects' logins and then the
platform's own with scripts/create_consumer_logins.py and create_platform_logins.py's survey and apply, then runs deploy-costing.yml's steps in order, each
as the login U12 gives it, and reports every step that would have failed:

  a   the projects' logins (the checklist's steps 2 and 3, the two scripts themselves, on a stand-in for the PC's folders); the platform's logins and the copack/voidfinder hand-over (step 4)
  0a  the guard's inputs: raw_schema.sql at RAW_REFERENCE_COMMIT, today's raw_schema.sql and dbt's manifest
  0b  sql/drop_guard.sql with force_recreate, LEFTOVER as committed (empty)
  1   sql/world_hashes.sql, the dated record, as cinderhaven_ci_reader
  2   generation/seed_all.py as cinderhaven_rebuild, not the superuser
  2x  what the rebuild left of the consumer schemas: every relation, and the object that read raw; and the preserved
      tables' hashes before and after, as cinderhaven_preserve_hash
  3   the post-rebuild hashes against the off-host manifest: --manifest's, and whether the committed one is there. This
      database sorts text as US English does, as production does, not by code point as lane 1's
  5   the owner's backup command on the rebuilt world, its file restored into a throwaway database, every table counted
  4   tests/test_costing_integrity.sql, as cinderhaven_ci_reader
  D   Dagster's daily build on the rebuilt world, before and after create_platform_logins.py --retire's changes
  P   every project login, made before the rebuild, still reads what it read: after step 2, and after step D
  R   the RAW_REFERENCE_COMMIT move: the guard on the rebuilt world at the old reference, then at the
      commit of today's raw_schema.sql
  L   the relock: scripts/verify_canonical.py on the rebuilt world, and the three canon scripts, each as its own login
  T   the retired-token list: each moving key's printed forms against every live value

What it reads of the canon it reports by key name and count, never by value: the repository is public. Truth is
never read: the guard reads it through public.truth_populated(), a boolean.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import shutil
import tempfile
import time
from decimal import Decimal
from pathlib import Path

import psycopg2
import yaml
from psycopg2 import sql

import harness
import local_db
import offhost_manifest
import project_folders

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backup_production  # noqa: E402
import check_consumer_credentials as ccc  # noqa: E402
import create_consumer_logins as ccl  # noqa: E402
import create_platform_logins as cpl  # noqa: E402
from script_login import SCRIPT_LOGINS  # noqa: E402

DB = "cinderhaven"  # dbt's sources name the database; the rehearsal runs in one of that name, on its own instance
LANE_PORT = os.environ.get("HARNESS_PG_PORT_2") or "55434"  # the harness's second instance (`python tests/local_db.py start --lanes 2`), never lane 1's world
GEN_LOGIN, READ_LOGIN = cpl.REBUILD, cpl.CI_READER
DAGSTER = "cinderhaven_dagster"
# The consumer schemas' owners. The EDI tool's login is made here by create_consumer_logins.py; the forecast's exists, as in
# production.
OWNERS = {"edi_raw": "edi_reconciliation_tool", "edi_staging": "edi_reconciliation_tool",
          "edi_marts": "edi_reconciliation_tool", "production_demand_forecast": "cinderhaven_demand_forecast"}
#: The logins that read this database: step 2 makes the first group and moves the .env of the second.
READERS = (*ccl.CONSUMERS, *ccl.MOVES)
PROJECTS = tuple(c.login for c in READERS)
MADE = {c.login for c in ccl.CONSUMERS}
ROLES = (*cpl.LOGINS, cpl.CI_READER, DAGSTER, *sorted({*OWNERS.values(), *PROJECTS, *ccl.DONE.values()}))
FOLDERS = Path(tempfile.gettempdir()) / "u12_project_folders"  # kept between the dry run's steps; made-up values
#: Production sorts text as glibc's en_US.utf8 (read 2026-12-23, run 51465723275). Windows has no such locale, so here it is
#: ICU's US English; the dry run on GitHub names production's own.
LOCALE = os.environ.get("STAND_IN_LOCALE") or "LOCALE_PROVIDER icu ICU_LOCALE 'en-US'"
REFERENCE = "934785e"  # deploy-costing.yml's RAW_REFERENCE_COMMIT
COPACK_FIVE = ("co_packers", "production_lines", "sku_production_config", "production_schedule", "sku_inventory")
# What production holds outside the platform's DDL, per the records (spec DECISIONS 2026-11-17 catalog read,
# platform DECISIONS 2026-11-30 read, fleet-ops 2026-12-18). Empty stand-ins: the rebuild must leave each alone.
CONSUMER_SCHEMAS = {
    "edi_raw": ["x12_850"], "edi_staging": [], "edi_marts": ["fct_match"],
    "production_demand_forecast": ["forecast_snapshot", "forecast_week_snapshot", "snapshot_meta_t", "acc_t"],
    "dimension_weight_integrity": ["netsuite_items", "fct_dimension_cost"],
    "retail_velocity_decision_tool": ["stg_category_benchmarks"],
}

results: list[tuple[str, bool, str]] = []


def note(step: str, ok: bool, detail: str) -> None:
    results.append((step, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {step}: {detail}", flush=True)


def conn_for(vals: dict, user: str | None = None, password: str | None = None):
    v = dict(vals, HARNESS_PG_DB=DB)
    if user:
        v = dict(v, HARNESS_PG_USER=user, HARNESS_PG_PASSWORD=password)
    return psycopg2.connect(harness.dsn(v), connect_timeout=10)


def psql_file(vals: dict, sql_text: str, user=None, password=None) -> list[tuple]:
    with conn_for(vals, user, password) as c, c.cursor() as cur:
        cur.execute(sql_text)
        rows = cur.fetchall() if cur.description else []
    c.close()
    return rows


def git_show(commit: str, path: str) -> str:
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, text=True,
                          check=True, encoding="utf-8").stdout


# ── the stand-in ────────────────────────────────────────────────────

def build_stand_in(vals: dict, gen_pw: str) -> None:
    admin = psycopg2.connect(harness.dsn(vals), connect_timeout=10)
    admin.autocommit = True
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {DB} TEMPLATE template0 {LOCALE}")
        for role in ROLES:
            c.execute(f"DROP ROLE IF EXISTS {role}")
    admin.close()
    with conn_for(vals) as c, c.cursor() as cur:
        cur.execute((ROOT / "sql" / "truth_roles.sql").read_text(encoding="utf-8"))
        cur.execute(git_show(REFERENCE, "sql/raw_schema.sql"))
        cur.execute(git_show(REFERENCE, "sql/costing_schema.sql"))
        cur.execute((ROOT / "sql" / "copack_schema.sql").read_text(encoding="utf-8"))  # PDF's, pre-U2: same five
        cur.execute("CREATE SCHEMA IF NOT EXISTS voidfinder; CREATE TABLE IF NOT EXISTS voidfinder.store_addresses "
                    "(store_id text PRIMARY KEY, street text NOT NULL, city text NOT NULL, state text NOT NULL, zip text NOT NULL)")
        cur.execute((ROOT / "sql" / "truth_roles.sql").read_text(encoding="utf-8"))   # grants on what now exists
        populated = 0
        cur.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'raw' AND c.relkind = 'r' ORDER BY 1")
        for (t,) in cur.fetchall():
            cur.execute("SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute "
                        "WHERE attrelid = %s::regclass AND attnum > 0 AND NOT attisdropped AND attnotnull "
                        "AND NOT atthasdef", (f'raw."{t}"',))
            req = cur.fetchall()
            sample = {"date": "'2023-01-02'", "boolean": "true"}
            cols = ", ".join(f'"{c}"' for c, _ in req)
            vals_ = ", ".join(sample.get(ty, "'2023-01-02 00:00'" if ty.startswith("timestamp") else
                                         "'x'" if ("char" in ty or ty == "text") else "1") + f"::{ty}"
                              for _, ty in req)
            cur.execute("SAVEPOINT p")
            try:
                cur.execute(f'INSERT INTO raw."{t}" ({cols}) VALUES ({vals_})' if req
                            else f'INSERT INTO raw."{t}" DEFAULT VALUES')
                populated += 1
            except psycopg2.Error:
                cur.execute("ROLLBACK TO SAVEPOINT p")
        for schema, tables in CONSUMER_SCHEMAS.items():
            cur.execute(f'CREATE SCHEMA "{schema}"')
            for t in tables:
                cur.execute(f'CREATE TABLE "{schema}"."{t}" (id int)')
                cur.execute(f'INSERT INTO "{schema}"."{t}" VALUES (1)')
        # A consumer object that reads a platform table: the case a DROP ... CASCADE would remove without a word.
        cur.execute("CREATE VIEW edi_staging.stg_platform_orders AS SELECT * FROM raw.retailer_orders")
        for repo, login in ccl.DONE.items():
            cur.execute(f"CREATE ROLE {login} LOGIN PASSWORD %s" + ("" if repo in ccc.OWN_DATABASE else " IN ROLE cinderhaven_reader"),
                        (gen_pw,))
        for schema, owner in OWNERS.items():
            if owner in MADE:
                continue  # the superuser's until make_project_logins, as in production today
            cur.execute(f'ALTER SCHEMA "{schema}" OWNER TO {owner}')
            for t in CONSUMER_SCHEMAS[schema]:
                cur.execute(f'ALTER TABLE "{schema}"."{t}" OWNER TO {owner}')
        cur.execute(f"CREATE ROLE {READ_LOGIN} LOGIN PASSWORD %s IN ROLE cinderhaven_reader", (gen_pw,))
        cur.execute(f"CREATE ROLE {DAGSTER} LOGIN PASSWORD %s IN ROLE cinderhaven_dbt", (gen_pw,))
    c.close()
    print(f"  stand-in: raw/costing at {REFERENCE} ({populated} raw tables populated), copack's five, "
          f"{len(CONSUMER_SCHEMAS)} consumer schemas, one consumer view on raw", flush=True)


def step(script: str, vals: dict, *args: str, typed: str = "") -> subprocess.CompletedProcess:
    """One of the owner's two login scripts, run as its .ps1 runs it: the proxy's port, the administrator's .env, a typed word."""
    env = harness.child_env(vals)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--port", vals["HARNESS_PG_PORT"], "--env-file",
                           str(FOLDERS / "platform.env"), "--read-map", str(FOLDERS / "read_map.md"), *args],
                          cwd=ROOT, env=env, input=typed, capture_output=True, text=True, encoding="utf-8", errors="replace")


def verdicts(out: str) -> tuple[set[str], set[str]]:
    """The projects a login script printed PASS and FAIL for."""
    seen = re.findall(r"^  (PASS|FAIL)  ([\w-]+)", out, re.MULTILINE)
    return tuple({name for word, name in seen if word == w} for w in ("PASS", "FAIL"))


def make_project_logins(vals: dict, own: str) -> None:
    """The checklist's steps 2 and 3, by the scripts themselves, in the owner's order of 2026-12-24: a step 2 that leaves
    projects out, a step 3 that names them, step 2 again, step 3 again. Until that day this step was a copy of step 2 with
    its .env check replaced by nothing, and nine projects it had never looked at failed in production."""
    shutil.rmtree(FOLDERS, ignore_errors=True)
    admin, pw = vals["HARNESS_PG_USER"], vals["HARNESS_PG_PASSWORD"]
    # The folders name the administrator as production does; the harness's own has a name of its own.
    fly = "|".join(project_folders.build(FOLDERS, ccl, "postgres", pw, DB, own))
    (FOLDERS / "platform.env").write_text(f"POSTGRES_USER={admin}\nPOSTGRES_PASSWORD={pw}\nPOSTGRES_DB={DB}\n")
    everyone = {c.repo for c in ccl.CONSUMERS} | set(ccl.DONE)
    (FOLDERS / "read_map.md").write_text("### A\n\n" + "".join(f"**`{n}`** A.\n" for n in sorted(everyone)) + "\n### B\n\n### C\n")
    step2 = ("create_consumer_logins.py", vals, "--projects", str(FOLDERS), "--flyctl", fly, "--backup-dir", str(FOLDERS))
    step3 = ("check_consumer_credentials.py", vals, "--fleet-root", str(FOLDERS))
    waiting = {r for group in project_folders.NINE.values() for r in group}
    # dimension-weight-integrity had its login all along: step 3 did not know its setting names.
    late = waiting - set(project_folders.NINE["setting names of its own"])
    first = [a for c in ccl.CONSUMERS if c.repo not in waiting for a in ("--only", c.repo)]

    runs = [step(*step2, *first, typed="CREATE\n"), step(*step3)]
    good, bad = verdicts(runs[1].stdout)
    note("a  step 3 names every project step 2 left out", runs[0].returncode == 0 and bad == late,
         f"step 2 made {len(verdicts(runs[0].stdout)[0])}; step 3: {len(bad)} fail, {'the right ones' if bad == late else sorted(bad ^ late)}")
    stopped = step(*step2, typed="\n")
    note("a  step 2 changes nothing without the typed word", "Not confirmed: nothing changed" in stopped.stdout
         and verdicts(step(*step3).stdout)[1] == late, "Enter alone, then step 3 as before")
    runs += [step(*step2, typed="CREATE\n"), step(*step3)]
    done, failed = verdicts(runs[2].stdout)
    note("a  step 2 again: the projects left out", runs[2].returncode == 0 and done == late and not failed,
         f"exit {runs[2].returncode}, {len(done)} pass, {len(failed)} fail" + ("" if done == late else f"; {sorted(done ^ late)}"))
    good, bad = verdicts(runs[3].stdout)
    note("a  step 3 again: every project on its own login", runs[3].returncode == 0 and good == everyone | {"cinderhaven_validator"},
         f"{len(good)} pass, {len(bad)} fail" + (f": {sorted(bad)}" if bad else ""))
    again = step(*step2)
    note("a  step 2 a third time changes nothing", again.returncode == 0 and "Nothing to create or move" in again.stdout, "nothing to do")
    said = "".join(r.stdout + r.stderr for r in (*runs, stopped, again))
    held = {pw, own, *project_passwords().values()}
    note("a  no password printed by either script", not any(p in said for p in held if p), f"{len(held)} looked for")
    for r in runs:
        if r.returncode and (r is not runs[1]):
            print(*[ln for ln in (r.stdout + r.stderr).splitlines() if not any(p in ln for p in held if p)][-25:], sep="\n")


def project_passwords() -> dict[str, str]:
    """Each project login's password, from the stand-in .env the login script wrote."""
    out = {}
    for c in READERS:
        _, password = ccl.creds_from_env(ccl.replace(c, env_file=FOLDERS / c.env_file.relative_to(ccl.PROJECTS)))
        out[c.login] = password or ""
    return out


def project_access(vals: dict) -> dict[str, dict]:
    """What each project login can do now, logged in as itself. Names only, never a row.

    `WHERE false` reads nothing, but the server still checks the login's right to the relation, and for a view its owner's
    right to what is under it."""
    out, passwords = {}, project_passwords()
    for project in READERS:
        try:
            conn = conn_for(vals, project.login, passwords[project.login])
        except psycopg2.OperationalError:
            out[project.login] = {"in": False, "reads": [], "refused": [], "owns": [], "over": []}
            continue
        reads, refused, owns, over = [], [], [], []
        with conn.cursor() as cur:
            # Before the rebuild there is no truth schema, as in production today.
            cur.execute("SELECT rolsuper, CASE WHEN EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'truth') "
                        "THEN has_schema_privilege('truth', 'USAGE') ELSE false END FROM pg_roles WHERE rolname = current_user")
            over = [what for what, has in zip(("superuser", "truth"), cur.fetchone()) if has]
            cur.execute("SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                        "WHERE c.relkind IN ('r', 'p', 'v', 'm') AND (n.nspname IN ('raw', 'costing', 'copack', 'voidfinder') "
                        "OR n.nspname ~ '^public_' OR n.nspname = ANY(%s)) ORDER BY 1, 2", (list(project.owns),))
            for schema, name in cur.fetchall():
                cur.execute("SAVEPOINT p")
                try:
                    cur.execute(sql.SQL("SELECT FROM {} WHERE false").format(sql.Identifier(schema, name)))
                    reads.append(f"{schema}.{name}")
                except psycopg2.errors.InsufficientPrivilege:
                    refused.append(f"{schema}.{name}")
                    cur.execute("ROLLBACK TO SAVEPOINT p")
            for schema in project.owns:
                cur.execute("SAVEPOINT p")
                try:
                    cur.execute(sql.SQL("CREATE TABLE {} (x int)").format(sql.Identifier(schema, "u12_probe")))
                    owns.append(schema)
                except psycopg2.errors.InsufficientPrivilege:
                    cur.execute("ROLLBACK TO SAVEPOINT p")
        conn.rollback()  # the probe tables never land
        conn.close()
        out[project.login] = {"in": True, "reads": reads, "refused": refused, "owns": owns, "over": over}
    return out


#: What a project reads and the rebuild drops and makes again. copack and voidfinder hold tables of others too.
REBUILT = ("raw.", "costing.", "public_")


def access_lost(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    """Why a project would notice the rebuild; empty when none would."""
    out = []
    for login, was in before.items():
        now = after[login]
        if not now["in"]:
            out.append(f"{login} cannot log in")
            continue
        out += [f"{login} is refused {t}" for t in now["refused"] if t in was["reads"] or t.startswith(REBUILT)]
        out += [f"{login} finds {t} gone" for t in was["reads"] if t not in now["reads"] and t not in now["refused"]]
        out += [f"{login} no longer writes {s}" for s in was["owns"] if s not in now["owns"]]
        out += [f"{login} has {what}" for what in now["over"]]
        out += [f"{login} finds nothing in {s}" for s in REBUILT if not any(t.startswith(s) for t in now["reads"])]
    return out


def note_access(step: str, before: dict[str, dict], after: dict[str, dict]) -> None:
    lost = access_lost(before, after)
    counts = sorted({len(a["reads"]) for a in after.values()})
    note(step, not lost, "; ".join(lost[:6]) + (f"; {len(lost)} in all" if len(lost) > 6 else "") if lost else
         f"{len(after)} logins, the same passwords, {counts[0]} to {counts[-1]} relations read each, none gone or refused that "
         f"was read before or that the rebuild made; {', '.join(s for a in after.values() for s in a['owns'])} still written by their owner")


def make_logins(vals: dict, gen_pw: str) -> None:
    """create_platform_logins.py's own survey and apply; its prompt, backup, secrets and .env are its tests' matter."""
    with tempfile.TemporaryDirectory() as tmp:
        env_file = Path(tmp) / ".env"
        env_file.write_text("")
        with conn_for(vals) as c:
            s = cpl.survey(c, env_file)
            assert not s["problems"], s["problems"]
            with c.cursor() as cur:
                cpl.apply(cur, s, dict.fromkeys(cpl.LOGINS, gen_pw), DB)
        c.close()
    checks = {login: cpl.verify(vals["HARNESS_PG_HOST"], int(vals["HARNESS_PG_PORT"]), DB, login, gen_pw)
              for login in (cpl.REBUILD, cpl.PRESERVE)}
    note("a  create_platform_logins.py: logins and hand-over", all(ok for ok, _ in checks.values()),
         f"{len(cpl.LOGINS)} logins, {len(s['handover'])} ownership changes; "
         + "; ".join(f"{k}: {d}" for k, (_, d) in checks.items()))


def preserved(vals: dict, pw: str) -> dict[str, tuple]:
    """sql/preserved_hashes.sql, read as cinderhaven_preserve_hash."""
    rows = psql_file(vals, (ROOT / "sql" / "preserved_hashes.sql").read_text(encoding="utf-8"), cpl.PRESERVE, pw)
    return {t: (n, h) for t, n, h in rows}


def table_counts(vals: dict, db: str) -> dict[str, int]:
    """Every user table's row count, in every schema. Compared, never printed: truth is among them."""
    conn = psycopg2.connect(harness.dsn(dict(vals, HARNESS_PG_DB=db)), connect_timeout=10)
    with conn.cursor() as cur:
        cur.execute("SELECT format('%I.%I', n.nspname, c.relname) FROM pg_class c JOIN pg_namespace n "
                    "ON n.oid = c.relnamespace WHERE c.relkind IN ('r', 'p') AND n.nspname !~ '^pg_' "
                    "AND n.nspname <> 'information_schema'")
        out = {}
        for (t,) in cur.fetchall():
            cur.execute(f"SELECT count(*) FROM {t}")
            out[t] = cur.fetchone()[0]
    conn.close()
    return out


def backup_and_restore(vals: dict) -> None:
    """scripts/backup_production.py as the owner's wrapper runs it, then its file into an empty database."""
    copy = "u12_rehearsal_restore"
    with tempfile.TemporaryDirectory() as tmp:
        # The harness's login, handed over in memory; reading it from a .env is tests/test_backup_production.py's.
        backup_production.admin_creds = lambda _: {"user": vals["HARNESS_PG_USER"], "password": vals["HARNESS_PG_PASSWORD"],
                                                   "db": DB}
        t = time.time()
        code = backup_production.main(["--port", vals["HARNESS_PG_PORT"], "--backup-dir", tmp])
        dumps = list(Path(tmp).glob("backup-prod-*.dump"))
        note("5  backup_production.py", code == 0 and len(dumps) == 1, f"exit {code} in {time.time() - t:.0f}s")
        if code or not dumps:
            return
        admin = psycopg2.connect(harness.dsn(vals), connect_timeout=10)
        admin.autocommit = True
        with admin.cursor() as c:
            c.execute(f"DROP DATABASE IF EXISTS {copy} WITH (FORCE)")
            c.execute(f"CREATE DATABASE {copy} TEMPLATE template0 LOCALE_PROVIDER icu ICU_LOCALE 'en-US'")
        cmd, env = local_db.client("pg_restore", vals, "-w", "-d", copy, "-j", "3", "--exit-on-error", str(dumps[0]))
        t = time.time()
        r = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        was, now = table_counts(vals, DB), table_counts(vals, copy)
        bad = sorted(k for k in was.keys() | now.keys() if was.get(k) != now.get(k))
        note("5  its file restored into a throwaway database", r.returncode == 0 and bool(was) and not bad,
             f"pg_restore exit {r.returncode} in {time.time() - t:.0f}s; {len(was)} tables, {len(was) - len(bad)} with equal "
             "row counts" + (f"; differ: {', '.join(bad[:6])}" if bad else "")
             + (f"; {r.stderr.strip().splitlines()[-1][:160]}" if r.returncode and r.stderr.strip() else ""))
        with admin.cursor() as c:
            c.execute(f"DROP DATABASE {copy} WITH (FORCE)")
        admin.close()


def dagster_build(vals: dict, pw: str) -> tuple[bool, str]:
    """One view, and all that is built on it, rebuilt as Dagster's login. Replacing a view drops the views on it, so a build of
    the one alone would leave them missing; the daily build remakes every model."""
    env = harness.child_env(dict(vals, HARNESS_PG_DB=DB, HARNESS_PG_USER=DAGSTER, HARNESS_PG_PASSWORD=pw))
    r = subprocess.run(harness.dbt_cmd("run", "--select", "stg_retailers+"), cwd=ROOT / "cinderhaven",
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    errs = sorted(set(re.findall(r"must be owner of \w+ \w+|permission denied for \w+ \w+", r.stdout)))
    return r.returncode == 0, "stg_retailers and every model on it replaced" if r.returncode == 0 else "; ".join(errs) or "failed"


# ── step 0: the guard ───────────────────────────────────────────────

def guard_inputs(vals: dict, reference: str) -> tuple[str, str]:
    """(expected, raw_reference JSON), as Step 0a makes them, on a scratch database of the harness instance."""
    scratch = "u12_rehearsal_scratch"
    admin = psycopg2.connect(harness.dsn(vals), connect_timeout=10)
    admin.autocommit = True
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {scratch} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {scratch}")
    cols = ("SELECT coalesce(json_object_agg(relname, cols), '{}') FROM (SELECT c.relname, "
            "json_agg(a.attname ORDER BY a.attnum) AS cols FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped "
            "WHERE n.nspname = 'raw' AND c.relkind = 'r' GROUP BY c.relname) t")
    with psycopg2.connect(harness.dsn(dict(vals, HARNESS_PG_DB=scratch))) as s, s.cursor() as cur:
        cur.execute(git_show(reference, "sql/raw_schema.sql"))
        cur.execute(cols)
        ref = json.dumps(cur.fetchone()[0])
        cur.execute("DROP SCHEMA raw CASCADE")
        cur.execute((ROOT / "sql" / "raw_schema.sql").read_text(encoding="utf-8"))
        cur.execute("SELECT string_agg('raw.' || relname, ',') FROM pg_class c JOIN pg_namespace n "
                    "ON n.oid = c.relnamespace WHERE n.nspname = 'raw' AND c.relkind = 'r'")
        raw = cur.fetchone()[0]
    s.close()
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {scratch} WITH (FORCE)")
    admin.close()
    return f"{raw},{dbt_expected(vals)}", ref


_DBT_EXPECTED: list[str] = []


def dbt_expected(vals: dict) -> str:
    if not _DBT_EXPECTED:
        env = harness.child_env(dict(vals, HARNESS_PG_DB=DB))
        subprocess.run(harness.dbt_cmd("parse", "-q"), cwd=ROOT / "cinderhaven", env=env, check=True,
                       capture_output=True)
        nodes = json.loads((ROOT / "cinderhaven" / "target" / "manifest.json").read_text(encoding="utf-8"))["nodes"]
        _DBT_EXPECTED.append(",".join(sorted(f"{n['schema']}.{n.get('alias') or n['name']}" for n in nodes.values()
                                             if n["resource_type"] in ("model", "seed", "snapshot")
                                             and n["config"].get("materialized") != "ephemeral")))
    return _DBT_EXPECTED[0]


def run_guard(vals: dict, expected: str, ref: str, force: bool, leftover: str = "",
              user=None, password=None) -> list[str]:
    with conn_for(vals, user, password) as c, c.cursor() as cur:
        for k, v in (("force_recreate", "true" if force else "false"), ("expected", expected),
                     ("raw_reference", ref), ("leftover", leftover)):
            cur.execute("SELECT set_config(%s, %s, false)", (f"drop_guard.{k}", v))
        cur.execute((ROOT / "sql" / "drop_guard.sql").read_text(encoding="utf-8"))
        rows = [r[0] for r in cur.fetchall()]
    c.close()
    return rows


def summarize(refusals: list[str]) -> str:
    kinds: dict[str, int] = {}
    for r in refusals:
        k = r.split(":")[0]
        kinds[k] = kinds.get(k, 0) + 1
    return ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) or "no refusals"


# ── the relock ──────────────────────────────────────────────────────

def forms(value) -> set[str]:
    """The printed forms the plan lists for a retired figure (U12 step 4, Supersedes)."""
    d = Decimal(str(value))
    out = {str(value)}
    if d == d.to_integral_value():
        n = int(d)
        out |= {str(n), f"{n:,}", f"{n:_}"}
    else:
        out |= {f"{d:,}", f"{d:f}".replace(".", ".", 1)}
        out.add(f"{int(d.to_integral_value()):,}")
    if abs(d) >= 1_000_000:
        out.add(f"${d / 1_000_000:.1f}M")
    return {f for f in out if len(f.strip("$-0.,_")) >= 3}


def flatten(node, prefix=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from flatten(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        yield prefix, node


def relock(vals: dict, pw: str | None = None) -> None:
    env = dict(harness.child_env(dict(vals, HARNESS_PG_DB=DB)))
    r = subprocess.run([sys.executable, "scripts/verify_canonical.py"], cwd=ROOT, env=env, capture_output=True,
                       text=True, encoding="utf-8")
    text = r.stdout + r.stderr
    scratch = Path(tempfile.gettempdir()) / "u12_rehearsal_verify.txt"
    scratch.write_text(text, encoding="utf-8")  # values stay on this PC, outside the repository
    yml = yaml.safe_load((ROOT / "reference" / "canonical_values.yml").read_text(encoding="utf-8"))
    keys = {k for k, _ in flatten({k: v for k, v in yml.items() if k not in ("meta", "supersedes", "history",
                                                                              "producers")})}
    # verify_canonical.py's own FAIL lines: "<key>: documented X, live Y" or "..., <repo> gives Y"; "no producer"
    moving = sorted({m for m in re.findall(r"(?m)^\s*FAIL ([\w.]+): documented .*?(?:, live |gives )", text)})
    missing = sorted({m for m in re.findall(r"(?m)^\s*FAIL ([\w.]+): documented .*no producer", text)})
    # it emits the two vendored artifacts from the yml on every run; the rehearsal leaves the tree as it found it
    subprocess.run(["git", "checkout", "--", "reference/canonical_values.json", "reference/supersedes.txt"], cwd=ROOT)
    note("L  verify_canonical.py on the rebuilt world", r.returncode == 0,
         f"exit {r.returncode}; {len(keys)} documented figures; {len(moving)} named as differing, {len(missing)} "
         f"named as not produced (full output kept on this PC at {scratch})")
    # The rehearsal database's DATABASE_URL, always: unset, the script would use its .env key and localhost:5432, which
    # can be a tunnel to production. stdin closed, so nothing can wait at a prompt.
    for script, (login, _) in SCRIPT_LOGINS.items():
        own = dict(vals, HARNESS_PG_DB=DB, **({"HARNESS_PG_USER": login, "HARNESS_PG_PASSWORD": pw} if pw else {}))
        r2 = subprocess.run([sys.executable, f"scripts/{script}.py"], cwd=ROOT, env=harness.child_env(own),
                            capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=600)
        shown = [ln.strip() for ln in (r2.stdout + r2.stderr).splitlines() if ln.strip()]
        drift = [ln.split()[1].rstrip(":") for ln in shown if ln.startswith("XX ")]
        note(f"L  {script}.py as {login if pw else 'the superuser'}", r2.returncode == 0, f"exit {r2.returncode}"
             + (f"; {len(drift)} drift: {', '.join(drift)}" if drift else
                f"; last: {shown[-1][:160]}" if r2.returncode and shown else ""))
    # T: the owner's rule (2026-12-22, (a)): ban every printed form of a retired figure but the ones a staying figure
    # still prints. It fails where that leaves an exact old number unbanned; withheld short forms are named for a read.
    live = {k: v for k, v in flatten({k: v for k, v in yml.items() if k not in ("meta", "supersedes", "history",
                                                                                "producers")})}
    retiring = {k: live[k] for k in moving if k in live}
    staying = {k: v for k, v in live.items() if k not in retiring}
    live_forms = {f for v in staying.values() for f in forms(v)}
    withheld = {k: sorted(forms(v) & live_forms) for k, v in retiring.items() if forms(v) & live_forms}
    unbanned = sorted(k for k, v in retiring.items() if str(v) in live_forms)
    sup = (ROOT / "reference" / "supersedes.txt").read_text(encoding="utf-8").split()
    already = sum(1 for k, v in retiring.items() if forms(v) & set(sup))
    note("T  retired-token list", not unbanned,
         f"{len(retiring)} moving keys -> {sum(len(forms(v)) for v in retiring.values())} printed forms; "
         f"{len(unbanned)} exact old numbers a staying figure still prints"
         + (f" ({', '.join(unbanned[:8])})" if unbanned else "") + f"; short forms withheld, pages to read: "
         + ("; ".join(f"{k} {', '.join(f)}" for k, f in withheld.items()) or "none") + f"; {already} already partly in supersedes.txt")


# ── main ────────────────────────────────────────────────────────────

def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--keep", action="store_true")
    p.add_argument("--relock-only", action="store_true", help="the relock steps alone, on a kept u12_rehearsal")
    p.add_argument("--manifest", type=Path, help="an off-host manifest to hold the rebuilt world to")
    args = p.parse_args(argv)
    if args.manifest and not args.manifest.exists():
        print(f"refusing: {args.manifest} does not exist", file=sys.stderr)
        return 2
    vals = dict(harness.harness_values(), HARNESS_PG_PORT=LANE_PORT, HARNESS_PG_DB="postgres")
    if harness.harness_values()["HARNESS_PG_PORT"] == LANE_PORT:
        print("refusing: lane 1 is on the rehearsal's port; its world is not rebuilt here", file=sys.stderr)
        return 2
    harness.guard(vals)
    if args.relock_only:
        relock(vals)
        args.keep = True
        return report(args, vals, time.time())
    gen_pw = os.urandom(16).hex()
    t0 = time.time()
    print("\n== stand-in for production (pre-regen)", flush=True)
    build_stand_in(vals, gen_pw)

    print("\n== The projects' logins, then the platform's own", flush=True)
    make_project_logins(vals, gen_pw)
    make_logins(vals, gen_pw)

    print("\n== Step 0: the drop guard", flush=True)
    expected, ref_old = guard_inputs(vals, REFERENCE)
    # Production holds no such view (read 2026-12-22, run 51228069442). The guard must refuse one; then it goes.
    refusals = run_guard(vals, expected, ref_old, force=True)
    want = ["depends on what the rebuild drops: edi_staging.stg_platform_orders (on raw.retailer_orders)"]
    note("0b drop guard refuses the consumer view that reads raw, and nothing else", refusals == want, summarize(refusals))
    with conn_for(vals) as c, c.cursor() as cur:
        cur.execute("DROP VIEW edi_staging.stg_platform_orders")
    c.close()
    kept = preserved(vals, gen_pw)  # after the planted view is gone: production has none
    projects = project_access(vals)  # the same: read earlier, the planted view reads as lost in the rebuild
    refusals = run_guard(vals, expected, ref_old, force=True)
    note("0b drop guard, force_recreate, LEFTOVER empty", not refusals, summarize(refusals))
    for line in refusals[:12]:
        print(f"        {line}")
    as_gen = run_guard(vals, expected, ref_old, force=True, user=READ_LOGIN, password=gen_pw)
    note("0b the same guard as a reader login (U12's Step 0 login)", as_gen == refusals,
         "same refusals" if as_gen == refusals else f"differs: {summarize(as_gen)}")

    print("\n== Step 1: world hashes before", flush=True)
    try:
        rows = psql_file(vals, (ROOT / "sql" / "world_hashes.sql").read_text(encoding="utf-8"), READ_LOGIN, gen_pw)
        note("1  world_hashes.sql as a reader login", True, f"{len(rows)} tables hashed")
    except psycopg2.Error as e:
        note("1  world_hashes.sql as a reader login", False, str(e).splitlines()[0])

    print("\n== Step 2: seed_all.py as the generator login (several minutes)", flush=True)
    env = harness.child_env(dict(vals, HARNESS_PG_DB=DB, HARNESS_PG_USER=GEN_LOGIN, HARNESS_PG_PASSWORD=gen_pw))
    t2 = time.time()
    r = subprocess.run([sys.executable, "generation/seed_all.py"], cwd=ROOT, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    log = Path(tempfile.gettempdir()) / "u12_rehearsal_seed_all.log"
    log.write_text(r.stdout + r.stderr, encoding="utf-8")
    tail = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()][-3:]
    note("2  seed_all.py as a generator login", r.returncode == 0,
         f"exit {r.returncode} in {time.time() - t2:.0f}s" + ("" if r.returncode == 0 else f"; last: {' | '.join(tail)}")
         + f" (log on this PC: {log})")
    if r.returncode != 0:
        print("\n== Step 2 again, as the instance's superuser, so the later steps can be rehearsed", flush=True)
        t2 = time.time()
        r = subprocess.run([sys.executable, "generation/seed_all.py"], cwd=ROOT,
                           env=harness.child_env(dict(vals, HARNESS_PG_DB=DB)), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        (log.with_name("u12_rehearsal_seed_all_superuser.log")).write_text(r.stdout + r.stderr, encoding="utf-8")
        tail = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()][-3:]
        note("2  seed_all.py as the superuser (the fallback)", r.returncode == 0,
             f"exit {r.returncode} in {time.time() - t2:.0f}s" + ("" if r.returncode == 0 else f"; last: {' | '.join(tail)}"))
        if r.returncode != 0:
            return report(args, vals, t0)

    print("\n== Step 2x: what the rebuild left of the consumers", flush=True)
    rows = psql_file(vals, "SELECT n.nspname, count(c.oid) FROM pg_namespace n LEFT JOIN pg_class c "
                           "ON c.relnamespace = n.oid AND c.relkind IN ('r','v','m') WHERE n.nspname = ANY(%s) "
                           "GROUP BY 1" .replace("%s", "ARRAY[" + ",".join(f"'{s}'" for s in CONSUMER_SCHEMAS) + "]"))
    got = dict(rows)
    want = {s: len(t) for s, t in CONSUMER_SCHEMAS.items()}
    lost = {s: (want[s], got.get(s, 0)) for s in want if got.get(s, 0) != want[s]}
    note("2x consumer schemas intact after the rebuild", not lost,
         "every relation still there" if not lost else
         "; ".join(f"{s}: {w} before, {g} after" for s, (w, g) in lost.items()))

    rebuilt = project_access(vals)
    note_access("P  the projects' logins after the rebuild", projects, rebuilt)

    after = preserved(vals, gen_pw)
    note("2x preserved tables' hashes as cinderhaven_preserve_hash", after == kept,
         f"{len(kept)} relations, {sum(after.get(k) == v for k, v in kept.items())} unchanged"
         + "".join(f"; {k} differs" for k in sorted(kept.keys() | after.keys()) if kept.get(k) != after.get(k)))

    print("\n== Step 3: post-rebuild hashes against the off-host manifest", flush=True)
    rows = psql_file(vals, (ROOT / "sql" / "world_hashes.sql").read_text(encoding="utf-8"), READ_LOGIN, gen_pw)
    if args.manifest:
        bad = offhost_manifest.differences(json.loads(args.manifest.read_text(encoding="utf-8")), rows)
        note("3  the rebuilt world against --manifest", not bad, f"{len(rows)} tables hashed, {len(bad)} differ"
             + (f": {', '.join(bad[:12])}" if bad else ""))
    committed = offhost_manifest.MANIFEST
    stale = (offhost_manifest.problems(json.loads(committed.read_text(encoding="utf-8")), offhost_manifest.world_files())
             if committed.exists() else ["absent: Step 3's python opens it and fails"])
    note("3  reference/offhost_world_manifest.json, committed", not stale, "; ".join(stale) or "present, this commit's")

    print("\n== Step 4: costing integrity", flush=True)
    rows = psql_file(vals, (ROOT / "tests" / "test_costing_integrity.sql").read_text(encoding="utf-8"),
                     READ_LOGIN, gen_pw)
    note("4  test_costing_integrity.sql", not rows, f"{len(rows)} failing checks")

    print("\n== The backup command", flush=True)
    backup_and_restore(vals)

    print("\n== Dagster's daily build", flush=True)
    built, said = dagster_build(vals, gen_pw)
    note("D  Dagster's daily build is refused until --retire", not built and "permission denied for schema" in said, said)
    with conn_for(vals) as c, c.cursor() as cur:
        cpl.hand_back(cur)
    c.close()
    note("D  Dagster's login after --retire's changes", *dagster_build(vals, gen_pw))
    note_access("P  the projects' logins after --retire's changes and a daily build", rebuilt, project_access(vals))

    print("\n== The RAW_REFERENCE_COMMIT move", flush=True)
    refusals = run_guard(vals, expected, ref_old, force=True)
    cols = [x for x in refusals if x.startswith("columns differ")]
    note(f"R  guard refuses the rebuilt world at the old pin {REFERENCE}, for its columns alone",
         bool(cols) and cols == refusals, f"{summarize(refusals)}; the pin moves after the rebuild (docs/runbook-regen.md)")
    new_ref = subprocess.run(["git", "log", "-1", "--format=%h", "--", "sql/raw_schema.sql"], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip()
    _, ref_new = guard_inputs(vals, new_ref)
    refusals = run_guard(vals, expected, ref_new, force=True)
    note(f"R  guard on the rebuilt world, reference {new_ref} (raw_schema.sql's last commit)", not refusals,
         summarize(refusals) + f"; {len(cols)} column refusals at the old pin")

    print("\n== The relock", flush=True)
    relock(vals, gen_pw)
    return report(args, vals, t0)


def report(args, vals: dict, t0: float) -> int:
    fails = [r for r in results if not r[1]]
    print(f"\n== {len(results) - len(fails)} pass, {len(fails)} fail, {time.time() - t0:.0f}s")
    for step, _, detail in fails:
        print(f"  FAIL  {step}: {detail}")
    if not args.keep:
        admin = psycopg2.connect(harness.dsn(vals), connect_timeout=10)
        admin.autocommit = True
        with admin.cursor() as c:
            c.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
            for role in ROLES:
                c.execute(f"DROP ROLE IF EXISTS {role}")
        admin.close()
    return 1 if fails else 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a world build")
    sys.exit(main(sys.argv[1:]))
