"""Plan U12: give a consumer repo its own writer login, hand it the schema U19a made for it,
and put the password where the repo reads it. The owner runs this through
scripts/create_writer_logins.ps1, which opens and closes the Fly proxy; no session runs it
against production.

In one run:
  1. reads the admin credential from the platform .env, inside this process only;
  2. checks each repo's local .env is gitignored, so the password never lands in git;
  3. surveys production: the login (it must not exist yet), the schema and its owner, every
     relation in it and its owner, and the read role the login joins;
  4. backs the database up with pg_dump and checks the file reads back; stops if not;
  5. prints the plan; asks for CREATE;
  6. re-surveys on a fresh connection and stops if anything changed since the plan; then in
     one transaction: creates the login (NOSUPERUSER, the server receives a SCRAM verifier
     only), makes it owner of the schema and of every relation in it, grants it USAGE and
     CREATE on the schema, CONNECT on the database, and membership of the read role;
  7. writes the login and its password into the repo's .env (a copy of the old file is kept
     beside it), then logs in as the new login and prints PASS/FAIL per repo.

No password or DSN is ever printed. This script creates; it never rotates: if a login
already exists it stops before the backup.

The-question-engine gets no writer login (owner, 2026-11-30): nothing reads the q12 tables its
retired materialize script wrote, so its empty schema is dropped in the same transaction (no
CASCADE: the drop fails, and everything rolls back, if anything is in it). It gets a reader
login at U12 with the other consumers.

Two logins that already exist lose SUPERUSER in the same transaction (owner, 2026-11-30):
cinderhaven_demand_forecast and retail_velocity_decision_tool. Each already owns its schema
(U19a). A superuser skips every privilege check, so the grants it lacks have never shown; each
first joins the platform read role, as a writer login does, and then must still be able to read
every relation on its app's search path. The survey rehearses this inside a transaction it
always rolls back (ALTER ROLE ... NOSUPERUSER, SET ROLE, read check, ROLLBACK): a gap stops the
run before the backup, named. apply() re-checks the same way before commit.
"""
from __future__ import annotations

import argparse
import os
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psycopg2
from dotenv import dotenv_values
from psycopg2 import sql

import prod_guard
from apply_truth_roles import scram_verifier
from rotate_and_place import admin_creds, backup

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT.parent.parent
CONFIRM = "CREATE"
KIND = {"r": "TABLE", "p": "TABLE", "v": "VIEW", "m": "MATERIALIZED VIEW", "S": "SEQUENCE"}


@dataclass
class Writer:
    repo: str
    login: str
    schema: str
    reads: str              # the platform read role the login joins (DWI reads raw.product_master)
    user_key: str           # the .env keys the repo's code reads
    password_key: str
    env_file: Path          # the repo's local, gitignored .env


WRITERS = [
    Writer("dimension-weight-integrity", "dimension_weight_integrity", "dimension_weight_integrity",
           "cinderhaven_reader", "CINDERHAVEN_DB_USER", "CINDERHAVEN_DB_PASSWORD",
           PROJECTS / "published" / "dimension-weight-integrity" / ".env"),
]

@dataclass
class Demote:
    repo: str
    login: str
    schema: str             # the schema it owns (U19a)
    reads: str              # the platform read role it joins before it loses SUPERUSER
    read_schemas: tuple     # the platform schemas on its app's search_path besides its own


DEMOTE = [
    Demote("production-demand-forecast", "cinderhaven_demand_forecast", "production_demand_forecast",
           "cinderhaven_reader", ("copack", "raw")),                          # app/db.py search_path
    Demote("retail-velocity-decision-tool", "retail_velocity_decision_tool", "retail_velocity_decision_tool",
           "cinderhaven_reader", ("public_marts", "public_staging", "raw")),  # app/db.py search_path
]


def unreadable(cur, d: Demote) -> list[str]:
    """As d.login (SET ROLE already done): every schema and relation on its search path it cannot read."""
    gaps = []
    for s in d.read_schemas:
        cur.execute("SELECT has_schema_privilege(%s, 'USAGE') FROM pg_namespace WHERE nspname = %s", (s, s))
        row = cur.fetchone()
        if row is None:
            continue  # not in this database
        if not row[0]:
            gaps.append(f"schema {s} (USAGE)")
            continue
        cur.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = %s AND c.relkind IN ('r','p','v','m','f') "
                    "AND NOT has_table_privilege(c.oid, 'SELECT') ORDER BY 1", (s,))
        gaps += [f"{s}.{n}" for (n,) in cur.fetchall()]
    return gaps


