"""U9 R1 step 2: product_master's physical figures and a shipment's pallets come from the spec (A2.07, A2.20-A2.23).

Fast tier: reads the catalogue and seed_retailer.pallets_for, no database.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))

import seed_config  # noqa: E402
from seed_retailer import pallets_for  # noqa: E402

SKU = {p["sku"]: p for p in seed_config.ALL_SKUS + seed_config.CLUB_SKUS}


def test_the_12oz_sauce_case_is_a208s_worked_case():
    p = SKU["CHP-AS-001-S"]
    assert p["case_weight_lbs"] == 13.63            # A2.08: 12.96 of product, 13.63 shipped with A2.23's carton
    assert p["case_dims"] == (10.8, 8.1, 8.5)       # A2.21
    assert p["pallet"] == {"club": (16, 6), "walmart": (16, 9), "grocery": (16, 6)}   # A2.07


def test_the_club_twin_pallet_is_a537s_75():
    assert SKU["CHP-AS-002-C"]["pallet"]["club"] == (15, 5)


def test_a_full_club_pallet_is_one_and_one_case_more_is_two():
    pack = SKU["CHP-AS-001-S"]["case_pack_qty"]
    full = 96 * pack
    assert pallets_for("costco", [["CHP-AS-001-S", full, full, None]]) == 1
    assert pallets_for("costco", [["CHP-AS-001-S", full + 1, full + 1, None]]) == 2
    # Walmart's taller limit takes 144 of the same case on one pallet
    assert pallets_for("walmart", [["CHP-AS-001-S", full + 1, full + 1, None]]) == 1


def test_lines_share_pallets_and_an_empty_shipment_still_takes_one():
    pack = SKU["CHP-AS-001-S"]["case_pack_qty"]
    half = 48 * pack
    rows = [["CHP-AS-001-S", half, half, None], ["CHP-AS-002-S", half, half, None]]
    assert pallets_for("kroger", rows) == 1
    assert pallets_for("kroger", [["CHP-AS-001-S", 10, 0, "short"]]) == 1
