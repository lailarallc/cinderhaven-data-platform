"""Egress path 4: every consumer connects as its own reader login (plan U4).

THE OWNER RUNS THIS; no session does (DECISIONS#u4-custody-shape, 2026-11-09):
it reads each repo's configured credential.

Population: the consumer read map's classes A and B, plus recall-blast-radius
(its own database on the same cluster), parsed from the map, never retyped.
For each repo it finds the configured credential:
  - a .env in the working copy (DATABASE_URL, or POSTGRES_USER / PGUSER), or
  - the Fly app's DATABASE_URL secret, read from inside the app with
    `flyctl ssh console` when the repo has a fly.toml and no .env credential.
It keeps only the LOGIN NAME. Nothing else from a credential is printed,
stored or used: the role's attributes are read through the administrator
connection, so no consumer password is ever sent
anywhere.

A repo whose credential names one of the host's allowed superusers (postgres,
flypgadmin, repmgr: the same three as generation/truth_writer.py) fails by name,
before any role lookup (owner, 2026-11-30).

A pass is a login that exists, is not a superuser, is a member of
cinderhaven_reader and holds no USAGE on truth. A repo named in OWN_DATABASE reads
only its own database: it passes without the membership, but only while its
credential names that database (reviewer ruling 20261220-1900, for owner review). On the host it also asserts
cinderhaven_validator has no LOGIN and no members. It reports today's state
(every consumer on the superuser fails) and goes green at U12, when each repo
gets its own reader login.

The owner's one command, which opens and closes the Fly proxy and asks for nothing:

    powershell -ExecutionPolicy Bypass -File scripts\\check_consumer_credentials.ps1

It passes the proxy's port (MOVE_PROXY_PORT). With a port, the administrator login comes from this repo's .env,
read inside this process only, and a DATABASE_URL left in the shell is ignored. Without one, DATABASE_URL names the
instance (the harness, a rehearsal). The session is read-only either way.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg2
from psycopg2.extensions import make_dsn

import prod_guard
from check_no_postgres_login import awake_machine, printenv

# The host's allowed superusers, written out (owner, 2026-11-30). This file may not import generation/
# (tests/test_import_ban.py), so the list is repeated here; tests/test_truth_writer.py fails if the two differ.
PLATFORM_SUPERUSERS = frozenset({"postgres", "flypgadmin", "repmgr"})

ROOT = Path(__file__).resolve().parent.parent
FLEET_ROOT = Path.home() / "projects"
READ_MAP = FLEET_ROOT / "active" / "cinderhaven-data-realism" / "docs" / "consumers" / "CONSUMER-READ-MAP.md"
EXTRA = ("recall-blast-radius",)
# Repos that read only their own database on the cluster: reader membership is printed, not required; every other
# arm holds, and the credential must name this database. A named list that only shrinks (owner queue ruling
# 20261220-1900-U12-recall-login, for owner review).
OWN_DATABASE = {"recall-blast-radius": "recall_blast_radius"}  # recall D-018: never reads cinderhaven


def population(read_map: Path) -> list[str]:
    text = read_map.read_text(encoding="utf-8")
    names: list[str] = []
    for head, nxt in (("### A", "### B"), ("### B", "### C")):
        block = text[text.index(head):text.index(nxt)]
        names += re.findall(r"^\*\*`([\w.-]+)`\*\*", block, re.MULTILINE)
    return sorted(set(names) | set(EXTRA))


def _user_from_dsn(dsn: str) -> str | None:
    if "://" in dsn:
        return urlparse(dsn).username
    m = re.search(r"\buser=(\S+)", dsn)
    return m.group(1) if m else None


def _db_from_dsn(dsn: str) -> str | None:
    if "://" in dsn:
        return urlparse(dsn).path.lstrip("/") or None
    m = re.search(r"\bdbname=(\S+)", dsn)
    return m.group(1) if m else None


def env_keys(name: str) -> tuple[str, str] | None:
    """(user key, database key) for a repo whose code reads its login from keys of its own, from the script that writes them.

    dimension-weight-integrity's are its own names; price-point-architecture's DATABASE_URL is another project's database.
    """
    import create_consumer_logins as ccl  # here, not at the top: that script imports this one
    from create_writer_logins import WRITERS
    keys = {c.repo: ("POSTGRES_USER", "POSTGRES_DB") for c in ccl.CONSUMERS if c.keys == "pg"}
    keys |= {w.repo: (w.user_key, w.user_key.replace("USER", "NAME")) for w in WRITERS}
    return keys.get(name)


def _env_vals(path: Path) -> dict[str, str]:
    vals = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\s*(?:export\s+)?([A-Z_]+)\s*=\s*['\"]?([^'\"\n]*)", line)
        if m:
            vals[m.group(1)] = m.group(2).strip()
    return vals


def db_from_env_file(path: Path, keys: tuple[str, str] | None = None) -> str | None:
    vals = _env_vals(path)
    if keys:
        return vals.get(keys[1])
    if vals.get("DATABASE_URL"):
        return _db_from_dsn(vals["DATABASE_URL"])
    return vals.get("POSTGRES_DB") or vals.get("PGDATABASE")


def user_from_env_file(path: Path, keys: tuple[str, str] | None = None) -> str | None:
    vals = _env_vals(path)
    if keys:
        return vals.get(keys[0])
    if vals.get("DATABASE_URL"):
        return _user_from_dsn(vals["DATABASE_URL"])
    return vals.get("POSTGRES_USER") or vals.get("PGUSER")


def user_from_fly(repo: Path) -> tuple[str | None, str]:
    user, _, source = credential_from_fly(repo)
    return user, source


def credential_from_fly(repo: Path) -> tuple[str | None, str | None, str]:
    toml = (repo / "fly.toml").read_text(encoding="utf-8")
    m = re.search(r'^app\s*=\s*["\']([^"\']+)', toml, re.MULTILINE)
    if not m:
        return None, None, "fly.toml names no app"
    try:
        machine, asleep = awake_machine(["flyctl"], m.group(1))
        if machine is None:
            return None, None, f"Fly app {m.group(1)}: not read: {asleep}"
        dsn = printenv(["flyctl"], m.group(1), machine, "DATABASE_URL")
    except (subprocess.TimeoutExpired, OSError, ValueError) as e:  # one unreachable app is one FAIL line, not the end of the run
        return None, None, f"Fly app {m.group(1)}: not read ({type(e).__name__})"
    user = _user_from_dsn(dsn) if dsn else None
    db = _db_from_dsn(dsn) if dsn else None
    del dsn
    return user, db, f"Fly secret of {m.group(1)}" if user else f"Fly app {m.group(1)}: no DATABASE_URL read"


def find_repo(name: str, fleet_root: Path) -> Path | None:
    """The repo's working copy: for a login create_consumer_logins.py places, the folder it writes the .env to.

    Some repos have an old second checkout under active/, and its .env is not the one the login script moves.
    Every other repo keeps its live checkout in published/, so that one wins.
    """
    import create_consumer_logins as ccl  # here, not at the top: that script imports this one
    placed = {c.repo: c.env_file.parent.relative_to(ccl.PROJECTS) for c in ccl.CONSUMERS}
    if name in placed:
        repo = fleet_root / placed[name]
        return repo if (repo / ".git").exists() else None
    hits = [p for p in fleet_root.glob(f"*/{name}") if (p / ".git").exists()]
    return min(hits, key=lambda p: (p.parent.name != "published", p.parent.name), default=None)


def credential(name: str, fleet_root: Path, no_fly: bool) -> tuple[str | None, str | None, str]:
    """(login name, database, where it was read), or (None, None, why there is none)."""
    repo = find_repo(name, fleet_root)
    if repo is None:
        return None, None, "no working copy"
    source = ""
    if (repo / ".env").is_file():
        source = ".env"
        keys = env_keys(name)
        user = user_from_env_file(repo / ".env", keys)
        if user:
            return user, db_from_env_file(repo / ".env", keys), source
        if keys:
            return None, None, f".env has no {keys[0]}"
    if (repo / "fly.toml").is_file():
        if no_fly:
            return None, None, "Fly-secret credential not checked (--no-fly)"
        user, db, source = credential_from_fly(repo)
        if user:
            return user, db, source
    return None, None, f"no configured credential found ({source or 'no .env, no fly.toml'})"


def role_verdict(cur, user: str, own_db: str | None = None, cred_db: str | None = None) -> tuple[bool, str]:
    cur.execute("SELECT rolsuper, rolcanlogin FROM pg_roles WHERE rolname = %s", (user,))
    row = cur.fetchone()
    if row is None:
        return False, f"login {user!r} does not exist on this host"
    superuser, can_login = row
    cur.execute("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cinderhaven_reader') "
                "AND pg_has_role(%s, 'cinderhaven_reader', 'MEMBER')", (user,))
    reader = cur.fetchone()[0]
    cur.execute("SELECT CASE WHEN EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'truth') "
                "THEN has_schema_privilege(%s, 'truth', 'USAGE') END", (user,))
    truth = cur.fetchone()[0]
    detail = (f"login {user!r}: superuser={superuser}, reader member={reader}, "
              f"truth USAGE={'n/a (no truth schema)' if truth is None else truth}")
    if own_db is None:
        return bool(can_login and not superuser and reader and not truth), detail
    ok = bool(can_login and not superuser and not truth and cred_db == own_db)
    return ok, f"{detail}, database={cred_db!r} (own database {own_db}, D-018)"


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--read-map", type=Path, default=READ_MAP)
    p.add_argument("--fleet-root", type=Path, default=FLEET_ROOT)
    p.add_argument("--no-fly", action="store_true", help="do not read Fly secrets (report those repos as unchecked)")
    p.add_argument("--port", type=int, default=int(os.environ.get("MOVE_PROXY_PORT") or 0),
                   help="the Fly proxy's port; the administrator login then comes from --env-file")
    p.add_argument("--env-file", type=Path, default=ROOT / ".env")
    args = p.parse_args(argv)
    if args.port:
        from rotate_and_place import admin_creds  # here, not at the top: the harness path needs no .env reader
        c = admin_creds(args.env_file)
        admin = make_dsn(host="localhost", port=args.port, dbname=c["db"], user=c["user"], password=c["password"])
        del c
    else:
        admin = os.environ.get("DATABASE_URL")
    if not admin:
        print("Run scripts\\check_consumer_credentials.ps1, or set DATABASE_URL to the instance to check.", file=sys.stderr)
        return 2
    try:
        prod_guard.check(admin)
    except prod_guard.ProdDatabaseError as e:
        print(f"prod_guard: {e}\nFor production, set ALLOW_PROD_DB=1 for this run.", file=sys.stderr)
        return 1

    # Every credential is read before the connection opens: a Fly read can take two minutes, and the proxy drops an
    # idle connection.
    found = {name: credential(name, args.fleet_root, args.no_fly) for name in population(args.read_map)}

    results: list[tuple[str, bool, str]] = []
    try:
        conn = psycopg2.connect(admin, connect_timeout=10)
    except psycopg2.OperationalError as e:
        print(f"Could not log in as the administrator, so nothing was checked: {str(e).strip().splitlines()[-1]}",
              file=sys.stderr)
        return 1
    conn.set_session(readonly=True)
    try:
        with conn.cursor() as cur:
            for name, (user, cred_db, source) in found.items():
                if user is None:
                    results.append((name, False, source))
                    continue
                if user in PLATFORM_SUPERUSERS:
                    results.append((name, False, f"login {user!r} is a Fly-managed superuser the host allows; "
                                                 f"no consumer may connect as it [{source}]"))
                    continue
                ok, detail = role_verdict(cur, user, OWN_DATABASE.get(name), cred_db)
                results.append((name, ok, f"{detail} [{source}]"))
            cur.execute("SELECT rolcanlogin, (SELECT count(*) FROM pg_auth_members m WHERE m.roleid = r.oid) "
                        "FROM pg_roles r WHERE rolname = 'cinderhaven_validator'")
            row = cur.fetchone()
            if row is None:
                results.append(("cinderhaven_validator", False, "role absent: apply sql/truth_roles.sql first"))
            else:
                results.append(("cinderhaven_validator", not row[0] and row[1] == 0,
                                f"LOGIN={row[0]}, members={row[1]} (must be False, 0 on this host)"))
    finally:
        conn.close()

    fails = sum(1 for _, ok, _ in results if not ok)
    for name, ok, detail in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}")
    print(f"\n{len(results) - fails} pass, {fails} fail")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
