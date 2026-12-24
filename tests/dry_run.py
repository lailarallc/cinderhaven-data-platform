"""The rebuild job's dry run (deploy-costing.yml, target: dry-run), and the read of what the job is connected to.

    python tests/dry_run.py stand-in      # the runner's own PostgreSQL made to look like production, with test logins
    python tests/dry_run.py logins before # what each project's login reads, written down; then `logins after` the rebuild
    python tests/dry_run.py target LOGIN  # who and where PG* points now; fails unless it is what TARGET says

`stand-in` is tests/rehearse_u12.py's: the pre-regen tables, the consumers' schemas, and the logins made by
create_consumer_logins.py itself, checked by check_consumer_credentials.py, and create_platform_logins.py's own survey and
apply, in the go-live checklist's order. Each login gets a password of its own from the job's DRY_ variables, so a
step given the wrong login's password fails as it would in production. They open a database that lives on one runner for one
run, so they are plain words in the workflow, as ci.yml's are, and nothing has to be stored or masked.

`logins after` logs in as every project with the password it had before the rebuild and fails if one lost anything: after the
rebuild, then after --retire's changes and one of Dagster's daily builds. Last it takes one project's read right away and
fails unless that shows, so a check that sees nothing cannot pass.

`target` reads the server, not the settings. A dry run must be on the server this runner started: same system
identifier as the data folder on its disk, no `flypgadmin` role (every Fly Postgres has it), nothing listening on 5432
where the tunnel would be, and no Fly token in reach. A production run must find `flypgadmin`.
"""
from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import psycopg2

import harness
import local_db

TUNNEL_PORT = 5432
#: Each login the job uses, and the job variable that holds its dry-run password.
PASSWORDS = {"cinderhaven_ci_reader": "DRY_READER", "cinderhaven_rebuild": "DRY_REBUILD",
             "cinderhaven_preserve_hash": "DRY_PRESERVE"}
PROJECT = "DRY_PROJECT"  # Dagster's; each project's own is in the stand-in .env step 2 wrote
BEFORE = Path(tempfile.gettempdir()) / "project_logins_before.json"  # relation names, no value


def stand_in() -> int:
    import rehearse_u12 as r
    vals = dict(harness.harness_values(), HARNESS_PG_DB="postgres")
    harness.guard(vals)
    first = secrets.token_hex(16)
    r.build_stand_in(vals, first)
    r.make_project_logins(vals, first)
    r.make_logins(vals, first)
    if not all(ok for _, ok, _ in r.results):
        return 1
    with r.conn_for(vals) as c, c.cursor() as cur:
        cur.execute("DROP VIEW edi_staging.stg_platform_orders")  # production has none (read 2026-12-22); the guard refuses one
        for login, name in PASSWORDS.items():
            cur.execute(f"ALTER ROLE {login} PASSWORD %s", (os.environ[name],))
        cur.execute(f"ALTER ROLE {r.DAGSTER} PASSWORD %s", (os.environ[PROJECT],))
    c.close()
    print(f"stand-in ready on port {vals['HARNESS_PG_PORT']}; {len(PASSWORDS)} test logins, a password each")
    return 0


def logins(when: str) -> int:
    import rehearse_u12 as r
    vals, pw = dict(harness.harness_values(), HARNESS_PG_DB="postgres"), os.environ[PROJECT]
    harness.guard(vals)
    now = r.project_access(vals)
    if when == "before":
        BEFORE.write_text(json.dumps(now))
        print(f"{len(now)} project logins, made before the rebuild; reads each: {sorted({len(a['reads']) for a in now.values()})}")
        return 0 if all(a["in"] and a["reads"] for a in now.values()) else 1
    was = json.loads(BEFORE.read_text())
    r.note_access("the projects' logins after the rebuild", was, now)
    with r.conn_for(vals) as c, c.cursor() as cur:
        r.cpl.hand_back(cur)
    c.close()
    r.note("Dagster's daily build after --retire's changes", *r.dagster_build(vals, pw))
    r.note_access("the projects' logins after --retire's changes and a daily build", now, r.project_access(vals))
    with r.conn_for(vals) as c, c.cursor() as cur:
        cur.execute(f"REVOKE cinderhaven_reader FROM {r.PROJECTS[0]}")
    c.close()
    lost = r.access_lost(now, r.project_access(vals))
    r.note("one project's read right taken away shows here", bool(lost) and all(x.startswith(r.PROJECTS[0] + " ") for x in lost),
           f"{len(lost)} losses named, all its own")
    return 0 if all(ok for _, ok, _ in r.results) else 1


