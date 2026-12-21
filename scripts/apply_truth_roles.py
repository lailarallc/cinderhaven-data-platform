"""Apply sql/truth_roles.sql to a host whose schemas predate the roles (production).

The owner runs this; no session does (DECISIONS#u4-custody-shape, 2026-11-09).
It transfers ownership of raw and costing to cinderhaven_generator, and of the
relations this project's dbt builds (cinderhaven/models) to cinderhaven_dbt;
copack, voidfinder, the dbt schemas themselves and every relation another repo
writes keep their owners (owner, 2026-11-11). It runs after a backup, and it
prints every change before it makes one.

    # 1. take a backup first
    # 2. set DATABASE_URL to the administrator DSN from the platform's secret location
    #    (production through a fly proxy also needs ALLOW_PROD_DB=1)
    python scripts/apply_truth_roles.py                                 # dry run: prints the changes, makes none
    python scripts/apply_truth_roles.py --dagster-login NAME            # dry run, plus Dagster's new login
    python scripts/apply_truth_roles.py --reader-login NAME             # dry run, plus a workflow reader login
    python scripts/apply_truth_roles.py --apply [--dagster-login NAME] [--reader-login NAME]
                                                                        # asks for APPLY, then one transaction

--rotate LOGIN (repeatable) gives cinderhaven_dagster or cinderhaven_ci_reader
a new password, the same way, and changes nothing else; any other role is
refused (owner, 2026-11-10, after both first passwords went unkept).

    python scripts/apply_truth_roles.py --rotate cinderhaven_dagster --rotate cinderhaven_ci_reader [--apply]

--reader-login creates a NEW non-superuser login, a member of cinderhaven_reader,
the same way, for the platform's own read paths (verify-production-figures.yml,
dump_flyio.sh). It must be cinderhaven_ci_reader, the user that workflow connects as.

--dagster-login creates a NEW non-superuser login, a member of cinderhaven_dbt
(path 5).

No password is ever printed (owner, 2026-12-21). Each is generated at apply time and,
after the commit, saved where it is read, by the same code rotate_and_place.py uses:
a cinderhaven_dbt login into ~/.dbt/profiles.yml (the old file is kept beside it), the
reader into the platform repo's POSTGRES_PASSWORD Actions secret. Both places are
checked before the typed confirmation. The script prints the login and the place. The
server receives only a SCRAM-SHA-256 verifier computed here, so no statement log can
hold the plaintext.

A run against anything but production must name its own places (--profiles, --gh), so a
test database's password never replaces a real one.

The DSN is never printed. The SQL applied is sql/truth_roles.sql, unchanged, then
the dbt-model transfers, in the same transaction.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import os
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg2
from psycopg2 import sql

import prod_guard

ROOT = Path(__file__).resolve().parent.parent
ROLES_SQL = ROOT / "sql" / "truth_roles.sql"
MODELS = ROOT / "cinderhaven" / "models"
ROLES = ("cinderhaven_generator", "cinderhaven_dbt", "cinderhaven_reader", "cinderhaven_validator")
SCHEMAS = ("raw", "costing", "copack", "voidfinder")
DBT_SCHEMAS = ("public_staging", "public_intermediate", "public_marts")
#: Written by other repos' logins; their owners stay, read grants only (owner, 2026-11-11).
WRITER_SCHEMAS = ("copack", "voidfinder")
KIND = {"r": "TABLE", "p": "TABLE", "v": "VIEW", "m": "MATERIALIZED VIEW"}
BACKUP_REMINDER = ("BACKUP: this transfers ownership of existing schemas. Confirm a backup of this database was "
                   "taken before running with --apply.")


def scram_verifier(password: str, iterations: int = 4096) -> str:
    """A SCRAM-SHA-256 verifier for `password`, the form Postgres stores (RFC 5802/7677).
    The generated password is ASCII, so SASLprep is the identity."""
    salt = secrets.token_bytes(16)
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    client_key = hmac.new(salted, b"Client Key", "sha256").digest()
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.new(salted, b"Server Key", "sha256").digest()
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"SCRAM-SHA-256${iterations}:{b64(salt)}${b64(stored_key)}:{b64(server_key)}"


def _relations(cur, schema: str, owner_to: str, out: list[str]) -> None:
    cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (schema,))
    row = cur.fetchone()
    if row is None:
        out.append(f"-- schema {schema}: absent here, nothing to transfer")
        return
    out.append(f"ALTER SCHEMA {schema} OWNER: {row[0]} -> {owner_to}")
    cur.execute("SELECT c.relname, c.relkind, pg_get_userbyid(c.relowner) FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = %s AND c.relkind IN ('r', 'p', 'v', 'm') ORDER BY 1", (schema,))
    for name, kind, owner in cur.fetchall():
        out.append(f"ALTER {KIND[kind]} {schema}.{name} OWNER: {owner} -> {owner_to}")


def dbt_models() -> dict[str, set[str]]:
    """The relations this project's dbt builds, per dbt schema, from cinderhaven/models/<layer>/**/*.sql
    (dbt_project.yml puts each layer in public_<layer>; no model sets an alias or schema)."""
    return {f"public_{layer}": {p.stem for p in (MODELS / layer).rglob("*.sql")}
            for layer in ("staging", "intermediate", "marts")}


def _dbt_relations(cur, schema: str) -> list[tuple[str, str, str]]:
    cur.execute("SELECT c.relname, c.relkind, pg_get_userbyid(c.relowner) FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = %s AND c.relkind IN ('r', 'p', 'v', 'm') ORDER BY 1", (schema,))
    return cur.fetchall()


def transfer_dbt_models(cur) -> None:
    """Give cinderhaven_dbt the relations this project's dbt builds; leave every other one alone."""
    models = dbt_models()
    for s in DBT_SCHEMAS:
        for name, kind, owner in _dbt_relations(cur, s):
            if name in models[s] and owner != "cinderhaven_dbt":
                cur.execute(sql.SQL("ALTER {} {}.{} OWNER TO cinderhaven_dbt").format(
                    sql.SQL(KIND[kind]), sql.Identifier(s), sql.Identifier(name)))


