"""Plan U12, step 1: every consumer repo in the path-4 population gets a login of its own, and its .env (or its
Fly secret) moves onto it. The owner runs this through scripts/create_consumer_logins.ps1, which opens and closes
the Fly proxy; no session runs it against production (owner queue rulebook, STOP 4).

The population is the read map's classes A and B plus recall-blast-radius (scripts/check_consumer_credentials.py's
`population()`, never retyped). Every repo in it is in exactly one of three lists below, and a test fails if the
read map and the lists disagree:
  CONSUMERS  gets a login here: a reader (member of cinderhaven_reader) or, where it writes its own schemas, a
             writer that owns them and is also a reader;
  DONE       has a login of its own already (created 2026-11-30 or by fleet-ops on 2026-12-18); where its live app
             holds that login and this PC's .env may not (MOVES), the .env is moved onto it;
  HELD       waits on something outside this script, with the reason.

In one run:
  1. reads the admin credential from the platform .env, inside this process only;
  2. surveys production and each repo: a login that already exists is skipped (this script creates, it never
     rotates); a repo whose .env is not gitignored, or whose DATABASE_URL points at another database, is "not
     ready" and left out of the plan, named. A missing DATABASE_URL is added, and where git ignores .env but not the
     copy kept beside it, .env.bak-* goes into that checkout's own .git/info/exclude; the plan says both;
     for each MOVES repo whose .env holds an administrator's login, reads the app's own login from inside the live app
     (waking it if it sleeps) and logs in with it once; the app and the database are not changed;
  3. backs the database up with pg_dump and checks the file reads back; stops if not;
  4. prints the plan, every login, grant, ownership change, .env key and Fly secret; asks for CREATE;
  5. re-surveys on a fresh connection and stops if anything changed since the plan;
  6. writes each repo's .env (a copy of the old file is kept beside it, gitignored), then in one transaction
     creates the logins (NOSUPERUSER, the server receives a SCRAM verifier only), grants CONNECT and
     cinderhaven_reader, hands each writer its schemas and their relations, and checks no new login has USAGE
     on truth; if the transaction fails, every .env is put back from its copy and nothing changed;
  7. sets each Fly secret (value on stdin), moves each MOVES repo's .env, then logs in with what every changed .env
     now holds and prints PASS/FAIL per repo. A moved .env that does not log in is put back.

In each repo's .env: a DATABASE_URL keeps its host, port and database and takes the new user and password; a repo
with no DATABASE_URL gets one at DEFAULT_HOST (a repo with a Fly secret does not: that secret is built from it); the
POSTGRES_USER / POSTGRES_PASSWORD pair is replaced. Any other key whose whole value is the superuser's password, and
any other *USER* key whose value is postgres, is removed (it would otherwise fail
scripts/check_no_postgres_login.py); a key that embeds that password or that user inside a longer value makes the
repo "not ready" instead, so nothing is guessed. No password or DSN is ever printed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlparse, urlunparse

import psycopg2
from dotenv import dotenv_values
from psycopg2 import sql

import prod_guard
from apply_truth_roles import scram_verifier
from check_consumer_credentials import PLATFORM_SUPERUSERS, READ_MAP, population
from check_no_postgres_login import ROLE, USER_KEY, users_in
from create_writer_logins import KIND, gitignored
from rotate_and_place import admin_creds, backup

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT.parent.parent
PUB = PROJECTS / "published"
CONFIRM = "CREATE"
READER = "cinderhaven_reader"
DEFAULT_HOST = "localhost:5432"  # where a new DATABASE_URL points, as each repo's README opens its Fly proxy


@dataclass(frozen=True)
class Consumer:
    repo: str
    login: str
    env_file: Path
    keys: str = "url"             # "url": DATABASE_URL; "pg": POSTGRES_USER / POSTGRES_PASSWORD
    owns: tuple = ()              # schemas the login owns (a writer); empty for a reader
    fly: tuple = ()               # (app, secret): a Fly secret that takes a DATABASE_URL on this login


def _r(repo: str, keys: str = "url", root: Path = PUB) -> Consumer:
    return Consumer(repo, repo.replace("-", "_") + "_reader", root / repo / ".env", keys)


CONSUMERS = [
    _r("channel-profitability-analysis"),
    _r("chargeback-prediction-model"),
    _r("contract-to-cash"),            # no longer a writer: its writer move deleted generate_dtc_payments.py (U19a)
    _r("otif-blind-spot"),
    _r("price-point-architecture", "pg", PROJECTS / "active"),  # analysis/readiness_gate.py: POSTGRES_USER/_PASSWORD
    _r("product-data-health-audit"),
    _r("retailer-deduction-recovery"),
    _r("retailer-scorecard-renegotiation-simulator"),
    _r("short-ship-cost"),
    _r("sku-rationalization-framework", "pg"),  # src/scoring/db.py: POSTGRES_USER/_PASSWORD (its PR 18, 2026-12-24)
    _r("slotmath-fair-share", "pg"),   # analysis/readiness_gate.py: POSTGRES_USER/_PASSWORD
    _r("trade-spend-data-diagnostic"),
    _r("trade-spend-leakage"),
    _r("where-the-money-comes-from"),
    # A writer (plan U4's role bullet): its loader and its dbt build write edi_raw, edi_staging and edi_marts.
    # Its workflow reads the password from the app's secret at run time, as it reads OPERATOR_PASSWORD today.
    Consumer("edi-reconciliation-tool", "edi_reconciliation_tool", PUB / "edi-reconciliation-tool" / ".env",
             "url", ("edi_raw", "edi_staging", "edi_marts"), ("edi-reconciliation-tool", "EDI_WRITER_DATABASE_URL")),
]

DONE = {
    "dimension-weight-integrity": "dimension_weight_integrity",         # writer, 2026-11-30
    "production-demand-forecast": "cinderhaven_demand_forecast",        # demoted, 2026-11-30
    "retail-velocity-decision-tool": "retail_velocity_decision_tool",   # demoted, 2026-11-30
    "the-question-engine": "the_question_engine_reader",                # fleet-ops, 2026-12-18 (ask-cinderhaven)
    "spinrate-sales-penetration": "spinrate_reader",                    # fleet-ops, 2026-12-18
    "voidfinder": "voidfinder_reader",                                  # fleet-ops, 2026-12-18
    # Its own database and its own login (recall D-016, D-018); no new login and no cinderhaven_reader membership
    # (owner queue ruling 20261220-1900-U12-recall-login, for owner review).
    "recall-blast-radius": "recall_blast_radius_app",
}

HELD: dict[str, str] = {}

#: DONE repos whose app reads DATABASE_URL and whose live app holds their login. fleet-ops moved the apps; four of the .env
#: files on this PC still held an administrator's login on 2026-12-24.
MOVES = [Consumer(r, DONE[r], PUB / r / ".env") for r in
         ("production-demand-forecast", "spinrate-sales-penetration", "the-question-engine", "voidfinder")]
KEPT = ".env.bak-*"


def keeps_a_copy(env_file: Path) -> bool:
    return gitignored(env_file.with_name(".env.bak-check"))


def ignore_the_copy(env_file: Path) -> None:
    """Tell this checkout's git to ignore the copy kept beside .env. Local to the checkout: nothing to commit."""
    if keeps_a_copy(env_file):
        return
    r = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"], cwd=env_file.parent, capture_output=True,
                       text=True, check=True)
    path = env_file.parent / r.stdout.strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(before + ("" if before.endswith("\n") or not before else "\n") + KEPT + "\n", encoding="utf-8")
    if not keeps_a_copy(env_file):
        raise RuntimeError(f"git still does not ignore {KEPT} in {env_file.parent}")


