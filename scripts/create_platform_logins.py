"""Plan U12, step 1: the platform's own logins, so no workflow and no script here logs in as `postgres`. The owner
runs this through scripts/create_platform_logins.ps1, which opens and closes the Fly proxy; no session runs it against
production (owner queue rulebook, STOP 4). Run scripts/create_consumer_logins.ps1 first: the edi_* schemas must
already belong to edi-reconciliation-tool's login.

Two logins for deploy-costing.yml:
  cinderhaven_rebuild        a member of cinderhaven_generator, for the seed_all.py step alone. Owner, 2026-11-09:
                             "created then, held by the owner, used once"; --retire drops it after the rebuild.
  cinderhaven_preserve_hash  SELECT on the schemas the rebuild must not touch (edi_*, production_demand_forecast)
                             and on nothing else. It is in no group role.
Their passwords go to org Actions secrets only this repository can read. The workflow's read steps (0, 1, 3 and 4)
use cinderhaven_ci_reader, which exists; it is checked here, not created.

Three readers for the owner's scripts, one each, their URLs in this repo's .env (scripts/script_login.py reads them):
  check_canonical_reader, export_revenue_truth_reader, query_canonical_reader

And the hand-over the rebuild needs: the schemas copack and voidfinder, copack's five platform tables and
voidfinder.store_addresses change owner to cinderhaven_generator. Any other relation in copack keeps its owner.

In one run: reads the admin credential from the platform .env, inside this process only; surveys production; backs it
up with pg_dump and checks the file reads back; prints the full plan; asks for CREATE; re-surveys and stops if anything
changed; then in one transaction makes every change, checks each login's reach, sets the Actions secrets and adds the
.env lines, and commits last. Any failure before the commit rolls the database back and restores the .env. Then it logs
in as each new login and prints PASS/FAIL. No password or DSN is printed. It creates; it never rotates.

    --retire   after the rebuild and its checks: hands the dbt relations the rebuild made to cinderhaven_dbt (or
               Dagster's daily build cannot replace them), everything else cinderhaven_rebuild owns to
               cinderhaven_generator, drops the login and deletes its secret. Same backup, plan and typed word (RETIRE).
"""
from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
from dotenv import dotenv_values
from psycopg2 import sql

import prod_guard
from apply_truth_roles import DBT_SCHEMAS, scram_verifier, transfer_dbt_models
from create_consumer_logins import with_login
from create_writer_logins import KIND, gitignored
from rotate_and_place import admin_creds, backup
from script_login import SCRIPT_LOGINS

ROOT = Path(__file__).resolve().parent.parent
ORG, REPO = "lailarallc", "cinderhaven-data-platform"
GENERATOR, READER, DBT = "cinderhaven_generator", "cinderhaven_reader", "cinderhaven_dbt"
REBUILD, PRESERVE, CI_READER = "cinderhaven_rebuild", "cinderhaven_preserve_hash", "cinderhaven_ci_reader"
SECRETS = {REBUILD: "CINDERHAVEN_REBUILD_PASSWORD", PRESERVE: "CINDERHAVEN_PRESERVE_HASH_PASSWORD"}
LOGINS = (REBUILD, PRESERVE, *(login for login, _ in SCRIPT_LOGINS.values()))
PRESERVED = ("edi_raw", "edi_staging", "edi_marts", "production_demand_forecast")
#: What the rebuild drops, refills or re-owns outside raw and costing (sql/copack_schema.sql, seed_void_patterns.py).
HANDOVER = {"copack": ("co_packers", "production_lines", "sku_production_config", "production_schedule",
                       "sku_inventory"),
            "voidfinder": ("store_addresses",)}
RELATIONS = ("SELECT c.relname, c.relkind, pg_get_userbyid(c.relowner) FROM pg_class c JOIN pg_namespace n "
             "ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relkind IN ('r','p','v','m') ORDER BY 1")
#: Every login that can write one of the six tables, but for its owner, who changes (owner, 2026-12-22).
WRITERS = ("SELECT r.rolname, r.rolsuper, string_agg(n.nspname || '.' || c.relname, ', ' ORDER BY 1) FROM pg_roles r "
           "CROSS JOIN pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
           "WHERE r.rolcanlogin AND n.nspname || '.' || c.relname = ANY(%s) AND (r.rolsuper OR (r.oid <> c.relowner "
           "AND (has_any_column_privilege(r.oid, c.oid, 'INSERT,UPDATE') "
           "OR has_table_privilege(r.oid, c.oid, 'DELETE,TRUNCATE')))) GROUP BY 1, 2 ORDER BY 1")