def problems(target: str, seen: dict) -> list[str]:
    """Why what the job is connected to is not what `target` says; empty when it is."""
    if target == "production":
        return [] if seen["flypgadmin"] else ["production has a flypgadmin role and this server has none"]
    if target != "dry-run":
        return [f"no such target: {target!r}"]
    out = []
    if seen["flypgadmin"]:
        out.append("this server has a flypgadmin role: it is a Fly Postgres")
    if seen["port"] == TUNNEL_PORT:
        out.append(f"port {TUNNEL_PORT} is the tunnel's")
    if seen["tunnel_open"]:
        out.append(f"something listens on {TUNNEL_PORT}, where the tunnel to production would be")
    if seen["fly_token"]:
        out.append("a Fly token is in this step's environment")
    if not seen["identifier"] or seen["identifier"] != seen["own_identifier"]:
        out.append("the server is not the one this runner started")
    return out


def _listening(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
        return True
    except OSError:
        return False


def _own_identifier(port: int) -> str:
    """The system identifier in the data folder on this machine's disk, or '' when there is no such folder."""
    d = local_db.data_dir(str(port))
    if not d.exists():
        return ""
    r = subprocess.run([local_db.tool("pg_controldata"), "-D", str(d)], capture_output=True, text=True,
                       env={**os.environ, "LC_ALL": "C"})
    return next((ln.split(":")[1].strip() for ln in r.stdout.splitlines() if ln.startswith("Database system identifier")), "")


def read_target(conn, dry: bool) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT session_user, current_database(), host(inet_server_addr()), inet_server_port(), "
                    "current_setting('server_version'), (SELECT coalesce(datcollate, '') FROM pg_database "
                    "WHERE datname = current_database()), EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'flypgadmin')")
        user, db, addr, _, version, sorts, fly = cur.fetchone()
        identifier = ""
        if dry:
            cur.execute("SELECT system_identifier::text FROM pg_control_system()")
            identifier = cur.fetchone()[0]
    port = conn.info.port
    return {"user": user, "db": db, "addr": addr, "port": port, "version": version, "sorts": sorts, "flypgadmin": fly,
            "identifier": identifier, "own_identifier": _own_identifier(port) if dry else "", "tunnel_open": _listening(TUNNEL_PORT),
            "fly_token": bool(os.environ.get("FLY_API_TOKEN") or os.environ.get("FLY_ACCESS_TOKEN"))}


def target(login: str) -> int:
    want = os.environ.get("TARGET", "")
    conn = psycopg2.connect("", connect_timeout=10)  # PG* and nothing else, as psql reads them
    conn.set_session(readonly=True)
    seen = read_target(conn, want != "production")
    conn.close()
    print(f"target: {want}\n  login {seen['user']}, database {seen['db']}, PostgreSQL {seen['version']}, sorts as {seen['sorts']}")
    print(f"  dialled {os.environ.get('PGHOST')}:{seen['port']}; the server's own address {seen['addr']}")
    print(f"  flypgadmin role: {seen['flypgadmin']}; a listener on {TUNNEL_PORT}: {seen['tunnel_open']}; Fly token here: {seen['fly_token']}")
    if want != "production":
        print(f"  server identifier {seen['identifier']}; the data folder on this runner's disk {seen['own_identifier'] or 'none'}")
    bad = problems(want, seen)
    if seen["user"] != login:
        bad.append(f"connected as {seen['user']}, not {login}")
    for b in bad:
        print(f"::error::{b}")
    print("REFUSED" if bad else f"This is the {want} server.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("the rebuild's dry run")
    if sys.argv[1:] == ["stand-in"]:
        sys.exit(stand_in())
    if sys.argv[1:] in (['logins', 'before'], ['logins', 'after']):
        sys.exit(logins(sys.argv[2]))
    if len(sys.argv) == 3 and sys.argv[1] == "target":
        sys.exit(target(sys.argv[2]))
    print(__doc__)
    sys.exit(2)
