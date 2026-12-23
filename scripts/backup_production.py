"""Back production up before the rebuild, and prove the file is whole (go-live step 5). Reads only.

The owner runs scripts/backup_production.ps1, which opens and closes the Fly proxy; no session runs it against
production. In one run:
  1. the administrator login is read from the platform .env, inside this process only;
  2. pg_dump writes backup-prod-<time>.dump (gitignored) in the platform folder: every schema of the database;
  3. pg_restore reads the whole file back, not only its table of contents, so a file cut short is caught;
  4. the file must hold the data of as many tables as the database has.
If any of these fails, the file is deleted: a dump left lying about looks like a backup.
Logins and their passwords are not in the file. They belong to the server, not to the database.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extensions import make_dsn

import prod_guard
from rotate_and_place import ROOT, admin_creds, backup, pg_command

TABLES = ("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relkind = 'r' "
          "AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema' AND NOT EXISTS (SELECT 1 FROM pg_depend d "
          "WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e')")


def whole(out: Path) -> tuple[bool, int]:
    """(every block of the file reads back, the number of tables whose data it holds)."""
    restore = pg_command("pg_restore")
    full = subprocess.run([*restore, "-f", os.devnull, str(out)], stdin=subprocess.DEVNULL, capture_output=True)
    toc = subprocess.run([*restore, "--list", str(out)], stdin=subprocess.DEVNULL, capture_output=True)
    held = sum(" TABLE DATA " in line for line in toc.stdout.decode(errors="replace").splitlines())
    return full.returncode == 0 and toc.returncode == 0, held


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=int(os.environ.get("MOVE_PROXY_PORT") or 0), help="the Fly proxy's port")
    p.add_argument("--env-file", type=Path, default=ROOT / ".env", help=argparse.SUPPRESS)
    p.add_argument("--backup-dir", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if not args.port:
        print("Run scripts\\backup_production.ps1; it opens the proxy this needs.", file=sys.stderr)
        return 2
    creds = admin_creds(args.env_file)
    dsn = make_dsn(host="localhost", port=args.port, dbname=creds["db"], user=creds["user"], password=creds["password"])
    try:
        prod_guard.check(dsn)
    except prod_guard.ProdDatabaseError as e:
        print(f"prod_guard: {e}", file=sys.stderr)
        return 1
    try:
        conn = psycopg2.connect(dsn, connect_timeout=10)
    except psycopg2.OperationalError as e:
        print(f"STOP: could not log in, so there is no backup: {str(e).strip().splitlines()[-1]}")
        return 1
    conn.set_session(readonly=True)
    with conn.cursor() as cur:
        cur.execute(TABLES)
        tables = cur.fetchone()[0]
    conn.close()  # not held through the dump: the proxy drops an idle connection

    out = args.backup_dir / f"backup-prod-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.dump"
    print(f"Backing up {tables} tables. This takes a few minutes ...", flush=True)
    ok, detail = backup(creds, args.port, out)
    if ok:
        read, held = whole(out)
        if not read:
            ok, detail = False, "the file does not read back to its end"
        elif held != tables:
            ok, detail = False, f"the file holds {held} tables' data and the database has {tables}"
    if not ok:
        out.unlink(missing_ok=True)
        print(f"STOP: there is no backup: {detail}. The file was deleted.")
        return 1
    print(f"Backup: {detail}, to its end. All {tables} tables are in it.\nThe file: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