TRUTH = ("SELECT CASE WHEN EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'truth') "
         "THEN has_schema_privilege(%s, 'truth', 'USAGE') ELSE false END")


def survey(conn, env_file: Path) -> dict:
    s = {"problems": [], "exists": [], "handover": [], "stays": [], "superusers": [], "preserved": {}}
    env_keys = dotenv_values(env_file).keys()
    with conn.cursor() as cur:
        for role in (GENERATOR, READER, DBT):
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
            if not cur.fetchone():
                s["problems"].append(f"group role {role} does not exist (apply sql/truth_roles.sql)")
        cur.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s) ORDER BY 1", (list(LOGINS),))
        s["exists"] = [r for (r,) in cur.fetchall()]
        if not s["problems"]:
            cur.execute("SELECT NOT rolsuper AND rolcanlogin AND pg_has_role(rolname, %s, 'MEMBER') FROM pg_roles "
                        "WHERE rolname = %s", (READER, CI_READER))
            row = cur.fetchone()
            if not row or not row[0]:
                s["problems"].append(f"{CI_READER} is not a non-superuser login in {READER}; the workflow's read steps "
                                     "need it (scripts/rotate_and_place.ps1)")
        for schema, tables in HANDOVER.items():
            cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (schema,))
            row = cur.fetchone()
            if row is None:
                continue  # the rebuild creates it, as the generator
            if row[0] != GENERATOR:
                s["handover"].append(("SCHEMA", schema, None, row[0]))
            cur.execute(RELATIONS, (schema,))
            for name, kind, owner in cur.fetchall():
                if name not in tables:
                    s["stays"].append((KIND[kind], schema, name, owner))
                elif owner != GENERATOR:
                    s["handover"].append((KIND[kind], schema, name, owner))
        cur.execute(WRITERS, ([f"{schema}.{t}" for schema, tables in HANDOVER.items() for t in tables],))
        for login, su, tables in cur.fetchall():
            if su:
                s["superusers"].append(login)
            elif login != REBUILD:
                s["problems"].append(f"{login} can write {tables} and would keep that after the hand-over; nothing but "
                                     "the rebuild may (owner, 2026-12-22)")
        for schema in PRESERVED:
            cur.execute("SELECT r.rolname, r.rolsuper FROM pg_namespace n JOIN pg_roles r ON r.oid = n.nspowner "
                        "WHERE n.nspname = %s", (schema,))
            row = cur.fetchone()
            if row is None:
                s["problems"].append(f"schema {schema} does not exist")
            elif row[1]:
                s["problems"].append(f"schema {schema} still belongs to the superuser {row[0]}; its repo's own login "
                                     "must own it first (scripts/create_consumer_logins.ps1)")
            else:
                cur.execute(RELATIONS, (schema,))
                s["preserved"][schema] = (row[0], [n for n, _, _ in cur.fetchall()])
    conn.rollback()
    for login, key in SCRIPT_LOGINS.values():
        if login not in s["exists"] and key in env_keys:
            s["problems"].append(f".env already has {key} but the login {login} does not exist; delete that line first")
    return s


def todo(s: dict) -> list[str]:
    return [login for login in LOGINS if login not in s["exists"]]


def print_plan(s: dict, db: str, env_file: Path) -> None:
    new = todo(s)
    print("\nThe plan, one transaction:")
    for login in new:
        print(f"\n  CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE (SCRAM verifier only)")
        if login == REBUILD:
            print(f"    GRANT {GENERATOR} TO {login}: it owns raw, costing, copack, voidfinder and truth")
        elif login == PRESERVE:
            print(f"    GRANT CONNECT ON DATABASE {db}")
            for schema, (owner, rels) in s["preserved"].items():
                print(f"    GRANT USAGE ON SCHEMA {schema}; SELECT on its {len(rels)} relation(s), and on what "
                      f"{owner} makes there later")
        else:
            print(f"    GRANT {READER} TO {login}")
        if login in SECRETS:
            print(f"    password: Actions secret {SECRETS[login]} of {ORG}, visible to {REPO} only")
        else:
            key = next(k for lo, k in SCRIPT_LOGINS.values() if lo == login)
            print(f"    password: a new line {key} in {env_file}")
    print("\n  Hand-over to cinderhaven_generator:")
    for kind, schema, name, owner in s["handover"]:
        print(f"    ALTER {kind} {schema}{'.' + name if name else ''} OWNER: {owner} -> {GENERATOR}")
    if not s["handover"]:
        print("    nothing: it owns them already")
    for kind, schema, name, owner in s["stays"]:
        print(f"    -- {kind} {schema}.{name}: owner stays {owner} (not a platform table)")
    print(f"    -- who can write those tables afterwards: {REBUILD} until --retire, and the superusers "
          f"{', '.join(s['superusers'])}, whom no grant can stop")
    for login in s["exists"]:
        print(f"\n  Skipped: {login} already exists; this script creates, it does not rotate")


