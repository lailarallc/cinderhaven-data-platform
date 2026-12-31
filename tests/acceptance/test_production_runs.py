"""A5.29's minimum economic run, and what A5.21 asks of every plant stockout, on the built world. PYTEST_DONT_REWRITE

The minimum is per run and per size (owner, 2026-12-21, ruling 20261221-0230): 2,000 units in-house, 5,000 co-packed,
launch builds included. A5.29's run floor, two of those a year on a recipe's sizes together, is the catalogue's rule and is
not read here. A5.21's share, every size-week with nothing on hand, is judged across seeds only (tests/plant_terms.py's
a521_stockout gates): one world's share scatters by about half a point, so no single world is held to it (2026-12-22).
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

ANCHORS = Path(__file__).resolve().parents[2] / "vendor" / "realism" / "anchors.yml"


def _row(anchor: str) -> str:
    return next(r["value"] for r in yaml.safe_load(ANCHORS.read_text(encoding="utf-8")) if r["anchor_id"] == anchor)


def minimum_runs() -> dict[str, int]:
    """{mode: units}, from A5.29's text."""
    a, b = re.search(r"Minimum economic run: in-house ([\d,]+) units.*?co-pack ([\d,]+) units", _row("A5.29"), re.S).groups()
    return {"in": int(a.replace(",", "")), "co": int(b.replace(",", ""))}


def small_runs(rows, mode_of: dict, minimum: dict) -> list[str]:
    """rows: (run id, size, units)."""
    return [f"{rid} {sku}: {units}" for rid, sku, units in rows if units < minimum[mode_of[sku]]]


def _modes() -> dict[str, str]:
    import seed_config
    return {p["sku"]: p["mode"] for p in seed_config.ALL_PRODUCTS}


def test_a_one_unit_run_fails():
    """Seed 3 wrote one before the minimum (DECISIONS 2026-12-17)."""
    least, modes = minimum_runs(), {"a": "in", "b": "co"}
    assert small_runs([("R1", "a", least["in"]), ("R2", "b", least["co"])], modes, least) == []
    assert small_runs([("R1", "a", 1), ("R2", "b", least["in"])], modes, least) == ["R1 a: 1", f"R2 b: {least['in']}"]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_no_production_run_is_under_a529s_minimum(db):
    with db.cursor() as cur:
        cur.execute("SELECT run_id, sku, units_produced FROM costing.fct_production_runs")
        rows = cur.fetchall()
    assert rows, "not yet generated: costing"
    small = small_runs(rows, _modes(), minimum_runs())
    assert not small, f"{len(small)} runs under A5.29's minimum: {small[:5]}"


def _unshipped(asked: str) -> str:
    """Lines still standing on orders that never shipped, by whether the order's asked date is `asked` ('<' or '>=') the
    last day it had to ship by: the longest a shipment of its channel has run behind its asked date, counted back from
    the window's end."""
    return " UNION ALL ".join(f"""
    SELECT l.sku, o.po_date FROM raw.{c}_orders o JOIN raw.{c}_order_lines l USING (order_id)
    WHERE l.units_current > 0 AND NOT EXISTS (SELECT 1 FROM raw.{c}_shipments s WHERE s.order_id = o.order_id)
      AND o.requested_ship_date + (SELECT max(s.ship_date - x.requested_ship_date) FROM raw.{c}_shipments s
                                   JOIN raw.{c}_orders x USING (order_id)) {asked} '2026-01-01'"""
                              for c in ("retailer", "distributor", "small_account"))


#: A PO whose every size is out writes no shipment, so its lines carry no shortfall: they are what still stands on an order
#: that never shipped, asked for early enough that it had to have.
NEVER_SHIPPED = _unshipped("<")
#: Every (size, week) an order was placed in that is still waiting at the window's end: asked for too late to say from the
#: data whether the plant was short or the order is simply not due.
WAITING = ("SELECT DISTINCT sku, po_date + ((13 - extract(isodow FROM po_date)::int) % 7) AS week "
           f"FROM ({_unshipped('>=')}) n")
