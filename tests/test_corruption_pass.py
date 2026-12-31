"""The corruption pass, without a database (plan U11 slice 8): the pass's own SQL runs on SQLite, over lots invented for the
test. tests/test_corruption_pass_db.py runs it on the harness.

Where a test needs damage no ruling names, it invents it. A failure says which check failed, never how many records or
which."""
from __future__ import annotations

import os
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import psycopg2
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import corruption_reversal  # noqa: E402
import gather_reads  # noqa: E402
import seed_all  # noqa: E402
import seed_config  # noqa: E402
import seed_corruption_pass as p  # noqa: E402
import three_worlds  # noqa: E402

LOTS = p.COPACKER_LOTS
RULED = p.DAMAGES[LOTS]
N = 20000
sqlite3.register_converter("DATE", lambda b: date.fromisoformat(b.decode()))


def cut(record) -> str:
    """Invented: the size's code arrives without its last character."""
    return record["sku"][:-1]


def damage(**changes) -> p.Damage:
    return p.Damage(**{**dict(root_cause="rc1", defect_type="test", dama_dimension="validity", column="sku", change=cut), **changes})


def lots(n=N) -> list[dict]:
    day = date(2023, 1, 7)
    return [{"lot_code": f"T-{i:05d}", "sku": f"SKU-{i % 50:02d}", "produced_date": day + timedelta(weeks=i % 150),
             "expiry_date": day + timedelta(weeks=i % 150, days=540), "units_produced": 1000 + i} for i in range(n)]


class Cursor:
    def __init__(self, conn):
        self.cur = conn.cursor()

    def execute(self, query, args=()):
        self.cur.execute(query.replace("%s", "?"), args)

    def __getattr__(self, name):
        return getattr(self.cur, name)


class Lite:
    """SQLite behind the three calls the pass makes of a connection."""
    def __init__(self):
        self.db = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
        self.db.execute("ATTACH ':memory:' AS costing")
        self.db.execute("ATTACH ':memory:' AS truth")
        self.db.execute("CREATE TABLE costing.dim_inventory_lots (lot_code TEXT PRIMARY KEY, sku TEXT, produced_date DATE, "
                        "expiry_date DATE, units_produced INT)")
        self.db.executemany("INSERT INTO costing.dim_inventory_lots VALUES (?, ?, ?, ?, ?)",
                            [(r["lot_code"], r["sku"], str(r["produced_date"]), str(r["expiry_date"]), r["units_produced"]) for r in lots(2000)])
        self.db.execute(f"CREATE TABLE truth.corruption_ledger (corruption_id INTEGER PRIMARY KEY, {', '.join(p.LEDGER_COLUMNS)})")

    def cursor(self):
        return Cursor(self.db)

    def lots(self):
        return self.db.execute("SELECT * FROM costing.dim_inventory_lots ORDER BY 1").fetchall()


@pytest.fixture
def world(monkeypatch):
    def record(conn, table, columns, rows):
        conn.db.executemany(f"INSERT INTO truth.{table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", rows)
    monkeypatch.setattr(p, "populate_truth", record)
    monkeypatch.delenv(p.WORLD_VAR, raising=False)
    return Lite()


# ---------------------------------------------------------------- what is damaged
def test_the_ruled_damage_is_the_only_one():
    assert list(p.DAMAGES) == [LOTS]
    assert (RULED.root_cause, RULED.defect_type, RULED.dama_dimension, RULED.column) == (
        "rc1", "date_auto_format", "consistency", "produced_date")


@pytest.mark.parametrize("made,expires,says", [
    ((2024, 3, 9), (2025, 9, 9), "2024-09-03"),
    ((2024, 9, 3), (2026, 3, 3), "2024-03-09"),
    ((2024, 3, 13), (2025, 9, 13), None),           # there is no thirteenth month
    ((2024, 3, 9), (2024, 9, 3), None),             # on the day it expires
    ((2024, 3, 9), (2024, 9, 4), "2024-09-03")])
def test_a_produced_date_is_swapped_where_that_is_a_date_before_the_lot_expires(made, expires, says):
    assert p.day_month_swapped({"produced_date": date(*made), "expiry_date": date(*expires)}) == says


def test_a_date_that_reads_the_same_swapped_is_never_damaged(monkeypatch):
    monkeypatch.setitem(p.A625_SEAM_LOSS, LOTS, 100)
    same = [{**r, "produced_date": date(2024, 5, 5)} for r in lots(50)]
    assert p.mutations(LOTS, RULED, same) == []