def apply(cur, s: dict, passwords: dict[str, str], db: str) -> None:
    """Every change, uncommitted; raises if a login would reach what it must not, or miss what it must read."""
    cur.execute("SET LOCAL lock_timeout = '15s'")
    ident = sql.Identifier
    for kind, schema, name, _ in s["handover"]:
        cur.execute(sql.SQL("ALTER {} {} OWNER TO {}").format(
            sql.SQL(kind), ident(schema, name) if name else ident(schema), ident(GENERATOR)))
    for login, password in passwords.items():
        cur.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(
            ident(login), sql.Literal(scram_verifier(password))))
        if login != PRESERVE:
            cur.execute(sql.SQL("GRANT {} TO {}").format(ident(GENERATOR if login == REBUILD else READER), ident(login)))
            continue
        cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(ident(db), ident(login)))
        for schema, (owner, _) in s["preserved"].items():
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(ident(schema), ident(login)))
            cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(ident(schema), ident(login)))
            # A dbt build replaces its tables, and a new table carries no old grant.
            cur.execute(sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} GRANT SELECT ON TABLES TO {}").format(
                ident(owner), ident(schema), ident(login)))
    for login in passwords:
        if login == REBUILD:
            continue  # the generator writes truth: that is the role's purpose
        cur.execute(TRUTH, (login,))
        if cur.fetchone()[0]:
            raise RuntimeError(f"{login} would hold USAGE on truth")
        if login == PRESERVE:
            cur.execute("SELECT has_schema_privilege(%s, 'raw', 'USAGE')", (login,))
            if cur.fetchone()[0]:
                raise RuntimeError(f"{login} would read raw; it reads the preserved schemas and nothing else")