def change_list(cur, logins: list[tuple[str, str]]) -> list[str]:
    """Every change sql/truth_roles.sql (and each new login) would make here, read from the catalog."""
    out: list[str] = []
    cur.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)", (list(ROLES),))
    have = {r for (r,) in cur.fetchall()}
    out += [f"CREATE ROLE {r} NOLOGIN" for r in ROLES if r not in have]
    cur.execute("SELECT pg_has_role('cinderhaven_generator', 'cinderhaven_dbt', 'MEMBER')"
                if "cinderhaven_generator" in have and "cinderhaven_dbt" in have else "SELECT false")
    if not cur.fetchone()[0]:
        out.append("GRANT cinderhaven_dbt TO cinderhaven_generator")
    cur.execute("SELECT current_database()")
    db = cur.fetchone()[0]
    out.append(f"GRANT CONNECT, CREATE ON DATABASE {db} TO cinderhaven_generator, cinderhaven_dbt")
    out.append(f"GRANT CONNECT ON DATABASE {db} TO cinderhaven_reader, cinderhaven_validator")
    for s in SCHEMAS:
        if s in WRITER_SCHEMAS:
            cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (s,))
            row = cur.fetchone()
            if row is None:
                out.append(f"-- schema {s}: absent here")
                continue
            out.append(f"-- schema {s}: owner stays {row[0]} (written by another repo; read grants only)")
        else:
            _relations(cur, s, "cinderhaven_generator", out)
            if out[-1].startswith("-- schema"):
                continue
        readers = "cinderhaven_reader, cinderhaven_validator" + ("" if s == "voidfinder" else ", cinderhaven_dbt")
        out.append(f"GRANT USAGE ON SCHEMA {s}, SELECT ON ALL TABLES IN SCHEMA {s} TO {readers}")
        out.append(f"GRANT SELECT ON ALL SEQUENCES IN SCHEMA {s} TO cinderhaven_reader")
    models = dbt_models()
    for s in DBT_SCHEMAS:
        cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (s,))
        row = cur.fetchone()
        if row is None:
            out.append(f"-- schema {s}: absent here")
            continue
        out.append(f"-- schema {s}: owner stays {row[0]}")
        out.append(f"GRANT USAGE (WITH GRANT OPTION), CREATE ON SCHEMA {s} TO cinderhaven_dbt")
        for name, kind, owner in _dbt_relations(cur, s):
            if name in models[s]:
                if owner != "cinderhaven_dbt":
                    out.append(f"ALTER {KIND[kind]} {s}.{name} OWNER: {owner} -> cinderhaven_dbt")
            else:
                out.append(f"-- {KIND[kind]} {s}.{name}: owner stays {owner} "
                           "(not built by this project's dbt; read grants only)")
        out.append(f"GRANT USAGE ON SCHEMA {s}, SELECT ON ALL TABLES IN SCHEMA {s} "
                   "TO cinderhaven_reader, cinderhaven_validator")
    out.append("CREATE OR REPLACE FUNCTION public.truth_populated() (SECURITY DEFINER, owner "
               "cinderhaven_generator; EXECUTE to reader, validator, generator)")
    for login, role in logins:
        out.append(f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE IN ROLE {role} "
                   f"(password generated at apply, saved to {PLACE[role]}, never printed)")
    return out


