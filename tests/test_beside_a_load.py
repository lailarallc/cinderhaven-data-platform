"""What else happens on an order beside an over-shipped load (ruling 20261226-2350): revisions, short dates, label charges, payments, disaster 1's week and
online orders that moved. test_over_ship.py has the load itself.

Every load here is made up, by hand or on every tenth line, so nothing below says anything of a built world. No database. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests"), str(ROOT / "tests" / "acceptance")]
import po_world  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_case_pack as k  # noqa: E402
import seed_config as c  # noqa: E402
import seed_costing as sc  # noqa: E402
import seed_lot_errors as lots  # noqa: E402
import seed_over_ship as so  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
import seed_plant_stockouts as ps  # noqa: E402
import test_case_pack_world as disaster  # noqa: E402
import test_remittance_residual as payments  # noqa: E402
from test_over_ship import SKU, WEEKS, _load, _sales, _walk, often  # noqa: E402

CHANNELS = ("retailer", "distributor")
WEEK = timedelta(days=7)


@pytest.fixture(scope="module")
def loaded():
    """po_world with every tenth line a case over and every tenth its own case pack over; what the short-dated step was handed, and what it gave."""
    held, updates, asked = {}, [], []
    with pytest.MonkeyPatch.context() as mp:
        for name in ("_WALKED", "_WRONG", "_FROM", "_CHARGED"):
            mp.setattr(lots, name, getattr(lots, name))
        mp.setattr(po_world, "settle", lambda m: held.update(sales=po_world.settle_loaded(m, chance=often)))
        real = sa.short_dated

        def short_dated(loads, filled, b):
            asked.append((loads, filled, real(loads, filled, b)))
            return asked[-1][-1]
        mp.setattr(sa, "short_dated", short_dated)
        world = po_world.build(mp, updates)
        done = {r[-1]: tuple(payments.Fraction(str(x)) for x in r[:-1]) for sql, rows in updates if "_remittances " in sql for r in rows}
        yield SimpleNamespace(world=world, done=done, asked=asked, sales=held["sales"], loads=so._SETTLED[0], walk=so._SETTLED[1], costing=costings(held["sales"]))


def costings(sales):
    """Costing's own walk of these orders: its lots, and what each line was filled from, in the order it left."""
    kept = {s: [x for x in v if x["channel"] not in ps.WHOLESALE or not ps.out(s, x["sold_on"])] for s, v in sales.items()}
    weeks = sc.week_ends(set(WEEKS), max(x["sold_on"] for v in kept.values() for x in v))
    p = {x["sku"]: x for x in so.ALL_PRODUCTS}
    got = sc.simulate({s: {"product_line": p[s]["product_line"]} for s in kept}, {}, kept, {s: {w for w in weeks if ps.out(s, w)} for s in kept}, [],
                      {s: cal.A529_MIN_RUN_UNITS[p[s]["mode"]] for s in kept}, weeks=weeks, over=so.walk())
    return got[1], got[4]


def shipped(world):
    """[(channel, shipment, order, size, ordered on the shipment, sent)]."""
    return [(ch, x["shipment_id"], order[x["shipment_id"]], x["sku"], int(x["units_ordered"]), int(x["units_shipped"])) for ch in CHANNELS
            for order in [{s["shipment_id"]: s["order_id"] for s in world[f"raw.{ch}_shipments"]}] for x in world[f"raw.{ch}_shipment_lines"]]


# ---------------------------------------------------------------- 4: a line the partner or Cinderhaven changed first
def test_a_revised_line_ships_over_on_its_current_quantity_and_is_billed_for_that(loaded):
    lines = {(x["order_id"], x["sku"]): (int(x["units_originally_requested"]), int(x["units_current"])) for ch in CHANNELS for x in loaded.world[f"raw.{ch}_order_lines"]}
    wanted, seen = {(x.order, x.sku): x for x in loaded.loads}, Counter()
    for _ch, _s, order, sku, ordered, sent in shipped(loaded.world):
        first, current = lines[order, sku]
        took = loaded.walk.sent.get((order, sku), 0)
        if first == current or not took:
            continue
        load, pack = wanted[order, sku], so.PRODUCT[sku]["case_pack_qty"]
        assert load.wanted == (pack if load.kind == so.ONE_CASE else current * (pack - 1)), "the slip is not on the current quantity"
        assert ordered == current and 0 < took <= load.wanted and sent == current + took - loaded.walk.short.get((order, sku), 0)
        assert so.invoiced(sent, ordered) == current, "the invoice is not the current quantity"
        seen["raised" if current > first else "reduced"] += 1
    assert seen["raised"] and seen["reduced"], "the case is not exercised"


