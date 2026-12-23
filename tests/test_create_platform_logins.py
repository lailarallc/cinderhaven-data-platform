"""scripts/create_platform_logins.py on the harness: survey, backup, plan, typed CREATE, one transaction with the
secrets and the .env lines inside it, PASS/FAIL; then --retire. And scripts/script_login.py: each canon script's own
login, no prompt.

Stands in for production before U12: raw and the dbt schemas, copack and voidfinder owned by the admin, the consumer
schemas owned by their repos' logins, truth. A fake pg_dump stands in for the backup and a fake gh records the secrets.
No real credential is involved: the admin is the harness's test login and every password is made by the run.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg2
import pytest
from dotenv import dotenv_values

import harness

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import create_platform_logins as cpl  # noqa: E402
import script_login  # noqa: E402

PROBE_DB = "u12_platform_logins_probe"
GROUPS = ("cinderhaven_generator", "cinderhaven_dbt", "cinderhaven_reader", "cinderhaven_validator")
OTHERS = (cpl.CI_READER, "edi_reconciliation_tool", "cinderhaven_demand_forecast")
FAKE_PG = """import sys
from pathlib import Path
if "pg_dump" in sys.argv:
    Path(sys.argv[sys.argv.index("-f") + 1]).write_text("fake dump")
elif "pg_restore" in sys.argv:
    print("1; 0 0 TABLE DATA raw product_master")
"""
FAKE_GH = """import sys
from pathlib import Path
here = Path(sys.argv[0]).parent
if (here / "gh_fails_on").exists() and (here / "gh_fails_on").read_text() in sys.argv:
    sys.exit(1)
if sys.argv[1:3] == ["secret", "set"]:
    (here / f"secret_{sys.argv[3]}").write_text(" ".join(sys.argv[4:]) + chr(10) + sys.stdin.read())
elif sys.argv[1:3] == ["secret", "delete"]:
    (here / f"secret_{sys.argv[3]}").unlink()
