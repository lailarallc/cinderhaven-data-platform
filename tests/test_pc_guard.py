"""Heavy work starts on GitHub, or on this PC with a reason in the log (generation/pc_guard.py; owner, 2026-12-24)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import pc_guard

ROOT = Path(__file__).resolve().parent.parent
#: The scripts under tests/, generation/ and docs/sizing/ that may start here, and why. Every other one must refuse.
LIGHT = {
    "generation/prod_guard.py": "reads which program holds a port",
    "tests/ci_by_hand.py": "plans by-hand.yml's jobs; what a job starts refuses for itself",
    "tests/make_harness_env.py": "writes a gitignored login; starts nothing",
    "tests/project_folders.py": "the rehearsal's stand-in for flyctl: reads and writes one JSON file",
    "tests/where_failed.py": "reads one log file and prints where it stopped",
    "tests/outage_world.py": "one replay, no database: the fast tier's own test runs it",
}
#: What a script is started with, where it also does something light.
HEAVY_ARGS = {"tests/harness.py": ["rebuild"], "tests/local_db.py": ["start"], "tests/seed_runs.py": ["--seeds", "1"]}


def scripts() -> list[str]:
    """Every tracked or new script that can be started: a main block, or a sizing written top to bottom."""
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "tests/*.py", "generation/*.py", "docs/sizing/*.py"],
                            cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return [f for f in listed if (ROOT / f).exists() and (f.startswith("docs/sizing/") or re.search(
        r'^if __name__ == .__main__.:', (ROOT / f).read_text(encoding="utf-8"), re.M))]


def _env(tmp_path, **extra) -> dict:
    """Off GitHub, with a home of its own and nothing to connect to if a guard were missing."""
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "CINDERHAVEN_ON_GITHUB", pc_guard.CHILD)}
    nowhere = {"HARNESS_PG_HOST": "127.0.0.1", "HARNESS_PG_PORT": "1", "HARNESS_PG_DB": "none", "HARNESS_PG_USER": "none",
               "HARNESS_PG_PASSWORD": "none", "DATABASE_URL": "host=127.0.0.1 port=1 dbname=none user=none"}
    return {**env, **nowhere, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path), "PYTHONIOENCODING": "utf-8", **extra}


def _start(args, env):
    return subprocess.run([sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)


def test_every_heavy_script_refuses_to_start_off_github(tmp_path):
    heavy = [s for s in scripts() if s not in LIGHT]
    assert {"generation/seed_all.py", "tests/local_db.py", "tests/shelf_expectation.py"} <= set(heavy)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        done = dict(zip(heavy, pool.map(lambda s: _start([s, *HEAVY_ARGS.get(s, [])], _env(tmp_path)), heavy)))
    started = {s: (r.returncode, r.stderr[-200:]) for s, r in done.items()
               if r.returncode != 1 or "runs on GitHub, not on this PC" not in r.stderr}
    assert started == {}, "these did not refuse; call pc_guard.require() first, or list them in LIGHT with the reason"
    assert not (tmp_path / ".cinderhaven").exists()


def test_the_light_list_names_only_scripts_that_exist():
    assert set(LIGHT) - set(scripts()) == set()


def test_a_database_test_is_refused_and_the_fast_tier_is_not(tmp_path):
    a_db_test = "tests/test_backup_production.py"
    r = _start(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "db", a_db_test], _env(tmp_path))
    assert r.returncode == pytest.ExitCode.USAGE_ERROR and "a database test runs on GitHub" in r.stderr + r.stdout
    r = _start(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not db", "tests/test_payment_days.py"], _env(tmp_path))
    assert r.returncode == 0, r.stdout[-800:]


@pytest.fixture
def at_home(monkeypatch, tmp_path):
    monkeypatch.setattr(pc_guard, "LOG", tmp_path / "home" / "on-this-pc.log")
    monkeypatch.setenv(pc_guard.CHILD, "")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    return pc_guard.LOG


@pytest.mark.parametrize("argv", [["x"], ["x", pc_guard.FLAG], ["x", pc_guard.FLAG, ""], ["x", pc_guard.FLAG, "yes"],
                                  ["x", pc_guard.FLAG, "--lanes 2"], ["x", pc_guard.FLAG + "="]])
def test_no_flag_or_no_written_reason_is_refused_and_logs_nothing(at_home, monkeypatch, argv):
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit, match="refusing"):
        pc_guard.require("a world build")
    assert not at_home.exists()


@pytest.mark.parametrize("flag", [[pc_guard.FLAG, "the pinned checkout is private"], [pc_guard.FLAG + "=the pinned checkout is private"]])
def test_a_written_reason_is_logged_and_leaves_the_scripts_own_arguments(at_home, monkeypatch, flag):
    monkeypatch.setattr(sys, "argv", ["x", "start", *flag, "--lanes", "2"])
    pc_guard.require("a local database")
    assert sys.argv == ["x", "start", "--lanes", "2"]
    (line,) = at_home.read_text(encoding="utf-8").splitlines()
    assert "a local database" in line and line.endswith("the pinned checkout is private")
    monkeypatch.setattr(sys, "argv", ["y"])
    pc_guard.require("a world build")                       # a process the run starts goes on, on the logged line
    monkeypatch.setenv(pc_guard.CHILD, "set by hand, in no log")
    with pytest.raises(SystemExit, match="refusing"):
        pc_guard.require("a world build")


def test_a_github_runner_is_never_stopped(at_home, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(sys, "argv", ["x"])
    pc_guard.require("a world build")
    assert not at_home.exists()
