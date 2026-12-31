"""Over-shipped loads (generation/seed_over_ship.py, plan U11 slice 5): off by default, and what they do once on.

Every wait and freight rate here is MADE UP and says so. The bundle's own are read by the seeders alone.
"""
from __future__ import annotations

import sys
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests" / "acceptance")]
import po_world  # noqa: E402
import realism_bundle  # noqa: E402
import seed_costing as sc  # noqa: E402
import seed_error_ledger as last  # noqa: E402
import seed_orders  # noqa: E402
import seed_over_ship as so  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
import seed_plant_stockouts as ps  # noqa: E402
import test_production_runs as rule  # noqa: E402
from seed_po_revisions import Line, Order  # noqa: E402
from test_error_injection import error, many, shares  # noqa: E402
from test_error_ledger import Rows  # noqa: E402

MADE_UP_WAIT = {so.SHOP: 9, so.PARTNER: 11}    # days; made up for these tests
MADE_UP_RATE = (100.0, 200.0, 300.0)     # $ a hundredweight by year; made up for these tests
SKU = next(p["sku"] for p in so.ALL_PRODUCTS if p["mode"] == "in" and p["pack_format"] != "club")
PACK = so.PRODUCT[SKU]["case_pack_qty"]
WEEKS = seed_orders.week_ends()


def _bundle():
    b = realism_bundle.load()
    for name, value in ((so.WAIT, MADE_UP_WAIT), (so.RETURN_RATE, MADE_UP_RATE)):
        b = b.patched(("constant", "group10_floors", name), value)
    return b


def _order(day, units, sku=SKU, transit=3):
    ship = day + timedelta(days=2)
    line = Line(sku, units, 500)
    line.current = line.original = units
    return Order(day, 1, [line], transit=transit, requested=ship, ship=ship, arrives=ship + timedelta(days=transit))


# ---------------------------------------------------------------- off, and refused
def test_nothing_ships_over_while_the_switch_is_off(monkeypatch):
    monkeypatch.setattr(so, "ON", False)
    assert not so.active()
    monkeypatch.setattr(so, "_SETTLED", None)
    assert so.shipped("RO-000001", SKU, 48) == 48 and so.walk() is None and not so.sold_less(SKU)
    so.check(None)


def test_the_pre_injection_world_ships_nothing_over(monkeypatch):
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.setenv(so.seed_error_injection.WORLD_VAR, "pre_injection")
    assert not so.active()


@pytest.mark.parametrize("name,read", ((so.WAIT, so.wait_days), (so.RETURN_RATE, so.return_rate)))
def test_a_number_no_row_gives_is_refused_and_never_defaulted(name, read):
    class Without:
        def constant(self, module, asked):
            if asked == name:
                raise AttributeError(name)
            return realism_bundle.load().constant(module, asked)
    with pytest.raises(so.Unregistered, match=name):
        read(Without())
    assert read(_bundle()) in (MADE_UP_WAIT, MADE_UP_RATE)


def test_a_run_with_the_switch_on_stops_before_any_order_is_written(monkeypatch):
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(cal, "placed", lambda _conn: ([("Walmart", _order(date(2024, 3, 5), 480))], [], []))
    monkeypatch.setattr(cal, "read", lambda _conn, _orders=None: ({}, set(), []))
    monkeypatch.setattr(so, "wait_days", lambda _b: so._registered("NO_SUCH_NUMBER", "a number no row gives", realism_bundle.load()))
    with pytest.raises(so.Unregistered):
        cal.settled(None)
    with pytest.raises(RuntimeError, match="given none"):
        cal.settle({}, WEEKS, [])


# ---------------------------------------------------------------- the draw
def _lines(n=400):
    day = date(2024, 3, 5)
    return [(a, f"{a}-{i}", _order(day, 10 * PACK)) for a in ("Walmart", "small") for i in range(n)]


def test_the_years_count_is_a513s_and_case_pack_slips_lean_to_the_accounts_that_key_by_hand():
    b, orders = realism_bundle.load(), _lines()
    got = so.candidates(orders, b)
    share = 0.4 / 100                                            # A5.13's midpoint, y2
    assert sum(x.chance[so.ONE_CASE] for x in got) == pytest.approx(len(orders) * share * 0.6)
    assert sum(x.chance[so.OWN_PACK] for x in got) == pytest.approx(len(orders) * share * 0.3)
    edi, keyed = got[0].chance, got[-1].chance
    assert edi[so.ONE_CASE] == keyed[so.ONE_CASE]
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    assert keyed[so.OWN_PACK] / edi[so.OWN_PACK] == pytest.approx(g10("manual_line")("character") / g10("A632_EDI")[1])


def test_costco_is_on_edi_from_the_third_year_and_the_share_climbs():
    b = realism_bundle.load()
    at = lambda y: so.candidates([(a, a, _order(date(y, 3, 5), PACK)) for a in ("Costco", "Walmart", "small")], b)  # noqa: E731
    assert [[x.edi for x in at(y)] for y in (2023, 2024, 2025)] == [[False, True, False]] * 2 + [[True, True, False]]
    assert [so.lines_over(y) for y in range(3)] == pytest.approx([0.3, 0.4, 0.5])


def test_a_cancelled_line_or_order_and_one_leaving_after_the_window_ship_nothing_over():
    kept, cut, gone, late = (_order(date(2024, 3, 5), PACK) for _ in range(4))
    cut.lines[0].cancelled, gone.cancel, late.ship = True, object(), so.WINDOW_END + timedelta(days=1)
    got = so.candidates([("small", n, o) for n, o in zip("kcgl", (kept, cut, gone, late))], realism_bundle.load())
    assert [x.order for x in got] == ["k"]


def _certain(kind, buyer=so.PARTNER, order="RO-000001", units=10 * PACK, day=date(2024, 3, 5)):
    chance = {so.ONE_CASE: float(kind == so.ONE_CASE), so.OWN_PACK: float(kind == so.OWN_PACK)}
    left = day + timedelta(days=2)
    return so.Candidate(order, SKU, 1, False, buyer, day, left, left + timedelta(days=3), units, 500, chance)


def test_a_slip_is_one_case_or_the_line_times_its_own_pack_and_only_the_second_comes_back():
    [one], [pack] = (so.draw([_certain(k)], _bundle()) for k in (so.ONE_CASE, so.OWN_PACK))
    assert (one.wanted, one.back) == (PACK, None)
    assert pack.wanted == 10 * PACK * (PACK - 1)


def _drawn_as_their_chances(lines) -> bool:
    n, kinds = len(lines), Counter(x.kind for x in so.draw(lines, _bundle()))
    return all(abs(kinds[k] / n - lines[0].chance[k]) < 0.03 for k in (so.ONE_CASE, so.OWN_PACK))


def test_the_lines_drawn_over_are_their_chances_share(monkeypatch):
    """On made-up lines with made-up chances, and it can fail: every line drawn over, or none. With check_shipped this stands in for the
    ledger's own test until LEDGER_ON (ruling 20261227-1100)."""
    lines = [replace(_certain(so.ONE_CASE, order=f"made-up-{i}"), chance={so.ONE_CASE: 0.2, so.OWN_PACK: 0.1}) for i in range(4000)]
    assert _drawn_as_their_chances(lines)
    for at in (0.0, 0.25, 0.99):                                 # every line a case over, every line a load, no line
        monkeypatch.setattr(so, "keyed_rng", lambda *_a, at=at: type("Rng", (), {"random": lambda self: at})())
        assert not _drawn_as_their_chances(lines), at