# ---------------------------------------------------------------- 5: short dates and labels on lines filled around a load
def test_a_short_date_is_judged_on_the_lots_the_line_was_filled_from_one_that_came_back_included(loaded):
    made, issues = loaded.costing
    dates = {code: (made_on, expires) for code, _sku, _rid, made_on, expires, _n in made}
    from_, newest, back = defaultdict(Counter), {}, set()
    for lot, sku, x, n in issues:
        if x["channel"] in ps.WHOLESALE:
            from_[x["order_id"], sku][dates[lot]] += n
            if dates[lot] < newest.get(sku, dates[lot]):
                back.add((x["order_id"], sku))       # an older lot after a newer one: only goods a load brought back do that
        newest[sku] = max(newest.get(sku, dates[lot]), dates[lot])
    judged, found = set(), 0
    for loads, filled, claims in loaded.asked:
        want = {}
        for load in loads:
            left = []
            for sku, _ in load.sent() if load.chargeable() else ():
                told = Counter()
                for made_on, expires, n in filled.get((load.order_id, sku), ()):
                    told[made_on, expires] += n
                assert told == from_[load.order_id, sku], "the lots read are not the lots costing filled the line from"
                judged.add((load.order_id, sku))
                left += [((expires - load.arrived).days / (expires - made_on).days, sku) for made_on, expires in told]
            if under := [x for x in left if x[0] < sa.least_life(load.account)]:
                want[load.order_id] = min(under)[1]
        assert {x.load.order_id: x.sku for x in claims} == want and len(claims) == len(want)
        found += len(want)
    assert found, "no order arrived short-dated: the case is not exercised"
    assert back & judged, "no line was filled from a lot that came back: the case is not exercised"


def test_a_line_that_shipped_over_draws_one_label_charge_at_most(loaded):
    over = {(ch, s, sku) for ch, s, _o, sku, ordered, sent in shipped(loaded.world) if sent > ordered}
    charged = Counter((ch, x["shipment_id"], x["sku"]) for ch in CHANNELS for x in loaded.world[f"raw.{ch}_chargebacks"] if x["reason"] == "label_fine")
    assert over & set(charged), "the case is not exercised"
    assert set(charged.values()) == {1}


# ---------------------------------------------------------------- 6: the fee in a payment
def test_the_fee_is_taken_once_and_the_payment_still_adds_up(loaded):
    on = loaded.world, loaded.done
    fees = {x["deduction_id"] for x in loaded.world["truth.deduction_errors"] if x["error_type"] == sa.SLIP}
    rows = [x for ch in CHANNELS for x in loaded.world[f"raw.{ch}_deductions"] if x["deduction_type"] == "overage"]
    assert fees and fees <= {x["deduction_id"] for x in rows} and len({x["deduction_id"] for x in rows}) == len(rows)
    over = Counter((s, sku) for _ch, s, _o, sku, ordered, sent in shipped(loaded.world) if sent > ordered)
    named = Counter((x["shipment_id"], x["sku"]) for x in loaded.world["truth.deduction_errors"] if x["error_type"] == sa.SLIP)
    assert set(named) <= set(over) and set(named.values()) == {1}, "a fee is on a line that did not ship over, or on one twice"
    paid = [x for x in rows if x["deduction_id"] in fees and x["remittance_id"]]
    assert paid and {x["remittance_id"] for x in paid} <= set(loaded.done), "no payment took a fee: the case is not exercised"
    payments.test_a_payment_loses_its_lines_its_fines_and_its_trade_and_nothing_else(on)
    payments.test_every_payment_holds_the_rows_rules_and_the_total_is_in_the_band(on)
    payments.test_truth_adds_up_to_the_lump_and_has_the_untyped_lines_whole(on)
    named_in = {r["remittance_id"] for r in loaded.world[f"truth.{payments.rr.TRUTH_TABLE}"] if r["deduction_type"] == "overage"}
    assert named_in & {x["remittance_id"] for x in paid}, "no lump holds a fee: the case is not exercised"