def check_new_login(cur, login: str) -> None:
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (login,))
    if cur.fetchone():
        raise SystemExit(f"{login}: a role by that name exists. This script creates new logins; "
                         "it never takes over or resets an existing one.")


#: Where each new login's password is saved, by role (owner, 2026-11-09; saved, not printed: owner, 2026-12-21).
PLACE = {"cinderhaven_dbt": "the cinderhaven target in ~/.dbt/profiles.yml",
         "cinderhaven_reader": "the POSTGRES_PASSWORD Actions secret of lailarallc/cinderhaven-data-platform"}
#: The user verify-production-figures.yml connects as; that secret is this login's and no other's.
READER_LOGIN = "cinderhaven_ci_reader"

#: The only logins --rotate touches (owner, 2026-11-10), each with the role it must still be in.
ROTATABLE = {"cinderhaven_dagster": "cinderhaven_dbt", "cinderhaven_ci_reader": "cinderhaven_reader"}


def apply_roles(conn, logins: list[tuple[str, str]]) -> dict[str, str]:
    """Run sql/truth_roles.sql and create each new login, in one transaction; return the
    new passwords. Prints nothing."""
    with conn.cursor() as cur:
        for login, _ in logins:
            check_new_login(cur, login)
    passwords = {}
    with conn.cursor() as cur:
        cur.execute(ROLES_SQL.read_text())
        transfer_dbt_models(cur)
        for login, role in logins:
            passwords[login] = secrets.token_urlsafe(32)
            cur.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {} IN ROLE {}")
                        .format(sql.Identifier(login), sql.Literal(scram_verifier(passwords[login])),
                                sql.Identifier(role)))
    conn.commit()
    return passwords


def check_rotatable(conn, names: list[str]) -> None:
    """Raise SystemExit unless every name is a rotatable, existing, non-superuser login still in its role."""
    for n in names:
        if n not in ROTATABLE:
            raise SystemExit(f"--rotate {n}: refused. Only {', '.join(ROTATABLE)} can be rotated.")
    with conn.cursor() as cur:
        for n in names:
            cur.execute("SELECT rolsuper, rolcanlogin, pg_has_role(%s, %s, 'MEMBER') FROM pg_roles "
                        "WHERE rolname = %s", (n, ROTATABLE[n], n))
            row = cur.fetchone()
            if row is None:
                raise SystemExit(f"--rotate {n}: no such login here; it is created with --dagster-login/--reader-login")
            if row != (False, True, True):
                raise SystemExit(f"--rotate {n}: refused; expected a non-superuser login in {ROTATABLE[n]}, "
                                 f"found superuser={row[0]} login={row[1]} member={row[2]}")