def survey_repo(c: Consumer, superpass: str, db: str) -> tuple[list[str], list[str]]:
    """(reasons it is not ready, keys holding the superuser's name or password that the placement removes)."""
    if not c.env_file.is_file():
        return [f"no .env at {c.env_file}"], []
    why, strip = [] if gitignored(c.env_file) else [".env is not gitignored"], []
    vals = dotenv_values(c.env_file)
    if c.keys == "url":
        url = vals.get("DATABASE_URL") or ""
        u = urlparse(url)
        if not url:
            if c.fly:
                why.append("DATABASE_URL missing, and the Fly secret is built from it")
        elif u.scheme not in ("postgres", "postgresql") or not u.hostname:
            why.append("DATABASE_URL is not a postgres URL")
        elif u.path.lstrip("/") != db:
            why.append(f"DATABASE_URL names database {u.path.lstrip('/')!r}, not {db}")
        own = ("DATABASE_URL",)
    else:
        own = ("POSTGRES_USER", "POSTGRES_PASSWORD")
    for k, v in vals.items():
        if k in own or not v:
            continue
        if (superpass and v.strip() == superpass) or (USER_KEY.search(k) and v.strip() == ROLE):
            strip.append(k)
        elif superpass and superpass in v:
            why.append(f"{k} embeds the superuser's password in a longer value; move it by hand first")
        elif ROLE in users_in(v):
            why.append(f"{k} connects as {ROLE} in a longer value; move it by hand first")
    del vals
    return why, strip