# ---------------------------------------------------------------- 2: disaster 1's week
@pytest.mark.parametrize("kind", (so.ONE_CASE, so.OWN_PACK))
def test_disaster_1s_week_stands_beside_a_load_on_its_size_or_the_run_comes_back(kind):
    """The week before the moved one, a load of the size leaves. The script's week, units and cut lines stand, or the run says it comes back."""
    mine, waited, fill = [], [], so.Walk.fill
    before = disaster.S.plant_week - WEEK

    def pick(lines):
        x = max((x for x in lines if x.sku == disaster.SKU and ps.week_ending(x.left) == before), key=lambda x: (x.units, x.order))
        x.chance.update({so.ONE_CASE: float(kind == so.ONE_CASE), so.OWN_PACK: float(kind == so.OWN_PACK)})
        mine.extend(so.draw([x], disaster.r.realism_bundle.load()))
        return list(mine)

    def watched(self, sku, sales, held, opens):
        out = fill(self, sku, sales, held, opens)
        waited.extend(x for x in self._waiting.get(sku, ()) if x["channel"] == k.SERVED)
        return out
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(so.Walk, "fill", watched)
        try:
            world = disaster.build(mp, pick)
        except k.ComesBack:
            return
        assert so._SETTLED[1].sent.get((mine[0].order, disaster.SKU)), "the load did not leave: the case is not exercised"
        assert not waited, "a line of Walmart's served first waits on the plant's shelf, and its shipment says it left on its day"
        for stands in (disaster.test_the_moved_week_is_the_plants_and_the_old_one_is_not, disaster.test_walmart_is_served_and_the_two_chains_are_cut_and_then_short,
                       disaster.test_one_line_carries_the_wrong_cost_and_it_is_the_centers, disaster.test_costing_will_read_the_orders_the_calendar_was_settled_on):
            stands(world)


def _the_week(*sales):
    return [dict(sold_on=WEEKS[4] - timedelta(days=d), channel=ch, units=n, order_id=oid) for d, ch, n, oid in sales]


@pytest.mark.parametrize("channel", (ps.SERVED, "retailer"))        # as the calendar's walk reads the line, and as costing's does
def test_a_line_served_first_is_never_cut_and_waits_after_every_online_order(channel, monkeypatch):
    monkeypatch.setattr(ps, "_SERVED", frozenset({("RO-W", SKU)} if channel == "retailer" else ()))
    week = _the_week((4, channel, 10, "RO-W"), (4, "retailer", 10, "RO-K"), (3, "dtc", 6, "A"), (2, "amazon", 6, "B"))
    for held, left, unserved in ((22, [10, 6, 6], False), (13, [10, 3], False), (10, [10], False), (9, [9], True)):
        over = so.Walk([_load(3, 5)])
        over.left(over.loads[SKU][0], 5)
        assert [x["units"] for x in over.fill(SKU, week, held, WEEKS[4] - timedelta(days=6))] == left
        assert over.short == {("RO-K", SKU): 10} and over.unserved == ({("RO-W", SKU)} if unserved else set())
        assert over.owed(SKU) == 22 - held


def test_a_walk_says_how_many_units_online_orders_wait_for_at_each_week_end():
    over = so.Walk([_load(3, 5)])
    over.left(over.loads[SKU][0], 5)
    over.fill(SKU, _the_week((3, "dtc", 6, "A"), (2, "amazon", 6, "B")), 9, WEEKS[4] - timedelta(days=6))
    assert over.owing == {(SKU, WEEKS[4]): 3}
    over.fill(SKU, [], 9, WEEKS[5] - timedelta(days=6))
    assert over.owing == {(SKU, WEEKS[4]): 3} and not over.owed(SKU)


def _served_week():
    """(a load, the first order it leaves short): the order the tests below serve first."""
    held = {s[0]: s[2] for s in _walk([])[1][3]}
    at = max(range(20, 60), key=lambda i: held[WEEKS[i]])
    load = _load(at, 10 ** 6, weeks_out=12)
    order = min(o for o, _ in _walk([load])[0].short)
    return load, order


def test_the_calendars_walk_and_costings_agree_in_the_week_a_line_is_served_first(monkeypatch):
    (load, order), plain = _served_week(), _sales()
    monkeypatch.setattr(ps, "_SERVED", frozenset())
    calendar, _ = _walk([load], [dict(x, channel=ps.SERVED) if x["order_id"] == order else x for x in plain])
    unruled, _ = _walk([load], plain)
    monkeypatch.setattr(ps, "_SERVED", frozenset({(order, SKU)}))
    costing, _ = _walk([load], plain)
    assert [getattr(calendar, x) for x in ("sent", "kept", "short", "emptied", "unserved", "owing")] == \
        [getattr(costing, x) for x in ("sent", "kept", "short", "emptied", "unserved", "owing")]
    assert (order, SKU) in unruled.short and (order, SKU) not in calendar.short, "the case is not exercised"


