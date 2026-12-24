"""The corruption pass on the harness's built world, rolled back (plan U11 slice 8). The damage is invented for the test:
tests/acceptance/test_r7_ledger.py reads the world's own. A failure says which check failed, never a count, a key or a value."""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import corruption_reversal  # noqa: E402
import gather_reads  # noqa: E402
import seed_corruption_pass as p  # noqa: E402
import three_worlds  # noqa: E402

pytestmark = pytest.mark.db
LEDGER = "truth.corruption_ledger"
LOT_TABLE = "costing.dim_inventory_lots"


def day_before(record) -> str:
    """Invented: a date one day early, which every lot can carry inside the table's own checks."""
    return str(record["produced_date"] - timedelta(days=1))


def year_late(invoice) -> str | None:
    """Invented: no seam is ruled onto an invoice."""
    return str(invoice["paid_date"] + timedelta(days=365)) if invoice["paid_date"] else None


def hashes(db) -> dict:
    with db.cursor() as cur:
        return {t: {cols: three_worlds.table_hash(cur, t, cols)} for t, cols in three_worlds.columns_of(cur).items()
                if t.startswith(("costing.", "truth."))}


def changed(a: dict, b: dict) -> list[str]:
    return [line.split(":")[0] for line in three_worlds.differences(a, b)]


@pytest.fixture
def lots_damaged(db, monkeypatch):
    monkeypatch.delenv(p.WORLD_VAR, raising=False)
    monkeypatch.setattr(p, "DAMAGES", {p.COPACKER_LOTS: p.Damage("rc1", "test", "validity", "produced_date", day_before)})
    # every lot, so that the test never says how many a real run damages
    monkeypatch.setattr(p, "A625_SEAM_LOSS", {p.COPACKER_LOTS: 100})
    corruption_reversal.revert(db)               # the world's own damage, once a seam is on
    with db.cursor() as cur:
        cur.execute("DELETE FROM truth.corruption_ledger")
    before = hashes(db)
    p.damage_records(db)
    return before


def test_only_the_lots_and_their_ledger_change(db, lots_damaged):
    assert changed(lots_damaged, hashes(db)) == [LOT_TABLE, LEDGER]


def test_no_lot_code_and_no_unit_moves(db, lots_damaged):
    cols = ("lot_code", "sku", "run_id", "expiry_date", "units_produced")
    with db.cursor() as cur:
        now = three_worlds.table_hash(cur, LOT_TABLE, cols)
        corruption_reversal.revert(db)
        assert three_worlds.table_hash(cur, LOT_TABLE, cols) == now


def test_taking_every_change_back_gives_the_same_tables(db, lots_damaged):
    corruption_reversal.revert(db)
    assert changed(lots_damaged, hashes(db)) == [LEDGER]


def test_a_value_the_table_refuses_stops_the_pass_without_naming_the_row(db, monkeypatch):
    monkeypatch.delenv(p.WORLD_VAR, raising=False)
    monkeypatch.setattr(p, "DAMAGES", {p.COPACKER_LOTS: p.Damage("rc1", "test", "validity", "produced_date", lambda r: "2999-01-01")})
    monkeypatch.setattr(p, "A625_SEAM_LOSS", {p.COPACKER_LOTS: 100})
    with pytest.raises(RuntimeError, match="^costing.dim_inventory_lots refuses a changed produced_date$"):
        p.damage_records(db)


def test_damage_to_a_table_the_gather_reads_moves_the_gather(db, monkeypatch):
    """So the acceptance test that the gather does not move can fail."""
    monkeypatch.delenv(p.WORLD_VAR, raising=False)
    monkeypatch.setitem(p.SEAMS, p.COPACKER_LOTS, ("costing.fct_supplier_invoices", "invoice_id"))
    monkeypatch.setattr(p, "DAMAGES", {p.COPACKER_LOTS: p.Damage("rc1", "test", "validity", "paid_date", year_late)})
    monkeypatch.setattr(p, "A625_SEAM_LOSS", {p.COPACKER_LOTS: 50})
    with db.cursor() as cur:
        before = gather_reads.gathered(cur)
        p.damage_records(db)
        moved = gather_reads.gathered(cur) != before
    assert moved, "the gather does not see damage in a table it reads"