def survey(conn, consumers: list[Consumer], superpass: str, fly_apps: set[str] | None, db: str) -> dict:
    out = {"_problems": []}
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (READER,))
        if not cur.fetchone():
            out["_problems"].append(f"read role {READER} does not exist (apply sql/truth_roles.sql)")
        for c in consumers:
            st = {"skip": None, "not_ready": [], "strip": [], "schemas": {}, "adds": env_adds(c)}
            cur.execute("SELECT rolsuper FROM pg_roles WHERE rolname = %s", (c.login,))
            if cur.fetchone():
                st["skip"] = f"login {c.login} already exists; this script creates, it does not rotate"
                out[c.repo] = st
                continue
            st["not_ready"], st["strip"] = survey_repo(c, superpass, db)
            if c.fly and fly_apps is not None and c.fly[0] not in fly_apps:
                st["not_ready"].append(f"Fly app {c.fly[0]} not found")
            for s in c.owns:
                cur.execute("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = %s", (s,))
                row = cur.fetchone()
                if row is None:
                    st["not_ready"].append(f"schema {s} does not exist")
                    continue
                cur.execute("SELECT c.relname, c.relkind, pg_get_userbyid(c.relowner) FROM pg_class c "
                            "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s "
                            "AND c.relkind IN ('r','p','v','m','S') "
                            "AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid "
                            "AND d.deptype IN ('a','i') AND d.classid = 'pg_class'::regclass) ORDER BY 1", (s,))
                st["schemas"][s] = {"owner": row[0], "relations": [tuple(r) for r in cur.fetchall()]}
            out[c.repo] = st
    conn.rollback()
    return out


def env_adds(c: Consumer) -> list[str]:
    """What the placement adds to the repo's folder besides the login, for the plan."""
    if not c.env_file.is_file():
        return []
    out = []
    if not keeps_a_copy(c.env_file):
        out.append(f"git does not ignore the kept copy: {KEPT} added to this checkout's .git/info/exclude")
    return out


def survey_moves(moves: list[Consumer], superpass: str, db: str) -> dict:
    """Each MOVES repo's .env: already on its login ("skip"), to be moved, or not ready. Reads no Fly app."""
    out = {}
    for m in moves:
        st = {"skip": None, "not_ready": [], "strip": [], "adds": env_adds(m)}
        user = creds_from_env(m)[0] if m.env_file.is_file() else None
        if user == m.login:
            st["skip"] = f".env already connects as {m.login}"
        else:
            st["not_ready"], st["strip"] = survey_repo(m, superpass, db)
            if user and user not in PLATFORM_SUPERUSERS:
                st["not_ready"].append(f".env connects as {user}, which is neither {m.login} nor an administrator")
        out[m.repo] = st
    return out