@pytest.mark.parametrize("ruled", [damage(), RULED], ids=["every lot can be", "only a swappable date"])
def test_the_share_of_all_records_is_a6_25s(ruled):
    got = len(p.mutations(LOTS, ruled, lots()))
    want = seed_config.A625_SEAM_LOSS[LOTS] / 100
    assert abs(got / N - want) < 4 * (want / N) ** 0.5, "the damaged share is not the row's"


def test_too_few_records_to_carry_the_share_are_refused():
    with pytest.raises(ValueError, match="too few"):
        p.mutations(LOTS, damage(change=lambda r: "x" if r["lot_code"].endswith("001") else None), lots())


def test_the_pass_moves_no_shared_stream_and_repeats_itself():
    import random
    random.seed(5)
    state = random.getstate()
    first = p.mutations(LOTS, damage(), lots())
    assert random.getstate() == state, "the pass drew from the shared stream"
    assert first == p.mutations(LOTS, damage(), lots())
    kept = {m[5] for m in first}
    assert {m[5] for m in p.mutations(LOTS, damage(), lots()[::-1])} == kept, "the order of the records decides"


@pytest.mark.parametrize("column", ["lot_code", "run_id"])
def test_a_lot_code_and_a_run_are_never_changed(column):
    with pytest.raises(ValueError, match="never changes"):
        p.mutations(LOTS, damage(column=column), lots(10))


def test_a_lot_code_is_never_changed_where_it_is_not_the_key(monkeypatch):
    monkeypatch.setitem(p.SEAMS, LOTS, ("costing.fct_lot_shipments", "order_id"))
    with pytest.raises(ValueError, match="never changes lot_code"):
        p.check(LOTS, damage(column="lot_code"))


def test_units_are_never_changed():
    with pytest.raises(ValueError, match="money or units"):
        p.mutations(LOTS, damage(column="units_produced", change=lambda r: "7"), lots(100))


def test_the_translator_seam_is_named_and_refused():
    with pytest.raises(ValueError, match="855 and 856"):
        p.check("erp_edi_translator", damage())
    with pytest.raises(ValueError, match="not a seam ruled"):
        p.check("edi_retailer_997", damage())
    assert sorted(p.SEAMS) == sorted(seed_config.A625_SEAM_LOSS), "a seam with a rate and no table, or the reverse"
    assert not set(p.SEAMS) & set(p.WAITING)


# ---------------------------------------------------------------- the reversal
def test_taking_every_change_back_gives_the_same_table(world):
    before = world.lots()
    p.damage_records(world)
    after = world.lots()
    assert after != before, "the pass changed nothing"
    others = [[(*r[:2], *r[3:]) for r in rows] for rows in (before, after)]
    assert others[0] == others[1], "the pass changed another column"
    corruption_reversal.revert(world)
    assert world.lots() == before, "the ledger does not account for every change"


def test_a_change_the_ledger_does_not_hold_survives_the_reversal(world):
    before = world.lots()
    p.damage_records(world)
    world.db.execute("DELETE FROM truth.corruption_ledger WHERE corruption_id = (SELECT max(corruption_id) FROM truth.corruption_ledger)")
    corruption_reversal.revert(world)
    assert world.lots() != before


def test_a_ledger_row_that_does_not_match_its_record_stops_the_reversal(world):
    p.damage_records(world)
    world.db.execute("UPDATE costing.dim_inventory_lots SET produced_date = '1900-01-01'")
    with pytest.raises(RuntimeError, match="does not say what it should$"):
        corruption_reversal.revert(world)


@pytest.mark.parametrize("name", ["pre_injection", "pre_corruption"])
def test_no_other_world_is_damaged(world, monkeypatch, name):
    before = world.lots()
    monkeypatch.setenv(p.WORLD_VAR, name)
    with pytest.raises(RuntimeError, match="only the final world"):
        p.damage_records(world)
    assert world.lots() == before


def test_a_refused_change_never_repeats_the_databases_message():
    class Refuses:
        def execute(self, *_):
            raise psycopg2.IntegrityError("Failing row contains (SECRET)")
    with pytest.raises(RuntimeError) as e:
        p.change_one(Refuses(), "costing.dim_inventory_lots", "lot_code", "sku", "SECRET", "SECRET", "SECRET")
    assert "SECRET" not in str(e.value) and e.value.__suppress_context__


