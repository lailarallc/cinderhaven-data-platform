"""U9 R1 step 3: truth.defect_ledger holds exactly the defects product_master carries (database tier).

Needs a rebuilt world at run seed 0 (python tests/harness.py rebuild).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))

import seed_config  # noqa: E402

MISSING = tuple(f for fields in seed_config.OWN_FILE_FIELDS.values() for f in fields)


def _gtin_ok(g: str) -> bool:
    return g[-1] == seed_config._gtin14_check_digit(g[:13])


def _ledger(db, defect_type):
    with db.cursor() as cur:
        cur.execute("SELECT sku, field_name FROM truth.defect_ledger WHERE defect_type = %s", (defect_type,))
        return set(cur.fetchall())


def test_the_planted_check_digits_are_the_failing_ones(db):
    with db.cursor() as cur:
        cur.execute("SELECT sku, gtin14 FROM raw.product_master")
        failing = {(sku, "gtin14") for sku, g in cur.fetchall() if g is not None and not _gtin_ok(g)}
    assert failing == _ledger(db, "check_digit"), "planted check digits differ from the GTINs that fail"


def test_the_check_digit_count_is_a214s_share():
    n = len(seed_config.ALL_PRODUCTS)
    k = sum(not d["gtin_valid"] for d in seed_config.compute_defect_profile().values())
    assert k == round(seed_config.A214_MIX["check_digit"] / 100 * n), f"{k} planted on {n} SKUs"


def test_every_null_field_is_a_ledger_row_and_nothing_else_is(db):
    with db.cursor() as cur:
        cur.execute("SELECT sku, " + ", ".join(f"{c} IS NULL" for c in MISSING) + " FROM raw.product_master")
        null = {(r[0], c) for r in cur.fetchall() for c, gone in zip(MISSING, r[1:]) if gone}
    assert null == _ledger(db, "missing_field")