def test_a_load_waits_its_own_partners_days_from_the_day_it_is_found():
    for buyer, wait in MADE_UP_WAIT.items():
        [x] = so.draw([_certain(so.OWN_PACK, buyer)], _bundle())
        door = x.left + timedelta(days=3)
        assert x.back == so.found_on(x.left, door) + timedelta(days=wait + 3), buyer
    got = so.candidates([(a, a, _order(date(2024, 3, 5), PACK)) for a in ("small", "KeHE", "Sprouts")], realism_bundle.load())
    assert [x.buyer for x in got] == [so.SHOP, so.PARTNER, so.PARTNER]


def test_a_load_is_found_three_days_after_it_ships_and_never_before_it_arrives():
    """Owner queue 20261223-1415: A6.10's 3 days run from the ship day. Counted from the dock, these would be 5 and 8."""
    left = date(2024, 3, 7)
    assert [(so.found_on(left, left + timedelta(days=d)) - left).days for d in (2, 3, 5)] == [3, 3, 5]


def test_the_ledger_finds_a_load_on_the_day_its_return_clock_starts(monkeypatch):
    """Its row names found_on's day, and the frame keeps it whatever the draws say."""
    frame = so.seed_error_injection
    left, door = date(2024, 3, 7), date(2024, 3, 12)
    load = frame.Error("over_ship", left, "cinderhaven_staff", "over_ship", "order_line", "made up", 100.0, "short_ship", "short_ship",
                       "cinderhaven", always_found=so.found_on(left, door))
    clock = so.returns_on(left, door, 7) - timedelta(days=7) - (door - left)
    for u in (0.0, 0.5, 0.999):
        class Rng:
            random = staticmethod(lambda u=u: u)
        got = frame.fate(load, 0.0, Rng)
        assert got.detected == clock and not got.never_detected


@pytest.mark.parametrize("days", ({so.SHOP: 9}, {so.PARTNER: 11}, {}))
def test_a_wait_that_leaves_out_a_class_is_refused(days):
    with pytest.raises(so.Unregistered, match="one each"):
        so.wait_days(realism_bundle.load().patched(("constant", "group10_floors", so.WAIT), days))


def test_another_order_moves_no_lines_slip():
    b, lines = _bundle(), so.candidates(_lines(), realism_bundle.load())
    whole = so.draw(lines, b)
    some = {x.order for x in lines[::3]}
    assert so.draw([x for x in lines if x.order in some], b) == [x for x in whole if x.order in some]


# ---------------------------------------------------------------- the shelf
LEAST, LINE = 2000, so.PRODUCT[SKU]["product_line"]


def _sales(wholesale=2500, online=0):
    """A flat week: one PO each Tuesday, and `online` units each Friday."""
    return [dict(sold_on=w - timedelta(days=back), channel=ch, units=n, order_id=oid) for i, w in enumerate(WEEKS)
            for back, ch, n, oid in ((4, "retailer", wholesale, f"RO-{i + 1:06d}"), (1, "dtc", online, "")) if n]


def _load(at, units, weeks_out=4, kind=so.OWN_PACK):
    left = WEEKS[at] - timedelta(days=2)
    return so.Load(f"RO-{at + 1:06d}", SKU, kind, WEEKS[at] - timedelta(days=4), left,
                   left + timedelta(days=7 * weeks_out) if kind == so.OWN_PACK else None, units,
                   so.found_on(left, left + timedelta(days=3)) if kind == so.OWN_PACK else None)


def _walk(loads, sales=None, dark=()):
    sales, over = sales or _sales(), so.Walk(loads)
    got = sc.simulate({SKU: {"product_line": LINE}}, {}, {SKU: [x for x in sales if ps.week_ending(x["sold_on"]) not in dark]},
                      {SKU: set(dark)}, [], {SKU: LEAST}, weeks=WEEKS, over=over)
    return over, got


def test_a_walk_with_no_load_is_the_walk_there_was():
    plain = sc.simulate({SKU: {"product_line": LINE}}, {}, {SKU: _sales()}, {}, [], {SKU: LEAST}, weeks=WEEKS)
    over, got = _walk([])
    assert got == plain and not over.sent and not over.short and not over.emptied


def _balance(over, got):
    """Every unit made is sold, on the shelf, or on its way. What left after the last week was one of the two at its end."""
    runs, lots, _b, snaps, issues = got
    end = max(WEEKS)
    in_time = sum(n for _l, _s, x, n in issues if (x.get("ship_date") or x["sold_on"]) <= end or x["channel"] == "retailer")
    return sum(r[5] for r in runs), in_time + snaps[-1][2] + snaps[-1][3]


def test_a_load_ships_what_the_shelf_holds_and_no_more_and_comes_back_to_its_own_lots():
    held = {s[0]: s[2] for s in _walk([])[1][3]}
    at = next(i for i in range(20, 60) if held[WEEKS[i]] > 3000)
    small, big = _load(at, 1000), _load(at, 10 ** 6)
    over, got = _walk([small])
    assert over.sent == {(small.order, SKU): 1000} and not over.kept
    after = {s[0]: s[2] for s in got[3]}
    assert after[WEEKS[at]] == held[WEEKS[at]] - 1000
    over, got = _walk([big])
    assert over.sent == {(big.order, SKU): held[WEEKS[at]]}
    assert {s[0]: s[2] for s in got[3]}[WEEKS[at]] == 0 and (SKU, WEEKS[at]) in over.emptied
    for loads in ([small], [big]):
        made, there = _balance(*_walk(loads))
        assert made == there
    lots = {x[0]: x[5] for x in got[1]}
    out = Counter()
    for lot, _s, _x, n in got[4]:
        out[lot] += n
    assert all(out[lot] <= n for lot, n in lots.items()), "a lot gave more than was made in it"


def test_orders_the_shelf_cannot_fill_go_short_and_only_after_the_load_left():
    held = {s[0]: s[2] for s in _walk([])[1][3]}
    at = max(range(20, 60), key=lambda i: held[WEEKS[i]])
    over, got = _walk([_load(at, 10 ** 6, weeks_out=12)])
    assert over.short and {int(o[3:]) - 1 for o, _ in over.short} <= set(range(at + 1, at + 13))
    assert all(0 < n <= 2500 for n in over.short.values())
    made, there = _balance(over, got)
    assert made == there
    empty = {(s[1], s[0]) for s in got[3] if not s[2]}
    assert {(SKU, WEEKS[int(o[3:]) - 1]) for o, _ in over.short} <= empty, "a short in a week with stock on the shelf"


def test_the_last_order_of_the_week_goes_short_first_and_online_orders_are_never_cut():
    over = so.Walk([_load(3, 5)])
    over.left(over.loads[SKU][0], 5)
    day = WEEKS[4]
    week = [dict(sold_on=day - timedelta(days=d), channel=c, units=10, order_id=o)
            for d, c, o in ((4, "retailer", "RO-1"), (3, "distributor", "DO-1"), (1, "dtc", ""))]
    left = over.fill(SKU, week, 17, OPENS)
    assert over.short == {("DO-1", SKU): 10, ("RO-1", SKU): 3} and [x["units"] for x in left] == [7, 10]
    assert not over.owed(SKU)


# ---------------------------------------------------------------- an online order at an empty shelf (owner queue 20261223-1345)
OPENS = WEEKS[4] - timedelta(days=6)


def _online(order, units, days=1):
    return dict(sold_on=WEEKS[4] - timedelta(days=days), channel="dtc", units=units, order_id=order)


def _after_a_load():
    over = so.Walk([_load(3, 5)])
    over.left(over.loads[SKU][0], 5)
    return over