def test_the_ledgers_columns_are_the_tables():
    ddl = (ROOT / "sql" / "truth_schema.sql").read_text(encoding="utf-8")
    body = ddl.split("CREATE TABLE truth.corruption_ledger (")[1].split("\n);")[0]
    names = [line.split()[0] for line in body.splitlines() if line.strip() and not line.strip().startswith(("CHECK", "--"))]
    assert names == ["corruption_id", *p.LEDGER_COLUMNS]


def test_the_two_ledgers_never_meet():
    # The one name it takes from the injection frame is the variable that says which world is being built.
    source = Path(p.__file__).read_text(encoding="utf-8")
    assert "injection_ledger" not in source and "raw.error_events" not in source
    assert [line for line in source.splitlines() if "import" in line and "seed_error_injection" in line] == [
        "from seed_error_injection import WORLD_VAR"]


# ---------------------------------------------------------------- where it runs
@pytest.mark.parametrize("name", ["final", "pre_corruption", "pre_injection"])
def test_the_pass_is_the_last_generator_before_the_marts_and_runs_in_the_final_world_only(monkeypatch, name):
    from unittest.mock import MagicMock
    monkeypatch.setenv(p.WORLD_VAR, os.environ.get(p.WORLD_VAR, "final"))
    steps = []
    monkeypatch.setattr(seed_all.psycopg2, "connect", MagicMock())
    for quiet in ("coverage_gate", "dbt_env", "execute_ddl", "attach_foreign_keys", "assert_staging_built_here", "verify_counts"):
        monkeypatch.setattr(seed_all, quiet, lambda *a: None)
    monkeypatch.setattr(seed_all, "detach_foreign_keys", lambda conn: [])
    monkeypatch.setattr(seed_all, "start_generator", lambda module: lambda: None)
    monkeypatch.setattr(seed_all, "run_generator", steps.append)
    monkeypatch.setattr(seed_all, "run_dbt", lambda *a: steps.append("staging"))
    monkeypatch.setattr(seed_all, "full_build", lambda: steps.append("marts"))
    monkeypatch.setattr(seed_all.seed_case_pack, "record", lambda: None)       # no step ran, so disaster 1 is not settled
    seed_all.main(name)
    want = ["seed_costing", *(["seed_corruption_pass"] if name == "final" else []), "marts", "seed_consequences"]      # the last writes truth alone
    assert steps[-len(want):] == want and steps.count("seed_corruption_pass") == (name == "final")


# ---------------------------------------------------------------- the canonical gather (ruling 20261223-1300)
def damaged_and_gathered() -> set[str]:
    """The tables the pass may damage that the gather reads, itself or through a model."""
    return {p.SEAMS[seam][0] for seam in p.DAMAGES} & gather_reads.tables(";".join(gather_reads.statements()))


def test_the_gather_reads_no_table_the_pass_damages():
    assert not damaged_and_gathered(), "a ruling must say what must differ in the gather"


@pytest.mark.parametrize("table", ["costing.fct_supplier_invoices", "raw.sku_distributors", "raw.promotions"])
def test_a_seam_on_a_table_the_gather_reads_fails_until_ruled(monkeypatch, table):
    monkeypatch.setitem(p.SEAMS, LOTS, (table, "id"))
    assert damaged_and_gathered() == {table}


def test_the_gathers_tables_come_from_its_text_and_the_models_behind_it():
    assert gather_reads.tables("SELECT 1 FROM raw.stores") == {"raw.stores"}
    behind = gather_reads.tables("SELECT 1 FROM public_marts.fct_retailer_orders")
    assert {"public_marts.fct_retailer_orders", "raw.retailer_orders"} <= behind


# ---------------------------------------------------------------- tests/three_worlds.py reversal
@pytest.mark.parametrize("honest", [True, False])
def test_the_world_reversal_names_a_table_the_ledger_does_not_explain(monkeypatch, honest):
    from unittest.mock import MagicMock
    cols = ("a",)
    world = {"costing.x": "1", "raw.y": "2", "truth.corruption_ledger": "9", "public_marts.m": "9"}
    monkeypatch.setattr(three_worlds.corruption_reversal, "revert", lambda conn: world.update({"costing.x": "0"} if honest else {}))
    monkeypatch.setattr(three_worlds, "columns_of", lambda cur: dict.fromkeys(world, cols))
    monkeypatch.setattr(three_worlds, "table_hash", lambda cur, t, c: world[t])
    before = {t: {cols: h} for t, h in {**world, "costing.x": "0", "truth.corruption_ledger": "0", "public_marts.m": "0"}.items()}
    conn = MagicMock()
    assert three_worlds.reversal(conn, before) == ([] if honest else ["costing.x: rows differ"])
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