def rotate_passwords(conn, names: list[str]) -> dict[str, str]:
    """ALTER each login's password to a new generated one, commit, and return them. Prints nothing."""
    check_rotatable(conn, names)
    passwords = {n: secrets.token_urlsafe(32) for n in names}
    with conn.cursor() as cur:
        for n in names:
            cur.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(n),
                                                                    sql.Literal(scram_verifier(passwords[n]))))
    conn.commit()
    return passwords


def check_places(logins: list[tuple[str, str]], profiles: Path | None, gh: str | None) -> tuple[Path, list[str]]:
    """Before anything changes: every place a password will go can take it. Returns the places.
    Raises SystemExit otherwise, so a committed password always has somewhere to go."""
    import rotate_and_place as rap  # it imports this module, so not at the top
    roles = {role for _, role in logins}
    if os.environ.get("ALLOW_PROD_DB") != "1":
        missing = [flag for flag, role, given in (("--profiles", "cinderhaven_dbt", profiles),
                                                  ("--gh", "cinderhaven_reader", gh)) if role in roles and not given]
        if missing:
            raise SystemExit(f"This is not a production run (ALLOW_PROD_DB is not 1): pass {' and '.join(missing)}, so "
                             "this database's password does not replace production's. Nothing changed.")
    profiles, gh_cmd = profiles or Path.home() / ".dbt" / "profiles.yml", (gh or "gh").split("|")
    if "cinderhaven_dbt" in roles:
        try:
            rap.profile_credential(profiles)  # has a user and a password line to replace
            outputs = len(rap.yaml.safe_load(profiles.read_text(encoding="utf-8"))["cinderhaven"]["outputs"])
        except (OSError, KeyError, TypeError, AttributeError, StopIteration, rap.yaml.YAMLError) as e:
            raise SystemExit(f"{profiles}: no cinderhaven profile to write to ({type(e).__name__}). Nothing changed.")
        if outputs != 1:
            raise SystemExit(f"{profiles}: the cinderhaven profile has {outputs} outputs; expected one. Nothing changed.")
    if "cinderhaven_reader" in roles:
        try:
            ok = subprocess.run([*gh_cmd, "secret", "list", "--repo", rap.REPO], stdin=subprocess.DEVNULL,
                                capture_output=True).returncode == 0
        except OSError:
            ok = False
        if not ok:
            raise SystemExit(f"gh cannot reach the Actions secrets of {rap.REPO}; run gh auth login. Nothing changed.")
    return profiles, gh_cmd


def save_logins(logins: list[tuple[str, str]], passwords: dict[str, str], profiles: Path, gh: list[str]) -> int:
    """Save each login's password where it is read; print the login and the place, never the password."""
    import rotate_and_place as rap
    failed = 0
    for login, role in logins:
        try:
            if role == "cinderhaven_dbt":
                kept = rap.write_profile(profiles, login, passwords[login])
                saved, where = True, f"{profiles} (old file kept as {kept.name})"
            else:
                saved, where = rap.set_secret(gh, passwords[login]), PLACE[role]
        except (OSError, SystemExit) as e:  # the other logins are still saved
            saved, where = False, f"{PLACE[role]} ({type(e).__name__})"
        if saved:
            print(f"Login {login} ({role}): password saved to {where}")
        else:
            failed += 1
            again = (f"run --rotate {login} --apply for a new one" if login in ROTATABLE
                     else f"drop the role {login} and create it again")
            print(f"Login {login} ({role}): its password was NOT saved to {where} and is lost; {again}.")
    return 1 if failed else 0