def test_an_online_order_waits_only_once_every_wholesale_line_is_cut_and_ships_first_from_the_next_stock():
    over, shop = _after_a_load(), dict(sold_on=WEEKS[4], channel="small_account", units=10, order_id="SAO-1")
    first = _online("A", 6, days=3), _online("B", 6, days=2)
    left = over.fill(SKU, [*first, shop], 6, OPENS)
    assert over.short == {("SAO-1", SKU): 10} and left == [first[0]], "the later of the two waits, whole"
    assert over.owed(SKU) == 6
    later = OPENS + timedelta(days=7)
    left = over.fill(SKU, [_online("C", 4), shop], 11, later)
    assert [(x["order_id"], x["units"], x.get("ship_date")) for x in left] == [("B", 6, later), ("C", 4, None), ("SAO-1", 1, None)]
    assert left[0]["sold_on"] == first[1]["sold_on"], "sold, and costed, on its own day"
    assert not over.owed(SKU)


def test_an_online_order_the_shelf_can_part_fill_ships_the_part_and_the_rest_waits():
    over = _after_a_load()
    assert [x["units"] for x in over.fill(SKU, [_online("A", 6)], 4, OPENS)] == [4] and over.owed(SKU) == 2


def test_a_size_no_load_has_left_is_never_cut_or_made_to_wait():
    over, week = so.Walk([_load(3, 5)]), [_online("A", 6)]
    assert over.fill(SKU, week, 0, OPENS) == week and not over.owed(SKU)      # simulate then stops the run


def test_a_sale_no_later_stock_can_fill_stops_the_run():
    over = _after_a_load()
    over.fill(SKU, [_online("A", 6)], 0, OPENS)
    with pytest.raises(so.Unregistered, match="sale would be lost"):
        so.settle([], over)


def _waited(got):
    return [(lot, x, n) for lot, _s, x, n in got[4] if x["channel"] == "dtc" and x.get("ship_date")]


def _online_sales():
    """A flat week, half of it online, each online order its own."""
    return [dict(x, order_id=x["order_id"] or f"W-{x['sold_on']}") for x in _sales(1200, online=1300)]


def _emptying():
    """A walk whose load leaves online orders waiting."""
    for at in range(20, 60):
        over, got = _walk([_load(at, 10 ** 6, weeks_out=12)], _online_sales())
        if _waited(got):
            return over, got
    pytest.fail("no load made an online order wait: the case is not exercised")


def test_no_online_sale_is_lost_and_one_that_waited_left_from_stock_received_after_it():
    over, got = _emptying()
    sold = Counter()
    for _lot, _s, x, n in got[4]:
        sold[x["channel"], x["order_id"]] += n
    want = {("dtc", x["order_id"]): x["units"] for x in _online_sales() if x["channel"] == "dtc"}
    assert {k: v for k, v in sold.items() if k[0] == "dtc"} == want
    made, there = _balance(over, got)
    assert made == there
    done = {r[0]: r[4] for r in got[0]}
    run_of = {x[0]: x[2] for x in got[1]}
    for lot, x, _n in _waited(got):
        assert x["ship_date"] > x["sold_on"] and x["ship_date"] > done[run_of[lot]]
        assert ps.week_ending(x["ship_date"]) - timedelta(days=6) == x["ship_date"], "the first day of a week"
    rows = Counter((lot, x["channel"], x["order_id"]) for lot, _s, x, _n in got[4])
    assert max(rows.values()) == 1, "fct_lot_shipments keys on the lot, the channel and the order"


def _raw_lines(db):
    """The raw tables rule.KEPT reads, on sqlite: one order a channel, of 100, shipped whole."""
    db.execute("ATTACH ':memory:' AS raw")
    db.execute("CREATE TABLE raw.wholesale_returns (retailer_shipment_id, distributor_shipment_id, small_account_shipment_id, sku, units_returned)")
    for c in CHANNELS:
        db.executescript(f"""CREATE TABLE raw.{c}_shipment_lines (shipment_id, sku, units_shipped); CREATE TABLE raw.{c}_shipments (shipment_id, order_id);
            CREATE TABLE raw.{c}_order_lines (order_id, sku, units_current); INSERT INTO raw.{c}_shipments VALUES ('S', 'O');
            INSERT INTO raw.{c}_shipment_lines VALUES ('S', 's', 100); INSERT INTO raw.{c}_order_lines VALUES ('O', 's', 100);""")


@pytest.mark.parametrize("channel", ps.WHOLESALE)
def test_only_a_case_a_partner_kept_may_be_of_a_lot_made_after_its_orders_day(channel):
    """SOLD_BEFORE_MADE, a break planted for each thing a kept case has to be (ruling 20261227-0100). The run is in on 9 March; the order's day is the 5th."""
    import sqlite3

    def hits(over=12, units=(12,), left="'2024-03-10'", back=0):
        db = sqlite3.connect(":memory:").cursor()
        db.execute("ATTACH ':memory:' AS costing")
        db.executescript("""CREATE TABLE costing.fct_production_runs (run_id, completed_date, run_reason); CREATE TABLE costing.dim_inventory_lots (lot_code, run_id);
            CREATE TABLE costing.fct_lot_shipments (lot_code, channel, sold_on, ship_date, order_id, sku, units);
            INSERT INTO costing.fct_production_runs VALUES ('R', '2024-03-09', 'reorder'), ('Q', '2024-03-02', 'reorder'), ('T', '2024-03-09', 'reorder');
            INSERT INTO costing.dim_inventory_lots VALUES ('L', 'R'), ('M', 'T'), ('K', 'Q');""")
        _raw_lines(db)
        db.execute(f"UPDATE raw.{channel}_shipment_lines SET units_shipped = 100 + {over}")
        db.execute(f"INSERT INTO costing.fct_lot_shipments VALUES ('K', '{channel}', '2024-03-05', {left}, 'O', 's', 100)")
        for lot, n in zip("LM", units):
            db.execute(f"INSERT INTO costing.fct_lot_shipments VALUES ('{lot}', '{channel}', '2024-03-05', {left}, 'O', 's', {n})")
        if back:
            db.execute(f"INSERT INTO raw.wholesale_returns ({channel}_shipment_id, sku, units_returned) VALUES ('S', 's', {back})")
        return len(db.execute(rule.SOLD_BEFORE_MADE).fetchall())
    assert hits() == hits(units=(6, 6)) == 0, "a case kept, of one lot or two"
    assert hits(over=0) == 1, "a unit sold before its lot was made, and no load at all"
    assert hits(units=(13,)) == 1 and hits(units=(7, 6)) == 2, "more than went over"
    assert hits(left="'2024-03-09'") == hits(left="NULL") == 1, "it left before the run was in, or never"
    assert hits(back=12) == 1, "the load came back, so no case was kept"


