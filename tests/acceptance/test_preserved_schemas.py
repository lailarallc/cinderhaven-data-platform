"""What the rebuild must leave alone, and what it must refill (plan U19's contracts, checked again at U12's relock).

tests/harness.py plants stand-ins for EDI's schemas and production-demand-forecast's snapshot tables before every seed,
so the world under test is a full `make seed` over tables it could have lost. `voidfinder.store_addresses` is the other
kind of contract: the rebuild refills it, one row per store.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import harness

ROOT = Path(__file__).resolve().parents[2]
HASHES = (ROOT / "sql" / "preserved_hashes.sql").read_text(encoding="utf-8")
#: Every file that can write to the database during a rebuild.
WRITES = [p for d, ext in (("generation", "*.py"), ("sql", "*_schema.sql"), ("cinderhaven/models", "*"),
                           ("cinderhaven/macros", "*"), ("cinderhaven/snapshots", "*"))
          for p in sorted((ROOT / d).rglob(ext)) if p.is_file() and p.suffix in (".py", ".sql", ".yml")]


def _hashes(cur) -> dict[str, tuple[int, str]]:
    cur.execute(HASHES)
    return {t: (n, h) for t, n, h in cur.fetchall()}


def _planted(cur) -> dict[str, tuple[int, str]]:
    """What the hashes are for stand-ins nothing has touched, made afresh from the rows harness.py plants."""
    cur.execute("SELECT count(*), md5(string_agg(t::text, '|' ORDER BY t::text COLLATE \"C\")) "
                f"FROM (SELECT k::int, v::text, d::date, n::numeric(9,2) FROM (VALUES {harness.PRESERVED_ROWS}) "
                "AS x(k, v, d, n)) t")
    row = cur.fetchone()
    want = {f"{schema}.{t}": row for schema, tables in harness.PRESERVED.items() for t in tables}
    return {**want, "edi_staging.v_850": row}


def test_no_seeder_ddl_or_model_names_a_preserved_schema():
    seen = {p.name for p in WRITES}
    assert {"seed_all.py", "seed_void_patterns.py", "raw_schema.sql", "stg_retailers.sql"} <= seen, "the rebuild's own files were not found"
    names = re.compile(r"\b(" + "|".join(harness.PRESERVED) + r")\b")
    named = [str(p.relative_to(ROOT)) for p in WRITES if names.search(p.read_text(encoding="utf-8"))]
    assert not named, f"the rebuild must not touch another repo's schema: {named}"


def test_the_hash_file_and_the_login_cover_the_same_schemas():
    import create_platform_logins
    in_sql = set(re.findall(r"'([a-z_]+)'", re.search(r"nspname IN \((.*?)\)", HASHES).group(1)))
    assert in_sql == set(harness.PRESERVED) == set(create_platform_logins.PRESERVED)


@pytest.mark.db
def test_a_full_seed_leaves_every_preserved_table_byte_identical(db):
    with db.cursor() as cur:
        assert _hashes(cur) == _planted(cur)


@pytest.mark.db
@pytest.mark.parametrize("damage", [
    "UPDATE edi_raw.x12_850 SET v = 'a|c' WHERE k = 1",
    "DELETE FROM edi_marts.fct_match WHERE ctid = (SELECT min(ctid) FROM edi_marts.fct_match WHERE k = 2)",
    "DROP TABLE production_demand_forecast.snapshot_meta",
    "DROP VIEW edi_staging.v_850",
    "CREATE TABLE edi_marts.stray (k int)",
])
def test_one_changed_lost_or_added_thing_is_caught(db, damage):
    with db.cursor() as cur:
        cur.execute(damage)
        assert _hashes(cur) != _planted(cur)


@pytest.mark.db
def test_store_addresses_holds_one_row_for_each_store(db):
    with db.cursor() as cur:
        cur.execute("SELECT count(*) FROM raw.stores")
        assert cur.fetchone()[0] > 0, "not yet generated: raw.stores"
        cur.execute("SELECT count(*) FROM raw.stores s FULL JOIN voidfinder.store_addresses a USING (store_id) "
                    "WHERE s.store_id IS NULL OR a.store_id IS NULL")
        assert cur.fetchone()[0] == 0  # store_id is each table's primary key, so no store has two rows