def test_a_world_where_a_line_served_first_would_wait_comes_back(monkeypatch):
    load, order = _served_week()
    sales = {SKU: _sales()}
    walked = {SKU: [dict(x, channel=ps.SERVED) if x["order_id"] == order else x for x in sales[SKU]]}
    for module, name in ((ps, "_CALENDAR"), (ps, "_STANDING"), (ps, "_SERVED"), (so, "_SETTLED")):
        monkeypatch.setattr(module, name, getattr(module, name))
    monkeypatch.setattr(ps, "_SERVED", frozenset())
    monkeypatch.setattr(cal.resolve, "__defaults__", (lambda _s, _w: False, *cal.resolve.__defaults__[1:]))
    monkeypatch.setattr(k, "move_the_week", lambda verdicts, *_a: (verdicts, sales, walked, frozenset({(order, SKU)})))
    with pytest.raises(k.ComesBack) as stopped:
        cal.settle(sales, set(WEEKS), [], [load])
    assert stopped.value.why == "short"


# ---------------------------------------------------------------- 3: online orders that moved, on the real resolve
def test_a_load_alone_adds_nothing_to_the_weeks_an_online_move_decides_otherwise(monkeypatch):
    """The three calendars settle() works out carry the same loads: one that empties the shelf before a week that is honoured. No load found in this
    made-up world changes which week is honoured, so this shows the loads reach all three calendars, and not that a load that did change one adds nothing."""
    placed = {SKU: _sales(1200, online=1300)}
    drawn = {SKU: [dict(x, sold_on=x["sold_on"] - timedelta(days=1)) if x["channel"] == "dtc" and i % 20 == 1 else x for i, x in enumerate(placed[SKU])]}
    assert drawn != placed
    p, kept = so.PRODUCT[SKU], []
    line, least = {SKU: p["product_line"]}, {SKU: cal.A529_MIN_RUN_UNITS[p["mode"]]}
    weeks = sc.week_ends(set(WEEKS), max(x["sold_on"] for x in placed[SKU]))
    real, others = cal.resolve, cal.resolve.__defaults__[1:]

    def at(week):
        return lambda s, w: s == SKU and w == week
    for i in range(20, 100):
        for back in (1, 2, 3):
            load = _load(i - back, 10 ** 6, weeks_out=12)
            if not cal.honoured(real(placed, weeks, [], line, least, at(WEEKS[i]), [load]))[SKU]:
                continue
            over = so.Walk([load])
            cal.shelf(SKU, line[SKU], {}, {WEEKS[i]}, weeks, [], least[SKU], over=over, orders=placed[SKU])
            if over.emptied:
                kept.append((WEEKS[i], load))
        if kept:
            break
    assert kept, "no load empties the shelf before a week that is honoured: the case is not exercised"
    week, load = kept[0]
    monkeypatch.setattr(real, "__defaults__", (at(week), *others))
    seen = []

    def resolve(sales, *args, **kwargs):
        seen.append(tuple(kwargs["loads"]))
        return real(sales, *args, **kwargs)
    monkeypatch.setattr(cal, "resolve", resolve)
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(c, "RUN_SEED", 0)                  # the world that stops when one week is decided otherwise
    for module, name in ((ps, "_CALENDAR"), (ps, "_STANDING"), (ps, "_SERVED"), (so, "_SETTLED")):
        monkeypatch.setattr(module, name, getattr(module, name))
    monkeypatch.setattr(cal.seed_lot_errors, "settle", lambda *_a: None)      # one size alone here, and no order of it is read
    cal.settle(placed, set(WEEKS), [], [load], drawn=drawn, ordinary=drawn)
    assert seen == [(load,)] * 3


def test_the_spike_centres_are_drawn_on_worlds_that_ship_over(monkeypatch):
    """Gap 1's choice: the expectation's worlds take the build's own step, at the rows' own rates."""
    import spike_expectation as e
    seen = []
    monkeypatch.setattr(po_world, "build", lambda _mp: seen.append(po_world.settle))
    with pytest.raises(ValueError, match="zip"):          # nothing was built, so there is no bucket 3 to draw again
        e._replay()
    assert seen == [po_world.settle_loaded]