def test_a_unit_that_waited_is_never_taken_for_a_damaged_lot_date():
    """The two readings on one small world: SOLD_BEFORE_MADE asks the run, never the lot's produced_date, and slice 8's mark is a lot
    whose date is not its run's."""
    import sqlite3

    from test_r7_ledger import DISAGREE
    db = sqlite3.connect(":memory:").cursor()
    db.execute("ATTACH ':memory:' AS costing")
    db.executescript("""CREATE TABLE costing.fct_production_runs (run_id, completed_date, run_reason);
        CREATE TABLE costing.dim_inventory_lots (lot_code, run_id, produced_date);
        CREATE TABLE costing.fct_lot_shipments (lot_code, channel, sold_on, ship_date, order_id, sku, units);
        INSERT INTO costing.fct_production_runs VALUES ('R', '2024-03-09', 'reorder');
        INSERT INTO costing.dim_inventory_lots VALUES ('L', 'R', '2024-03-09');
        INSERT INTO costing.fct_lot_shipments VALUES ('L', 'dtc', '2024-03-05', '2024-03-10', 'A', 's', 1), ('L', 'dtc', '2024-03-12', NULL, 'B', 's', 1);""")
    _raw_lines(db)
    hits = lambda sql: len(db.execute(sql).fetchall())  # noqa: E731
    assert (hits(rule.SOLD_BEFORE_MADE), hits(DISAGREE)) == (0, 0), "a unit that waited is neither"
    db.execute("UPDATE costing.dim_inventory_lots SET produced_date = '2024-09-03'")
    assert (hits(rule.SOLD_BEFORE_MADE), hits(DISAGREE)) == (0, 1), "a damaged date is only itself"
    for bad in ("'dtc', '2024-03-05', NULL", "'dtc', '2024-03-05', '2024-03-08'", "'retailer', '2024-03-05', '2024-03-10'"):
        db.execute(f"INSERT INTO costing.fct_lot_shipments VALUES ('L', {bad}, 'C', 's', 1)")
    assert hits(rule.SOLD_BEFORE_MADE) == 3, "each planted unit left before its lot was made"


def test_a_kept_case_leaves_with_its_order_and_a_shorted_or_dark_line_ships_nothing_over():
    at = 30
    case = _load(at, PACK, kind=so.ONE_CASE)
    over, got = _walk([case])
    assert over.kept == over.sent == {(case.order, SKU): PACK}
    assert sum(n for _l, _s, x, n in got[4] if x["order_id"] == case.order) == 2500 + PACK
    rows = Counter((lot, x["order_id"]) for lot, _s, x, _n in got[4])
    assert max(rows.values()) == 1, "fct_lot_shipments keys on the lot and the order"
    assert not so.Walk([case]).leaving(SKU, WEEKS[at], {WEEKS[at]})
    over = so.Walk([case])
    over.short[case.order, SKU] = 1
    assert not over.leaving(SKU, WEEKS[at], ())


# ---------------------------------------------------------------- the acceptance rule, on what the walk makes
def _raw(loads, over, got):
    """emptied_by_a_load's three arguments, as read_loads would find them in raw and costing."""
    made = [(r[1], ps.week_ending(r[4]) if r[6] == "launch_build" else r[4] + timedelta(days=7), r[5]) for r in got[0]]
    taken = Counter()
    for _lot, s, x, n in got[4]:
        online = x["channel"] == "dtc" and x.get("ship_date")
        taken[s, ps.week_ending(online or x["sold_on"])] += n
    rows = [(x.sku, ps.week_ending(x.sold_on), ps.week_ending(x.left),
             ps.week_ending(x.back) + timedelta(days=7) if x.back else None, over.sent[x.order, x.sku])
            for x in loads if (x.order, x.sku) in over.sent]
    return made, [(s, w, n) for (s, w), n in taken.items()], rows


@pytest.mark.parametrize("sales", (None, "online"))
@pytest.mark.parametrize("kind,units", ((so.OWN_PACK, 10 ** 6), (so.ONE_CASE, PACK)))
def test_the_empty_week_rule_reads_from_raw_what_the_walk_did(kind, units, sales):
    """Every week the walk says a load emptied is one the shipment shows, and the same weeks with the shipment gone fail."""
    seen = 0
    for at in range(20, 70):
        loads = [_load(at, units, kind=kind)]
        over, got = _walk(loads, sales and _online_sales())
        empty = [(s[1], s[0]) for s in got[3] if not s[2]]
        made, taken, rows = _raw(loads, over, got)
        assert rule.emptied_by_a_load(empty, made, taken, rows) == over.emptied
        assert not rule.emptied_by_a_load(empty, made, taken, [])
        seen += len(over.emptied)
    assert seen or kind == so.ONE_CASE, "no week was emptied: the case is not exercised"


# ---------------------------------------------------------------- the calendar, the writers and costing together
def often(i: int) -> dict[str, float]:
    return {so.ONE_CASE: float(i % 10 == 0), so.OWN_PACK: float(i % 10 == 5)}


@pytest.fixture(scope="module")
def world():
    """po_world with the switch on, every tenth candidate a case-pack slip and every tenth a case over (made up, so that this
    says nothing about a built world)."""
    from _pytest.monkeypatch import MonkeyPatch
    mp = MonkeyPatch()
    b = _bundle()
    held = {}
    mp.setattr(po_world, "settle", lambda m: held.update(sales=po_world.settle_loaded(m, b, often)))
    try:
        yield {**po_world.build(mp), "sales": held["sales"], "settled": so._SETTLED}
    finally:
        mp.undo()


CHANNELS = ("retailer", "distributor", "small_account")


def _shipped(world, channel):
    """[(order, size, current, shipped, reason, price)] of a channel's shipped lines."""
    ships = {s["shipment_id"]: s["order_id"] for s in world[f"raw.{channel}_shipments"]}
    lines = {(x["order_id"], x["sku"]): x for x in world[f"raw.{channel}_order_lines"]}
    out = []
    for x in world[f"raw.{channel}_shipment_lines"]:
        k = ships[x["shipment_id"]], x["sku"]
        out.append((*k, int(lines[k]["units_current"]), int(x["units_shipped"]), x["shortfall_reason"], float(lines[k]["unit_price"])))
    return out


@pytest.mark.parametrize("channel", CHANNELS)
def test_each_writer_ships_what_the_settled_walk_says(world, channel):
    walk = world["settled"][1]
    kinds = Counter()
    for order, sku, current, sent, reason, _price in _shipped(world, channel):
        over, short = walk.sent.get((order, sku), 0), walk.short.get((order, sku), 0)
        if sent == 0 and not short:
            assert reason in ps.PLANT_CAUSES
            continue
        assert sent == current + over - short, (order, sku)
        assert (reason in ps.PLANT_CAUSES) == bool(short), "a short carries a plant cause, a load over none"
        kinds["over" if over else "short" if short else "whole"] += 1
    assert kinds["over"] and kinds["whole"], "the case is not exercised"


def test_no_label_charge_falls_on_a_line_that_shipped_nothing(world):
    """Slice 6a charges a wrong size's shipped lines. A line out at the plant, or cut to nothing by a load, is no load to charge."""
    charged = 0
    for channel in ("retailer", "distributor"):
        sent = {(x["shipment_id"], x["sku"]): int(x["units_shipped"]) for x in world[f"raw.{channel}_shipment_lines"]}
        keys = [(c["shipment_id"], c["sku"]) for c in world[f"raw.{channel}_chargebacks"] if c["reason"] == "label_fine"]
        assert all(sent[k] for k in keys)
        charged += len(keys)
    assert charged, "no line was charged: the case is not exercised"


def test_a_partner_is_billed_for_the_smaller_of_what_shipped_and_what_it_ordered(world):
    """The remittances' gross, retailers and distributors, is the invoice; what shipped is worth more."""
    for channel in ("retailer", "distributor"):
        rows = _shipped(world, channel)
        billed = sum(round(min(sent, current) * price * 100) for *_, current, sent, _r, price in rows) / 100
        gross = sum(float(r["gross_amount"]) for r in world[f"raw.{channel}_remittances"])
        whole = sum(round(sent * price * 100) for *_, sent, _r, price in rows) / 100
        assert gross <= billed + 1 < whole