def set_secret(gh: list[str], name: str, value: str) -> None:
    r = subprocess.run([*gh, "secret", "set", name, "--org", ORG, "--visibility", "selected", "--repos", REPO],
                       input=value, text=True, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh could not set the org secret {name}")


def verify(host: str, port: int, db: str, login: str, password: str) -> tuple[bool, str]:
    try:
        conn = psycopg2.connect(host=host, port=port, dbname=db, user=login, password=password, connect_timeout=10)
    except psycopg2.OperationalError as e:
        return False, f"could not log in ({str(e).splitlines()[-1].strip()})"
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
            su = cur.fetchone()[0]
            cur.execute(TRUTH, (login,))
            truth = cur.fetchone()[0]
            if login == REBUILD:
                cur.execute("SELECT count(*) FROM pg_namespace WHERE nspname = ANY(%s) "
                            "AND NOT pg_has_role(nspowner, 'USAGE')", (["raw", "costing", *HANDOVER],))
                foreign = cur.fetchone()[0]
                return not su and foreign == 0, f"superuser={su}, generated schemas it does not own={foreign}"
            schemas = list(PRESERVED) if login == PRESERVE else ["raw", "public_staging", "public_marts"]
            cur.execute("SELECT count(*), count(*) FILTER (WHERE NOT has_schema_privilege(n.oid, 'USAGE') "
                        "OR NOT has_table_privilege(c.oid, 'SELECT')) FROM pg_class c JOIN pg_namespace n "
                        "ON n.oid = c.relnamespace WHERE n.nspname = ANY(%s) AND c.relkind IN ('r','p','v','m')",
                        (schemas,))
            total, unread = cur.fetchone()
    finally:
        conn.close()
    return not su and not truth and total > 0 and unread == 0, \
        f"superuser={su}, truth USAGE={truth}, reads {total - unread} of {total} relations"


def create(conn_str: str, args, creds: dict, gh: list[str], env_file: Path) -> int:
    conn = psycopg2.connect(conn_str, connect_timeout=10)
    try:
        s = survey(conn, env_file)
    finally:
        conn.close()  # not held through the backup and the prompt: the proxy drops an idle connection
    if s["problems"]:
        print("STOP: " + "; ".join(s["problems"]) + ". Nothing changed.")
        return 1
    if not todo(s) and not s["handover"]:
        print("Every login exists and the generator owns copack and voidfinder. Nothing to do. Nothing changed.")
        return 0
    if not take_backup(args, creds):
        return 1
    print_plan(s, creds["db"], env_file)
    if input("\nType CREATE to do this: ").strip() != "CREATE":
        print("Not confirmed: nothing changed.")
        return 1

    passwords = {login: secrets.token_urlsafe(32) for login in todo(s)}
    lines = "".join(f"{key}={with_login('postgresql://localhost:5432/' + creds['db'], login, passwords[login])}\n"
                    for login, key in SCRIPT_LOGINS.values() if login in passwords)
    before = env_file.read_bytes()
    conn = psycopg2.connect(conn_str, connect_timeout=10)
    try:
        if survey(conn, env_file) != s:
            print("STOP: production or .env changed between the plan above and the confirmation. Nothing changed; run "
                  "the script again for a fresh plan.")
            return 1
        try:
            with conn.cursor() as cur:
                apply(cur, s, passwords, creds["db"])
            for login, name in SECRETS.items():
                if login in passwords:
                    set_secret(gh, name, passwords[login])
            if lines:
                with env_file.open("ab") as f:  # added at the end; no existing line is touched, so no copy is kept
                    f.write((b"" if before.endswith(b"\n") or not before else b"\n") + lines.encode())
            conn.commit()
        except Exception as e:  # noqa: BLE001 - anything before the commit undoes the lot
            conn.rollback()
            env_file.write_bytes(before)
            print(f"FAILED, rolled back, .env put back: {str(e).strip().splitlines()[0]}. No login was made. A secret "
                  "set before the failure opens nothing and is replaced on the next run.")
            return 1
    finally:
        conn.close()
    print("Committed.\n")
    results = [(login, *verify(args.host, args.port, creds["db"], login, pw)) for login, pw in passwords.items()]
    del passwords, lines
    for login, ok, detail in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {login}: {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


def owned(cur) -> list[tuple]:
    """Every schema and relation cinderhaven_rebuild owns."""
    cur.execute("SELECT n.nspname, c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE pg_get_userbyid(c.relowner) = %s AND c.relkind IN ('r','p','v','m','S') ORDER BY 1, 2", (REBUILD,))
    rows = cur.fetchall()
    cur.execute("SELECT nspname FROM pg_namespace WHERE pg_get_userbyid(nspowner) = %s ORDER BY 1", (REBUILD,))
    return [(n, None, "schema") for (n,) in cur.fetchall()] + rows


def hand_back(cur) -> None:
    """The dbt relations to cinderhaven_dbt, everything else cinderhaven_rebuild owns to the generator, then drop it."""
    ident = sql.Identifier
    cur.execute("SET LOCAL lock_timeout = '15s'")
    for schema in DBT_SCHEMAS:
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {0} TO {1} WITH GRANT OPTION; GRANT CREATE ON SCHEMA {0} TO {1}")
                    .format(ident(schema), ident(DBT)))
    transfer_dbt_models(cur)
    cur.execute(sql.SQL("REASSIGN OWNED BY {} TO {}").format(ident(REBUILD), ident(GENERATOR)))
    if owned(cur):
        raise RuntimeError(f"{REBUILD} still owns something after REASSIGN; DROP OWNED would drop it")
    cur.execute(sql.SQL("DROP OWNED BY {0}; DROP ROLE {0}").format(ident(REBUILD)))


def retire(conn_str: str, args, creds: dict, gh: list[str]) -> int:
    conn = psycopg2.connect(conn_str, connect_timeout=10)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (REBUILD,))
            if not cur.fetchone():
                print(f"{REBUILD} does not exist. Nothing to retire. Nothing changed.")
                return 0
            cur.execute("SELECT public.truth_populated()")
            if not cur.fetchone()[0]:
                print("STOP: truth is empty, so the rebuild has not run here. Nothing changed.")
                return 1
            have = owned(cur)
    finally:
        conn.close()
    if not take_backup(args, creds):
        return 1
    per: dict[str, int] = {}
    for n, _, _ in have:
        per[n] = per.get(n, 0) + 1
    print("\nThe plan, one transaction:")
    print(f"  {REBUILD} owns: " + (", ".join(f"{k} ({v})" for k, v in per.items()) or "nothing"))
    print(f"  GRANT USAGE (WITH GRANT OPTION), CREATE ON SCHEMA {', '.join(DBT_SCHEMAS)} TO {DBT}")
    print(f"  the relations this project's dbt builds there: OWNER -> {DBT}")
    print(f"  REASSIGN OWNED BY {REBUILD} TO {GENERATOR} (what is left)\n  DROP OWNED BY {REBUILD} (grants only, by then); "
          f"DROP ROLE {REBUILD}\n  delete the {ORG} Actions secret {SECRETS[REBUILD]}")
    if input("\nType RETIRE to do this: ").strip() != "RETIRE":
        print("Not confirmed: nothing changed.")
        return 1
    conn = psycopg2.connect(conn_str, connect_timeout=10)
    try:
        with conn.cursor() as cur:
            if owned(cur) != have:
                print("STOP: production changed since the plan. Nothing changed; run the script again.")
                return 1
            hand_back(cur)
        conn.commit()
    except Exception as e:  # noqa: BLE001
        conn.rollback()
        print(f"FAILED, rolled back, nothing changed: {str(e).strip().splitlines()[0]}")
        return 1
    finally:
        conn.close()
    print(f"Committed. {REBUILD} is gone.")
    r = subprocess.run([*gh, "secret", "delete", SECRETS[REBUILD], "--org", ORG], capture_output=True,
                       stdin=subprocess.DEVNULL)
    print(f"  {'PASS' if r.returncode == 0 else 'FAIL'}  secret {SECRETS[REBUILD]} "
          + ("deleted" if r.returncode == 0 else "NOT deleted; it opens nothing now, delete it on GitHub"))
    return r.returncode and 1


