"""The harness's databases as ordinary programs, on this PC and on GitHub's runners (owner, 2026-12-19 and 2026-12-23).

    python tests/local_db.py start # makes an instance the first time, starts what is not running
    python tests/local_db.py status
    python tests/local_db.py stop

One PostgreSQL instance, on HARNESS_PG_PORT (55432; `--lanes 2` adds 55434), on 127.0.0.1
only, with tests/harness.env's login. Production's major version (PG_MAJOR). tests/ci_databases.sh installs it on a
GitHub runner and starts it with this file.
Never a Windows service and never port 5432: that port can be a tunnel to production. The data is rebuilt from nothing
at every seed, so durability is off and an instance may be deleted and made again at any time.

The programs are EnterpriseDB's package (get.enterprisedb.com, postgresql.org's own link), unpacked at PG_BIN; the data
sits outside the checkout, so every worktree shares it.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import harness

PG_MAJOR = 17  # production's: cinderhaven-db runs flyio/postgres-flex:17.2 (read 2026-12-19)
PG_BIN = Path(os.environ.get("CINDERHAVEN_PG_BIN") or Path.home() / "tools" / "pg17" / "pgsql" / "bin")
DATA_ROOT = Path(os.environ.get("CINDERHAVEN_PG_DATA") or Path.home() / "pgdata" / "cinderhaven-harness")
FORBIDDEN_PORT = "5432"
#: A 2 GB world rebuilt from nothing at every seed: no durability, a small write log (owner, 2026-12-17). Never on a server
#: that holds data nobody can rebuild.
TUNING = {"fsync": "off", "synchronous_commit": "off", "full_page_writes": "off", "max_wal_size": "1GB",
          "wal_level": "minimal", "max_wal_senders": "0", "shared_buffers": "1GB", "work_mem": "64MB",
          "maintenance_work_mem": "512MB", "effective_cache_size": "4GB"}
#: Surroundings an instance would otherwise take from its machine. No Unix socket: a Linux runner's default folder is root's.
SURROUNDINGS = {"listen_addresses": "'127.0.0.1'", "timezone": "'UTC'", "log_timezone": "'UTC'",
                "datestyle": "'iso, mdy'", "lc_messages": "'C'", "unix_socket_directories": "''"}
#: Text sorts by code point, whatever the machine's language is.
INITDB = ["-E", "UTF8", "--locale=C", "--locale-provider=builtin", "--builtin-locale=C.UTF-8", "-A", "scram-sha-256"]


class LocalDbError(RuntimeError):
    pass


def tool(name: str) -> str:
    """One of PostgreSQL's programs: PG_BIN's, else the PATH's (a Linux runner)."""
    exe = PG_BIN / (name + (".exe" if sys.platform == "win32" else ""))
    found = str(exe) if exe.exists() else shutil.which(name)
    if not found:
        raise LocalDbError(f"{name} not found at {PG_BIN} or on the PATH; set CINDERHAVEN_PG_BIN")
    return found


def client(name: str, vals: dict, *args: str) -> tuple[list[str], dict]:
    """A client program's command and environment for the harness instance in `vals`; the password is never on the line."""
    return ([tool(name), "-h", vals["HARNESS_PG_HOST"], "-p", vals["HARNESS_PG_PORT"], "-U", vals["HARNESS_PG_USER"],
             *args], {**os.environ, "PGPASSWORD": vals["HARNESS_PG_PASSWORD"]})


def check_port(port: str) -> None:
    if str(port) == FORBIDDEN_PORT:
        raise LocalDbError(f"port {FORBIDDEN_PORT} is never the harness's: it can be a tunnel to production")


def data_dir(port: str) -> Path:
    return DATA_ROOT / str(port)


def _run(cmd: list[str], env=None, ok=(0,)) -> int:
    # No pipe: the server pg_ctl starts would hold it open and this call would never return.
    r = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if r.returncode not in ok:
        raise LocalDbError(f"{Path(cmd[0]).stem} exit {r.returncode}")
    return r.returncode


def settings(port: str) -> str:
    rows = {"port": port, **SURROUNDINGS, **TUNING}
    return "".join(f"{k} = {v}\n" for k, v in rows.items())


def create(port: str, vals: dict) -> None:
    """A new empty instance. The login is tests/harness.env's, handed to initdb in a file that is then deleted."""
    d = data_dir(port)
    d.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pw = Path(tmp) / "pw"
        pw.write_text(vals["HARNESS_PG_PASSWORD"], encoding="utf-8")
        _run([tool("initdb"), "-D", str(d), "-U", vals["HARNESS_PG_USER"], "--pwfile", str(pw), *INITDB])
    (d / "harness.conf").write_text(settings(port), encoding="utf-8")
    with (d / "postgresql.conf").open("a", encoding="utf-8") as f:
        f.write("\ninclude = 'harness.conf'\n")


def running(port: str) -> bool:
    return data_dir(port).exists() and _run([tool("pg_ctl"), "status", "-D", str(data_dir(port))], ok=(0, 3, 4)) == 0


def start(port: str, vals: dict) -> str:
    check_port(port)
    major = re.search(r"(\d+)", subprocess.run([tool("postgres"), "--version"], capture_output=True, text=True).stdout)
    if not major or int(major.group(1)) != PG_MAJOR:
        raise LocalDbError(f"{PG_BIN} is not PostgreSQL {PG_MAJOR}, production's major version")
    vals = {**vals, "HARNESS_PG_PORT": str(port)}
    if running(port):
        return "already running"
    harness.guard(vals)  # whoever else holds the port is refused here or by the server's own bind
    new = not (data_dir(port) / "PG_VERSION").exists()
    if new:
        create(port, vals)
    _run([tool("pg_ctl"), "start", "-w", "-t", "60", "-D", str(data_dir(port)), "-l", str(data_dir(port) / "server.log")])
    if new:
        cmd, env = client("createdb", vals, vals["HARNESS_PG_DB"])
        _run(cmd, env)
    return "made and started" if new else "started"


def stop(port: str) -> str:
    if not running(port):
        return "not running"
    _run([tool("pg_ctl"), "stop", "-w", "-m", "fast", "-D", str(data_dir(port))])
    return "stopped"


def main(argv: list[str]) -> int:
    import seed_runs
    p = argparse.ArgumentParser()
    p.add_argument("do", choices=("start", "stop", "status"))
    p.add_argument("--lanes", type=int, choices=range(1, seed_runs.MAX_LANES + 1), default=1)
    a = p.parse_args(argv)
    vals = harness.harness_values()
    try:
        for i in range(a.lanes):
            port = seed_runs.lane_port(i, vals)
            did = (start(port, vals) if a.do == "start" else stop(port) if a.do == "stop"
                   else "running" if running(port) else "not running")
            print(f"lane {i + 1}, port {port}: {did}")
    except LocalDbError as e:
        print(f"local_db: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    if "start" in sys.argv:
        pc_guard.require("a local database")
    sys.exit(main(sys.argv[1:]))
