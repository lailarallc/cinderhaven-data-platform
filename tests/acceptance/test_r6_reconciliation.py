"""The R6 reconciliation suite (plan U7): `tests/r6_reconciliation.py`'s pytest wrapper. PYTEST_DONT_REWRITE

The planted cases run on in-memory lines, so they hold in the fast tier; their quantities are synthetic. The
presence legs, cancellation floors, A5.19's 855 discrepancy, the late_cancel rate and the scored-in-full gap are
draws tested across seeds on the world, which U10 writes.
"""
from __future__ import annotations

from datetime import date

import pytest

import r6_reconciliation as r6

D1, D2, D3, D4 = date(2024, 3, 1), date(2024, 3, 5), date(2024, 3, 9), date(2024, 3, 20)


def line(orig=10, current=10, shipments=()):
    return r6.Line("PO1", "S1", orig, current, list(shipments))


def rev(d, who, before, after, sku="S1", kind="quantity_change"):
    return r6.Revision(d, sku, who, kind, before, after)


def stored_for(ln, revs):
    t = r6.terms(ln, revs)
    return {k: getattr(t, k) for k in r6.FIVE}


def check(ln, revs, stored=None):
    return r6.problems(ln, revs, stored if stored is not None else stored_for(ln, revs))


# ---------------------------------------------------------------- the identity, line by line
def test_a_cut_and_a_short_ship_reconcile_as_two_terms():
    ln, revs = line(current=8, shipments=[(D4, 6)]), [rev(D1, "retailer", 10, 8)]
    t = r6.terms(ln, revs)
    assert (t.retailer_reduction, t.fill_failure, t.over_ship) == (2, 2, 0)
    assert check(ln, revs) == []


def test_split_shipments_sum_so_the_second_erases_no_fill_failure():
    ln = line(shipments=[(D3, 6), (D4, 4)])
    assert r6.terms(ln, []).fill_failure == 0 and check(ln, []) == []


def test_over_ship_is_the_clipped_part_and_the_identity_still_sums():
    ln = line(shipments=[(D4, 12)])
    t = r6.terms(ln, [])
    assert (t.fill_failure, t.over_ship) == (0, 2) and check(ln, []) == []


def test_a_retailer_increase_nets_up_with_every_term_non_negative():
    ln, revs = line(current=12, shipments=[(D4, 12)]), [rev(D1, "retailer", 10, 12)]
    assert r6.terms(ln, revs).retailer_increase == 2 and check(ln, revs) == []


def test_a_stored_decomposition_that_does_not_sum_fails():
    ln, revs = line(current=8, shipments=[(D4, 6)]), [rev(D1, "retailer", 10, 8)]
    bad = dict(stored_for(ln, revs), fill_failure=1)
    assert any("stored terms sum to" in p for p in check(ln, revs, bad))


def test_a_term_moved_between_initiators_sums_but_fails_the_rebuild():
    ln, revs = line(current=8, shipments=[(D4, 8)]), [rev(D1, "retailer", 10, 8)]
    swapped = dict(stored_for(ln, revs), retailer_reduction=0, cinderhaven_reduction=2)
    got = check(ln, revs, swapped)
    assert not any("sum to" in p for p in got) and any("the revisions rebuild" in p for p in got)


def test_a_negative_stored_term_fails():
    ln = line(shipments=[(D4, 10)])
    assert any("< 0" in p for p in check(ln, [], dict(stored_for(ln, []), over_ship=-1, fill_failure=-1)))


def test_a_stored_units_current_the_revisions_do_not_rebuild_fails():
    assert any("units_current 9" in p for p in check(line(current=9, shipments=[(D4, 9)]), []))


# ---------------------------------------------------------------- revisions
def test_a_cinderhaven_increase_fails():
    ln, revs = line(current=12, shipments=[(D4, 12)]), [rev(D1, "cinderhaven", 10, 12)]
    assert any("Cinderhaven-initiated increase" in p for p in check(ln, revs))


def test_a_revision_that_starts_from_the_wrong_quantity_fails():
    ln, revs = line(current=7, shipments=[(D4, 7)]), [rev(D1, "retailer", 9, 7)]
    assert any("starts at 9" in p for p in check(ln, revs))


def test_a_whole_order_cancel_takes_an_open_line_to_zero_and_ships_nothing():
    ln, revs = line(current=0), [rev(D2, "retailer", None, None, sku=None, kind="cancel_order")]
    t = r6.terms(ln, revs)
    assert (t.current, t.retailer_reduction) == (0, 10) and check(ln, revs) == []


def test_a_line_closed_before_a_whole_order_cancel_takes_none_of_it():
    ln = line(shipments=[(D1, 10)])
    revs = [rev(D2, "retailer", None, None, sku=None, kind="cancel_order")]
    assert r6.terms(ln, revs).current == 10 and check(ln, revs) == []


def test_a_whole_order_date_change_contributes_zero():
    ln = line(shipments=[(D4, 10)])
    assert check(ln, [rev(D2, "cinderhaven", None, None, sku=None, kind="date_change")]) == []


def test_a_whole_order_cut_fails_as_undefined_until_a5_08_is_ruled():
    """05:153: no line reconciles by accident."""
    ln = line(current=10, shipments=[(D4, 10)])
    revs = [rev(D2, "retailer", 40, 30, sku=None, kind="quantity_change")]
    assert any("undefined until A5.08" in p for p in check(ln, revs))


def test_a_cancelled_line_that_shipped_fails():
    ln = line(current=0, shipments=[(D4, 3)])
    revs = [rev(D1, "retailer", 10, 0, kind="cancel_line")]
    assert any("cancelled to 0 and shipped" in p for p in check(ln, revs))


# ---------------------------------------------------------------- the line's other rules
def test_an_original_below_one_fails():
    assert any("< 1" in p for p in check(r6.Line("PO1", "S1", 0, 0, []), []))


def test_the_original_never_changes_across_a_regen():
    assert r6.immutable({("PO1", "S1"): 10}, {("PO1", "S1"): 10}) == []
    assert r6.immutable({("PO1", "S1"): 10}, {("PO1", "S1"): 11}) == ["PO1/S1: units_originally_requested 10 -> 11"]


def test_a_late_cancel_is_a_retailer_cancel_order_that_ships_nothing_and_is_never_fined():
    ok = rev(D2, "retailer", None, None, sku=None, kind="cancel_order")
    assert r6.late_cancel_problems(ok, shipped=0, fined=False) == []
    wrong = rev(D2, "cinderhaven", None, None, sku=None, kind="cancel_order")
    assert [p.split(": ")[1] for p in r6.late_cancel_problems(wrong, shipped=2, fined=True)] == [
        "cinderhaven cancel_order, not retailer cancel_order", "shipped 2", "fined"]


# ---------------------------------------------------------------- the world (U11's pre-corruption split)
@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_every_line_of_every_channel_reconciles(db):
    """Red by design until U10 lands spec:05's columns and its stored decomposition: the missing columns are named
    first, then what U10 owes, and nothing skips."""
    missing = r6.missing_columns(db)
    assert missing == [], "spec:05's columns not yet in raw: " + ", ".join(missing)
    assert r6.OWED_BY_U10 == (), "awaiting U10: " + "; ".join(r6.OWED_BY_U10)