def take_backup(args, creds: dict) -> bool:
    out = args.backup_dir / f"backup-prod-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.dump"
    print(f"\nBacking up the database to {out.name} (a few minutes) ...", flush=True)
    ok, detail = backup(creds, args.port, out, args.fake_pg)
    print(f"Backup: {detail}" if ok else f"STOP: backup failed: {detail}. Nothing changed.")
    return ok


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--retire", action="store_true", help="after the rebuild: drop cinderhaven_rebuild")
    p.add_argument("--port", type=int, default=int(os.environ.get("MOVE_PROXY_PORT", "15434")))
    p.add_argument("--env-file", type=Path, default=ROOT / ".env")
    p.add_argument("--gh", help=argparse.SUPPRESS)            # tests: "program|argument"
    p.add_argument("--fake-pg", default="", help=argparse.SUPPRESS)
    p.add_argument("--backup-dir", type=Path, default=ROOT, help=argparse.SUPPRESS)
    p.add_argument("--host", default="localhost", help=argparse.SUPPRESS)
    args = p.parse_args(argv)

    if os.environ.get("ALLOW_PROD_DB") != "1" and not args.gh:
        print("STOP: this is not a production run (ALLOW_PROD_DB is not 1): pass --gh, so a test database's password "
              "does not replace production's secret. Nothing changed.")
        return 1
    if not args.env_file.is_file() or not gitignored(args.env_file):
        print(f"STOP: {args.env_file} is missing or not gitignored. Nothing changed.")
        return 1
    creds = admin_creds(args.env_file)
    conn_str = f"host={args.host} port={args.port} dbname={creds['db']} user={creds['user']} password={creds['password']}"
    try:
        prod_guard.check(conn_str)
    except prod_guard.ProdDatabaseError as e:
        print(f"prod_guard: {e}", file=sys.stderr)
        return 1
    gh = (args.gh or "gh").split("|")
    try:
        reachable = subprocess.run([*gh, "secret", "list", "--org", ORG], stdin=subprocess.DEVNULL,
                                   capture_output=True).returncode == 0
    except OSError:
        reachable = False
    if not reachable:
        print(f"STOP: gh cannot manage {ORG}'s org secrets; run `gh auth refresh -h github.com -s admin:org`. "
              "Nothing changed.")
        return 1
    if args.retire:
        return retire(conn_str, args, creds, gh)
    return create(conn_str, args, creds, gh, args.env_file)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
