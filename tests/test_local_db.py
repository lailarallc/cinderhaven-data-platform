"""The native harness instances (tests/local_db.py): never production's port, and the container's settings."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

import harness
import local_db

ROOT = Path(__file__).resolve().parent.parent


def test_the_native_tuning_is_the_harness_containers():
    import yaml
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    words = services["harness-db"]["command"].split()
    assert dict(w.split("=", 1) for w in words if "=" in w) == local_db.TUNING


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