#: Every wholesale line shorted at the plant, with the week of its PO date (generation/seed_plant_stockouts.py's week).
SHORTED = f"""
    SELECT DISTINCT sku, po_date + ((13 - extract(isodow FROM po_date)::int) % 7) AS week FROM ({NEVER_SHIPPED}) n UNION
    SELECT DISTINCT l.sku, o.po_date + ((13 - extract(isodow FROM o.po_date)::int) % 7) AS week
    FROM (SELECT s.order_id, l.sku, l.shortfall_reason FROM raw.retailer_shipment_lines l JOIN raw.retailer_shipments s USING (shipment_id)
          UNION ALL SELECT s.order_id, l.sku, l.shortfall_reason FROM raw.distributor_shipment_lines l
                    JOIN raw.distributor_shipments s USING (shipment_id)
          UNION ALL SELECT s.order_id, l.sku, l.shortfall_reason FROM raw.small_account_shipment_lines l
                    JOIN raw.small_account_shipments s USING (shipment_id)) l
    JOIN (SELECT order_id, po_date FROM raw.retailer_orders UNION ALL SELECT order_id, po_date FROM raw.distributor_orders
          UNION ALL SELECT order_id, po_date FROM raw.small_account_orders) o USING (order_id)
    WHERE l.shortfall_reason IS NOT NULL"""

#: The day a unit left the plant's shelf: its order's, and for an online order that waited for stock the day it left (the only
#: online rows with a ship_date).
LEFT_ON = "CASE WHEN s.channel IN ('dtc', 'amazon') THEN coalesce(s.ship_date, s.sold_on) ELSE s.sold_on END"
#: Every (size, week) a unit left the plant's shelf in, on any channel.
SOLD = f"""
    SELECT DISTINCT l.sku, {LEFT_ON} + ((13 - extract(isodow FROM {LEFT_ON})::int) % 7) AS week
    FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code)"""


#: Every line that shipped more than its PO's current quantity: (size, PO date, ship date, the day the goods were back at the
#: plant if they were, units over).
OVER_SHIPPED = " UNION ALL ".join(f"""
    SELECT l.sku, o.po_date, s.ship_date, r.received_date, l.units_shipped - ol.units_current
    FROM raw.{c}_shipment_lines l JOIN raw.{c}_shipments s USING (shipment_id) JOIN raw.{c}_orders o USING (order_id)
    JOIN raw.{c}_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku
    LEFT JOIN raw.wholesale_returns r ON r.{c}_shipment_id = l.shipment_id AND r.sku = l.sku
    WHERE l.units_shipped > ol.units_current""" for c in ("retailer", "distributor", "small_account"))
#: Every run: (size, the first week end its units are on the shelf, units). The launch build is there as it completes.
MADE = """
    SELECT sku, completed_date + CASE WHEN run_reason = 'launch_build' THEN (13 - extract(isodow FROM completed_date)::int) % 7
                                      ELSE 7 END, units_produced FROM costing.fct_production_runs"""
#: Units off the plant's shelf by size and week, on any channel.
TAKEN = f"""
    SELECT l.sku, {LEFT_ON} + ((13 - extract(isodow FROM {LEFT_ON})::int) % 7), sum(s.units)
    FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code) GROUP BY 1, 2"""
#: The same, wholesale only.
SHIPPED = SOLD + " WHERE s.channel NOT IN ('dtc', 'amazon')"


def unstocked_misses(shorted, empty) -> list[str]:
    """(size, week) pairs a line was shorted in where the shelf did not end empty: A5.21's data defects."""
    return [f"{s} {w}" for s, w in sorted(set(shorted) - set(empty))]