def test_costing_makes_and_sells_what_the_writers_shipped(world, monkeypatch):
    """Costing's own walk, a second time on the settled loads: the same loads and shorts, and a changed load stops the run."""
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(so, "_SETTLED", world["settled"])
    sales = {s: [x for x in v if x["channel"] not in ps.WHOLESALE or not ps.out(s, x["sold_on"])] for s, v in world["sales"].items()}
    dark = {s: {w for w in _all_weeks(world) if ps.out(s, w)} for s in sales}
    p = {x["sku"]: x for x in so.ALL_PRODUCTS}
    products = {s: {"product_line": p[s]["product_line"]} for s in sales}
    over = so.walk()
    got = sc.simulate(products, {}, sales, dark, [], {s: cal.A529_MIN_RUN_UNITS[p[s]["mode"]] for s in sales}, weeks=_all_weeks(world),
                      over=over)
    so.check(over)
    sold = Counter()
    for _lot, s, _x, n in got[4]:
        sold[s] += n
    for s, v in sales.items():
        assert sold[s] == sum(x["units"] for x in v) - sum(so.sold_less(s).values()), s
    over.sent[next(iter(over.sent))] += 1
    with pytest.raises(RuntimeError, match="another walk"):
        so.check(over)


def _all_weeks(world):
    return sc.week_ends(set(WEEKS), max(x["sold_on"] for v in world["sales"].values() for x in v))


# ---------------------------------------------------------------- the invoice, the freight, the print
def test_the_invoice_is_the_smaller_of_shipped_and_ordered():
    assert [so.invoiced(s, 48) for s in (0, 36, 48, 60, 576)] == [0, 36, 48, 48, 48]


def test_the_invoice_model_bills_no_unit_shipped_over():
    sql = (ROOT / "cinderhaven" / "models" / "intermediate" / "int_invoiced_lines.sql").read_text(encoding="utf-8")
    assert sql.count("least(sum(s.units_shipped), ol.units_current)") == 2 and sql.count("sum(s.units_shipped)") == 2


@pytest.mark.parametrize("channel", ("retailer", "distributor"))
def test_the_marts_let_no_unit_shipped_over_hide_a_short(channel):
    marts = ROOT / "cinderhaven" / "models" / "marts"
    assert "greatest(l.units_ordered - l.units_shipped, 0) as units_short" in (marts / f"fct_{channel}_shipment_lines.sql").read_text(encoding="utf-8")
    fill = (marts / f"mart_{channel}_reconciliation.sql").read_text(encoding="utf-8")
    assert "sum(least(l.units_shipped, ol.units_current)) as units_filled" in fill
    assert "round(st.total_units_filled::numeric / st.total_units_ordered, 4)" in fill


def test_return_freight_is_the_weight_that_comes_back_at_its_years_rate():
    case_weight, b = so.PRODUCT[SKU]["case_weight_lbs"], _bundle()
    for year, rate in ((2023, 100.0), (2024, 200.0), (2025, 300.0), (2026, 300.0)):
        assert so.return_freight(SKU, 100 * PACK, date(year, 1, 1), b) == pytest.approx(case_weight * rate, abs=0.01)
    load, case = _load(30, 100 * PACK), _load(31, PACK, kind=so.ONE_CASE)
    over = so.Walk([load, case])
    over.left(load, 50 * PACK)
    over.left(case, PACK)
    back = so.returned([load, case], over, b)
    assert back == [(load.order, SKU, 50 * PACK, load.back, so.pounds(SKU, 50 * PACK), so.return_freight(SKU, 50 * PACK, load.back, b))]
    rows = so.return_rows(back, {load.order: "RSH-1", case.order: "RSH-2"})
    assert rows == [("WR-000001", "RSH-1", None, None, *back[0][1:])]


def test_a_wrong_weight_or_rate_on_a_return_is_found():
    b, day, units = _bundle(), date(2024, 5, 1), 50 * PACK
    good = (SKU, units, day, so.pounds(SKU, units), so.return_freight(SKU, units, day, b))
    say = lambda *row: so.freight_problems([good, row], _bundle_of(b))  # noqa: E731
    assert so.freight_problems([good], _bundle_of(b)) == []
    assert say(*good[:3], good[3] + 1, good[4]) == ["the freight is not A5.40's rate on the weight", "the weight is not the units'"]
    assert say(*good[:4], good[4] + 0.01) == ["the freight is not A5.40's rate on the weight"]
    assert say(SKU, units, date(2023, 5, 1), *good[3:]) == ["the freight is not A5.40's rate on the weight"], "another year's rate"
    assert so.freight_problems([], lambda: pytest.fail("an empty table asks for no rate")) == []


def test_the_returns_are_written_once_the_shipments_are_and_nothing_is_while_the_switch_is_off(world, monkeypatch):
    """main() on the settled loads: every load back by the window's end is a row on its own shipment, and the table names no reason."""
    wrote = []
    ships = {s["order_id"]: s["shipment_id"] for c in CHANNELS for s in world[f"raw.{c}_shipments"]}

    over = [(order, sku, sent - current) for c in CHANNELS for order, sku, current, sent, *_ in _shipped(world, c) if sent > current]

    class Conn:
        __enter__ = cursor = lambda self: self
        __exit__ = close = lambda self, *_a: None

        def execute(self, sql, *_a):
            self.rows = over if sql == so.OVER_SQL else list(ships.items())
        fetchall = lambda self: self.rows
    monkeypatch.setattr(so.psycopg2, "connect", lambda *_a: Conn())
    monkeypatch.setattr(so, "execute_values", lambda _cur, sql, rows: wrote.append((sql, rows)))
    monkeypatch.setattr(realism_bundle, "load", _bundle_of(_bundle()))
    monkeypatch.setattr(so, "_SETTLED", world["settled"])
    monkeypatch.setattr(so, "ON", False)
    so.main()
    assert not wrote, "the switch is off"
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    so.main()
    [(sql, rows)] = wrote
    assert sql.startswith("INSERT INTO raw.wholesale_returns (" + ", ".join(so.RETURN_COLUMNS))
    loads, walk = world["settled"]
    back = {(ships[x.order], x.sku): walk.sent[x.order, x.sku] for x in loads
            if x.back and x.back <= so.WINDOW_END and (x.order, x.sku) in walk.sent}
    keys = {r[0]: [s for s in r[1:4] if s] for r in rows}
    assert back and {(keys[r[0]][0], r[4]): r[5] for r in rows} == back and all(len(k) == 1 for k in keys.values())
    assert {i for r in rows for i in (1, 2, 3) if r[i]} == {1, 2, 3}, "every channel sends goods back"
    assert so.freight_problems([r[4:9] for r in rows], realism_bundle.load) == []
    order, sku, n = over[0]
    for wrong in (over[1:], [*over, ("RO-999999", sku, n)], [(order, sku, n + 1), *over[1:]]):       # not shipped, not settled, another size
        with pytest.raises(RuntimeError, match="not the lines") as said:
            so.check_shipped(wrong, walk)
        assert order not in str(said.value) and sku not in str(said.value)


def test_the_returns_table_may_be_empty_only_while_nothing_ships_over(monkeypatch):
    import seed_all
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(so, "ON", False)
    assert seed_all.world_leaves_empty("raw.wholesale_returns") and not seed_all.world_leaves_empty("raw.retailer_shipments")
    monkeypatch.setattr(so, "ON", True)
    assert not seed_all.world_leaves_empty("raw.wholesale_returns")


def test_the_returns_table_says_nothing_about_why():
    ddl = (ROOT / "sql" / "raw_schema.sql").read_text(encoding="utf-8").split("CREATE TABLE raw.wholesale_returns (")[1].split(");")[0]
    named = [line.split()[0] for line in ddl.strip().splitlines()]
    assert tuple(n for n in named if n.islower()) == so.RETURN_COLUMNS
    assert not any(word in ddl.lower() for word in ("reason", "cause", "over", "error", "slip"))


