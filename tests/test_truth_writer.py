"""generation/truth_writer.py: the superuser refusal, and that it is the only way rows reach truth.

The source scan runs in the fast tier. The refusal tests run on the harness instance (db marker) in a
scratch database. Roles are cluster-level, so each test drops every role it creates; the harness's
only superuser is its bootstrap administrator, which is what "off the shared host" allows.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import psycopg2
import pytest

import harness
from truth_writer import link_truth, SHARED_HOST_ALLOWED, TruthWriteRefused, foreign_superusers, populate_truth

ROOT = Path(__file__).resolve().parent.parent
WRITER = "generation/truth_writer.py"

# A statement or call that puts rows into a truth table. Reads (SELECT ... FROM truth.x),
# DDL (CREATE TABLE truth.x, DROP SCHEMA truth) and grants are not writes.
WRITE_PATTERNS = [
    re.compile(r"\b(insert\s+into|copy|update|merge\s+into)\s+\"?truth\"?\s*\.", re.I),
    re.compile(r"\binsert\s+into\s+\{\}\s*\.", re.I),                        # schema passed as a parameter
    re.compile(r"Identifier\(\s*[\"']truth[\"']\s*[,)]"),                    # sql.Identifier("truth", ...)
    re.compile(r"\bschema\s*=\s*[\"']truth[\"']"),                           # to_sql(..., schema="truth"), dbt config
    re.compile(r"\+?schema:\s*[\"']?truth[\"']?\s*$", re.M),                 # dbt_project.yml +schema: truth
]
SCANNED = (".py", ".sql", ".sh", ".ps1", ".yml", ".yaml")


def truth_writes(text: str) -> list[str]:
    return [m.group(0) for p in WRITE_PATTERNS for m in p.finditer(text)]


def _tracked_sources() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f.endswith(SCANNED) and not f.startswith("tests/")]


def test_scanner_fires_on_every_write_shape():
    planted = [
        "INSERT INTO truth.defect_ledger (sku) VALUES ('x')",
        'insert into "truth".injection_ledger select 1',
        "COPY truth.defect_ledger FROM STDIN",
        "UPDATE truth.injection_ledger SET detected_date = NULL",
        "MERGE INTO truth.defect_ledger d USING x ON true",
        'sql.SQL("INSERT INTO {}.{} VALUES %s").format(sql.Identifier("truth"), t)',
        "df.to_sql('defect_ledger', engine, schema='truth')",
        "    +schema: truth\n",
    ]
    for text in planted:
        assert truth_writes(text), f"the scan missed a truth write: {text!r}"


def test_scanner_ignores_reads_and_ddl():
    for text in ["SELECT * FROM truth.defect_ledger", "CREATE TABLE truth.defect_ledger (sku text)",
                 "DROP SCHEMA IF EXISTS truth CASCADE", "GRANT SELECT ON ALL TABLES IN SCHEMA truth TO x",
                 "--exclude-schema=truth"]:
        assert not truth_writes(text), f"the scan flagged a non-write: {text!r}"


def test_no_code_outside_the_writer_writes_truth_rows():
    hits = {f: truth_writes((ROOT / f).read_text(encoding="utf-8", errors="replace")) for f in _tracked_sources()}
    writers = {f: h for f, h in hits.items() if h}
    assert WRITER in writers, "the scan no longer sees the writer's own insert: the scan or the writer changed"
    others = {f: h for f, h in writers.items() if f != WRITER}
    assert not others, f"rows reach truth outside {WRITER}: {others}"


def test_the_shared_host_allowed_list_is_three_names_written_out():
    # Owner, 2026-11-30: the list is these three, by name. Growing it takes an owner ruling.
    assert SHARED_HOST_ALLOWED == frozenset({"postgres", "flypgadmin", "repmgr"})


def test_the_consumer_credential_check_fails_the_same_three_names():
    import check_consumer_credentials
    assert check_consumer_credentials.PLATFORM_SUPERUSERS == SHARED_HOST_ALLOWED


# ---- the refusal, on the harness ------------------------------------------------------------

PROBE_DB = "truth_writer_probe"
PROBE_ROLES = ("tw_probe_super", "flypgadmin", "postgres", "repmgr", "retail_velocity_decision_tool")


@pytest.fixture
def probe():
    vals = harness.harness_values()
    harness.guard(vals)
    admin = psycopg2.connect(harness.dsn(vals), connect_timeout=5)
    admin.autocommit = True
    with admin.cursor() as c:
        for role in PROBE_ROLES:
            c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
            assert not c.fetchone(), f"role {role} already exists on the harness instance; refusing to touch it"
        c.execute(f"DROP DATABASE IF EXISTS {PROBE_DB} WITH (FORCE)")
        c.execute(f"CREATE DATABASE {PROBE_DB}")
    conn = psycopg2.connect(harness.dsn(dict(vals, HARNESS_PG_DB=PROBE_DB)), connect_timeout=5)
    with conn.cursor() as c:
        c.execute("CREATE SCHEMA truth; CREATE TABLE truth.defect_ledger (sku text, defect_type text); "
                  "CREATE VIEW truth.v AS SELECT 1 AS x")
    conn.commit()
    yield conn, admin
    conn.close()
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {PROBE_DB} WITH (FORCE)")
        for role in PROBE_ROLES:
            c.execute(f"DROP ROLE IF EXISTS {role}")
    admin.close()


def _rows(conn) -> int:
    with conn.cursor() as c:
        c.execute("SELECT count(*) FROM truth.defect_ledger")
        return c.fetchone()[0]


@pytest.mark.db
def test_off_host_the_bootstrap_admin_may_write(probe):
    conn, _ = probe
    n = populate_truth(conn, "defect_ledger", ["sku", "defect_type"], [("a", "x"), ("b", "y")])
    conn.commit()
    assert n == 2 and _rows(conn) == 2


@pytest.mark.db
@pytest.mark.parametrize("attrs", ["SUPERUSER LOGIN", "SUPERUSER NOLOGIN"])
def test_off_host_any_other_superuser_refuses(probe, attrs):
    conn, admin = probe
    with admin.cursor() as c:
        c.execute(f"CREATE ROLE tw_probe_super {attrs}")
    with pytest.raises(TruthWriteRefused, match="tw_probe_super"):
        populate_truth(conn, "defect_ledger", ["sku", "defect_type"], [("a", "x")])
    conn.rollback()
    assert _rows(conn) == 0


@pytest.mark.db
def test_on_the_shared_host_only_postgres_flypgadmin_and_repmgr_are_allowed(probe):
    conn, admin = probe
    with admin.cursor() as c:
        c.execute("SELECT rolname FROM pg_roles WHERE oid = 10")
        bootstrap = c.fetchone()[0]
        for role in ("flypgadmin", "postgres", "repmgr", "retail_velocity_decision_tool"):
            c.execute(f"CREATE ROLE {role} SUPERUSER NOLOGIN")
    with conn.cursor() as c:
        assert foreign_superusers(c) == sorted([bootstrap, "retail_velocity_decision_tool"])
    conn.rollback()
    with pytest.raises(TruthWriteRefused, match="retail_velocity_decision_tool"):
        populate_truth(conn, "defect_ledger", ["sku", "defect_type"], [("a", "x")])
    conn.rollback()
    with admin.cursor() as c:
        c.execute("ALTER ROLE retail_velocity_decision_tool NOSUPERUSER")
    with conn.cursor() as c:
        assert foreign_superusers(c) == [bootstrap]  # the marker present, the bootstrap admin is not allowed
    conn.rollback()


@pytest.mark.db
def test_only_a_truth_table_is_written(probe):
    conn, _ = probe
    for target in ("v", "no_such_table"):
        with pytest.raises(TruthWriteRefused, match="is not a table"):
            populate_truth(conn, target, ["x"], [(1,)])
        conn.rollback()


@pytest.mark.db
def test_the_writer_leaves_the_commit_to_its_caller(probe):
    conn, _ = probe
    populate_truth(conn, "defect_ledger", ["sku", "defect_type"], [("a", "x")])
    conn.rollback()
    assert _rows(conn) == 0


@pytest.mark.db
def test_a_link_fills_one_empty_row_each_or_is_refused(probe):
    conn, _ = probe
    populate_truth(conn, "defect_ledger", ["sku", "defect_type"], [("a", None), ("b", None), ("twice", None), ("twice", None), ("full", "x")])
    conn.commit()
    link_truth(conn, "defect_ledger", ("sku",), "defect_type", [("a", "one"), ("b", "two")])
    with conn.cursor() as c:
        c.execute("SELECT sku, defect_type FROM truth.defect_ledger WHERE sku IN ('a', 'b') ORDER BY 1")
        assert c.fetchall() == [("a", "one"), ("b", "two")]
    conn.rollback()
    for sku in ("nobody", "twice", "full"):
        with pytest.raises(TruthWriteRefused, match="exactly one empty row"):
            link_truth(conn, "defect_ledger", ("sku",), "defect_type", [(sku, "y")])
        conn.rollback()