def app_credential(flyctl: list[str], m: Consumer, db: str) -> tuple[str | None, str]:
    """(the password the live app connects with, "") or (None, why not). Wakes the app: Fly runs no command in one that sleeps."""
    toml = m.env_file.with_name("fly.toml")
    found = re.search(r'^app\s*=\s*["\']([^"\']+)', toml.read_text(encoding="utf-8"), re.MULTILINE) if toml.is_file() else None
    if not found:
        return None, "fly.toml names no app"
    app = found.group(1)

    def fly(*args):
        return subprocess.run([*flyctl, *args, "-a", app], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    try:
        machines = json.loads(fly("machine", "list", "--json").stdout or "[]")
        if not machines:
            return None, f"Fly app {app} has no machine"
        machine = next((x for x in machines if x["state"] == "started"), None) or machines[0]
        if machine["state"] != "started" and fly("machine", "start", machine["id"]).returncode != 0:
            return None, f"Fly app {app} did not start"
        for _ in range(3):  # a machine reports started a moment before it takes a command
            r = fly("ssh", "console", "--machine", machine["id"], "-C", "printenv DATABASE_URL")
            url = next((ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith("postgres")), "")
            if url:
                break
            time.sleep(3)
    except (subprocess.TimeoutExpired, OSError, ValueError) as e:
        return None, f"Fly app {app}: not read ({type(e).__name__})"
    u = urlparse(url)
    if not u.username or not u.password:
        return None, f"Fly app {app}: no DATABASE_URL read"
    if unquote(u.username) != m.login:
        return None, f"Fly app {app} connects as {unquote(u.username)}, not {m.login}"
    if u.path.lstrip("/") != db:
        return None, f"Fly app {app} uses database {u.path.lstrip('/')!r}, not {db}"
    return unquote(u.password), ""


def ready(consumers: list[Consumer], s: dict) -> list[Consumer]:
    return [c for c in consumers if not s[c.repo]["skip"] and not s[c.repo]["not_ready"]]


def print_plan(consumers: list[Consumer], s: dict, db: str, moves: list[Consumer] = ()) -> None:
    go = ready(consumers, s)
    print(f"\nThe plan: {len(go)} login(s) to create in one transaction, {len(ready(moves, s))} .env file(s) to move onto a "
          "login that exists")
    for c in go:
        st = s[c.repo]
        print(f"\n  {c.repo}")
        print(f"    CREATE ROLE {c.login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE (SCRAM verifier only)")
        print(f"    GRANT CONNECT ON DATABASE {db}; GRANT {READER} TO {c.login}")
        for schema, info in st["schemas"].items():
            print(f"    ALTER SCHEMA {schema} OWNER: {info['owner']} -> {c.login}; GRANT USAGE, CREATE")
            for name, kind, owner in info["relations"]:
                print(f"    ALTER {KIND[kind]} {schema}.{name} OWNER: {owner} -> {c.login}")
        print(f"    .env: {env_keys_written(c, db)} in {c.env_file} (old file kept beside it)")
        print_env_changes(st)
        if c.fly:
            print(f"    Fly: {c.fly[1]} on {c.fly[0]} (a DATABASE_URL on {c.login}; the app restarts)")
    for m in ready(moves, s):
        print(f"\n  {m.repo}\n    {m.login} exists and its live app uses it; nothing changes in the database or on Fly")
        print(f"    .env: {env_keys_written(m, db)} in {m.env_file} (old file kept beside it)")
        print_env_changes(s[m.repo])
    skipped = [(c, s[c.repo]["skip"]) for c in (*consumers, *moves) if s[c.repo]["skip"]]
    waiting = [(c, "; ".join(s[c.repo]["not_ready"])) for c in (*consumers, *moves) if s[c.repo]["not_ready"]]
    for title, rows in (("Skipped", skipped), ("Not ready, left out", waiting)):
        if rows:
            print(f"\n  {title}:")
            for c, why in rows:
                print(f"    {c.repo}: {why}")
    print("\n  Not in this script: " + ", ".join(f"{r} (done: {l})" for r, l in DONE.items()
                                                 if r not in {m.repo for m in moves}))
    for r, why in HELD.items():
        print(f"  Held: {r}: {why}")


def env_keys_written(c: Consumer, db: str) -> str:
    if c.keys != "url":
        return "POSTGRES_USER, POSTGRES_PASSWORD"
    if dotenv_values(c.env_file).get("DATABASE_URL"):
        return "DATABASE_URL (user and password; host, port and database kept)"
    return f"adds DATABASE_URL (it has none), at {DEFAULT_HOST}/{db},"


def print_env_changes(st: dict) -> None:
    for line in st["adds"]:
        print(f"    {line}")
    if st["strip"]:
        print(f"    .env: removes {', '.join(st['strip'])} (the superuser's name or password)")


def apply(conn, consumers: list[Consumer], s: dict, passwords: dict[str, str], db: str) -> None:
    with conn.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '15s'")
        for c in consumers:
            login = sql.Identifier(c.login)
            cur.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(
                login, sql.Literal(scram_verifier(passwords[c.login]))))
            cur.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(db), login))
            cur.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(READER), login))
            for schema, info in s[c.repo]["schemas"].items():
                sid = sql.Identifier(schema)
                cur.execute(sql.SQL("ALTER SCHEMA {} OWNER TO {}").format(sid, login))
                cur.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA {} TO {}").format(sid, login))
                for name, kind, _ in info["relations"]:
                    cur.execute(sql.SQL("ALTER {} {}.{} OWNER TO {}").format(
                        sql.SQL(KIND[kind]), sid, sql.Identifier(name), login))
            cur.execute("SELECT CASE WHEN EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'truth') "
                        "THEN has_schema_privilege(%s, 'truth', 'USAGE') ELSE false END", (c.login,))
            if cur.fetchone()[0]:
                raise RuntimeError(f"{c.login} would hold USAGE on truth")
    conn.commit()