def demote(cur, d: Demote) -> list[str]:
    """Join the read role, drop SUPERUSER, and return what the login could then not read."""
    cur.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(d.reads), sql.Identifier(d.login)))
    cur.execute(sql.SQL("ALTER ROLE {} NOSUPERUSER").format(sql.Identifier(d.login)))
    cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(d.login)))
    try:
        return unreadable(cur, d)
    finally:
        cur.execute("RESET ROLE")


# Schemas U19a made for repos that turned out to write nothing; dropped only while empty.
DROP_SCHEMAS = ("the_question_engine",)


def gitignored(path: Path) -> bool:
    """True when git, run in the file's folder, says the file is ignored."""
    if not path.parent.is_dir():
        return False
    r = subprocess.run(["git", "check-ignore", "-q", path.name], cwd=path.parent, capture_output=True)
    return r.returncode == 0


def survey(conn, writers: list[Writer]) -> dict:
    out = {}
    with conn.cursor() as cur:
        for w in writers:
            problems = []
            cur.execute("SELECT rolsuper FROM pg_roles WHERE rolname = %s", (w.login,))
            if cur.fetchone():
                problems.append(f"login {w.login} already exists; this script creates, it does not rotate")
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (w.reads,))
            if not cur.fetchone():
                problems.append(f"read role {w.reads} does not exist")
            cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (w.schema,))
            row = cur.fetchone()
            if row is None:
                problems.append(f"schema {w.schema} does not exist (scripts/move_writer_tables.ps1 makes it)")
            rels = []
            if row is not None:
                cur.execute("SELECT c.relname, c.relkind, pg_get_userbyid(c.relowner) FROM pg_class c "
                            "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s "
                            "AND c.relkind IN ('r','p','v','m','S') "
                            # a serial's sequence follows its table's owner; listing it too would fail
                            "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid "
                            "AND d.deptype IN ('a','i') AND d.classid = 'pg_class'::regclass) "
                            "ORDER BY 1", (w.schema,))
                rels = [tuple(r) for r in cur.fetchall()]
            out[w.repo] = {"problems": problems, "schema_owner": row[0] if row else None, "relations": rels}
        for schema in DROP_SCHEMAS:
            cur.execute("SELECT count(c.oid) FROM pg_namespace n LEFT JOIN pg_class c ON c.relnamespace = n.oid "
                        "WHERE n.nspname = %s GROUP BY n.oid", (schema,))
            row = cur.fetchone()
            problems = [f"schema {schema} holds {row[0]} relation(s); it is dropped only while empty"]                 if row and row[0] else []
            out[f"drop:{schema}"] = {"problems": problems, "exists": row is not None}
        for d in DEMOTE:
            problems = []
            cur.execute("SELECT rolsuper FROM pg_roles WHERE rolname = %s", (d.login,))
            row = cur.fetchone()
            su = row[0] if row else None
            cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (d.schema,))
            owner = cur.fetchone()
            if row is None:
                problems.append(f"login {d.login} does not exist")
            if owner is None or owner[0] != d.login:
                problems.append(f"schema {d.schema} is owned by {owner[0] if owner else 'nobody (absent)'}, "
                                f"not {d.login}")
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (d.reads,))
            if not cur.fetchone():
                problems.append(f"read role {d.reads} does not exist")
            if su and not problems:
                cur.execute("SAVEPOINT rehearse")  # rolled back below: the survey changes nothing
                gaps = demote(cur, d)
                cur.execute("ROLLBACK TO SAVEPOINT rehearse")
                if gaps:
                    problems.append(f"without SUPERUSER, {d.login} could not read: {', '.join(gaps)}")
            out[f"demote:{d.login}"] = {"problems": problems, "superuser": su}
    conn.rollback()
    return out