def unrefilled(empty, received, last_week, gone, sold, shorted, waiting=(), loaded=(), held=None, shipped=()) -> list[str]:
    """Empty (size, week)s, while the size is made and the window runs, that no run and no outage accounts for.

    An empty week is accounted for when a run of the size completes in it: a run completes at a week's end and is
    received for the next (seed_costing.simulate). Or when it is the start of an outage: every week after it ends empty
    with nothing of the size sold or shorted, up to a week the size is shorted in, which ends empty too and has the run
    completing in it. The size sold out, and its refill was late by the outage. Any other empty week is a defect.

    An outage's last week may instead hold an order still waiting at the window's end (`waiting`, WAITING): an order the
    size was short on there cannot be told from one not yet due, and leaving it out hid a real outage (owner, 2026-12-22,
    DECISIONS "a test defect"). The rest of the rule holds for it: every week empty, nothing sold, the run at the end.

    `loaded` are the weeks an over-shipped load emptied (`emptied_by_a_load`): they pass, and count for nothing else (owner,
    2026-12-23).
    Or when its co-packer is held (A10.07; ruling 20261225-1700, for owner review). `held` {size: (first week, last week)} is each size's own
    window from the ledger. An empty week inside it is accounted for when every later week to the window's last is empty too, with no
    wholesale unit `shipped` in it, and the slipped run completes in that last week. An in-house size has no window.

    `sold` and `shorted` are the (size, week)s with a unit off the shelf and with a line shorted at the plant. Ruled by
    the owner (DECISIONS, 2026-12-22); before, every empty week needed a run in it."""
    empty, sold, shorted, shipped = set(empty), set(sold), set(shorted), set(shipped)
    asked = shorted | set(waiting)

    def run_in(s, w) -> bool:
        return any(w - timedelta(days=6) <= d <= w for d in received.get(s, ()))

    def starts_an_outage(s, w, wanted) -> bool:
        w += timedelta(days=7)
        while (s, w) in empty and (s, w) not in sold and (s, w) not in wanted and w < last_week:
            w += timedelta(days=7)
        return (s, w) in empty and (s, w) in wanted and (s, w) not in sold and (run_in(s, w) or w == last_week)

    def waits_on_the_hold(s, w) -> bool:
        first, end = (held or {}).get(s, (w, w))
        later = [w + timedelta(days=7 * k) for k in range(1, (end - w).days // 7 + 1)]
        return first <= w < end and all((s, x) in empty and (s, x) not in shipped for x in later) and run_in(s, end)
    return [f"{s} {w}" for s, w in sorted(empty - set(loaded)) if w < last_week and (s not in gone or w < gone[s])
            and not run_in(s, w) and not starts_an_outage(s, w, shorted) and not starts_an_outage(s, w, asked) and not waits_on_the_hold(s, w)]


def emptied_by_a_load(empty, made, taken, loads) -> set:
    """The empty (size, week)s whose shipments show the cause: what should be on the shelf is what a load took off it.

    Owner, 2026-12-23: "a week emptied by an over-shipped load passes only when the shipment shows the cause". So a week
    passes when goods of the size are out on loads at its end, and they are exactly the units missing: made and on the shelf by
    then, less sold by then. A load of another size, one out at another time, and one too small to have emptied the shelf leave
    the two unequal.

    `made` is (size, first week end on the shelf, units), `taken` (size, week end, units sold), `loads` (size, PO's week end, week
    end it left in, first week end it is back on the shelf or None, units over). None: a case the partner kept. Costing counts it
    sold with its order, and it is missing from the week it leaves until a run is received."""
    out = set()
    for s, w in set(empty):
        runs = [(at, n) for size, at, n in made if size == s and at <= w]
        missing = sum(n for _, n in runs) - sum(n for size, at, n in taken if size == s and at <= w)
        away = 0
        for size, ordered, left, back, n in loads:
            if size != s:
                continue
            is_out = left <= w and (w < back if back else not any(left < at for at, _ in runs))
            away += n if is_out else 0
            if back is None and ordered <= w and (is_out or w < left):
                missing += n                 # sold in costing's books, and not before it left
        if 0 < missing == away:
            out.add((s, w))
    return out


def read_loads(cur) -> tuple[list, list, list]:
    """(made, taken, loads) of the world `cur` reads, for emptied_by_a_load. The shipment says what left; raw.wholesale_returns
    says only when it was back. Goods over that never came back are a case the partner kept (A5.13's one case, or as much of it
    as the shelf held), or, over a case, a load still out at the window's end."""
    cur.execute(OVER_SHIPPED)
    over = cur.fetchall()
    if not over:
        return [], [], []
    from seed_over_ship import PRODUCT
    from seed_plant_stockouts import week_ending
    loads = []
    for sku, ordered, left, received, n in over:
        back = None
        if received:                     # received as a run is, for the week after it is back
            back = week_ending(received) + timedelta(days=7)
        elif n > PRODUCT[sku]["case_pack_qty"]:
            back = date.max
        loads.append((sku, week_ending(ordered), week_ending(left), back, n))
    cur.execute(MADE)
    made = cur.fetchall()
    cur.execute(TAKEN)
    return made, cur.fetchall(), loads


def excused_by_waiting(*rule, waiting) -> list[str]:
    """The empty (size, week)s only an order still waiting at the window's end accounts for: unrefilled's six arguments."""
    return sorted(set(unrefilled(*rule)) - set(unrefilled(*rule, waiting=waiting)))


def read_rule(cur) -> tuple[tuple, list]:
    """(unrefilled's six arguments, the waiting weeks) of the world `cur` reads."""
    import seed_config

    def rows(sql):
        cur.execute(sql)
        return cur.fetchall()
    received = {}
    for s, d in rows("SELECT sku, completed_date FROM costing.fct_production_runs"):
        received.setdefault(s, []).append(d)
    empty = rows("SELECT sku, snapshot_date FROM costing.fct_inventory_snapshot WHERE units_on_hand = 0")
    last = rows("SELECT max(snapshot_date) FROM costing.fct_inventory_snapshot")[0][0]
    return (empty, received, last, dict(seed_config.DISCONTINUED), rows(SOLD), rows(SHORTED)), rows(WAITING)


def read_hold(cur) -> dict:
    """unrefilled's `held` and `shipped` of the world `cur` reads: the windows from the ledger, not from the world."""
    import realism_bundle
    import seed_costing
    from seed_config import ALL_PRODUCTS
    from seed_plant_stockouts import week_ending
    slip = seed_costing.slip_windows(realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS})
    cur.execute(SHIPPED)
    return dict(held={s: (week_ending(on), week_ending(until)) for s, (on, until) in slip.items()}, shipped=cur.fetchall())


def test_a_fill_miss_in_a_week_with_stock_fails():
    from datetime import date
    empty = [("a", date(2024, 1, 6))]
    assert unstocked_misses([("a", date(2024, 1, 6))], empty) == []
    assert unstocked_misses([("a", date(2024, 1, 13))], empty) == ["a 2024-01-13"]


def test_an_empty_shelf_left_empty_fails():
    from datetime import date
    w = date(2024, 1, 6)
    assert unrefilled([("a", w)], {"a": [w]}, date(2025, 12, 27), {}, (), ()) == []
    assert unrefilled([("a", w)], {"a": [w + timedelta(days=7)]}, date(2025, 12, 27), {}, (), ()) == [f"a {w}"]
    assert unrefilled([("a", w)], {}, date(2025, 12, 27), {"a": w}, (), ()) == []


def test_empty_weeks_before_a_stockout_week_are_its_outage_and_no_others_are():
    """Sold out, two quiet weeks, then a week the size is shorted in with the run at its end: one outage. Each planted
    break of it leaves the weeks before the break unaccounted for."""
    from datetime import date
    w = [date(2024, 1, 6) + timedelta(days=7 * i) for i in range(4)]
    empty, last = [("a", x) for x in w[:3]], date(2025, 12, 27)

    def left(empty=empty, runs=(w[2],), sold=(("a", w[0]),), shorted=(("a", w[2]),)):
        return unrefilled(empty, {"a": list(runs)}, last, {}, sold, shorted)
    first, second, third = (f"a {x}" for x in w[:3])
    assert left() == []
    assert left(shorted=()) == [first, second], "no outage after them"
    assert left(shorted=[("b", w[2])]) == [first, second], "another size's outage"
    assert left(runs=()) == [first, second, third], "the outage's own end has no run"
    assert left(runs=(w[3],)) == [first, second, third], "the run comes a week after the outage"
    assert left(sold=[("a", w[0]), ("a", w[1])]) == [first], "the size sold in between"
    assert left(empty=[("a", w[0]), ("a", w[2])]) == [first], "a week with stock in between"
    assert left(shorted=[("a", w[1]), ("a", w[2])]) == [first], "a line shorted in between, in a week with no run at its end"


def test_an_order_waiting_at_the_windows_end_ends_an_outage_and_nothing_less_does():
    """Seed 1's December 2025 (run 51162926241): sold out 12-06, empty to 12-20, the run that week, and the order placed
    12-16 asked for on 01-04. Planted breaks of it, all in December, still fail."""
    from datetime import date
    w = [date(2025, 11, 29) + timedelta(days=7 * i) for i in range(6)]         # 11-29 .. 01-03
    last = w[-1]
    a, b, end = w[1], w[2], w[3]

    def left(empty=(a, b, end), runs=(end,), sold=(a,), waiting=(("x", end),), shorted=()):
        return unrefilled([("x", d) for d in empty], {"x": list(runs)}, last, {}, [("x", d) for d in sold], shorted, waiting)
    assert left() == []
    assert left(waiting=()) == [f"x {a}", f"x {b}"], "no stockout and no waiting order after them"
    assert left(empty=(a,), runs=(b,), waiting=()) == [f"x {a}"], "one empty December week, nothing after it"
    assert left(waiting=[("x", a)]) == [f"x {a}", f"x {b}"], "the order waits from before the outage's end"
    assert left(waiting=[("y", end)]) == [f"x {a}", f"x {b}"], "another size's order"
    assert left(waiting=[("x", w[4])]) == [f"x {a}", f"x {b}"], "the order came once the shelf was filled"
    assert left(runs=()) == [f"x {a}", f"x {b}", f"x {end}"], "no run at the end"
    assert left(sold=(a, b)) == [f"x {a}"], "the size sold in between"
    assert left(empty=(a, end)) == [f"x {a}"], "a week with stock in between"
    rule = [("x", d) for d in (a, b, end)], {"x": [end]}, last, {}, [("x", a)]
    assert excused_by_waiting(*rule, (), waiting=[("x", end)]) == [f"x {a}", f"x {b}"]
    assert excused_by_waiting(*rule, [("x", end)], waiting=[("x", end)]) == [], "the short already accounts for them"


def test_a_week_an_over_shipped_load_emptied_passes_only_when_the_shipment_shows_it():
    """Owner, 2026-12-23. 5,000 made; 1,000 sold a week; a load of 2,000 leaves in the second week and is back on the shelf
    in the fifth. The third week ends empty, and the 2,000 on the load are what should be there."""
    w = [date(2024, 3, 2) + timedelta(days=7 * i) for i in range(8)]
    last = w[-1]

    def left(week=w[2], size="a", out=w[1], back=w[4], units=2000, made=((w[0], 5000),), loads=None):
        taken = [("a", x, 1000) for x in w[:3]]
        load = [(size, out, out, back, units)] if loads is None else loads
        ok = emptied_by_a_load([("a", week)], [("a", *x) for x in made], taken, load)
        return unrefilled([("a", week)], {}, last, {}, [("a", x) for x in w[:3]], (), loaded=ok)
    bad = [f"a {w[2]}"]
    assert left() == []
    assert left(loads=[]) == bad, "a planted empty week with no stockout and no over-shipment"
    assert left(size="b") == bad, "another size's load"
    assert left(units=1999) == bad, "a load too small to have emptied the shelf"
    assert left(units=12) == bad, "one case over, with 2,000 units missing"
    assert left(out=w[3]) == bad, "it left after the week"
    assert left(out=w[0], back=w[2]) == bad, "it was back on the shelf by the week"
    assert left(made=((w[0], 3000),)) == bad, "the shelf sold out: nothing is missing, load or no load"
    assert left(units=1000, loads=[("a", w[1], w[1], w[4], 1000), ("a", w[0], w[0], w[3], 1000)]) == [], "two loads together"


def test_a_case_the_partner_kept_shows_as_the_cause_until_a_run_is_received():
    """Costing counts it sold with its order: 12 of the 3,012 made went over on the second week's order."""
    w = [date(2024, 3, 2) + timedelta(days=7 * i) for i in range(6)]
    taken = [("a", w[0], 1000), ("a", w[1], 1012), ("a", w[2], 1000)]
    case = [("a", w[1], w[2], None, 12)]
    ok = lambda week, made=((w[0], 3012),), loads=case: emptied_by_a_load(  # noqa: E731
        [("a", week)], [("a", *x) for x in made], taken, loads)
    assert ok(w[2]) and ok(w[3]), "it left in the week, and nothing has been made since"
    assert not ok(w[1]), "it had not left"
    assert not ok(w[2], loads=[])
    assert not ok(w[4], made=((w[0], 3012), (w[3], 500))), "a run has been received since"


def test_a_held_size_may_be_empty_to_its_windows_end_and_nothing_less():
    """Sold out in the second week of a five-week window, empty to its end, the slipped run in the last week. Each planted break still fails."""
    from datetime import date
    w = [date(2024, 11, 30) + timedelta(days=7 * i) for i in range(7)]
    window = {"co": (w[0], w[4])}

    def left(size="co", empty=w[1:5], runs=(w[4],), shipped=(w[1],), held=window):
        return unrefilled([(size, d) for d in empty], {size: list(runs)}, date(2025, 12, 27), {}, [(size, d) for d in shipped], (),
                          held=held, shipped=[(size, d) for d in shipped])
    assert left() == []
    assert left(empty=(w[1],), runs=()) == [f"co {w[1]}"], "an empty week inside the hold, then stock with no run"
    assert left(empty=(w[1], w[2], w[4])) == [f"co {w[1]}", f"co {w[2]}"], "stock in between"
    assert left(size="in") == [f"in {d}" for d in w[1:4]], "an in-house size has no hold"
    assert left(empty=w[1:6]) == [f"co {w[5]}"], "empty the week after its run lands"
    assert left(runs=(w[5],)) == [f"co {d}" for d in w[1:5]], "the run comes a week after the window"
    assert left(shipped=(w[1], w[3])) == [f"co {w[1]}", f"co {w[2]}"], "a wholesale unit shipped in between"
    assert left(held={"co": (w[2], w[4])}) == [f"co {w[1]}"], "empty before its own window"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_plant_short_falls_in_a_week_the_shelf_ends_empty(db):
    """A5.21: a fill miss without a stockout week is a data defect. Read from the data alone: the lines shorted, the weeks
    the plant's shelf ended empty."""
    with db.cursor() as cur:
        cur.execute(SHORTED)
        shorted = cur.fetchall()
        cur.execute("SELECT sku, snapshot_date FROM costing.fct_inventory_snapshot WHERE units_on_hand = 0")
        empty = cur.fetchall()
    assert shorted, "not yet generated: no line shorted at the plant"
    missed = unstocked_misses(shorted, empty)
    assert not missed, f"{len(missed)} of {len(set(shorted))} shorted size-weeks with stock on the shelf: {missed[:5]}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_stockout_weeks_reconcile_to_production_timing(db):
    """Carry-forward row "Out of stocks -- manufacturer": every week the shelf ends empty while the size is made, a run of
    the size completes in it, received the week after, or the week starts an outage that ends so (`unrefilled`), or its co-packer is held, or an
    over-shipped load emptied it (`emptied_by_a_load`)."""
    with db.cursor() as cur:
        rule, waiting = read_rule(cur)
        hold = read_hold(cur)
        loaded = emptied_by_a_load(rule[0], *read_loads(cur))
    assert rule[2] and rule[4], "not yet generated: costing"
    left = unrefilled(*rule, waiting=waiting, loaded=loaded, **hold)
    assert not left, f"{len(left)} empty size-weeks with no run completing in them and no outage they start: {left[:5]}"


@pytest.mark.db
@pytest.mark.world("final")
def test_empty_and_short_weeks_reconcile_in_a_world_with_loads(db):
    """The two tests above on the world as it is shipped. Every plant short falls in a week the shelf ends empty; every empty week
    has its run, its outage, its co-packer's hold or a shipment that shows the load; and with the shipments out of the reading, the weeks they
    explain are not explained (owner, 2026-12-23), so the pass is not the rule letting everything through."""
    with db.cursor() as cur:
        rule, waiting = read_rule(cur)
        made, taken, loads = read_loads(cur)
        hold = read_hold(cur)
    assert rule[2] and rule[4], "not yet generated: costing"
    assert not unstocked_misses(rule[5], rule[0]), "a line shorted at the plant in a week with stock on the shelf"
    loaded = emptied_by_a_load(rule[0], made, taken, loads)
    assert not unrefilled(*rule, waiting=waiting, loaded=loaded, **hold), "an empty week no run, no outage, no held co-packer and no load explains"
    assert not emptied_by_a_load(rule[0], made, taken, []), "a week passes as emptied by a load no shipment shows"


#: Units that left before the lot they came from was made, by the lot's own run: never the lot's produced_date, which slice 8 may
#: have damaged on its way in. Two may be one, and each left once the run was in: an online order that waited for stock, and a case the partner
#: kept, which left with its order's truck and is written on the order's day (ruling 20261227-0100): no more on a line than went over on it.
KEPT = " UNION ALL ".join(f"""
    SELECT '{c}' AS channel, s.order_id, l.sku, l.units_shipped - ol.units_current AS units_over
    FROM raw.{c}_shipment_lines l JOIN raw.{c}_shipments s USING (shipment_id)
    JOIN raw.{c}_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku
    LEFT JOIN raw.wholesale_returns r ON r.{c}_shipment_id = l.shipment_id AND r.sku = l.sku
    WHERE l.units_shipped > ol.units_current AND r.sku IS NULL""" for c in ("retailer", "distributor", "small_account"))
SOLD_BEFORE_MADE = f"""
    SELECT 1 FROM (SELECT s.channel, s.order_id, s.sku, s.ship_date, r.completed_date,
                          sum(s.units) OVER (PARTITION BY s.channel, s.order_id, s.sku) AS early
                   FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code) JOIN costing.fct_production_runs r USING (run_id)
                   WHERE s.sold_on < r.completed_date AND r.run_reason <> 'launch_build'
                     AND NOT (s.channel IN ('dtc', 'amazon') AND s.ship_date IS NOT NULL AND s.ship_date > r.completed_date)) e
    LEFT JOIN ({KEPT}) k ON k.channel = e.channel AND k.order_id = e.order_id AND k.sku = e.sku
    WHERE k.units_over IS NULL OR e.early > k.units_over OR e.ship_date IS NULL OR e.ship_date <= e.completed_date"""
#: An online order waits only where a load of its size had left.
WAITED_WITHOUT_A_LOAD = f"""
    SELECT 1 FROM costing.fct_lot_shipments s
    WHERE s.channel IN ('dtc', 'amazon') AND s.ship_date IS NOT NULL
      AND (s.ship_date <= s.sold_on OR NOT EXISTS (SELECT 1 FROM ({OVER_SHIPPED}) o WHERE o.sku = s.sku AND o.ship_date < s.ship_date))"""


@pytest.mark.db
@pytest.mark.world("final")
def test_a_unit_sold_before_its_lot_was_made_waited_online_or_is_a_case_a_partner_kept(db):
    """One of two readings in a test of their own each, for a public log names the test and not its message (ruling 20261227-0100). Until 2026-12-26
    both were in test_a_unit_sold_before_its_lot_was_made_is_an_online_order_that_waited."""
    with db.cursor() as cur:
        cur.execute(f"SELECT NOT EXISTS ({SOLD_BEFORE_MADE})")
        assert cur.fetchone()[0], "a unit left before its lot's run was in"


@pytest.mark.db
@pytest.mark.world("final")
def test_an_online_order_that_waited_has_a_load_of_its_size_that_left_before(db):
    with db.cursor() as cur:
        cur.execute(f"SELECT NOT EXISTS ({WAITED_WITHOUT_A_LOAD})")
        assert cur.fetchone()[0], "an online order waited and no shipment shows why"


#: Every line that shipped over, as what_no_slip_explains reads it: (size, is it a small shop's, the PO's current quantity, units over, ship date, the day it
#: reached the partner, the day the goods were back, units back).
SLIPS = " UNION ALL ".join(f"""
    SELECT l.sku, {int(c == "small_account")} AS small, ol.units_current, l.units_shipped - ol.units_current, s.ship_date, s.delivery_date, r.received_date, r.units_returned
    FROM raw.{c}_shipment_lines l JOIN raw.{c}_shipments s USING (shipment_id)
    JOIN raw.{c}_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku
    LEFT JOIN raw.wholesale_returns r ON r.{c}_shipment_id = l.shipment_id AND r.sku = l.sku
    WHERE l.units_shipped > ol.units_current""" for c in ("retailer", "distributor", "small_account"))


def what_no_slip_explains(rows, wait: dict, window_end: date) -> list[str]:
    """What is wrong with SLIPS' rows, by kind and never by row (ruling 20261227-0010). A line is over by one case, or by no more than its own quantity
    taken as cases, for the shelf may have held less. More than a case over is the second kind: it is back by the day A5.41's `wait` gives, or
    that day is past the window. A second-kind load the shelf cut to a case or less reads as a case kept, and raw cannot tell the two apart."""
    from seed_error_injection import cases_as_eaches
    from seed_over_ship import PARTNER, PRODUCT, SHOP, returns_on
    bad = set()
    for sku, small, current, over, left, door, back, came in rows:
        pack = PRODUCT[sku]["case_pack_qty"]
        if over != pack and over > cases_as_eaches(current, pack) - current:
            bad.add("a line is over by more than either slip sends")
        if (came or 0) > over:
            bad.add("more came back than went over")
        if over > pack:
            due = returns_on(left, door, wait[SHOP if small else PARTNER]) if door else date.max      # not there by the window's end
            if back is None and due <= window_end:
                bad.add("a load of more than a case never came back")
            if back and back > due:
                bad.add("a load came back later than A5.41's days")
    return sorted(bad)


@pytest.mark.db
@pytest.mark.world("final")
def test_every_line_shipped_over_is_a_slip_the_registry_has_and_a_big_one_comes_back(db):
    """Says pass, or which kind of thing is wrong, and nothing of the lines."""
    import realism_bundle
    import seed_config
    import seed_over_ship
    with db.cursor() as cur:
        cur.execute(SLIPS)
        rows = cur.fetchall()
    assert what_no_slip_explains(rows, seed_over_ship.wait_days(realism_bundle.load()), seed_config.WINDOW_END) == []


@pytest.mark.db
@pytest.mark.world("final")
def test_goods_sent_back_are_the_units_shipped_over_at_the_registered_freight(db):
    """raw.wholesale_returns against the shipment that sent the goods and A5.40's rate on the weight. Says pass or fail only."""
    import realism_bundle
    import seed_over_ship
    with db.cursor() as cur:
        cur.execute("""SELECT NOT EXISTS (SELECT sku, received_date, units_returned FROM raw.wholesale_returns EXCEPT ALL
            SELECT sku, received_date, units_over FROM (""" + OVER_SHIPPED.replace("l.units_shipped - ol.units_current", "l.units_shipped - ol.units_current AS units_over", 1)
                    + ") o WHERE received_date IS NOT NULL)")
        assert cur.fetchone()[0], "goods came back that no shipment sent over"
        cur.execute("SELECT sku, units_returned, received_date, weight_lbs, return_freight FROM raw.wholesale_returns")
        rows = cur.fetchall()
    assert seed_over_ship.freight_problems(rows, realism_bundle.load) == []