# ---------------------------------------------------------------- the ledger's rows, named for its last step
def _slips(load, units):
    b, walk = _bundle(), so.Walk([load])
    walk.left(load, units)
    return b, [(n.error, n.consequences) for n in so.slips([load], walk, {load.order: "RSH-1"}, b)]


def test_a_returned_load_costs_its_freight_and_a_kept_case_its_own_cost():
    load, case = _load(30, 100 * PACK), _load(31, PACK, kind=so.ONE_CASE)
    b, [(e, shows)] = _slips(load, 100 * PACK)
    freight = so.return_freight(SKU, 100 * PACK, load.back, b)
    assert (e.cost, e.always_found, e.magnitude) == (freight, so.found_on(load.left, load.left + timedelta(days=3)), 100 * PACK)
    assert [(c.table, c.amount) for c in shows] == [("raw.retailer_shipment_lines", 0), ("raw.wholesale_returns", freight)]
    b, [(e, shows)] = _slips(case, PACK)
    p = so.PRODUCT[SKU]
    assert e.cost == pytest.approx(PACK * float(p["cogs_per_unit"]) * sc.cost_path(b)[0], abs=0.01) and e.always_found is None
    assert [(c.table, c.amount) for c in shows] == [("raw.retailer_shipment_lines", e.cost)]


def test_an_overage_fee_is_one_more_cost_of_the_same_slip():
    load = _load(30, 100 * PACK)
    _b, [(plain, _)] = _slips(load, 100 * PACK)
    walk = so.Walk([load])
    walk.left(load, 100 * PACK)
    [n] = so.slips([load], walk, {load.order: "RSH-1"}, _bundle(), {("RSH-1", SKU): ("DED-9", 156.37), ("RSH-2", SKU): ("DED-8", 1.0)})
    assert n.error.cost == pytest.approx(plain.cost + 156.37) and n.consequences[-1].key == {"deduction_id": "DED-9"}
    assert sum(c.amount for c in n.consequences) == pytest.approx(n.error.cost) and n.consequences[-1].table == "raw.retailer_deductions"


def test_a_load_still_out_at_the_windows_end_has_its_row_and_raw_has_no_dollar_of_it():
    """Ruling 20261223-1700: the freight to come, at 2025's rate, marked as in no raw row."""
    late = so.Load("RO-1", SKU, so.OWN_PACK, date(2025, 12, 20), date(2025, 12, 22), date(2026, 1, 9), 100, date(2025, 12, 25))
    b, [(e, shows)] = _slips(late, 100)
    assert e.cost == so.cents(so.pounds(SKU, 100) / so.CWT * MADE_UP_RATE[2]) / so.CENTS and e.always_found == late.found
    assert [(c.table, c.amount, c.not_in_raw) for c in shows] == [("raw.retailer_shipment_lines", e.cost, so.TO_COME)]
    walk = so.Walk([late])
    walk.left(late, 100)
    assert so.returned([late], walk, b) == []


def test_no_freight_is_written_for_a_load_that_left_after_the_ledgers_last_day(monkeypatch):
    late = so.Load("RO-1", SKU, so.OWN_PACK, date(2025, 12, 30), date(2026, 1, 1), date(2026, 1, 2), PACK, date(2026, 1, 1))
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(so, "_SETTLED", ([late], so.Walk([late])))
    monkeypatch.setattr(so.psycopg2, "connect", lambda *_a: Rows([]))
    monkeypatch.setattr(so, "execute_values", lambda *_a, **_k: pytest.fail("it wrote"))
    with pytest.raises(ValueError, match="after the ledger's last day"):
        so.main()


def test_the_stream_names_nothing_and_reads_nothing_while_it_is_off(monkeypatch):
    monkeypatch.setattr(so, "ON", False)
    assert so.named(None) == []
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.setenv(so.seed_error_injection.WORLD_VAR, "pre_injection")
    assert so.named(None) == []


def test_the_last_step_names_solves_and_settles_the_slips_beside_invented_errors(world, monkeypatch):
    """Both switches' code on, on po_world's made-up loads. A failure names a check and never a figure."""
    frame, b, (loads, walk) = so.seed_error_injection, _bundle(), world["settled"]
    monkeypatch.setattr(so, "_SETTLED", (loads, walk))
    monkeypatch.setattr(realism_bundle, "load", lambda *_a: b)
    monkeypatch.setattr(frame, "STREAMS", ("invented", "hidden", so.STREAM))
    ships = {x["order_id"]: x["shipment_id"] for c in CHANNELS for x in world[f"raw.{c}_shipments"]}
    slips = so.slips(loads, walk, ships, b)
    size = 10 * sum(n.error.cost for n in slips) / sum(e.cost for e in many(4 * len(slips)))         # the slips are a small part of it
    others = [replace(e, stream="invented", cost=round(e.cost * size, 2)) for e in many(4 * len(slips))]
    never = [error(i, stream="hidden", cost=max(e.cost for e in others) / 100, always_hidden=True) for i in range(9)]
    raw, truth = {}, {}

    def insert(_cur, sql, rows, **_k):
        raw.setdefault(sql.split()[2], []).extend(rows)

    def absent(_cur, consequences):
        """The frame's own check that each row is there, on po_world's rows and the returns step's."""
        real = {(f"raw.{c}_shipment_lines", x["shipment_id"], x["sku"]) for c in CHANNELS for x in world[f"raw.{c}_shipment_lines"]}
        real |= {("raw.wholesale_returns", r[0]) for r in so.return_rows(so.returned(loads, walk, b), ships)} | {("raw.t",)}
        return [c.table for c in consequences if (c.table, *(v for v in c.key.values() if c.table != "raw.t")) not in real]
    monkeypatch.setattr(frame, "execute_values", insert)
    monkeypatch.setattr(frame, "missing_rows", absent)
    monkeypatch.setattr(frame, "next_ids", lambda _cur, _t, _c, n: list(range(1, n + 1)))
    monkeypatch.setattr(frame, "populate_truth", lambda _c, table, names, rows: truth.update({table: [dict(zip(names, r, strict=True)) for r in rows]}))
    in_raw = lambda errors: [frame.Named(e, (frame.Consequence("raw.t", {"id": e.entity_id}, e.cost),)) for e in errors]  # noqa: E731
    after = lambda _c, drawn: [(f, () if f.resolution == "corrected" else n.consequences) for n, f in drawn]  # noqa: E731

    class Ships(Rows):                                                             # and no overage fee was charged
        def execute(self, q, *_a):
            self.rows = [] if q == so.FEES_SQL else list(ships.items())
            if "_orders ORDER BY" in q:                                             # what each order is: one PO an account's day would do
                self.rows = [(o, "an account", "2024-01-01") for o in sorted(ships) if o.startswith(so.ORDER_PREFIX[q.split("raw.")[1].split("_orders")[0]])]
    last.run(Ships([]), (last.Stream("invented", lambda _c: in_raw(others), settle=after),
                         last.Stream("hidden", lambda _c: [frame.Named(e) for e in never], in_ledger=True),
                         last.Stream(so.STREAM, so.named)))

    ledger = {x["entity_id"]: x for x in truth["injection_ledger"] if x["error_type"] == so.STREAM}
    over = {f"{o}/{s}" for c in CHANNELS for o, s, asked, sent, *_ in _shipped(world, c) if sent > asked}
    assert set(ledger) == over and len(ledger) == len(slips), "one row for each line shipped over"
    events = {x[0]: dict(zip(frame.EVENT_COLUMNS, x, strict=True)) for x in raw["raw.error_events"]}
    assert set(raw) == {"raw.error_events"}, "the step writes one raw table"
    caused = {}
    for x in truth["injection_consequences"]:
        caused.setdefault(x["injection_id"], []).append(x)
    seen = Counter()
    for load in loads:
        if (row := ledger.get(f"{load.order}/{load.sku}")) is None:
            continue
        rows, event = caused[row["injection_id"]], events.get(row["error_event_id"])
        assert so.cents(sum(x["amount"] for x in rows)) == so.cents(row["expected_cost"]), "the rows add up to the cost"
        assert row["resolution"] != "corrected"
        if load.back is None:
            seen["kept"] += 1
            continue
        assert not row["never_detected"] and row["detected_date"] == (load.found if load.found <= frame.LEDGER_END else None)
        out = load.back > so.WINDOW_END
        seen["out" if out else "back"] += 1
        assert [x["not_in_raw"] for x in rows] == ([so.TO_COME] if out else [None, None])
        if event:
            seen["out, found"] += out
            assert out == (event["financial_impact"] is None) == (event["resolution"] is None), "a cost to come is empty in raw, on an open row"
            assert out or so.cents(event["financial_impact"]) == so.cents(row["expected_cost"])
    assert all(seen[k] for k in ("kept", "back", "out", "out, found")), "a case this test is about is not in po_world"
    # solved with the rest: the whole batch expects A6.07's two shares, and the kept cases hide as any error may
    batch = others + never + [n.error for n in slips]
    chances = frame.hidden_chances(batch)
    assert shares(batch, chances) == pytest.approx((0.30, 0.20), abs=1e-6)
    assert all((p == 0) == bool(e.always_found) and (p == 1 or not e.always_hidden) for p, e in zip(chances, batch))


