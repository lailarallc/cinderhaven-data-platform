"""Plan U12: before the `postgres` superuser's password rotates, nothing may still log in as `postgres`.

THE OWNER RUNS THIS; no session does: it reads .env files and Fly secrets (owner queue rulebook, STOP 4).
The rotation itself is fleet-ops' `rotation/rotate_db_superuser.py`; this is the check that must pass first
(owner, 2026-12-17; spec DECISIONS, known exposure of that date: "a check fails if any .env in the portfolio,
any Fly app's secret or any workflow still authenticates as postgres").

Three arms. Every finding is a FAIL; nothing is skipped, and a place the check cannot read is a FAIL, not a pass.

  1. .env files. Every `.env` and `.env.*` (not `.env.example`) under fleet-ops' scan roots
     (rotation/targets.json), in any folder that is not a dependency or VCS folder. A file fails when a
     connection URL in it names user `postgres`, when a user key (`*USER*`) is `postgres`, or when any value
     equals the superuser's current password (read in this process from the source .env targets.json names,
     never printed). The source .env itself is the administrator's one place and is exempt by name.
     Kept copies (`.env.bak-*`) fail too, with a note: delete each once its repo runs on its own login.
  2. Fly secrets. Every app `flyctl apps list` shows, except the database app itself. An app with a secret
     whose name looks like a database credential (DATABASE_URL, or a name holding PG, POSTGRES or DB) is read
     from inside its machine (`flyctl ssh console -C printenv NAME`), as scripts/check_consumer_credentials.py
     does; only the user name, and whether the value equals the superuser's password, is kept. Fly runs no command
     in an app that is asleep, so one that sleeps by itself is woken first, and goes back to sleep by itself. One that
     does not (switched off by hand, or a scheduled job, which starting would run) is left alone. An app that
     cannot be read is a FAIL ("not read").
  3. Workflows. Every `.github/workflows/*.yml|yaml` under the scan roots. A workflow fails when it names the
     database app's own superuser secrets (OPERATOR_PASSWORD, SU_PASSWORD), or when a workflow, job or step
     environment, or a connection string in a step, sets user `postgres` for a connection that is not a
     service container the job declares (a scratch instance on the runner is not production). So does
     `flyctl postgres connect` with no user named, or with `postgres` named: with none, flyctl passes `postgres`, and the database app supplies its password.
  4. Code, in the path-4 population only (the read map's classes A and B, and recall-blast-radius): tracked source
     that hardcodes user `postgres` (`user="postgres"`), names it in a connection URL, or falls back to it when no
     user is set (`getenv("..USER..", "postgres")`, `env.PGUSER || "postgres"`, `${PGUSER:-postgres}`, dbt's
     `env_var(...)`), on one line or across several, or that runs `flyctl postgres connect` with no user, or `postgres`, named. Test files are left out; workflows are arm 3's. A fallback is a FAIL too: a repo whose .env loses its user key would
     connect as the superuser again, with the password the rotation hands every .env that holds it.

    python scripts/check_no_postgres_login.py                 # the whole portfolio
    python scripts/check_no_postgres_login.py --no-fly        # .env and workflows only (Fly reported unchecked)

No password, DSN or secret value is printed. Exit 0 only when every arm passes.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import yaml
from dotenv import dotenv_values

FLEET_ROOT = Path.home() / "projects"
TARGETS = FLEET_ROOT / "active" / "fleet-ops" / "rotation" / "targets.json"
ROLE = "postgres"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", "site-packages", "renv", ".Rproj.user"}
SUPER_SECRETS = ("OPERATOR_PASSWORD", "SU_PASSWORD")
CRED_SECRET = re.compile(r"DATABASE_URL|PG|POSTGRES|(^|_)DB(_|$)", re.I)
USER_KEY = re.compile(r"USER", re.I)
URL_USER = re.compile(r"postgres(?:ql)?://([^:@/\s]+)", re.I)
KV_USER = re.compile(r"(?:^|\s)user=([^\s'\"]+)")
DASH_U = re.compile(r"(?:^|\s)-U\s*([^\s'\"]+)")
FLY_CONNECT = re.compile(r"""\bfly(?:ctl)?["',\s]+(?:postgres|pg)["',\s]+connect\b"""
                         r"""(?![^\n]*(?:-u\b|--user\b)["',\s=]*(?!postgres\b)[^\s"',=\]])""")
