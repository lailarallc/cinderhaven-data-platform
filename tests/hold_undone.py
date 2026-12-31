"""The co-packers' hold's wholesale moves, for the checks that hold orders to the plan they were made on (U10, A10.07; ruling
20261225-1700, question 2, for owner review). PYTEST_DONT_REWRITE

The plan is made with no hold in sight, and the hold then moves units: off the orders it cuts and on to a later order of the account, or to
none. A check of the plan's own arithmetic adds them back through truth.hold_moves. Only the tests in READ_UNDONE do, and only through
test_generator_parity._wholesale and order_plan.units_by_month, which take read()'s list as an argument. Every other test reads the world
as it is built, and tests/probes/hold_table.py prints that reading beside each of these checks.

Every finding here is a kind, never a unit, an order or an amount: they come from truth.
"""
from __future__ import annotations

from collections import defaultdict

#: Every test that takes the undone read. tests/test_hold_undone.py fails when a test outside the list reads it.
READ_UNDONE = {
    "test_generator_parity.py": ("test_small_account_gross_equals_the_ladder", "test_wholesale_gross_by_account_equals_the_ladder",
                                 "test_the_account_table_and_the_accounts_that_decline_are_a5_38s",
                                 "test_dso_on_the_built_account_mix_is_a9_11s", "test_the_receivables_and_the_builds_months_are_a9_12s",
                                 "test_the_days_payments_land_on_blend_to_a9_11s"),       # its account mix alone: the payments are read as built
    "disaster_1_linked.py": ("wholesale_failed", "days_missed"),          # disaster 1's linked checks (U11, ruling 20261226-0200): the same tests, its cut put back as well
    "test_orders_follow_sales.py": ("test_order_months_follow_the_sales_they_cover",)}

MOVES = "SELECT channel, order_id, sku, units, again_order_id, price_cents FROM truth.hold_moves"
LINES = " UNION ALL ".join(f"SELECT l.order_id, l.sku, l.units_current, round(100 * l.unit_price)::int FROM raw.{c}_order_lines l"
                           for c in ("retailer", "distributor", "small_account"))


def _rows(conn, sql) -> list:
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def adjustments(moves, price: dict) -> list[tuple]:
    """[(order, size, units, cents)] to add to raw's lines: a cut's units back on the order it was cut from, at the price that line was
    invoiced at, and off the order that took them, at that one's. `price` {(order, size): cents}."""
    out = []
    for _channel, order, sku, units, again, cents in moves:
        out.append((order, sku, units, units * cents))
        if again is not None:
            out.append((again, sku, -units, -units * price[again, sku]))
    return out


def lines(conn) -> dict:
    """{(order, size): (units, cents a unit)} of raw, at the right price: a line keyed at a wrong tier (U11) is the plan's line, and the slip is no
    move of the hold's. right_price names them from the generator's own list."""
    import right_price
    right = {k: c for channel in right_price.CHANNELS for k, c in right_price.built(conn, channel).right.items()}
    return {(o, s): (n, right.get((o, s), c)) for o, s, n, c in _rows(conn, LINES)}


def read(conn) -> list[tuple]:
    """adjustments() of the built world."""
    return adjustments(_rows(conn, MOVES), {k: c for k, (_n, c) in lines(conn).items()})


def identity_problems(moves, built: dict, plain: dict, whose: dict) -> list[str]:
    """What the moves do not account for between the built orders and the same world's with no hold. `built` and `plain` {(order, size):
    (units, cents a unit)}; `whose` {order: (account, year)}.

    By account, size and the year of the cut, units cut = ordered again + lost; by account and size, what the later orders gained is what
    was ordered again; and, line for line on every order, the built units with the moves undone are the no-hold build's, in units and dollars."""
    bad, cut, moved, gained, again_ = set(), defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int)
    if set(built) != set(plain):
        bad.add("a line is in one build only")
    for (order, sku), (units, _c) in plain.items():
        less = units - built.get((order, sku), (0, 0))[0]
        if less > 0:
            cut[*whose[order], sku] += less
        elif less < 0:
            gained[whose[order][0], sku] -= less
    for _channel, order, sku, units, again, _cents in moves:
        moved[*whose[order], sku] += units
        if again is not None:
            again_[whose[order][0], sku] += units
            if whose[again][0] != whose[order][0]:
                bad.add("a cut is ordered again on another account's order")
    if cut != moved:
        bad.add("cut is not ordered again and lost, by account, size and year")
    if gained != again_:
        bad.add("the later orders did not gain what was ordered again")
    try:
        extra = adjustments(moves, {k: c for k, (_n, c) in built.items()})
    except KeyError:
        return sorted(bad | {"a cut is ordered again on an order without the size"})
    undone = {k: [n, n * c] for k, (n, c) in built.items()}
    for order, sku, units, cents in extra:
        line = undone.setdefault((order, sku), [0, 0])
        line[0] += units
        line[1] += cents
    if any(undone.get(k, [0, 0]) != [n, n * c] for k, (n, c) in plain.items()):
        bad.add("a line with the moves undone is not the no-hold build's")
    return sorted(bad)
