"""scripts/backup_production.py on the harness: a real pg_dump, restored into a throwaway database and counted; and a
file that is cut short or misses a table is never left behind as a backup."""
from __future__ import annotations

import subprocess

import psycopg2
import pytest

import backup_production as bp
import harness
import local_db

pytestmark = pytest.mark.db

SOURCE, COPY = "backup_probe", "backup_probe_restored"
SETUP = """
CREATE SCHEMA raw; CREATE SCHEMA truth; CREATE SCHEMA edi_raw;
CREATE TABLE raw.stores (id int PRIMARY KEY, name text);
INSERT INTO raw.stores SELECT g, 'store ' || g FROM generate_series(1, 5000) g;
CREATE TABLE raw.orders (id serial PRIMARY KEY, store int REFERENCES raw.stores);
INSERT INTO raw.orders (store) SELECT 1 + g % 5000 FROM generate_series(1, 20000) g;
CREATE TABLE raw.empty (x int);
CREATE TABLE raw.scans (d int, v text) PARTITION BY RANGE (d);
CREATE TABLE raw.scans_1 PARTITION OF raw.scans FOR VALUES FROM (0) TO (10);
INSERT INTO raw.scans SELECT g % 10, md5(g::text) FROM generate_series(1, 9000) g;
CREATE TABLE truth.cause (x int); INSERT INTO truth.cause VALUES (1), (2);
CREATE TABLE edi_raw.x12_850 (body text); INSERT INTO edi_raw.x12_850 VALUES ('a|b'), (NULL);
CREATE VIEW raw.v AS SELECT * FROM raw.stores;
"""


def _counts(vals, db) -> dict[str, int]:
    conn = psycopg2.connect(harness.dsn(dict(vals, HARNESS_PG_DB=db)))
    with conn.cursor() as c:
        c.execute("SELECT format('%I.%I', schemaname, tablename) FROM pg_tables "
                  "WHERE schemaname NOT IN ('pg_catalog', 'information_schema')")
        out = {}
        for (t,) in c.fetchall():
            c.execute(f"SELECT count(*) FROM {t}")
            out[t] = c.fetchone()[0]
    conn.close()
    return out


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    vals = harness.harness_values()
    harness.guard(vals)
    admin = psycopg2.connect(harness.dsn(vals))
    admin.autocommit = True
    with admin.cursor() as c:
        for name in (SOURCE, COPY):
            c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
            c.execute(f"CREATE DATABASE {name} TEMPLATE template0")
    conn = psycopg2.connect(harness.dsn(dict(vals, HARNESS_PG_DB=SOURCE)))
    with conn, conn.cursor() as c:
        c.execute(SETUP)
    conn.close()
    env = tmp_path_factory.mktemp("env") / ".env"
    env.write_text(f"POSTGRES_USER={vals['HARNESS_PG_USER']}\nPOSTGRES_PASSWORD={vals['HARNESS_PG_PASSWORD']}\n"
                   f"POSTGRES_DB={SOURCE}\n", encoding="utf-8")
    yield vals, env
    with admin.cursor() as c:
        for name in (SOURCE, COPY):
            c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
    admin.close()


def _run(probe, tmp_path) -> int:
    vals, env = probe
    return bp.main(["--port", vals["HARNESS_PG_PORT"], "--env-file", str(env), "--backup-dir", str(tmp_path)])


def test_the_backup_restores_every_table_with_every_row(probe, tmp_path, capsys):
    vals, _ = probe
    assert _run(probe, tmp_path) == 0
    out = capsys.readouterr()
    assert vals["HARNESS_PG_PASSWORD"] not in out.out + out.err and "All 6 tables are in it" in out.out
    (dump,) = tmp_path.glob("backup-prod-*.dump")
    cmd, env = local_db.client("pg_restore", vals, "-w", "-d", COPY, "--exit-on-error", str(dump))
    r = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    was = _counts(vals, SOURCE)
    assert len(was) == 7 and _counts(vals, COPY) == was  # six with rows of their own, and the partitioned parent


def _spoil(monkeypatch, change):
    real = bp.backup

    def spoiled(creds, port, out, fake=""):
        done = real(creds, port, out, fake)
        change(out)
        return done
    monkeypatch.setattr(bp, "backup", spoiled)


def test_a_file_cut_short_is_not_kept(probe, tmp_path, capsys, monkeypatch):
    _spoil(monkeypatch, lambda out: out.write_bytes(out.read_bytes()[:-20000]))
    assert _run(probe, tmp_path) == 1
    assert "does not read back to its end" in capsys.readouterr().out and not list(tmp_path.iterdir())


def test_a_file_that_misses_a_table_is_not_kept(probe, tmp_path, capsys, monkeypatch):
    whole = bp.whole
    monkeypatch.setattr(bp, "whole", lambda out: (whole(out)[0], whole(out)[1] - 1))
    assert _run(probe, tmp_path) == 1
    assert "holds 5 tables' data and the database has 6" in capsys.readouterr().out and not list(tmp_path.iterdir())


def test_a_refused_login_says_so_and_leaves_no_file(probe, tmp_path, capsys):
    vals, _ = probe
    bad = tmp_path / "bad.env"
    bad.write_text("POSTGRES_USER=nobody_here\nPOSTGRES_PASSWORD=not-it\nPOSTGRES_DB=backup_probe\n", encoding="utf-8")
    assert bp.main(["--port", vals["HARNESS_PG_PORT"], "--env-file", str(bad), "--backup-dir", str(tmp_path)]) == 1
    out = capsys.readouterr()
    assert "there is no backup" in out.out and "not-it" not in out.out + out.err and not list(tmp_path.glob("*.dump"))
