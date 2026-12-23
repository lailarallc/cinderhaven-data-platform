"""The native harness instances (tests/local_db.py): never production's port, and the GitHub runners' settings."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

import harness
import local_db

ROOT = Path(__file__).resolve().parent.parent


def test_the_runners_databases_are_this_files_at_productions_version():
    script = (ROOT / "tests" / "ci_databases.sh").read_text(encoding="utf-8")
    assert 'python tests/local_db.py start --lanes "$1"' in script
    assert f"postgresql-{local_db.PG_MAJOR} " in script and f"/usr/lib/postgresql/{local_db.PG_MAJOR}/bin" in script


DOCKER_CALL = re.compile(r"\bdocker\W{1,5}(?:compose|run|exec|build|start|ps|logs|info|cp|rm|volume)\b|testcontainers", re.I)


def docker_calls(files) -> list[str]:
    return [f for f, text in files if DOCKER_CALL.search(text)]


def test_nothing_that_runs_calls_docker():
    """Docker Desktop is off this PC (owner, 2026-12-23). Every tracked script and workflow, and the two documents whose steps are
    followed; the dated logs keep their history. Left out: this file, and test_ci_seeds.py, whose guard names a docker command."""
    kinds = ["*.py", "*.sh", "*.ps1", "*.yml", "*.yaml", "*.toml", "Makefile", "README.md", "CLAUDE.md"]
    named = subprocess.run(["git", "ls-files", *kinds], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    read = [(f, (ROOT / f).read_text(encoding="utf-8", errors="replace")) for f in named
            if not f.startswith("vendor/") and f not in ("tests/test_local_db.py", "tests/test_ci_seeds.py") and (ROOT / f).exists()]
    assert len(read) > 100 and docker_calls(read) == []
    assert not list(ROOT.glob("docker-compose*"))
    planted = [("a.sh", "docker run -d x"), ("b.md", "docker compose up"), ("c.py", '["docker", "exec"]'), ("d.py", "# no Docker here")]
    assert docker_calls(planted) == ["a.sh", "b.md", "c.py"]


def test_no_instance_is_made_or_started_on_5432(monkeypatch):
    monkeypatch.setattr(local_db.subprocess, "run", lambda *a, **k: pytest.fail("a program ran"))
    with pytest.raises(local_db.LocalDbError, match="tunnel to production"):
        local_db.start("5432", {})


def test_the_instance_answers_this_machine_only_and_keeps_utc():
    s = local_db.settings("55432")
    assert "port = 55432\n" in s and "listen_addresses = '127.0.0.1'\n" in s and "timezone = 'UTC'\n" in s


def test_the_password_is_never_on_a_command_line(monkeypatch):
    monkeypatch.setattr(local_db, "tool", lambda name: name)
    vals = dict(zip(harness.KEYS, ("127.0.0.1", "55432", "db", "someone", "a-secret")))
    cmd, env = local_db.client("pg_dump", vals, "-Fc")
    assert "a-secret" not in " ".join(cmd) and env["PGPASSWORD"] == "a-secret"


def test_another_major_version_is_refused(monkeypatch):
    monkeypatch.setattr(local_db, "tool", lambda name: sys.executable)  # "Python 3.13": not PostgreSQL 17
    with pytest.raises(local_db.LocalDbError, match="production's major version"):
        local_db.start("55432", {})