def with_login(url: str, user: str, password: str) -> str:
    u = urlparse(url)
    host = u.hostname if ":" not in (u.hostname or "") else f"[{u.hostname}]"
    netloc = f"{quote(user, safe='')}:{quote(password, safe='')}@{host}" + (f":{u.port}" if u.port else "")
    return urlunparse(u._replace(netloc=netloc))


def place(c: Consumer, password: str, strip: list[str], stamp: str, db: str) -> Path:
    """Rewrite the repo's .env, keeping every other line; returns the kept copy."""
    kept = c.env_file.with_name(f".env.bak-{stamp}")
    shutil.copy2(c.env_file, kept)
    vals = dotenv_values(c.env_file)
    drop = set(strip) | ({"DATABASE_URL"} if c.keys == "url" else {"POSTGRES_USER", "POSTGRES_PASSWORD"})
    lines = [ln for ln in c.env_file.read_text().splitlines()
             if ln.split("=", 1)[0].strip().removeprefix("export ").strip() not in drop]
    if c.keys == "url":
        url = vals.get("DATABASE_URL") or f"postgresql://{DEFAULT_HOST}/{db}"
        lines.append(f"DATABASE_URL={with_login(url, c.login, password)}")
    else:
        lines += [f"POSTGRES_USER={c.login}", f"POSTGRES_PASSWORD={password}"]
    del vals
    c.env_file.write_text("\n".join(lines) + "\n")
    return kept


def set_fly(flyctl: list[str], c: Consumer, password: str, db_url: str) -> tuple[bool, str]:
    app, name = c.fly
    value = with_login(db_url, c.login, password)
    r = subprocess.run([*flyctl, "secrets", "import", "-a", app], input=f"{name}={value}\n", text=True,
                       capture_output=True)
    del value
    return r.returncode == 0, f"{name} on {app}" + ("" if r.returncode == 0 else " NOT SET (flyctl failed)")


def creds_from_env(c: Consumer) -> tuple[str | None, str | None]:
    vals = dotenv_values(c.env_file)
    if c.keys == "url":
        u = urlparse(vals.get("DATABASE_URL") or "")
        return (unquote(u.username) if u.username else None), (unquote(u.password) if u.password else None)
    return vals.get("POSTGRES_USER"), vals.get("POSTGRES_PASSWORD")


