"""docs/sizing/refused_rows.py on rows made by hand: it finds the deductions on one side only and says what was refused. No database."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))
import refused_rows as rr  # noqa: E402


def side(deductions, errors=(), refused=()) -> dict:
    return {"raw.retailer_deductions": [dict(zip(("deduction_id", "order_id", "deduction_type", "deduction_date", "amount"), d)) for d in deductions],
            "truth.deduction_errors": [dict(zip(("deduction_id", "error_type", "sku"), e)) for e in errors],
            "raw.retailer_receipt_lines": [{"shipment_id": s, "sku": k, "discrepancy_reason": "quality_rejection"} for s, k in refused],
            "raw.retailer_shipments": [{"order_id": f"O{i}", "shipment_id": f"S{i}"} for i in range(4)]}


KEPT = ("O0", "short_ship", "2024-02-01", "10.00")


def test_a_changed_id_alone_is_no_change():
    assert rr.compare(side([("D1", *KEPT)]), side([("D2", *KEPT)])) == ([], {})


def test_an_added_row_is_named_with_the_error_behind_it_and_what_was_refused():
    new = [("D2", "O1", "short_ship", "2024-03-01", "75.00"), ("D3", "O2", "short_ship", "2024-03-02", "20.00"), ("D4", "O3", "short_ship", "2024-03-03", "5.00")]
    lines, net = rr.compare(side([("D1", *KEPT)], refused=[("S1", "A"), ("S2", "B")]),
                            side([("D1", *KEPT), *new], errors=[("D2", "receiving_miscount", "A"), ("D3", "receiving_miscount", "A")]))
    assert [x.split("before, ")[1] for x in lines] == ["its own line was refused", "another line on its load was refused", "nothing refused on its load"]
    assert "receiving_miscount on A" in lines[0] and "no error behind it" in lines[2]
    assert net == {"short_ship": [3, 100.0]}


def test_a_row_that_only_moved_to_another_order_nets_to_nothing():
    lines, net = rr.compare(side([("D1", *KEPT)]), side([("D1", "O1", *KEPT[1:])]))
    assert [x.split()[0] for x in lines] == ["added", "gone"] and net == {"short_ship": [0, 0.0]}