PORT = re.compile(r"(?:port=|:)(\d{4,5})\b")


# ── arm 1: .env files ───────────────────────────────────────────────

def env_files(roots: list[Path]):
    for root in roots:
        if not root.is_dir():
            continue
        stack = [root]
        while stack:
            d = stack.pop()
            try:
                entries = list(d.iterdir())
            except OSError:
                continue
            for p in entries:
                if p.is_dir():
                    if p.name not in SKIP_DIRS:
                        stack.append(p)
                elif (p.name == ".env" or p.name.startswith(".env.")) and p.name != ".env.example":
                    yield p


def users_in(value: str) -> set[str]:
    out = set(URL_USER.findall(value)) | set(KV_USER.findall(value))
    if "://" in value:
        u = urlparse(value.strip()).username
        if u:
            out.add(u)
    return out


def env_verdict(path: Path, superpass: str | None) -> list[str]:
    try:
        vals = dotenv_values(path)
    except (OSError, UnicodeDecodeError) as e:
        return [f"not read ({type(e).__name__})"]
    why = []
    for key, value in vals.items():
        if value is None:
            continue
        if ROLE in users_in(value):
            why.append(f"{key} connects as {ROLE}")
        elif USER_KEY.search(key) and value.strip() == ROLE:
            why.append(f"{key}={ROLE}")
        if superpass and value.strip() and superpass in value:
            why.append(f"{key} holds the superuser's password")
    if why and path.name.startswith(".env.bak"):
        why.append("a kept copy: delete it once the repo runs on its own login")
    return why


# ── arm 2: Fly secrets ──────────────────────────────────────────────