def verify(host: str, port: int, c: Consumer, db: str, password: str | None = None) -> tuple[bool, str]:
    """Log in with what the repo's .env now holds (at the proxy's host and port) and check the login's shape. With a
    password, log in as c.login with that one instead: a MOVES login, before its .env is touched."""
    user, password = (c.login, password) if password else creds_from_env(c)
    try:
        conn = psycopg2.connect(host=host, port=port, dbname=db, user=user, password=password, connect_timeout=10)
    except psycopg2.OperationalError as e:
        return False, f"could not log in ({str(e).splitlines()[-1].strip()})"
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT rolsuper, pg_has_role(current_user, %s, 'MEMBER') FROM pg_roles "
                        "WHERE rolname = current_user", (READER,))
            su, member = cur.fetchone()
            cur.execute("SELECT CASE WHEN EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'truth') "
                        "THEN has_schema_privilege('truth', 'USAGE') ELSE false END")
            truth = cur.fetchone()[0]
            cur.execute("SELECT has_schema_privilege('raw', 'USAGE')")
            reads_raw = cur.fetchone()[0]
            owns_all = True
            for s in c.owns:
                cur.execute(sql.SQL("CREATE TABLE {}.u12_probe (x int)").format(sql.Identifier(s)))
                cur.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                            "WHERE n.nspname = %s AND pg_get_userbyid(c.relowner) <> current_user", (s,))
                owns_all &= cur.fetchone()[0] == 0
        conn.rollback()  # the probe tables never land
    finally:
        conn.close()
    ok = user == c.login and not su and member and not truth and reads_raw and owns_all
    return ok, (f"logged in as {user}, superuser={su}, reader member={member}, truth USAGE={truth}, "
                f"reads raw={reads_raw}" + (f", owns {', '.join(c.owns)}={owns_all}" if c.owns else ""))


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=int(os.environ.get("MOVE_PROXY_PORT", "15434")))
    p.add_argument("--env-file", type=Path, default=ROOT / ".env")
    p.add_argument("--read-map", type=Path, default=READ_MAP)
    p.add_argument("--only", action="append", default=[], help=argparse.SUPPRESS)      # tests: a subset
    p.add_argument("--repo-env", action="append", default=[], help=argparse.SUPPRESS)  # tests: repo=path
    p.add_argument("--projects", type=Path, default=PROJECTS, help=argparse.SUPPRESS)  # the rehearsal's folders
    p.add_argument("--flyctl", default="flyctl", help=argparse.SUPPRESS)               # tests: "python|fake"
    p.add_argument("--fake-pg", default="", help=argparse.SUPPRESS)
    p.add_argument("--backup-dir", type=Path, default=ROOT, help=argparse.SUPPRESS)
    p.add_argument("--host", default="localhost", help=argparse.SUPPRESS)
    args = p.parse_args(argv)

    pop = set(population(args.read_map))
    listed = {c.repo for c in CONSUMERS} | set(DONE) | set(HELD)
    if pop != listed and not args.only:
        print("STOP: the read map's population and this script's lists differ. Nothing changed.")
        print(f"  in the map, not here: {sorted(pop - listed)}\n  here, not in the map: {sorted(listed - pop)}")
        return 1

    paths = {c.repo: args.projects / c.env_file.relative_to(PROJECTS) for c in (*CONSUMERS, *MOVES)}
    paths.update((repo, Path(path)) for repo, path in (pair.split("=", 1) for pair in args.repo_env))
    consumers, moves = ([replace(c, env_file=paths[c.repo]) for c in group if not args.only or c.repo in args.only]
                        for group in (CONSUMERS, MOVES))

    creds = admin_creds(args.env_file)
    admin = f"host={args.host} port={args.port} dbname={creds['db']} user={creds['user']} password={creds['password']}"
    try:
        prod_guard.check(admin)
    except prod_guard.ProdDatabaseError as e:
        print(f"prod_guard: {e}", file=sys.stderr)
        return 1

    flyctl = args.flyctl.split("|")
    fly_apps = None
    if any(c.fly for c in consumers):
        r = subprocess.run([*flyctl, "apps", "list", "--json"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL)
        fly_apps = {a.get("Name") or a.get("name") for a in json.loads(r.stdout or "[]")} if r.returncode == 0 else set()

    conn = psycopg2.connect(admin, connect_timeout=10)
    try:
        s = survey(conn, consumers, creds["password"], fly_apps, creds["db"])
    finally:
        conn.close()  # not held through the backup and the prompt: the proxy drops an idle connection
    if s["_problems"]:
        print("STOP: " + "; ".join(s["_problems"]) + ". Nothing changed.")
        return 1
    s.update(survey_moves(moves, creds["password"], creds["db"]))
    before = json.loads(json.dumps({m.repo: s[m.repo] for m in moves}))
    app_passwords = {}
    for m in ready(moves, s):
        print(f"Reading the live app's own login for {m.repo} (up to two minutes) ...", flush=True)
        password, why = app_credential(flyctl, m, creds["db"])
        if password:
            works, detail = verify(args.host, args.port, m, creds["db"], password)
            why = "" if works else f"the live app's login does not pass: {detail}"
        if why:
            s[m.repo]["not_ready"].append(why)
        else:
            app_passwords[m.login] = password
    go, move = ready(consumers, s), ready(moves, s)
    if not go and not move:
        print_plan(consumers, s, creds["db"], moves)
        print("\nNothing to create or move. Nothing changed.")
        return 0 if all(s[c.repo]["skip"] for c in (*consumers, *moves)) else 1

    if go:
        out = args.backup_dir / f"backup-prod-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.dump"
        print(f"\nBacking up the database to {out.name} (a few minutes) ...", flush=True)
        ok, detail = backup(creds, args.port, out, args.fake_pg)
        if not ok:
            print(f"STOP: backup failed: {detail}. Nothing changed.")
            return 1
        print(f"Backup: {detail}")
    else:
        print("\nNo backup: this plan changes nothing in the database.")
    print_plan(consumers, s, creds["db"], moves)
    left_out = [c.repo for c in (*consumers, *moves) if s[c.repo]["not_ready"]]
    if left_out:
        print(f"\n  WARNING: {len(left_out)} project(s) are left out of this plan: {', '.join(left_out)}. Go-live step 3 will "
              "fail on them. Press Enter to stop here and have them fixed first.")
    if input(f"\nType {CONFIRM} to do this: ").strip() != CONFIRM:
        print("Not confirmed: nothing changed.")
        return 1

    passwords = {c.login: secrets.token_urlsafe(32) for c in go}
    fly_urls = {c.repo: dotenv_values(c.env_file).get("DATABASE_URL") for c in go if c.fly}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    conn = psycopg2.connect(admin, connect_timeout=10)
    kept: dict[str, Path] = {}
    try:
        if survey(conn, consumers, creds["password"], fly_apps, creds["db"]) != {k: v for k, v in s.items() if k not in before} \
                or survey_moves(moves, creds["password"], creds["db"]) != before:
            print("STOP: production or a repo changed between the plan above and the confirmation. Nothing "
                  "changed; run the script again for a fresh plan.")
            return 1
        try:
            for c in go:
                ignore_the_copy(c.env_file)
                kept[c.repo] = place(c, passwords[c.login], s[c.repo]["strip"], stamp, creds["db"])
            apply(conn, go, s, passwords, creds["db"])
        except Exception as e:  # noqa: BLE001 - any failure rolls the transaction back and restores every .env
            try:
                conn.rollback()
            except psycopg2.Error:
                pass  # a lost connection never committed
            for c in go:
                if c.repo in kept:
                    shutil.copy2(kept[c.repo], c.env_file)
                    kept[c.repo].unlink()
            print(f"FAILED, rolled back, every .env put back, nothing changed: {str(e).strip().splitlines()[0]}")
            return 1
        print("Committed.")
    finally:
        conn.close()

    results = []
    for c in go:
        if c.fly:
            results.append((f"{c.repo} (Fly)", *set_fly(flyctl, c, passwords[c.login], fly_urls[c.repo])))
        results.append((c.repo, *verify(args.host, args.port, c, creds["db"])))
    for m in move:
        try:
            ignore_the_copy(m.env_file)
            copy = place(m, app_passwords[m.login], s[m.repo]["strip"], stamp, creds["db"])
        except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
            results.append((m.repo, False, f"its .env was not moved ({type(e).__name__}); the old file is as it was or beside it"))
            continue
        ok, detail = verify(args.host, args.port, m, creds["db"])
        if not ok:
            shutil.copy2(copy, m.env_file)
            copy.unlink()
            detail += "; its .env was put back"
        results.append((m.repo, ok, detail))
    del passwords, app_passwords
    print()
    for name, ok, detail in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}")
    if left_out:
        print(f"\n  Not done (not ready): {', '.join(left_out)}. Fix each as printed above and run again.")
    return 0 if all(ok for _, ok, _ in results) and not left_out else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
