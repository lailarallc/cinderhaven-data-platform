"""tests/hold_undone.py: the hold's moves account for every unit between the built orders and the no-hold ones, a wrong move is caught, and
only the listed tests read through them. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

import hold_undone as hu

TESTS = Path(__file__).resolve().parent
WHOSE = {"1": ("x", 2024), "2": ("x", 2025), "3": ("x", 2025), "4": ("y", 2025)}
PLAIN = {("1", "a"): (60, 500), ("1", "b"): (24, 300), ("2", "a"): (36, 510), ("3", "a"): (48, 510), ("4", "a"): (12, 510)}
MOVES = [("retailer", "1", "a", 24, "3", 500), ("retailer", "1", "a", 5, None, 500), ("retailer", "2", "a", 36, "3", 510)]
#: the hold on PLAIN: order 1 loses 29 of size a, order 2 all 36 (raw then keeps the list price), order 3 takes 60
BUILT = {**PLAIN, ("1", "a"): (31, 500), ("2", "a"): (0, 520), ("3", "a"): (108, 510)}


def test_the_moves_account_for_every_unit():
    assert hu.identity_problems(MOVES, BUILT, PLAIN, WHOSE) == []


@pytest.mark.parametrize("moves, built", [
    (MOVES[1:], BUILT),                                                                 # a cut with no move
    ([*MOVES[:1], ("retailer", "1", "a", 6, None, 500), MOVES[2]], BUILT),              # a unit too many lost
    ([MOVES[0], MOVES[1], (*MOVES[2][:4], None, 510)], BUILT),                          # written lost, yet it was ordered again
    ([(*MOVES[0][:4], "4", 500), *MOVES[1:]], BUILT),                                   # ordered again on another account's order
    ([(*MOVES[0][:4], "2", 500), *MOVES[1:]], BUILT),                                   # on another order of the account
    ([*MOVES[:2], (*MOVES[2][:5], 520)], BUILT),                                        # the cut line's price is raw's, not the invoice's
    (MOVES, {**BUILT, ("1", "b"): (12, 300)}),                                          # raw cut a line the moves do not name
    (MOVES, {k: v for k, v in BUILT.items() if k != ("1", "b")}),                       # raw lost a line
])
def test_a_wrong_move_fails(moves, built):
    assert hu.identity_problems(moves, built, PLAIN, WHOSE)


def test_only_the_listed_tests_read_the_world_with_the_moves_undone():
    found = {}
    for path in [*TESTS.glob("*.py"), *TESTS.glob("*/*.py")]:
        if path.name in ("hold_undone.py", Path(__file__).name):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if "hold_undone" in ast.dump(node):
                found.setdefault(path.name, set()).add(getattr(node, "name", "the module"))
    assert found == {name: set(tests) for name, tests in hu.READ_UNDONE.items()}


def orders_as_built(db, monkeypatch) -> dict:
    """seed_plant_calendar.accounts_of the world, with disaster 1 (U11) settled in this process as the build settled it: the center's order is the one at the
    wrong cost, and Kroger's and Sprouts' lines are cut where they shipped none in the script's week. A failure names no order and no size.

    Orders are planned on what Costco's members wanted, before any club runs out (seed_club_stock), so its sales are put back first, from the
    answer key: truth.sales_lost holds the clubs' rows and no other account's. The test ends rolled back (conftest._rollback_after_db_test), and
    `db` is the harness's own throwaway database, which harness.guard holds it to. That the undo is still tested is the break below: with one move
    left out, the same comparison fails."""
    import seed_case_pack as k
    import seed_plant_calendar as cal
    from seed_plant_stockouts import week_ending
    with db.cursor() as cur:
        cur.execute("UPDATE raw.scan_data d SET units_sold = t.units_wanted FROM truth.sales_lost t"
                    " WHERE (t.sku, t.week_ending, t.store_id) = (d.sku, d.week_ending, d.store_id)")
    if not k.active():
        return cal.accounts_of(db)
    for name, value in (("_SETTLED", None), ("_READY", True), ("_CUTS", None), ("_LINES", {})):
        monkeypatch.setattr(k, name, value)
    step, sku = k.item()
    if not sku:
        return cal.accounts_of(db)
    with db.cursor() as cur:
        cur.execute("SELECT order_id, po_date FROM raw.retailer_order_lines JOIN raw.retailer_orders USING (order_id)"
                    " WHERE retailer_id = %s AND sku = %s AND po_unit_price = %s", (k.WALMART, sku, k.wrong_cost(sku)))
        at = cur.fetchall()
        cur.execute("SELECT o.po_date, l.units_shipped FROM raw.retailer_orders o JOIN raw.retailer_shipments USING (order_id)"
                    " JOIN raw.retailer_shipment_lines l USING (shipment_id) WHERE o.retailer_id = ANY(%s) AND l.sku = %s", ([k.KROGER, k.SPROUTS], sku))
        shipped = [n for day, n in cur.fetchall() if week_ending(day) == k.SCRIPTED.plant_week]
    assert len(at) == 1, "not one order at the wrong cost"
    (order, day), = at
    _account, o = cal.accounts_of(db)["retailer"][int(order.rsplit("-", 1)[1]) - 1]         # the order as it was before the surge: its ship-to point is not in raw
    assert o.day == day, "the center's order is not where raw numbers it"
    monkeypatch.setattr(k, "_SETTLED", k.Settled(sku, step, (o.day, o.ship_to), o.arrives, (), ()))
    orders = cal.accounts_of(db)
    if shipped and not any(shipped):
        monkeypatch.setattr(k, "_CUTS", k.SCRIPTED.plant_week)
        k.cut(orders["retailer"])
    return orders


@pytest.mark.db
@pytest.mark.acceptance    # it runs on every world the listed tests run on
@pytest.mark.world("pre_injection")
def test_the_built_orders_with_the_moves_undone_are_the_no_hold_builds(db, monkeypatch):
    """The same world's orders made again with no hold settled (seed_plant_calendar.accounts_of), beside raw's, every line of every order."""
    import seed_plant_calendar as cal
    import seed_plant_hold
    assert seed_plant_hold.settled() is None
    plain, whose = {}, {}
    for channel, those in orders_as_built(db, monkeypatch).items():
        for place, (account, o) in enumerate(those, 1):
            order = f"{cal.ORDER_ID[channel]}{place:06d}"
            whose[order] = account, o.day.year
            plain |= {(order, ln.sku): (ln.current, ln.price) for ln in o.lines}
    built = hu.lines(db)
    # a line cancelled in both builds bills nothing: raw keeps its list price, the plan its invoiced one
    built |= {k: (0, plain[k][1]) for k, (n, _c) in built.items() if not n and k in plain and not plain[k][0]}
    moves = hu._rows(db, hu.MOVES)
    assert moves, "no hold is built"
    problems = hu.identity_problems(moves, built, plain, whose)
    assert problems == [], "; ".join(problems)
    # planted: one move left out must fail on the same world
    assert hu.identity_problems(moves[1:], built, plain, whose), "a move left out is not seen"
