"""The native harness instances (tests/local_db.py): never production's port, and the GitHub runners' settings."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

import harness
import local_db

ROOT = Path(__file__).resolve().parent.parent


def test_the_runners_databases_take_this_tuning_and_the_postgres_service_never_does():
    import yaml
    script = (ROOT / "tests" / "ci_databases.sh").read_text(encoding="utf-8")
    assert "flags=$(python tests/local_db.py flags)" in script and f"postgres:{local_db.PG_MAJOR}-alpine postgres $flags" in script
    assert local_db.TUNING["fsync"] == "off"
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    assert list(services) == ["postgres"] and "fsync" not in str(services["postgres"].get("command", ""))


def test_no_instance_is_made_or_started_on_5432(monkeypatch):
    monkeypatch.setattr(local_db.subprocess, "run", lambda *a, **k: pytest.fail("a program ran"))
    with pytest.raises(local_db.LocalDbError, match="tunnel to production"):
        local_db.start("5432", {})


def test_the_instance_answers_this_machine_only_and_keeps_the_containers_clock():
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
