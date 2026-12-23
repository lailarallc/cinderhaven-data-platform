"""tests/offhost_manifest.py: what it refuses, and what makes two worlds, or a manifest and a commit, differ."""
from __future__ import annotations

import json

import pytest

import harness
import offhost_manifest as om

ROWS = [("raw.stores", 3, "aa"), ("raw.orders", 0, "bb")]


def test_the_same_world_has_no_difference_and_each_kind_of_change_is_named():
    m = om.make(ROWS, "f")
    assert om.differences(m, list(reversed(ROWS))) == []
    assert om.differences(m, [("raw.stores", 3, "ax"), ROWS[1]]) == ["raw.stores"]
    assert om.differences(m, [("raw.stores", 4, "aa"), ROWS[1]]) == ["raw.stores"]
    assert om.differences(m, ROWS[:1]) == ["raw.orders"]
    assert om.differences(m, [*ROWS, ("copack.stray", 1, "cc")]) == ["copack.stray"]


def test_a_manifest_of_no_tables_is_refused():
    with pytest.raises(om.ManifestError):
        om.make([], "f")


def test_a_manifest_is_stale_once_a_world_file_changes():
    good = {**om.make(ROWS, "f"), "python": "3.13.1"}
    assert om.problems(good, "f") == []
    assert "have changed" in om.problems(good, "g")[0]
    assert om.problems({**good, "run_seed": 1}, "f") and om.problems({**good, "python": "3.14.0"}, "f")
    assert om.problems({**good, "tables": []}, "f")


def test_check_fails_on_a_missing_and_on_a_stale_manifest(tmp_path, capsys):
    path = tmp_path / "m.json"
    assert om.main(["--check", "--out", str(path)]) == 1
    path.write_text(json.dumps({**om.make(ROWS, "old"), "python": "3.13.1"}))
    assert om.main(["--check", "--out", str(path)]) == 1 and "stale" in capsys.readouterr().err
    path.write_text(json.dumps({**om.make(ROWS, om.world_files()), "python": "3.13.1"}))
    assert om.main(["--check", "--out", str(path)]) == 0


def test_the_committed_manifest_waits_for_both_writers():
    units = {"U10": {"done": True}, "U11": {"done": False}}
    assert om.unfinished(units) == ["U11"]
    assert om.unfinished({"U10": {"done": True}, "U11": {"done": True}}) == []


def test_nothing_is_built_from_uncommitted_files(monkeypatch, tmp_path):
    monkeypatch.setattr(om, "uncommitted", lambda: ["sql/raw_schema.sql"])
    monkeypatch.setattr(harness, "run_seed", lambda *_: pytest.fail("it built"))
    assert om.main(["--out", str(tmp_path / "m.json")]) == 1 and not list(tmp_path.iterdir())


@pytest.mark.db
def test_the_world_hash_is_the_same_whatever_language_the_database_sorts_in(db):
    """Production's language is not on record. Code points put 'B' before 'a'; US English does not."""
    import psycopg2
    vals = harness.harness_values()
    admin = psycopg2.connect(harness.dsn(vals))
    admin.autocommit = True
    text = (harness.ROOT / "sql" / "world_hashes.sql").read_text(encoding="utf-8")
    seen, orders = [], []
    try:
        for name, how in (("hash_c", "LOCALE_PROVIDER builtin BUILTIN_LOCALE 'C.UTF-8'"),
                          ("hash_en", "LOCALE_PROVIDER icu ICU_LOCALE 'en-US'")):
            with admin.cursor() as c:
                c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
                c.execute(f"CREATE DATABASE {name} TEMPLATE template0 {how}")
            conn = psycopg2.connect(harness.dsn(dict(vals, HARNESS_PG_DB=name)))
            with conn.cursor() as c:
                c.execute("CREATE SCHEMA raw; CREATE TABLE raw.t (v text); INSERT INTO raw.t VALUES ('a'), ('B'), ('_c'), ('É')")
                c.execute("SELECT string_agg(v, ',' ORDER BY v) FROM raw.t")
                orders.append(c.fetchone()[0])
                c.execute(text)
                seen.append(c.fetchall())
            conn.close()
    finally:
        with admin.cursor() as c:
            for name in ("hash_c", "hash_en"):
                c.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        admin.close()
    assert orders[0] != orders[1], "the two databases sort alike, so this proves nothing"
    assert seen[0] == seen[1] and len(seen[0]) == 1