def print_plan(writers: list[Writer], s: dict) -> None:
    print("\nThe plan, one transaction:")
    for w in writers:
        st = s[w.repo]
        print(f"\n  {w.repo}")
        print(f"    CREATE ROLE {w.login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE (SCRAM verifier only)")
        print(f"    GRANT CONNECT ON DATABASE; GRANT {w.reads} TO {w.login}")
        print(f"    ALTER SCHEMA {w.schema} OWNER: {st['schema_owner']} -> {w.login}; GRANT USAGE, CREATE")
        for name, kind, owner in st["relations"]:
            print(f"    ALTER {KIND[kind]} {w.schema}.{name} OWNER: {owner} -> {w.login}")
        if not st["relations"]:
            print(f"    (no relations in {w.schema})")
        print(f"    then {w.user_key} and {w.password_key} into {w.env_file} (old file kept beside it)")
    for d in DEMOTE:
        if s[f"demote:{d.login}"]["superuser"]:
            print(f"\n  {d.repo}: GRANT {d.reads} TO {d.login}; ALTER ROLE {d.login} NOSUPERUSER "
                  f"(it owns {d.schema}; rehearsed: it still reads {', '.join(d.read_schemas)})")
        else:
            print(f"\n  {d.repo}: {d.login} is already NOSUPERUSER, nothing to do")
    for schema in DROP_SCHEMAS:
        if s[f"drop:{schema}"]["exists"]:
            print(f"\n  DROP SCHEMA {schema} (empty; no CASCADE, so it fails and rolls everything back if not)")
        else:
            print(f"\n  schema {schema}: absent, nothing to drop")


def apply(conn, db: str, writers: list[Writer], s: dict, passwords: dict[str, str]) -> None:
    with conn.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '15s'")
        for w in writers:
            login, schema = sql.Identifier(w.login), sql.Identifier(w.schema)
            cur.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(
                login, sql.Literal(scram_verifier(passwords[w.login]))))
            cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(db), login))
            cur.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(w.reads), login))
            cur.execute(sql.SQL("ALTER SCHEMA {} OWNER TO {}").format(schema, login))
            cur.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA {} TO {}").format(schema, login))
            for name, kind, _ in s[w.repo]["relations"]:
                cur.execute(sql.SQL("ALTER {} {}.{} OWNER TO {}").format(
                    sql.SQL(KIND[kind]), schema, sql.Identifier(name), login))
        for d in DEMOTE:
            if s[f"demote:{d.login}"]["superuser"]:
                gaps = demote(cur, d)
                if gaps:
                    raise RuntimeError(f"without SUPERUSER, {d.login} could not read: {', '.join(gaps)}")
        for name in DROP_SCHEMAS:
            if s[f"drop:{name}"]["exists"]:
                cur.execute(sql.SQL("DROP SCHEMA {}").format(sql.Identifier(name)))  # no CASCADE
    conn.commit()


def place(w: Writer, password: str) -> None:
    """Set the two keys in the repo's .env, keeping every other line; the old file is kept beside it."""
    lines = []
    if w.env_file.exists():
        shutil.copy2(w.env_file, w.env_file.with_name(f".env.bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}"))
        lines = w.env_file.read_text().splitlines()
    keep = [ln for ln in lines if ln.split("=", 1)[0].strip() not in (w.user_key, w.password_key)]
    keep += [f"{w.user_key}={w.login}", f"{w.password_key}={password}"]
    w.env_file.write_text("\n".join(keep) + "\n")