"""
WORLD = """
CREATE SCHEMA raw; CREATE TABLE raw.product_master AS SELECT 1 AS sku; CREATE SCHEMA costing;
CREATE SCHEMA copack; CREATE TABLE copack.co_packers (x int); CREATE TABLE copack.sku_inventory (x int);
CREATE TABLE copack.someone_elses (x int);
CREATE SCHEMA voidfinder; CREATE TABLE voidfinder.store_addresses (x int);
CREATE SCHEMA public_staging; CREATE VIEW public_staging.stg_retailers AS SELECT 1 AS x;
CREATE SCHEMA public_intermediate; CREATE SCHEMA public_marts; CREATE TABLE public_marts.dim_retailers (x int);
"""
CONSUMERS = """
CREATE SCHEMA truth; CREATE TABLE truth.cause AS SELECT 1 AS x;
ALTER SCHEMA truth OWNER TO cinderhaven_generator; ALTER TABLE truth.cause OWNER TO cinderhaven_generator;
CREATE SCHEMA edi_raw AUTHORIZATION edi_reconciliation_tool; CREATE TABLE edi_raw.x12_850 (x int);
CREATE SCHEMA edi_staging AUTHORIZATION edi_reconciliation_tool; CREATE VIEW edi_staging.v AS SELECT * FROM edi_raw.x12_850;
CREATE SCHEMA edi_marts AUTHORIZATION edi_reconciliation_tool; CREATE TABLE edi_marts.fct_match (x int);
CREATE SCHEMA production_demand_forecast AUTHORIZATION cinderhaven_demand_forecast;
CREATE TABLE production_demand_forecast.snapshot_meta (x int);
ALTER TABLE edi_raw.x12_850 OWNER TO edi_reconciliation_tool; ALTER VIEW edi_staging.v OWNER TO edi_reconciliation_tool;
ALTER TABLE edi_marts.fct_match OWNER TO edi_reconciliation_tool;
"""


@pytest.fixture
def world(tmp_path):
    vals = harness.harness_values()
    admin = psycopg2.connect(harness.dsn(vals), connect_timeout=5)
    admin.autocommit = True
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {PROBE_DB} WITH (FORCE)")
        c.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)", ([*cpl.LOGINS, *OTHERS],))
        assert not c.fetchall(), "these logins exist on the harness instance already; refusing to touch them"
        c.execute("SELECT rolname FROM pg_roles WHERE rolname = ANY(%s)", (list(GROUPS),))
        groups_before = {r for (r,) in c.fetchall()}
        c.execute(f"CREATE DATABASE {PROBE_DB}")
    probe = dict(vals, HARNESS_PG_DB=PROBE_DB)
    _sql(probe, WORLD, (ROOT / "sql" / "truth_roles.sql").read_text(encoding="utf-8"),
         f"CREATE ROLE {cpl.CI_READER} LOGIN IN ROLE cinderhaven_reader; CREATE ROLE edi_reconciliation_tool; "
         "CREATE ROLE cinderhaven_demand_forecast", CONSUMERS)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".env\n")
    (tmp_path / ".env").write_text(f"POSTGRES_USER={vals['HARNESS_PG_USER']}\nPOSTGRES_DB={PROBE_DB}\n"
                                   f"POSTGRES_PASSWORD={vals['HARNESS_PG_PASSWORD']}")  # no newline at the end
    (tmp_path / "fake_pg.py").write_text(FAKE_PG)
    (tmp_path / "fake_gh.py").write_text(FAKE_GH)
    yield probe, tmp_path
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {PROBE_DB} WITH (FORCE)")
        for role in (*cpl.LOGINS, *OTHERS, *(g for g in GROUPS if g not in groups_before)):
            c.execute(f"DROP ROLE IF EXISTS {role}")
    admin.close()


def _sql(probe, *statements):
    with psycopg2.connect(harness.dsn(probe)) as conn, conn.cursor() as c:
        for s in statements:
            c.execute(s)
        rows = c.fetchall() if c.description else []
    conn.close()
    return rows


def _run(probe, tmp, typed, *extra):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "create_platform_logins.py"), "--port", probe["HARNESS_PG_PORT"], "--host",
         probe["HARNESS_PG_HOST"], "--env-file", str(tmp / ".env"), "--fake-pg", f"{sys.executable}|{tmp / 'fake_pg.py'}",
         "--gh", f"{sys.executable}|{tmp / 'fake_gh.py'}", "--backup-dir", str(tmp), *extra],
        input=typed, capture_output=True, text=True, cwd=ROOT, env=harness.child_env(probe))


def _made(probe) -> set[str]:
    return {r for (r,) in _sql(probe, f"SELECT rolname FROM pg_roles WHERE rolname IN {cpl.LOGINS}")}


def _owner(probe, relation) -> str:
    return _sql(probe, f"SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = '{relation}'::regclass")[0][0]


def _passwords(tmp) -> dict[str, str]:
    env = dotenv_values(tmp / ".env")
    out = {login: urlparse(env[key]).password for login, key in script_login.SCRIPT_LOGINS.values()}
    return out | {login: (tmp / f"secret_{name}").read_text().split("\n")[1] for login, name in cpl.SECRETS.items()}


def _as(probe, login, password, statement):
    return _sql(dict(probe, HARNESS_PG_USER=login, HARNESS_PG_PASSWORD=password), statement)


@pytest.mark.db
def test_makes_every_login_hands_over_the_schemas_and_prints_no_password(world):
    probe, tmp = world
    before = (tmp / ".env").read_text()
    r = _run(probe, tmp, "CREATE\n")
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("  PASS  ") == 5 and "  FAIL  " not in r.stdout, r.stdout
    assert _made(probe) == set(cpl.LOGINS)
    plan = r.stdout[:r.stdout.index("Type CREATE")]
    changes = [ln.split(" OWNER:")[0].split()[-1] for ln in plan.splitlines() if ln.strip().startswith("ALTER ")]
    assert changes == ["copack", "copack.co_packers", "copack.sku_inventory", "voidfinder", "voidfinder.store_addresses"]
    assert plan.index("Backup:") < plan.index("ALTER "), "the plan was printed before the backup"
    assert f"and the superusers {probe['HARNESS_PG_USER']}" in plan
    assert not _sql(probe, f"SELECT 1 FROM pg_roles WHERE rolname IN {cpl.LOGINS} AND (rolsuper OR rolcreaterole)")
    for rel in ("copack.co_packers", "copack.sku_inventory", "voidfinder.store_addresses"):
        assert _owner(probe, rel) == "cinderhaven_generator", rel
    assert _owner(probe, "copack.someone_elses") == probe["HARNESS_PG_USER"], "another repo's table changed owner"
    assert (tmp / ".env").read_text().startswith(before + "\n"), "an existing .env line changed"
    for name in cpl.SECRETS.values():
        flags = (tmp / f"secret_{name}").read_text().split("\n")[0]
        assert flags == "--org lailarallc --visibility selected --repos cinderhaven-data-platform", flags
    for pw in [*_passwords(tmp).values(), probe["HARNESS_PG_PASSWORD"]]:
        assert pw not in r.stdout + r.stderr, "a password reached the output"


@pytest.mark.db
def test_each_login_reaches_its_own_data_and_no_more(world):
    probe, tmp = world
    assert _run(probe, tmp, "CREATE\n").returncode == 0
    pw = _passwords(tmp)
    _as(probe, cpl.REBUILD, pw[cpl.REBUILD], "DROP TABLE copack.co_packers; CREATE TABLE copack.co_packers (x int)")
    _sql(probe, "SET ROLE edi_reconciliation_tool; DROP TABLE edi_marts.fct_match; "
                "CREATE TABLE edi_marts.fct_match AS SELECT 7 AS x")  # what a dbt build does to a table
    assert _as(probe, cpl.PRESERVE, pw[cpl.PRESERVE], "SELECT x FROM edi_marts.fct_match") == [(7,)]
    assert _as(probe, "check_canonical_reader", pw["check_canonical_reader"], "SELECT * FROM raw.product_master") == [(1,)]
    for login, forbidden in ((cpl.PRESERVE, "raw.product_master"), (cpl.PRESERVE, "truth.cause"),
                             ("query_canonical_reader", "truth.cause"), ("export_revenue_truth_reader", "edi_raw.x12_850")):
        with pytest.raises(psycopg2.errors.InsufficientPrivilege):
            _as(probe, login, pw[login], f"SELECT * FROM {forbidden}")


@pytest.mark.db
@pytest.mark.parametrize("break_it, says", [
    ("typed", "Not confirmed"),
    ("truth", "would hold USAGE on truth"),
    ("secret", "could not set the org secret CINDERHAVEN_PRESERVE_HASH_PASSWORD"),
    ("superuser_owner", "still belongs to the superuser"),
    ("gh", "cannot manage"),
    ("writer", "edi_reconciliation_tool can write copack.sku_inventory"),
])
def test_a_stop_or_a_failure_changes_nothing(world, break_it, says):
    probe, tmp = world
    if break_it == "truth":
        _sql(probe, "GRANT USAGE ON SCHEMA truth TO cinderhaven_reader")
    elif break_it == "secret":
        (tmp / "gh_fails_on").write_text("CINDERHAVEN_PRESERVE_HASH_PASSWORD")
    elif break_it == "writer":  # one column is enough
        _sql(probe, "ALTER ROLE edi_reconciliation_tool LOGIN; GRANT UPDATE (x) ON copack.sku_inventory TO edi_reconciliation_tool")
    elif break_it == "gh":
        (tmp / "gh_fails_on").write_text("list")
    elif break_it == "superuser_owner":
        _sql(probe, f"ALTER SCHEMA edi_raw OWNER TO {probe['HARNESS_PG_USER']}")
    before = (tmp / ".env").read_bytes()
    r = _run(probe, tmp, "no\n" if break_it == "typed" else "CREATE\n")
    assert r.returncode == 1 and says in r.stdout, r.stdout + r.stderr
    assert _made(probe) == set() and (tmp / ".env").read_bytes() == before
    assert _owner(probe, "copack.co_packers") == probe["HARNESS_PG_USER"]


@pytest.mark.db
def test_a_second_run_changes_nothing(world):
    probe, tmp = world
    assert _run(probe, tmp, "CREATE\n").returncode == 0
    before = (tmp / ".env").read_bytes()
    r = _run(probe, tmp, "CREATE\n")
    assert r.returncode == 0 and "Nothing to do" in r.stdout and (tmp / ".env").read_bytes() == before


@pytest.mark.db
def test_retire_drops_the_rebuild_login_and_leaves_dagster_able_to_build(world):
    probe, tmp = world
    assert _run(probe, tmp, "CREATE\n").returncode == 0
    pw = _passwords(tmp)
    _sql(probe, f"DROP SCHEMA public_staging, public_intermediate, public_marts CASCADE")
    _as(probe, cpl.REBUILD, pw[cpl.REBUILD], "CREATE SCHEMA public_staging; CREATE SCHEMA public_intermediate; "
        "CREATE SCHEMA public_marts; CREATE VIEW public_staging.stg_retailers AS SELECT 1 AS x; "
        "CREATE TABLE public_marts.dim_retailers (x int); CREATE TABLE raw.left_over (x int)")
    r = _run(probe, tmp, "RETIRE\n", "--retire")
    assert r.returncode == 0, r.stdout + r.stderr
    assert cpl.REBUILD not in _made(probe) and not (tmp / f"secret_{cpl.SECRETS[cpl.REBUILD]}").exists()
    assert _owner(probe, "raw.left_over") == "cinderhaven_generator"
    _sql(probe, "SET ROLE cinderhaven_dbt; DROP VIEW public_staging.stg_retailers; DROP TABLE public_marts.dim_retailers; "
                "CREATE TABLE public_marts.dim_retailers (x int)")


def test_refuses_a_test_run_that_would_set_a_real_secret(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "create_platform_logins.py"), "--env-file",
                        str(tmp_path / ".env")], capture_output=True, text=True, cwd=ROOT, stdin=subprocess.DEVNULL,
                       env={k: v for k, v in harness.os.environ.items() if k != "ALLOW_PROD_DB"})
    assert r.returncode == 1 and "pass --gh" in r.stdout and "Nothing changed" in r.stdout, r.stdout


# -- script_login.py ----------------------------------------------------------

def _url(login: str) -> str:
    return cpl.with_login("postgresql://localhost:5432/cinderhaven", login, "p")


@pytest.fixture
def connected(monkeypatch, tmp_path):
    """script_login with its own .env and a recorder in psycopg2.connect's place: no database is reached."""
    calls = []
    monkeypatch.setattr(script_login, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(script_login.psycopg2, "connect", lambda dsn, **kw: calls.append((dsn, kw)))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("PGPORT", raising=False)
    return tmp_path / ".env", calls


def test_a_script_uses_its_own_key_and_keeps_the_admin_password_out_of_the_environment(connected, monkeypatch):
    env, calls = connected
    url = _url("check_canonical_reader")
    env.write_text(f"POSTGRES_PASSWORD=admin\nCHECK_CANONICAL_DATABASE_URL={url}\n")
    monkeypatch.setenv("PGPORT", "5434")
    script_login.connect("check_canonical")
    assert calls == [(url, {"port": "5434"})] and "admin" not in harness.os.environ.values()


def test_the_callers_database_url_wins(connected, monkeypatch):
    env, calls = connected
    env.write_text(f"CHECK_CANONICAL_DATABASE_URL={_url('check_canonical_reader')}\n")
    monkeypatch.setenv("DATABASE_URL", "host=localhost port=55440")
    script_login.connect("check_canonical")
    assert calls == [("host=localhost port=55440", {})]


@pytest.mark.parametrize("text, says", [
    ("POSTGRES_PASSWORD=admin\n", "no QUERY_CANONICAL_DATABASE_URL"),
    (f"QUERY_CANONICAL_DATABASE_URL={_url('postgres')}\n", "does not name"),
    (f"QUERY_CANONICAL_DATABASE_URL={_url('check_canonical_reader')}\n", "does not name")])
def test_no_key_or_another_login_stops_before_connecting(connected, text, says):
    env, calls = connected
    env.write_text(text)
    with pytest.raises(SystemExit, match=says):
        script_login.connect("query_canonical")
    assert calls == []


def test_no_script_asks_for_a_password():
    asks = [p.name for p in (ROOT / "scripts").glob("*.py") if "getpass" in p.read_text(encoding="utf-8")]
    assert asks == [], f"scripts that prompt for a password: {asks}"
    for script in script_login.SCRIPT_LOGINS:
        src = (ROOT / "scripts" / f"{script}.py").read_text(encoding="utf-8")
        assert f'connect("{script}"' in src and "psycopg2.connect" not in src, script
