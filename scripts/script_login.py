"""The login each owner-run canon script connects as: its own reader, never `postgres` (plan U12).

DATABASE_URL from the caller wins (a local copy, the harness, the rehearsal). Without it, the script's own key is read
from this repo's .env, and only that key: the file also holds the administrator's password, which never enters the
environment. The key must name the script's own login, so pasting the postgres login there is refused. Nothing prompts.

scripts/create_platform_logins.ps1 (owner-run) creates the logins and writes the keys. PGPORT moves the port, for a
proxy that is not on 5432.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg2
from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
#: script -> (its login, its .env key)
SCRIPT_LOGINS = {s: (f"{s}_reader", f"{s.upper()}_DATABASE_URL")
                 for s in ("check_canonical", "export_revenue_truth", "query_canonical")}


def connect(script: str, **kwargs):
    if os.environ.get("DATABASE_URL"):
        return psycopg2.connect(os.environ["DATABASE_URL"], **kwargs)
    login, key = SCRIPT_LOGINS[script]
    url = dotenv_values(ENV_FILE).get(key) if ENV_FILE.is_file() else None
    if not url:
        raise SystemExit(f"{script}: no DATABASE_URL, and no {key} in {ENV_FILE}. "
                         "scripts/create_platform_logins.ps1 creates the login and writes the key.")
    if urlparse(url).username != login:
        raise SystemExit(f"{script}: {key} does not name this script's own login, {login}. Refusing.")
    if os.environ.get("PGPORT"):
        kwargs["port"] = os.environ["PGPORT"]
    return psycopg2.connect(url, **kwargs)
