"""Egress path 4 (plan U4): the consumer-credential check, against the harness instance.

Fixture repos carry .env files whose credentials name test logins made here;
no real consumer credential is read.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import psycopg2
import pytest

import harness

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parent.parent
MAP = ("### A\n\n**`live-good`** — A.\n\n**`live-super`** — A.\n\n### B\n\n**`extract-none`** — B.\n\n"
       "**`extract-missing-login`** — B.\n\n**`uses-postgres`** — B.\n\n**`uses-flypgadmin`** — B.\n\n"
       "**`uses-repmgr`** — B.\n\n### C\n")
LOGINS = {"live_good_probe": "IN ROLE cinderhaven_reader", "live_super_probe": "SUPERUSER"}


@pytest.fixture
def fleet(tmp_path, db):
    with db.cursor() as c:
        for name, attrs in LOGINS.items():
            c.execute(f"DROP ROLE IF EXISTS {name}; CREATE ROLE {name} LOGIN {attrs}")
    db.commit()
    root = tmp_path / "fleet"
    envs = {"live-good": "DATABASE_URL=postgresql://live_good_probe@localhost:5432/cinderhaven\n",
            "live-super": "POSTGRES_USER=live_super_probe\nPOSTGRES_PASSWORD=x\n",
            "extract-missing-login": "PGUSER=no_such_login_probe\n",
            "uses-postgres": "PGUSER=postgres\n",
            "uses-flypgadmin": "DATABASE_URL=postgresql://flypgadmin@localhost:5432/cinderhaven\n",
            "uses-repmgr": "POSTGRES_USER=repmgr\n"}
    for repo in ("live-good", "live-super", "extract-none", "extract-missing-login", "recall-blast-radius",
                 "uses-postgres", "uses-flypgadmin", "uses-repmgr"):
        d = root / "active" / repo
        (d / ".git").mkdir(parents=True)
        if repo in envs:
            (d / ".env").write_text(envs[repo])
    m = tmp_path / "map.md"
    m.write_text(MAP, encoding="utf-8")
    yield root, m
    with db.cursor() as c:
        for name in LOGINS:
            c.execute(f"DROP ROLE IF EXISTS {name}")
    db.commit()


def test_the_check_reports_pass_and_fail_by_repo(fleet):
    root, m = fleet
    env = harness.child_env(harness.harness_values())
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_consumer_credentials.py"), "--read-map", str(m),
                        "--fleet-root", str(root), "--no-fly"], capture_output=True, text=True, env=env, cwd=ROOT)
    out = r.stdout
    assert r.returncode == 1
    assert "PASS  live-good: login 'live_good_probe': superuser=False, reader member=True" in out
    assert "FAIL  live-super: login 'live_super_probe': superuser=True" in out
    assert "FAIL  extract-none: no configured credential found" in out
    assert "FAIL  extract-missing-login: login 'no_such_login_probe' does not exist" in out
    for login in ("postgres", "flypgadmin", "repmgr"):  # by name, whether or not the login exists here
        assert f"FAIL  uses-{login}: login '{login}' is a Fly-managed superuser the host allows" in out
    assert "recall-blast-radius" in out  # the named extra is in the population
    assert "PASS  cinderhaven_validator: LOGIN=False, members=0" in out
    assert "localhost:5432" not in out and "PASSWORD" not in out


# ── recall-blast-radius's own-database exception (owner queue ruling 20261220-1900, for owner review) ──
OWN_LOGIN = "own_db_probe"
OWN_MAP = ("### A\n\n### B\n\n**`not-listed`** — B.\n\n### C\n")


def _own_db_run(tmp_path, db, attrs: str, env_text: str, truth_usage: bool = False):
    with db.cursor() as c:
        c.execute(f"DROP ROLE IF EXISTS {OWN_LOGIN}; CREATE ROLE {OWN_LOGIN} LOGIN {attrs}")
        c.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'truth'")
        made_truth = not c.fetchone()
        if made_truth:
            c.execute("CREATE SCHEMA truth")
        if truth_usage:
            c.execute(f"GRANT USAGE ON SCHEMA truth TO {OWN_LOGIN}")
    db.commit()
    root = tmp_path / "fleet"
    for repo, text in (("recall-blast-radius", env_text),
                       ("not-listed", f"DATABASE_URL=postgresql://{OWN_LOGIN}@h:1/recall_blast_radius\n")):
        d = root / "published" / repo
        (d / ".git").mkdir(parents=True)
        (d / ".env").write_text(text)
    m = tmp_path / "map.md"
    m.write_text(OWN_MAP, encoding="utf-8")
    try:
        env = harness.child_env(harness.harness_values())
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_consumer_credentials.py"), "--read-map",
                            str(m), "--fleet-root", str(root), "--no-fly"], capture_output=True, text=True, env=env,
                           cwd=ROOT)
    finally:
        with db.cursor() as c:
            if truth_usage and not made_truth:
                c.execute(f"REVOKE USAGE ON SCHEMA truth FROM {OWN_LOGIN}")
            if made_truth:
                c.execute("DROP SCHEMA truth")
            c.execute(f"DROP ROLE IF EXISTS {OWN_LOGIN}")
        db.commit()
    return [ln for ln in r.stdout.splitlines() if "recall-blast-radius" in ln][0], r.stdout


OWN_URL = f"DATABASE_URL=postgresql://{OWN_LOGIN}@h:15432/recall_blast_radius\n"


def test_recall_passes_on_its_own_database_without_reader_membership_and_an_unlisted_repo_does_not(tmp_path, db):
    line, out = _own_db_run(tmp_path, db, "", OWN_URL)
    assert line.startswith("  PASS") and "reader member=False" in line and "own database recall_blast_radius, D-018" \
        in line, line
    assert "FAIL  not-listed: login 'own_db_probe': superuser=False, reader member=False" in out


def test_recall_fails_as_a_superuser(tmp_path, db):
    line, _ = _own_db_run(tmp_path, db, "SUPERUSER", OWN_URL)
    assert line.startswith("  FAIL") and "superuser=True" in line, line


def test_recall_fails_on_a_platform_superuser_name(tmp_path, db):
    line, _ = _own_db_run(tmp_path, db, "", "DATABASE_URL=postgresql://postgres@h:15432/recall_blast_radius\n")
    assert line.startswith("  FAIL") and "Fly-managed superuser" in line, line


def test_recall_fails_with_usage_on_truth(tmp_path, db):
    line, _ = _own_db_run(tmp_path, db, "", OWN_URL, truth_usage=True)
    assert line.startswith("  FAIL") and "truth USAGE=True" in line, line


def test_recall_fails_when_its_credential_names_cinderhaven(tmp_path, db):
    line, _ = _own_db_run(tmp_path, db, "", f"DATABASE_URL=postgresql://{OWN_LOGIN}@h:15432/cinderhaven\n")
    assert line.startswith("  FAIL") and "database='cinderhaven'" in line, line


# ── The owner's one command (go-live step 3): the proxy's port and the platform .env, nothing typed ──
def _port_run(fleet, tmp_path, vals, password: str):
    root, m = fleet
    env_file = tmp_path / "admin.env"  # stands in for the platform's .env; it holds the harness's own test login
    env_file.write_text(f"POSTGRES_USER={vals['HARNESS_PG_USER']}\nPOSTGRES_PASSWORD={password}\n"
                        f"POSTGRES_DB={vals['HARNESS_PG_DB']}\n", encoding="utf-8")
    env = harness.child_env(vals)
    env["DATABASE_URL"] = "host=localhost port=1 dbname=wrong user=wrong"  # a stray value in the shell must not win
    env["MOVE_PROXY_PORT"] = vals["HARNESS_PG_PORT"]
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_consumer_credentials.py"), "--read-map",
                           str(m), "--fleet-root", str(root), "--no-fly", "--env-file", str(env_file)],
                          capture_output=True, text=True, env=env, cwd=ROOT, stdin=subprocess.DEVNULL)


def test_with_a_port_the_login_comes_from_the_env_file_and_a_stray_database_url_is_ignored(fleet, tmp_path):
    vals = harness.harness_values()
    r = _port_run(fleet, tmp_path, vals, vals["HARNESS_PG_PASSWORD"])
    assert "PASS  live-good: login 'live_good_probe'" in r.stdout, r.stdout + r.stderr
    assert "FAIL  live-super" in r.stdout and r.returncode == 1
    assert vals["HARNESS_PG_PASSWORD"] not in r.stdout + r.stderr


def test_a_refused_administrator_login_checks_nothing_and_prints_no_password(fleet, tmp_path):
    r = _port_run(fleet, tmp_path, harness.harness_values(), "not-the-password-probe")
    assert r.returncode == 1 and "nothing was checked" in r.stderr, r.stdout + r.stderr
    assert "PASS" not in r.stdout and "Traceback" not in r.stderr
    assert "not-the-password-probe" not in r.stdout + r.stderr


def test_a_fly_app_that_does_not_answer_is_one_named_line_not_the_end_of_the_run(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import check_consumer_credentials as ccc

    repo = tmp_path / "published" / "sleepy"
    (repo / ".git").mkdir(parents=True)
    (repo / "fly.toml").write_text('app = "sleepy-app"\n', encoding="utf-8")

    def hang(*a, **k):
        raise subprocess.TimeoutExpired("flyctl", 120)

    monkeypatch.setattr(ccc.subprocess, "run", hang)
    user, db_name, why = ccc.credential("sleepy", tmp_path, no_fly=False)
    assert user is None and db_name is None and "sleepy-app: not read (TimeoutExpired)" in why