def fly(flyctl: list[str], *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run([*flyctl, *args], capture_output=True, text=True, timeout=timeout,
                          stdin=subprocess.DEVNULL)


def awake_machine(flyctl: list[str], app: str) -> tuple[str | None, str]:
    """(a machine of the app that takes a command, "") or (None, why not). Starts one only if it sleeps by itself."""
    r = fly(flyctl, "machine", "list", "-a", app, "--json")
    machines = json.loads(r.stdout or "[]") if r.returncode == 0 else []
    if not machines:
        return None, "it has no machine" if r.returncode == 0 else "machine list failed"
    up = next((m for m in machines if m["state"] == "started"), None)
    if up:
        return up["id"], ""
    for m in machines:
        cfg = m.get("config") or {}
        naps = any(s.get("autostop") not in (None, False, "off") for s in cfg.get("services") or [])
        if naps and not cfg.get("schedule"):
            ok = fly(flyctl, "machine", "start", m["id"], "-a", app).returncode == 0
            return (m["id"], "") if ok else (None, "it did not start")
    return None, "it is switched off, and does not sleep by itself, so it was not started"


def printenv(flyctl: list[str], app: str, machine: str, name: str) -> str:
    for attempt in range(3):  # a machine reports started a moment before it takes a command
        if attempt:
            time.sleep(3)
        r = fly(flyctl, "ssh", "console", "-a", app, "--machine", machine, "-C", f"printenv {name}")
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return ""


def fly_findings(flyctl: list[str], db_app: str, superpass: str | None) -> list[tuple[str, bool, str]]:
    r = fly(flyctl, "apps", "list", "--json")
    if r.returncode != 0:
        return [("fly apps", False, "flyctl apps list failed; Fly secrets not read")]
    apps = sorted(a.get("Name") or a.get("name") for a in json.loads(r.stdout or "[]"))
    out = []
    for app in apps:
        if app == db_app:
            continue  # its own OPERATOR_PASSWORD is the role's source; the rotation sets it
        r = fly(flyctl, "secrets", "list", "-a", app, "--json")
        if r.returncode != 0:
            out.append((f"fly:{app}", False, "secrets list failed; not read"))
            continue
        names = sorted(s.get("Name") or s.get("name") for s in json.loads(r.stdout or "[]"))
        creds = [n for n in names if CRED_SECRET.search(n)]
        if not creds:
            out.append((f"fly:{app}", True, "no database secret"))
            continue
        print(f"Reading {app} ...", flush=True)
        why, unread = [], []
        try:
            machine, asleep = awake_machine(flyctl, app)
        except (subprocess.TimeoutExpired, ValueError) as e:
            machine, asleep = None, type(e).__name__
        if machine is None:
            out.append((f"fly:{app}", False, f"{', '.join(creds)} not read: {asleep}"))
            continue
        for name in creds:
            try:
                value = printenv(flyctl, app, machine, name)
            except subprocess.TimeoutExpired:
                value = ""
            if not value:
                unread.append(name)
                continue
            if ROLE in users_in(value) or (USER_KEY.search(name) and value == ROLE):
                why.append(f"{name} connects as {ROLE}")
            if superpass and superpass in value:
                why.append(f"{name} holds the superuser's password")
            del value
        if unread:
            why.append(f"not read from a machine: {', '.join(unread)}")
        out.append((f"fly:{app}", not why, "; ".join(why) or f"{', '.join(creds)}: own login"))
    return out


# ── arm 3: workflows ────────────────────────────────────────────────

def _service_ports(job: dict) -> set[str]:
    ports = set()
    for svc in (job.get("services") or {}).values():
        for p in (svc or {}).get("ports") or []:
            ports.add(str(p).split(":")[0])
    return ports


def _env_names_postgres(env: dict) -> list[str]:
    hits = []
    for k, v in (env or {}).items():
        v = str(v)
        if ROLE in users_in(v) or (USER_KEY.search(str(k)) and v.strip() == ROLE):
            hits.append(str(k))
    return hits


def _env_on_service(env: dict, ports: set[str]) -> bool:
    """The environment points at a service container: a port value or a connection string's port is one of them."""
    for k, v in (env or {}).items():
        v = str(v)
        if "PORT" in str(k).upper() and v.strip().strip('"') in ports:
            return True
        if any(p in ports for p in PORT.findall(v)):
            return True
    return False


def workflow_verdict(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    why = [f"reads {s}, the database app's own superuser secret" for s in SUPER_SECRETS
           if re.search(rf"\b{s}\b", text)]
    try:
        doc = yaml.safe_load(text) or {}
    except yaml.YAMLError as e:
        return why + [f"not parsed ({e.__class__.__name__})"]
    top = doc.get("env") or {}
    for jname, job in (doc.get("jobs") or {}).items():
        job = job or {}
        ports = _service_ports(job)
        jenv = {**top, **(job.get("env") or {})}
        job_hits = _env_names_postgres(jenv)
        for i, step in enumerate(job.get("steps") or []):
            step = step or {}
            senv = {**jenv, **(step.get("env") or {})}
            label = step.get("name") or step.get("uses") or f"step {i + 1}"
            own = _env_names_postgres(step.get("env") or {})
            run = str(step.get("run") or "")
            run_users = (users_in(run) | set(DASH_U.findall(run))) & {ROLE}
            if FLY_CONNECT.search(run):
                why.append(f"job {jname}, step '{label}': flyctl postgres connect signs in as {ROLE}")
            on_service = _env_on_service(senv, ports) or any(p in ports for p in PORT.findall(run) if run_users)
            if (own or run_users) and not on_service:
                what = ", ".join(own) or "a connection in its run"
                why.append(f"job {jname}, step '{label}': {what} connects as {ROLE}")
        if job_hits and not _env_on_service(jenv, ports):
            why.append(f"job {jname}: {', '.join(job_hits)} connects as {ROLE} (job or workflow env)")
    return why


def workflow_files(roots: list[Path]):
    for root in roots:
        if not root.is_dir():
            continue
        for wf in root.glob("**/.github/workflows/*"):
            if wf.suffix in (".yml", ".yaml") and not (SKIP_DIRS & set(wf.parts)):
                yield wf


# ── arm 4: code in the path-4 population ────────────────────────

CODE_HARD = re.compile(r"""\buser\s*=\s*["']postgres["']""")
CODE_DEFAULT = re.compile(r"""(?:getenv|environ\.get|Sys\.getenv|get|env_var)\(\s*["'][A-Z_]*USER[A-Z_]*["']\s*,\s*"""
                          r"""(?:unset\s*=\s*)?["']postgres["']""")
CODE_OR = re.compile(r"""\b[A-Z_]*USER[A-Z_]*["'\])]*\s*(?:\|\||\?\?|\bor\b|:-)\s*["']?postgres\b""")
CODE_URL = re.compile(r"""\bpostgres(?:ql)?(?:\+\w+)?://postgres[:@]""", re.I)
CODE_SUFFIXES = {".py", ".R", ".r", ".Rmd", ".qmd", ".ipynb", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".sh",
                 ".ps1", ".toml", ".yml", ".yaml"}


def code_findings(repo: Path) -> list[str]:
    r = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True)
    hits = []
    for rel in r.stdout.splitlines():
        f = repo / rel
        if f.suffix not in CODE_SUFFIXES or "test" in f.name.lower() or rel.startswith(".github/"):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        found = {text.count("\n", 0, m.start()) + 1
                 for rx in (CODE_HARD, CODE_DEFAULT, CODE_OR, CODE_URL, FLY_CONNECT) for m in rx.finditer(text)}
        hits += [f"{rel}:{n}" for n in sorted(found)]
    return hits


# ── main ────────────────────────────────────────────────────────────

def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fleet-root", type=Path, default=FLEET_ROOT)
    p.add_argument("--targets", type=Path, default=TARGETS)
    p.add_argument("--no-fly", action="store_true", help="do not read Fly secrets (reported as one FAIL)")
    p.add_argument("--read-map", type=Path, default=None, help="the consumer read map (default: the spec repo's)")
    p.add_argument("--flyctl", default="flyctl", help=argparse.SUPPRESS)  # tests: "python|fake_fly.py"
    args = p.parse_args(argv)

    targets = json.loads(args.targets.read_text(encoding="utf-8"))
    roots = [args.fleet_root / r for r in targets["scan_roots"]]
    source = (args.fleet_root / targets["source_env"]).resolve()
    superpass = dotenv_values(source).get(targets["source_key"]) if source.is_file() else None

    results: list[tuple[str, bool, str]] = []
    if not superpass:
        results.append(("superuser password", False, f"not found in {targets['source_env']}; "
                                                     "the password arm cannot run"))
    seen = set()
    for f in env_files(roots):
        rf = f.resolve()
        if rf in seen or rf == source:
            continue
        seen.add(rf)
        why = env_verdict(f, superpass)
        if why:
            results.append((str(f.relative_to(args.fleet_root)), False, "; ".join(why)))
    env_checked = len(seen)

    wf_seen = set()
    for wf in workflow_files(roots):
        rw = wf.resolve()
        if rw in wf_seen:
            continue
        wf_seen.add(rw)
        why = workflow_verdict(wf)
        if why:
            results.append((str(wf.relative_to(args.fleet_root)), False, "; ".join(why)))

    from check_consumer_credentials import READ_MAP, find_repo, population
    for name in population(args.read_map or READ_MAP):
        repo = find_repo(name, args.fleet_root)
        if repo is None:
            results.append((f"code:{name}", False, "no working copy; code not read"))
            continue
        hits = code_findings(repo)
        if hits:
            results.append((f"code:{name}", False, f"connects as {ROLE} in code: {', '.join(hits[:5])}"
                                                   + (f" and {len(hits) - 5} more" if len(hits) > 5 else "")))

    if args.no_fly:
        results.append(("fly apps", False, "not checked (--no-fly)"))
    else:
        results += [r for r in fly_findings(args.flyctl.split("|"), targets["db_app"], superpass)]
    del superpass

    fails = [r for r in results if not r[1]]
    for name, ok, detail in results:
        if not ok or name.startswith("fly:"):
            print(f"  {'PASS' if ok else 'FAIL'}  {name}: {detail}")
    print(f"\n.env files read: {env_checked}; workflows read: {len(wf_seen)}; "
          f"Fly apps read: {sum(1 for r in results if r[0].startswith('fly:'))}")
    print(f"{len(fails)} fail" + ("" if fails else ": nothing logs in as postgres; the rotation may proceed"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