def test_the_frame_takes_a_slips_rows_whole():
    """The frame's own shares of the dollars add to the error's, and it keeps a load's day whatever it draws."""
    _b, [(e, shows)] = _slips(_load(30, 100 * PACK), 100 * PACK)
    assert sum(c.amount for c in shows) == e.cost and e.occurred <= e.always_found
    assert so.seed_error_injection.caught_ratio("po_acknowledgment", e.deduction_type, e.lag) == min(so.seed_error_injection.A612_CAUGHT.values())


def test_the_print_is_the_rates_and_never_the_draw(monkeypatch):
    lines = so.candidates(_lines(), realism_bundle.load())
    monkeypatch.setattr(so, "draw", lambda *_a: pytest.fail("the print drew"))
    monkeypatch.setattr(so, "keyed_rng", lambda *_a: pytest.fail("the print drew"))
    week = ps.week_ending(lines[0].left)
    say = "\n".join(so.expected(lines, {SKU: {week: 5 * PACK}}, lambda *_a: False))
    n = len(lines) * 0.4 / 100
    extra = 10 * PACK * (PACK - 1) * 5.0
    assert f"y2 {so.OWN_PACK}: {n * 0.3:.1f} slips expected (A5.13), ${n * 0.3 * extra:,.0f}" in say
    assert f"${n * 0.3 * 5 * PACK * 5.0:,.0f} capped at the shelf" in say
    assert so.expected(lines, {}, lambda *_a: True) == so.expected([], {}, lambda *_a: False), "a size out ships nothing over"


def test_the_shipments_and_the_returns_are_read_from_raw_and_a_case_is_kept(monkeypatch):
    """read_loads on raw rows: only what shipped above the PO, a case over kept, more than one back on the day raw says or still
    out."""
    import sqlite3
    db = sqlite3.connect(":memory:").cursor()
    db.execute("ATTACH ':memory:' AS raw")
    db.execute("CREATE TABLE raw.wholesale_returns (retailer_shipment_id, distributor_shipment_id, small_account_shipment_id, sku, received_date)")
    for c in CHANNELS:
        db.executescript(f"""CREATE TABLE raw.{c}_shipment_lines (shipment_id, sku, units_shipped);
            CREATE TABLE raw.{c}_shipments (shipment_id, order_id, ship_date, delivery_date);
            CREATE TABLE raw.{c}_orders (order_id, po_date); CREATE TABLE raw.{c}_order_lines (order_id, sku, units_current);
            INSERT INTO raw.{c}_orders VALUES ('o', '2024-03-05');
            INSERT INTO raw.{c}_shipments VALUES ('s', 'o', '2024-03-07', '2024-03-10');
            INSERT INTO raw.{c}_shipment_lines VALUES ('s', 'whole', 48), ('s', 'short', 12);
            INSERT INTO raw.{c}_order_lines VALUES ('o', 'whole', 48), ('o', 'short', 48), ('o', '{SKU}', 100);""")
    assert db.execute(rule.OVER_SHIPPED).fetchall() == []
    for c, sent in zip(CHANNELS, (100 + PACK, 5000, 5000)):
        db.execute(f"INSERT INTO raw.{c}_shipment_lines VALUES ('s', '{SKU}', {sent})")
    db.execute(f"INSERT INTO raw.wholesale_returns VALUES (NULL, 's', NULL, '{SKU}', '2024-04-02'), (NULL, NULL, 's', 'whole', '2024-04-02')")

    class Cursor:
        def execute(self, sql):
            self.rows = [(s, *(x and date.fromisoformat(x) for x in days), n) for s, *days, n in db.execute(sql).fetchall()
                         ] if sql == rule.OVER_SHIPPED else []

        def fetchall(self):
            return self.rows
    monkeypatch.setattr(realism_bundle, "load", lambda *_a: pytest.fail("the day is raw's, not a registered wait"))
    _made, _taken, loads = rule.read_loads(Cursor())
    assert [(b, n) for *_, b, n in loads] == [(None, PACK), (date(2024, 4, 13), 4900), (date.max, 4900)]