def rotate(conn, names: list[str], apply: bool, profiles: Path | None = None, gh: str | None = None) -> int:
    """Give each named login a new generated password; change nothing else."""
    check_rotatable(conn, names)
    print(f"\n{len(names)} change(s):")
    for n in names:
        print(f"  ALTER ROLE {n} PASSWORD (new, generated at apply, saved to {PLACE[ROTATABLE[n]]}, "
              "never printed; nothing else changes)")
    if not apply:
        print("\nDry run: nothing changed. Re-run with --apply to make these changes.")
        return 0
    logins = [(n, ROTATABLE[n]) for n in names]
    places = check_places(logins, profiles, gh)
    if input("\nType APPLY to make these changes in one transaction: ").strip() != "APPLY":
        print("Not confirmed: nothing changed.")
        return 1
    passwords = rotate_passwords(conn, names)
    print("Applied and committed. The old passwords no longer work.")
    return save_logins(logins, passwords, *places)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apply", action="store_true", help="make the changes (asks for confirmation)")
    p.add_argument("--dagster-login", help="create Dagster's own login, a member of cinderhaven_dbt")
    p.add_argument("--reader-login", help="create a workflow reader login, a member of cinderhaven_reader")
    p.add_argument("--rotate", action="append", metavar="LOGIN",
                   help=f"new password for an existing login, repeatable; only {', '.join(ROTATABLE)}")
    p.add_argument("--profiles", type=Path, help="the dbt profiles file to save to (default: ~/.dbt/profiles.yml)")
    p.add_argument("--gh", help=argparse.SUPPRESS)  # tests pass a fake: "program|argument"
    args = p.parse_args(argv)
    if args.rotate and (args.dagster_login or args.reader_login):
        raise SystemExit("--rotate runs alone: it changes passwords and nothing else")
    if args.reader_login not in (None, READER_LOGIN):
        raise SystemExit(f"--reader-login {args.reader_login}: refused; {PLACE['cinderhaven_reader']} is read as "
                         f"{READER_LOGIN}, so only that login can be saved there")
    logins = [(n, r) for n, r in ((args.dagster_login, "cinderhaven_dbt"),
                                  (args.reader_login, "cinderhaven_reader")) if n]
    if len({n for n, _ in logins}) != len(logins):
        raise SystemExit("--dagster-login and --reader-login must name different logins")

    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("Set DATABASE_URL to the administrator DSN from the platform's secret location.", file=sys.stderr)
        return 2
    if not args.rotate:
        print(BACKUP_REMINDER)
    try:
        prod_guard.check(dsn)
    except prod_guard.ProdDatabaseError as e:
        print(f"prod_guard: {e}\nFor the production apply, set ALLOW_PROD_DB=1 for this run.", file=sys.stderr)
        return 1

    conn = psycopg2.connect(dsn, connect_timeout=10)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_user, current_database(), inet_server_port()")
            user, db, port = cur.fetchone()
            print(f"Target: database {db}, port {port}, as {user}")
        if args.rotate:
            return rotate(conn, list(dict.fromkeys(args.rotate)), args.apply, args.profiles, args.gh)
        with conn.cursor() as cur:
            for login, _ in logins:
                check_new_login(cur, login)
            changes = change_list(cur, logins)
        print(f"\n{len(changes)} change(s):")
        for c in changes:
            print(f"  {c}")
        if not args.apply:
            print("\nDry run: nothing changed. Re-run with --apply to make these changes.")
            return 0
        places = check_places(logins, args.profiles, args.gh)
        if input("\nType APPLY to make these changes in one transaction: ").strip() != "APPLY":
            print("Not confirmed: nothing changed.")
            return 1
        passwords = apply_roles(conn, logins)
        print("Applied and committed.")
        return save_logins(logins, passwords, *places)
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