def verify(host: str, port: int, db: str, w: Writer) -> tuple[bool, str]:
    """Log in with what the repo's .env now holds, and check what a dbt run needs."""
    vals = dotenv_values(w.env_file)
    user, password = vals.get(w.user_key), vals.get(w.password_key)
    try:
        conn = psycopg2.connect(host=host, port=port, dbname=db, user=user, password=password, connect_timeout=10)
    except psycopg2.OperationalError as e:
        return False, f"could not log in ({str(e).splitlines()[-1].strip()})"
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
            su = cur.fetchone()[0]
            cur.execute("SELECT count(*) FILTER (WHERE pg_get_userbyid(c.relowner) <> current_user) FROM pg_class c "
                        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s", (w.schema,))
            not_owned = cur.fetchone()[0]
            cur.execute(sql.SQL("CREATE TABLE {}.u12_probe (x int)").format(sql.Identifier(w.schema)))
            cur.execute("SELECT has_schema_privilege('raw', 'USAGE')")
            reads_raw = cur.fetchone()[0]
        conn.rollback()  # the probe table never lands
    finally:
        conn.close()
    ok = user == w.login and not su and not_owned == 0 and reads_raw
    return ok, (f"logged in as {user}, superuser={su}, relations in {w.schema} it does not own={not_owned}, "
                f"can create there=True, reads raw={reads_raw}")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=int(os.environ.get("MOVE_PROXY_PORT", "15434")))
    p.add_argument("--env-file", type=Path, default=ROOT / ".env")
    p.add_argument("--repo-env", action="append", default=[], help=argparse.SUPPRESS)  # tests: repo=path
    p.add_argument("--fake-pg", default="", help=argparse.SUPPRESS)  # tests pass a fake
    p.add_argument("--backup-dir", type=Path, default=ROOT, help=argparse.SUPPRESS)
    p.add_argument("--host", default="localhost", help=argparse.SUPPRESS)
    args = p.parse_args(argv)

    writers = WRITERS
    for pair in args.repo_env:
        repo, path = pair.split("=", 1)
        writers = [Writer(**{**w.__dict__, "env_file": Path(path)}) if w.repo == repo else w for w in writers]

    creds = admin_creds(args.env_file)
    admin = f"host={args.host} port={args.port} dbname={creds['db']} user={creds['user']} password={creds['password']}"
    try:
        prod_guard.check(admin)
    except prod_guard.ProdDatabaseError as e:
        print(f"prod_guard: {e}", file=sys.stderr)
        return 1

    # the copy place() keeps of the old file holds credentials too
    unsafe = [w for w in writers if not (gitignored(w.env_file) and gitignored(w.env_file.with_name(".env.bak-check")))]
    if unsafe:
        print("STOP: a repo's .env is not gitignored, so the password could be committed. Nothing changed.")
        for w in unsafe:
            print(f"  {w.repo}: {w.env_file}")
        return 1

    conn = psycopg2.connect(admin, connect_timeout=10)
    try:
        s = survey(conn, writers)
    finally:
        conn.close()  # not held through the backup and the prompt: the proxy drops an idle connection
    problems = [f"{k}: {x}" for k, v in s.items() for x in v["problems"]]
    if problems:
        print("STOP: production is not in a state this plan carries. Nothing changed.")
        for x in problems:
            print(f"  {x}")
        return 1

    out = args.backup_dir / f"backup-prod-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.dump"
    print(f"\nBacking up the database to {out.name} (a few minutes) ...", flush=True)
    ok, detail = backup(creds, args.port, out, args.fake_pg)
    if not ok:
        print(f"STOP: backup failed: {detail}. Nothing changed.")
        return 1
    print(f"Backup: {detail}")
    print_plan(writers, s)
    if input(f"\nType {CONFIRM} to do this: ").strip() != CONFIRM:
        print("Not confirmed: nothing changed.")
        return 1

    passwords = {w.login: secrets.token_urlsafe(32) for w in writers}
    conn = psycopg2.connect(admin, connect_timeout=10)
    try:
        if survey(conn, writers) != s:
            print("STOP: production changed between the plan above and the confirmation. Nothing changed; "
                  "run the script again for a fresh plan.")
            return 1
        try:
            apply(conn, creds["db"], writers, s, passwords)
        except Exception as e:  # noqa: BLE001 - any failure rolls the whole transaction back
            try:
                conn.rollback()
            except psycopg2.Error:
                pass  # a lost connection never committed: the server rolled the transaction back
            print(f"FAILED, rolled back, nothing changed: {str(e).strip().splitlines()[0]}")
            return 1
        print("Committed.")
    finally:
        conn.close()

    results = []
    for w in writers:
        place(w, passwords[w.login])
        results.append((w.repo, *verify(args.host, args.port, creds["db"], w)))
    check = psycopg2.connect(admin, connect_timeout=10)
    try:
        with check.cursor() as cur:
            for schema in DROP_SCHEMAS:
                cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (schema,))
                results.append((f"schema {schema}", cur.fetchone() is None, "absent"))
            for d in DEMOTE:  # read back as each login, now that it is no longer superuser
                cur.execute("SELECT rolsuper FROM pg_roles WHERE rolname = %s", (d.login,))
                su = cur.fetchone()[0]
                cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (d.schema,))
                owner = cur.fetchone()[0]
                cur.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(d.login)))
                gaps = unreadable(cur, d)
                cur.execute("RESET ROLE")
                results.append((d.repo, not su and owner == d.login and not gaps,
                                f"{d.login}: superuser={su}, owns {d.schema}={owner == d.login}, "
                                f"unreadable on its search path={len(gaps)}"))
    finally:
        check.close()
    print()
    for name, ok, detail in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