def test_a_line_over_by_no_slip_and_a_big_load_that_never_comes_back_are_found():
    """what_no_slip_explains, with a planted break for each thing it says."""
    left, door, wait, end = date(2024, 3, 7), date(2024, 3, 10), MADE_UP_WAIT, so.WINDOW_END
    due, big = so.returns_on(left, door, wait[so.PARTNER]), 100 * PACK - 100
    line = lambda over, back=None, small=0, day=left, to=door, came=None: (SKU, small, 100, over, day, to, back, came or (over if back else None))  # noqa: E731
    told = lambda *rows: rule.what_no_slip_explains(rows, wait, end)  # noqa: E731
    late, never = ["a load came back later than A5.41's days"], ["a load of more than a case never came back"]
    assert told(line(PACK), line(PACK - 1), line(big, due), line(big // 2, due)) == []
    assert told(line(big + 1, due)) == ["a line is over by more than either slip sends"]
    assert told(line(big)) == told(line(PACK + 1)) == never
    assert told(line(big, due + timedelta(days=1))) == late
    assert told(line(big, due, came=big + 1)) == ["more came back than went over"] and told(line(big, due, came=big - 1)) == []
    shop = so.returns_on(left, door, wait[so.SHOP])
    assert shop != due and told(line(big, shop, 1)) == [] and told(line(big, shop + timedelta(days=1), 1)) == late
    assert told(line(big, None, 0, end - timedelta(days=3), end)) == told(line(big, None, 0, end, None)) == [], "the window ended first"


def _fill_check(channel, lines, rows=1, explains=True) -> bool:
    """Does assert_fill_rate_in_band's own SQL, on sqlite, fail a partner with these lines? A line is (ordered, sent, back) and, for a day of its
    own, (left, door). Days are counts here; the check's arithmetic is the same. `explains=False` leaves out what the slips explain."""
    import re
    import sqlite3
    left, end = 0, 1000
    day_back = "max(x.delivery_date, x.ship_date + 3) + 7 + (x.delivery_date - x.ship_date)"
    text = (ROOT / "cinderhaven" / "tests" / "assert_fill_rate_in_band.sql").read_text(encoding="utf-8")
    text = re.sub(r"\{\{ (?:ref|source)\((?:'raw', )?'(\w+)'\) \}\}", r"\1", text).replace("::numeric", " * 1.0")
    text = re.sub(r"\{% set .*?%\}\n", "", text).replace("{{ day_back }}", day_back).replace("{{ window_end }}", str(end))
    assert "{" not in text
    if not explains:
        text = text.replace(" - units_explained)", ")")
    db = sqlite3.connect(":memory:")
    db.create_function("least", 2, min)
    for c in ("retailer", "distributor"):
        db.executescript(f"""CREATE TABLE stg_{c}_orders (order_id, {c}_id, total_units);
            CREATE TABLE stg_{c}_shipments (shipment_id, order_id, units_shipped, ship_date, delivery_date);
            CREATE TABLE stg_{c}_shipment_lines (shipment_id, sku, units_shipped); CREATE TABLE stg_{c}_order_lines (order_id, sku, units_current);""")
    db.executescript("""CREATE TABLE wholesale_returns (retailer_shipment_id, distributor_shipment_id, sku, units_returned);
        CREATE TABLE stg_product_master (sku, case_pack_qty);""")
    for i, (ordered, sent, back, *days) in enumerate(lines):          # an order a line, so that each has its days
        at, door = days or (left, left + 3)
        db.execute("INSERT INTO stg_product_master VALUES (?, ?)", (str(i), PACK))
        db.execute(f"INSERT INTO stg_{channel}_orders VALUES ('o{i}', 'P', {ordered})")
        db.execute(f"INSERT INTO stg_{channel}_shipments VALUES ('s{i}', 'o{i}', {sent}, ?, ?)", (at, door))
        db.execute(f"INSERT INTO stg_{channel}_order_lines VALUES ('o{i}', '{i}', {ordered})")
        db.execute(f"INSERT INTO stg_{channel}_shipment_lines VALUES ('s{i}', '{i}', {sent})")
        if back:
            db.executemany(f"INSERT INTO wholesale_returns ({channel}_shipment_id, sku, units_returned) VALUES ('s{i}', '{i}', ?)", [(back // rows,)] * rows)
    return bool(db.execute(text).fetchall())


@pytest.mark.parametrize("channel", ["retailer", "distributor"])
def test_the_fill_check_reads_what_a_partner_kept_and_still_stops_what_it_was_written_for(channel):
    """100% on what was kept and no slip explains, 85% on what was filled."""
    failing = lambda *lines, **how: _fill_check(channel, lines, **how)  # noqa: E731
    assert not failing((100, 90, 0), (100, 1200, 1100)), "a load that went back"
    assert failing((100, 90, 0), (100, 1200, 0)), "a load that never went back"
    assert failing((100, 90, 0), (100, 1200, 1000)), "more kept than ordered"
    assert failing((100, 60, 0), (100, 1200, 1100)), "a fill under 85%"
    assert not failing((100, 90, 0), (100, 1200, 1100), rows=2), "two return rows on one line"
    assert failing((100, 60, 0), (100, 1200, 1100), rows=2), "two return rows count a line's filled units twice"


@pytest.mark.parametrize("channel", ["retailer", "distributor"])
def test_the_fill_check_lets_a_partner_short_nowhere_keep_the_case_a_slip_sent_and_no_more(channel):
    """Ruling 20261227-1100. The first two failed before it."""
    n, full = 10 * PACK, (10 * PACK, 10 * PACK, 0)
    failing = lambda *lines, **how: _fill_check(channel, lines, **how)  # noqa: E731
    case, late = (n, n + PACK, 0), (n, n * PACK, 0, 990, 993)            # back on day 1003: found on 993, seven days, three days' transit
    for line in (case, late, (n, n * PACK, 0, 995, None)):
        assert not failing(full, line) and failing(full, line, explains=False), line
    assert not failing(full, case, case), "a case on each of two lines"
    assert failing(full, (n, n + PACK + 1, 0)) and failing(full, (n, n + 2 * PACK, 0)), "two cases on one line"
    assert failing(full, (n, n * PACK, 0, 987, 990)), "due back on the window's last day, and not back"
    assert not failing(full, (n, n * PACK, 0, 988, 991)), "due the day after it"
    assert failing((n, 6 * PACK, 0), case), "a fill under 85%"


def test_the_fill_check_and_the_slip_test_explain_the_same_lines_by_the_same_days():
    """One rule, two readers: on a partner short nowhere, with nothing back, the check stops where what_no_slip_explains speaks."""
    import yaml
    b, given = realism_bundle.load(), yaml.safe_load((ROOT / "cinderhaven" / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
    assert given["over_ship_days"] == {"found": so.A610_LAG_DAYS["uom_keying"], "wait": so.wait_days(b)} and set(so.wait_days(b)) == {so.SHOP, so.PARTNER}
    assert given["window_end"] == so.WINDOW_END.isoformat()
    text = (ROOT / "cinderhaven" / "tests" / "assert_fill_rate_in_band.sql").read_text(encoding="utf-8")
    assert """"greatest(x.delivery_date, x.ship_date + " ~ days.found ~ ") + " ~ days.wait.partner ~ " + (x.delivery_date - x.ship_date)\"""" in text
    n, end, seen = 10 * PACK, so.WINDOW_END, set()
    for over in (1, PACK - 1, PACK, PACK + 1, n * PACK - n):
        for before in range(0, 30):
            for transit in (1, 3, 6, None):
                left = end - timedelta(days=before)
                door = transit and left + timedelta(days=transit)
                said = rule.what_no_slip_explains([(SKU, 0, n, over, left, door, None, None)], so.wait_days(b), end)
                stops = _fill_check("retailer", [(n, n + over, 0, 1000 - before, transit and 1000 - before + transit)])
                assert stops == bool(said), (over, before, transit)
                seen.add(stops)
    assert seen == {True, False}


def _bundle_of(b):
    return lambda *_a: b


def test_a_run_with_the_switch_on_settles_the_loads_and_prints_the_expectation_only(monkeypatch):
    """seed_plant_calendar.settled, the whole step, on one size and made-up rates; the log is the same whatever is drawn."""
    orders = [("KeHE", _order(w - timedelta(days=4), 2496)) for w in WEEKS]
    monkeypatch.setattr(cal.seed_case_pack, "CASE_PACK_ON", False)       # settled on the stores' scans, and there are none here
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(so, "lines_over", lambda _y: 20.0)
    monkeypatch.setattr(realism_bundle, "load", _bundle_of(_bundle()))
    monkeypatch.setattr(cal, "placed", lambda _conn: (orders, [], []))
    monkeypatch.setattr(cal, "read", lambda _conn, some=None: (cal.standing(*some, []), set(WEEKS), []))
    logs = []
    for seed in (so.OVER_SHIP_SEED, so.OVER_SHIP_SEED + 5000):
        for module, name in ((ps, "_CALENDAR"), (ps, "_STANDING"), (so, "_SETTLED")):
            monkeypatch.setattr(module, name, None)
        monkeypatch.setattr(so, "OVER_SHIP_SEED", seed)
        logs.append([])
        cal.settled(None, logs[-1].append)
        loads, walk = so._SETTLED
        assert loads and walk.sent and set(walk.sent) <= {(x.order, x.sku) for x in loads}
    assert logs[0] == logs[1] and "never what was drawn" in logs[0][0]
