"""generation/seed_case_pack.py on made-up rows: disaster 1's prices, stores, order, cuts, deduction, match, own site, ledger entry and switch. No database."""
from __future__ import annotations

import copy
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from random import Random

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import realism_bundle  # noqa: E402
import seed_case_pack as k  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_over_ship  # noqa: E402
import seed_own_site as site  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
import seed_plant_stockouts as plant  # noqa: E402
import seed_po_revisions as po  # noqa: E402
import shelf_plan  # noqa: E402

B = realism_bundle.load()
SPENT = (2600, 2607, 2613, 2619)         # run seeds already used up; a script has no world behind it
S, SKU, OTHER = k.SCRIPTED, "CHP-SC-006-S", "CHP-SC-005-S"
WEEKS_2024 = [d for d in (date(2024, 1, 6) + timedelta(weeks=i) for i in range(52))]
ARRIVES = date(2024, 9, 4)


def fresh():
    shelf_plan.chain_shelf.cache_clear()
    shelf_plan.velocity.cache_clear()


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(k, "CASE_PACK_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.setattr(c, "RUN_SEED", SPENT[0])
    for name, value in (("_SETTLED", None), ("_READY", False), ("_CUTS", None), ("_DEDUCTION", None), ("_LINES", {}), ("_TOOK", {})):
        monkeypatch.setattr(k, name, value)
    fresh()
    yield
    fresh()


@pytest.fixture(params=SPENT)
def seeded(request, monkeypatch):
    monkeypatch.setattr(c, "RUN_SEED", request.param)
    fresh()


def settle(step=1, sku=SKU, day=date(2024, 8, 7), ship_to=0):
    k.settle_on(k.Settled(sku, step, (day, ship_to), ARRIVES, ("S1", "S2"), ("S1",)))


# ---------------------------------------------------------------- the switch
def test_it_ships_on_and_off_moves_nothing(monkeypatch):
    from importlib import util
    spec = util.spec_from_file_location("case_pack_as_shipped", k.__file__)
    shipped = util.module_from_spec(spec)
    sys.modules[spec.name] = shipped
    spec.loader.exec_module(shipped)
    assert shipped.CASE_PACK_ON is True
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    settle()                                                             # even a settled world is not read
    plan, events, orders = [("RET-KROGER", object())], [("x",)], {"orders": [], "cancellations": []}
    assert k.settled() is None and k.surge(k.WALMART) is None and k.surge_order([], []) is None and k.cut(plan) == 0
    assert k.match_event(events) == events and k.own_site(orders) is orders and k.named(None) == []
    v, sales = {SKU: {S.plant_week: None}}, {SKU: []}
    assert k.move_the_week(v, sales, {}, None) == (v, sales, sales, frozenset())
    assert k.po_prices([1.0], [("RO-1", SKU)], None) == [1.0]


def test_the_world_with_no_errors_has_none_of_it(monkeypatch):
    settle()
    assert k.surge(k.WALMART)
    monkeypatch.setattr(inj, "injecting", lambda: False)
    assert k.surge(k.WALMART) is None and k.settled() is None


def test_a_world_it_came_back_from_has_none_of_it_and_says_so(monkeypatch):
    import pickle
    import harness
    assert (k.OFF, k.GUARD) == (harness.DISASTER_1_OFF, harness.DISASTER_1) and k.first_line() is None
    monkeypatch.setenv(k.OFF, "cancels")
    assert not k.active() and k.settled() is None and k.own_site(plan := {"orders": []}) is plan and k.match_event([]) == []
    assert "run seed 2600 came back: fewer subscriptions" in k.first_line().replace("Run", "run") and "rehearsal" in k.first_line()
    assert k.record()["legs"] == {"why": "cancels", "disaster 1": False, "Kroger": False, "Sprouts": False, "cuts": False, "Amazon": False, "a center passed over by the script's rule": False}
    monkeypatch.setattr(c, "RUN_SEED", 0)
    with pytest.raises(RuntimeError, match="never built with the disaster off"):
        k.active()
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    assert k.first_line() is None and k.record() is None and not k.active()
    monkeypatch.setattr(c, "RUN_SEED", SPENT[0])
    e = pickle.loads(pickle.dumps(k.ComesBack("jars")))                  # the online stores run in a process of their own
    assert e.why == "jars" and str(e) == str(k.ComesBack("jars"))
    assert not any(ch.isdigit() for why in k.WHY.values() for ch in why.replace("disaster 1", ""))


def test_a_reader_before_the_step_stops_the_run():
    with pytest.raises(RuntimeError, match="not settled"):
        k.settled()


# ---------------------------------------------------------------- the script, the prices
def test_the_script_is_the_answers_and_the_rulings():
    assert (S.surge_days, S.online, S.surge, S.order_times, S.dry, S.site_share, S.most_jars, S.resellers, S.match, S.cancels) == (4, .08, 40, 4, 60, .3, 2000, 2, 5.49, 12)
    assert (S.cancel_from, S.cancel_to, S.leave_early_to) == (date(2024, 8, 12), date(2024, 8, 18), date(2024, 12, 31))
    assert (S.keyed, S.found, S.ordered_from) == (date(2024, 8, 5), date(2024, 8, 8), date(2024, 8, 6))
    assert (S.site_from, S.site_to, S.plant_week) == (date(2024, 8, 12), date(2024, 9, 1), date(2024, 8, 17)) and S.plant_week.isoweekday() == 6
    assert (S.deducted, S.filed) == (date(2024, 9, 9), date(2024, 10, 7)) and (S.filed - S.deducted).days < 60
    assert S.match_from == date(2024, 9, 22) and S.match_from.isoweekday() == 7
    assert all(d.year == 2024 for d in vars(S).values() if isinstance(d, date))


def test_the_wrong_prices_are_a_twelfth_of_that_years():
    assert k.KEYED_PACK == 144
    assert abs(k.wrong_shelf(SKU) - c.shelf_price("Walmart", SKU, 1) / 12) <= .005
    assert abs(k.wrong_cost(SKU) - c.wholesale_price(k.WALMART, SKU, S.keyed) / 12) <= .005


def test_the_resellers_price_is_under_every_grocery_shelf(monkeypatch):
    assert k.under_the_shelf(SKU, 1)
    real = k.shelf_price
    monkeypatch.setattr(k, "shelf_price", lambda b, s, t: 5.29 if b == "Sprouts" else real(b, s, t))
    assert not k.under_the_shelf(SKU, 1) and k.under_the_shelf(SKU, 2)    # step 2 has no Sprouts
    monkeypatch.setattr(k, "shelf_price", lambda b, s, t: 5.49 if b == "Walmart" else real(b, s, t))
    assert not any(k.under_the_shelf(SKU, step) for step in range(5))     # Walmart lists it in every step


def test_the_legs_follow_the_items_own_step(seeded):
    step, sku = k.item()
    on_list = {ch: sku in k.on_all_through(shelf_plan.chain_shelf(ch)) for ch in k.CHAINS}
    assert on_list["Walmart"] and k.legs(step) == {k.KROGER: on_list["Kroger"], k.SPROUTS: on_list["Sprouts"]}


def test_the_build_stops_if_the_hold_holds_the_disasters_size(seeded, monkeypatch):
    held = {p["sku"] for p in c.ALL_PRODUCTS if p["mode"] != "in"}
    assert held
    k.check_not_held(held)                                               # a co-packed size is never the disaster's
    monkeypatch.setattr(k, "item", lambda: (1, SKU))
    with pytest.raises(RuntimeError) as stop:
        k.check_not_held(held | {SKU})
    assert SKU not in str(stop.value)
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    k.check_not_held(held | {SKU})


# ---------------------------------------------------------------- the stores
def world(units=6):
    stores = [("S", "TX", f"S{i:03d}") for i in range(200)]
    rng = Random(5)
    return stores, {(s, w): (n := rng.randint(0, units), n * 700) for *_, s in stores for w in WEEKS_2024}


def test_the_centers_are_equal_runs_and_every_store_has_one():
    got = k.runs([("W", "CA", "9"), ("N", "OH", "3"), ("N", "OH", "2"), ("N", "MI", "8"), ("S", "TX", "1")], 2)
    assert got == [["8", "2"], ["3", "1", "9"]]


def _scans(arrives=ARRIVES):
    stores, rows = world()
    center = k.runs(stores, 2)[0]
    dry = k.dry_stores(center)
    return rows, center, dry, k.scans(rows, center, dry, arrives, 700, 58)[0]


def scan_faults(rows, center, dry, changed, arrives=ARRIVES):
    now = {**rows, **changed}
    first, back = k.SURGE_WEEK, plant.week_ending(arrives)
    out = []
    if len(dry) != 60 or not set(dry) <= set(center):
        out.append("not sixty of the center's stores")
    if any(now[s, w][0] for s in dry for w in WEEKS_2024 if first < w < back):
        out.append("a sale from an empty shelf")
    elsewhere = {(now[at][0] > rows[at][0]) - (now[at][0] < rows[at][0]) for at in rows if at[0] not in center or (at[1] != first and at[0] not in dry)}
    if {1, -1} <= elsewhere:                                                    # what the two add is taken there, or what they lack is put there
        out.append("units both added and taken elsewhere")
    if sum(n for n, _ in now.values()) != sum(n for n, _ in rows.values()):
        out.append("the chain's year of units moved")
    if any(n < 0 or d < 0 or (n == 0) != (d == 0) for n, d in now.values()):
        out.append("dollars without units")
    return out


def test_the_surge_the_empty_shelves_and_the_year(seeded):
    rows, center, dry, changed = _scans()
    assert scan_faults(rows, center, dry, changed) == []
    grew = sum(changed[s, k.SURGE_WEEK][0] - rows[s, k.SURGE_WEEK][0] for s in center)
    ordinary = sum(n for (s, _), (n, _) in rows.items() if s in center) / len(WEEKS_2024)
    assert abs(grew / (ordinary * 39 * .08 * 4 / 7) - 1) < .15
    paid = sum(changed[s, k.SURGE_WEEK][1] - rows[s, k.SURGE_WEEK][1] for s in center)
    assert paid < grew * 58                                             # each at the wrong price, the ordinary online units among them


SCAN_FAULTS = {
    "a sale from an empty shelf": lambda rows, center, dry, ch: ch.update({(dry[0], date(2024, 8, 24)): (1, 700)}),
    "added and taken elsewhere": lambda rows, center, dry, ch: ch.update({(s, k.SURGE_WEEK): (n, n * 700) for s, n in (("S198", 99), ("S199", 0))}),
    "the chain's year of units moved": lambda rows, center, dry, ch: ch.pop(next(at for at in ch if at[0] not in center)),
    "not sixty": lambda rows, center, dry, ch: dry.pop(),
}


@pytest.mark.parametrize("name", SCAN_FAULTS)
def test_each_scan_rule_finds_its_fault(name):
    got = _scans()
    SCAN_FAULTS[name](*got)
    assert any(name in x for x in scan_faults(*got))


def test_the_week_the_order_arrives_sells_on_the_days_left():
    assert [k.days_back(date(2024, 9, 7), d) for d in (date(2024, 9, 1), date(2024, 9, 4), date(2024, 9, 7), date(2024, 9, 9))] == [7, 4, 1, 0]


def test_a_store_of_another_center_cannot_be_dry_and_too_few_stores_come_back():
    stores, rows = world()
    first, second = k.runs(stores, 2)
    with pytest.raises(ValueError, match="another center"):
        k.scans(rows, first, [second[0]], ARRIVES, 700, 58)
    with pytest.raises(k.ComesBack, match="run seed 2600 comes back: fewer of the center's stores"):
        k.dry_stores(first[:59])


# ---------------------------------------------------------------- which center, and when its order arrives
def an_order(day, ship_to, arrives, sku=SKU, cancelled=False):
    ln = po.Line(sku, 480, 480)
    ln.current = 480
    o = po.Order(day, ship_to, [ln], arrives=arrives, asked=day + timedelta(days=7))
    o.cancel = po.Row(day, "retailer", "cancel_order", "x") if cancelled else None
    return o


def test_the_first_center_whose_order_stands_and_the_arrival_the_plan_gives_back():
    stores, rows = world()
    seen = []

    def life(now, ordered):
        seen.append(ordered)
        late = 0 if ordered is None else 2                              # the surge in the plan moves its arrival, once
        return [an_order(date(2024, 8, 5), 1, ARRIVES), an_order(date(2024, 8, 6), 0, ARRIVES, OTHER), an_order(date(2024, 8, 6), 1, ARRIVES, cancelled=True),
                an_order(date(2024, 8, 8), 0, ARRIVES + timedelta(days=late))]
    found, changed = k.choose(SKU, 1, life, stores, 2, rows)
    center = k.runs(stores, 2)[0]
    assert found.order == (date(2024, 8, 8), 0) and found.arrives == ARRIVES + timedelta(days=2) and len(seen) == 3
    assert scan_faults(rows, center, list(found.dry), changed, found.arrives) == [] and list(found.surged) == center
    assert found.passed == ((date(2024, 8, 6), 1, k.CANCELLED),)                   # an order without the size is no center passed over


def test_a_center_whose_order_the_surge_cancels_is_passed_over_and_said():
    stores, rows = world()

    def life(now, ordered):
        return [an_order(date(2024, 8, 6), 1, ARRIVES, cancelled=ordered == ((date(2024, 8, 6), 1), SKU)), an_order(date(2024, 8, 8), 0, ARRIVES)]
    found, _ = k.choose(SKU, 1, life, stores, 2, rows)
    assert found.order == (date(2024, 8, 8), 0) and found.passed == ((date(2024, 8, 6), 1, k.BY_THE_SURGE),)
    k.settle_on(found)
    assert k.record()["legs"]["a center passed over by the script's rule"] is True
    assert k.record()["kept"] == {"center": ["2024-08-08", 0], "passed": [["2024-08-06", 1, k.BY_THE_SURGE]]}


def test_an_order_that_never_settles_or_never_comes_is_said():
    stores, rows = world()
    days = iter(range(100))
    with pytest.raises(k.ComesBack, match="never settles"):
        k.choose(SKU, 1, lambda *_: [an_order(date(2024, 8, 8), 0, ARRIVES + timedelta(days=next(days)))], stores, 2, rows)
    with pytest.raises(k.ComesBack, match="no center"):
        k.choose(SKU, 1, lambda *_: [an_order(date(2024, 8, 8), 0, ARRIVES, cancelled=True)], stores, 2, rows)
    with pytest.raises(k.ComesBack, match="before a store"):
        k.choose(SKU, 1, lambda *_: [an_order(date(2024, 8, 8), 0, date(2024, 8, 10))], stores, 2, rows)


# ---------------------------------------------------------------- the order, on the retailers' own planner
def test_the_surge_line_is_four_times_and_the_year_holds_to_the_cent():
    import seed_ladder as lv
    import seed_orders
    skus = [p for p in c.ALL_SKUS if p["available_from"] < date(2023, 6, 1)][:12]
    units = {p["sku"]: {w: 900 - 20 * j for w in seed_orders.week_ends() if p["available_from"] < w} for j, p in enumerate(skus)}
    sales = seed_orders.Sales(k.WALMART, units, {p["sku"]: p["available_from"] for p in skus}, {})

    def plan(surge=None):
        return seed_orders.plan_account(c.init_rng(3), k.WALMART, sales, lambda s, d: c.wholesale_price(k.WALMART, s, d), surge=surge)
    before = plan()
    first = next(p for p in before if p.day >= S.ordered_from and any(s == skus[0]["sku"] for s, _ in p.lines))
    at, sku = (first.day, first.ship_to), skus[0]["sku"]
    after = plan((at, sku))
    line = lambda pos: dict(next(p for p in pos if (p.day, p.ship_to) == at).lines)[sku]  # noqa: E731
    assert [(p.day, p.ship_to) for p in after] == [(p.day, p.ship_to) for p in before]        # no order is added
    pack = seed_orders.PRODUCT[sku]["case_pack_qty"]
    assert line(after) % (4 * pack) == 0 and 3.5 < line(after) / line(before) < 4.5
    worth = Counter()
    for p in after:
        worth[p.day.year] += sum(u * lv.cents(c.wholesale_price(k.WALMART, s, p.day)) for s, u in p.lines)
    targets = seed_orders.account_targets(k.WALMART, B)
    assert all(worth[y] == targets[y] for y in worth)


def test_the_wrong_cost_is_on_the_centers_line_alone():
    settle()
    plan = [("RET-KROGER", an_order(date(2024, 8, 7), 0, ARRIVES)), (k.WALMART, an_order(date(2024, 8, 7), 0, ARRIVES)), (k.WALMART, an_order(date(2024, 8, 7), 1, ARRIVES))]
    at = k.surge_order(plan, [("RO-1",), ("RO-2",), ("RO-3",)])
    assert at == ("RO-2", SKU)
    with pytest.raises(RuntimeError, match="as the stores' weeks were settled"):
        k.surge_order([(k.WALMART, an_order(date(2024, 8, 7), 0, ARRIVES + timedelta(days=1)))], [("RO-2",)])
    lines = [("RO-1", SKU, 1), ("RO-2", OTHER, 1), ("RO-2", SKU, 1), ("RO-3", SKU, 1)]
    assert k.po_prices([4.8] * 4, lines, at) == [4.8, 4.8, k.wrong_cost(SKU), 4.8]


# ---------------------------------------------------------------- the plant's week and the cuts
def sale(day, order_id, channel="retailer", units=100):
    return dict(sold_on=day, channel=channel, units=units, order_id=order_id)


WHO = {"RO-1": k.WALMART, "RO-2": k.KROGER, "RO-3": k.SPROUTS, "RO-4": "RET-REGIONAL"}


def moved(kept=(date(2024, 3, 2), date(2024, 11, 2), date(2025, 8, 16)), refuse=lambda _sales: False):
    settle()
    day = date(2024, 8, 14)
    sales = {SKU: [sale(day, i) for i in WHO] + [sale(day, "RO-9", "distributor"), sale(date(2024, 8, 20), "RO-2")], OTHER: [sale(day, "RO-2")]}
    asked = {}

    def again(sku, mine, drawn):
        asked.update(sales=mine, on=[w for w in (*kept, S.plant_week) if drawn(sku, w)])
        return {w: None if w != S.plant_week or not refuse(mine) else cal.STOCK for w in {*kept, S.plant_week} - {date(2024, 11, 2)}}
    verdicts = {SKU: dict.fromkeys(kept), OTHER: {}}
    return verdicts, sales, asked, k.move_the_week(verdicts, sales, WHO, again)


def test_the_nearest_week_of_the_year_moves_and_the_count_holds(monkeypatch):
    monkeypatch.setattr(plant, "drawn", lambda s, w: True)
    before, sales, asked, (after, standing, walked, served) = moved()
    assert len(after[SKU]) == len(before[SKU]) and S.plant_week in after[SKU] and date(2024, 11, 2) not in after[SKU]
    assert date(2024, 11, 2) not in asked["on"] and S.plant_week in asked["on"]
    assert served == {("RO-1", SKU)}
    left = {x["order_id"]: x["units"] for x in standing[SKU][:5]}                             # the week's Kroger and Sprouts lines stand at what the cut leaves
    assert left == {"RO-1": 100, "RO-2": k.cut_to("RO-2", 100), "RO-3": k.cut_to("RO-3", 100), "RO-4": 100, "RO-9": 100} and 0 < left["RO-2"] < 100
    assert standing[SKU][5] == sales[SKU][5] and [x["units"] for x in walked[SKU]] == [x["units"] for x in standing[SKU]]           # the next week's does not move
    assert [x["channel"] for x in walked[SKU]][:2] == [k.SERVED, "retailer"] and standing[OTHER] == sales[OTHER]


@pytest.mark.parametrize("plant_of_it", [dict(refuse=lambda _sales: True), dict(kept=(date(2023, 3, 4), date(2025, 8, 16)))])
def test_a_week_the_plant_refuses_or_a_year_with_none_cuts_nothing(plant_of_it, monkeypatch, capsys):
    monkeypatch.setattr(plant, "drawn", lambda s, w: True)
    before, sales, _, after = moved(**plant_of_it)
    assert after == (before, sales, sales, frozenset()) and k._CUTS is None and "no lines are cut" in capsys.readouterr().out
    assert k.cut([(k.KROGER, an_order(date(2024, 8, 14), 0, ARRIVES))]) == 0


def test_a_week_the_plant_takes_and_then_cannot_short_comes_back(monkeypatch):
    monkeypatch.setattr(plant, "drawn", lambda s, w: True)
    with pytest.raises(k.ComesBack, match="cannot short what is left"):
        moved(refuse=lambda mine: any(x["channel"] == k.SERVED for x in mine))
    assert k._CUTS is None


def test_a_cut_is_an_ordinary_one_in_whole_cases(seeded):
    low, _, high = B.constant("group10_floors", "CUT_DEPTH")
    shares = [(4800 - k.cut_to(f"RO-{i:06d}", 4800)) / 4800 for i in range(400)]
    assert all(low <= x <= high for x in shares) and .3 < sorted(shares)[200] < .4                # A5.04's 35% for Cinderhaven's own
    for planned in (12, 24, 36, 60, 480, 481):
        left = k.cut_to("RO-000001", planned)
        assert left > 0 and (planned - left) % 12 == 0 and planned - left <= high * planned and (left < planned or planned == 12)
    assert k.cut_to("RO-000001", 480) == k.cut_to("RO-000001", 480)


def test_the_cuts_are_the_two_chains_lines_of_the_moved_week():
    settle()
    k._CUTS = S.plant_week
    plan = [(a, an_order(day, 0, ARRIVES)) for a in (k.WALMART, k.KROGER, k.SPROUTS, "RET-REGIONAL") for day in (date(2024, 8, 10), date(2024, 8, 11), date(2024, 8, 17), date(2024, 8, 18))]
    plan.append((k.KROGER, an_order(date(2024, 8, 14), 0, ARRIVES, cancelled=True)))
    assert k.cut(plan) == 4
    cut = [(a, o.day) for a, o in plan if 0 < o.lines[0].current < 480]
    assert cut == [(a, d) for a in (k.KROGER, k.SPROUTS) for d in (date(2024, 8, 11), date(2024, 8, 17))]
    o = plan[5][1]
    row = o.rows[-1]
    left = k.cut_to("RO-000006", 480)
    assert (row.who, row.kind, row.reason, row.before, row.after, row.number) == (po.CINDERHAVEN, "cut", "allocation_shortage", 480, left, 1)
    assert o.lines[0].revisions == 1 and o.lines[0].planned == o.lines[0].current == left
    assert k._LINES == dict.fromkeys(("RO-000006", "RO-000007", "RO-000010", "RO-000011"), 1)
    assert set(k.took()) == {(o, k.settled().sku) for o in k._LINES} and all(u > 0 and u % k.PACK == 0 for u in k.took().values())


def test_a_line_served_first_is_not_out(monkeypatch):
    for name in ("_CALENDAR", "_STANDING", "_SERVED"):
        monkeypatch.setattr(plant, name, getattr(plant, name))
    plant.settle({SKU: {S.plant_week}}, {}, frozenset({("RO-1", SKU)}))
    day = date(2024, 8, 14)
    assert not plant.out(SKU, day, "RO-1") and plant.out(SKU, day, "RO-2") and plant.out(SKU, day)


# ---------------------------------------------------------------- the deduction
def took(account, amount, day, i=0):
    return (None, account, f"RO-{i}", None, "shortage", "22", amount, day, "2024-12-01", False)


def pools(n=360):
    structural = [took(k.WALMART, 700.25 + i, f"2024-{i % 12 + 1:02d}-12", i) for i in range(n)] + [took(k.WALMART, 900.0, "2023-09-12"), took(k.WALMART, 900.0, "2025-01-02"), took(k.KROGER, 900.0, "2024-09-02")]
    return structural, [took(k.WALMART, 55.5, f"2024-{i % 12 + 1:02d}-28", i) for i in range(36)]


def total(rows, account=k.WALMART, at="2024"):
    return round(sum(d[6] for d in rows if d[1] == account and d[7].startswith(at)), 2)


def test_the_deduction_is_the_received_units_on_the_one_line():
    full = c.wholesale_price(k.WALMART, SKU, S.keyed)
    assert k.shortfall(SKU, full, 1000) == round((full - k.wrong_cost(SKU)) * 1000, 2)
    assert k.shortfall(SKU, full, 0) == 0


def test_the_year_deducts_what_it_did_and_no_month_is_emptied(seeded):
    before = pools()
    after, _ = k.net(before, 20_000.17)
    assert round(total(sum(before, [])) - total(sum(after, [])), 2) == 20_000.17
    outside = lambda ls: [d for rows in ls for d in rows if (d[1], d[7][:4]) != (k.WALMART, "2024")]  # noqa: E731
    left = [total(sum(after, []), at=f"2024-{m:02d}") / total(sum(before, []), at=f"2024-{m:02d}") for m in range(1, 13)]
    assert min(left) > .6 and sum(x < 1 for x in left) > 6
    gone, cut = [d for rows in before for d in rows if d not in sum(after, [])], [d for rows in after for d in rows if d not in sum(before, [])]
    assert len(cut) <= 1 and 20 < len(gone) < 80                                 # whole rows, and the last cut to the cent
    assert outside(after) == outside(before) and all(d[6] > 0 for rows in after for d in rows)
    assert before == pools()                                                     # the lists handed in are left alone


def test_the_rows_taken_say_what_would_put_them_back():
    before = pools()
    after, taken = k.net(before, 20_000.17)
    number = {id(d): f"RD-{n}" for n, d in enumerate(sum(after, []))}
    kept, gone = {number[id(d)]: d for d in sum(after, [])}, k.displaced(taken, number)
    assert sum(round(100 * r[4]) for r in gone) == 2_000_017 and {r[0] for r in gone} == set(k.POOLS)
    cut = [r for r in gone if r[5]]
    assert len(cut) <= 1 and all(r[4] > 0 for r in gone)
    now = Counter((d[2], d[4], d[7], round(100 * d[6])) for i, d in kept.items() if i not in {r[5] for r in cut})
    now += Counter((order, kind, day, round(100 * (v + (kept[i][6] if i else 0)))) for _, order, kind, day, v, i in gone)
    assert now == Counter((d[2], d[4], d[7], round(100 * d[6])) for d in sum(before, []))


def test_any_order_of_the_same_rows_gives_the_same_total_way():
    """Ruling 20261225-2345: a switch that moves a row to another order deals again which rows give way, never how much."""
    before, taken = pools(), []
    renamed = [[(d[0], d[1], f"{d[2]}-moved", *d[3:]) if n % 3 == 0 else d for n, d in enumerate(rows)] for rows in before]
    for lists in (before, [rows[::-1] for rows in before], renamed):
        after, gone = k.net(lists, 20_000.17)
        assert round(total(sum(lists, [])) - total(sum(after, [])), 2) == 20_000.17 and sum(x[2] for x in gone) == 2_000_017
        taken.append({x[1][2:8] for x in gone})
    assert taken[0] == taken[1] != taken[2]


def test_a_year_too_small_stops_the_build_and_is_never_capped():
    all_of_it = total(sum(pools(), []))
    assert total(sum(k.net(pools(), all_of_it)[0], [])) == 0
    with pytest.raises(k.ComesBack, match="its year's pool"):
        k.net(pools(), all_of_it + .01)


def test_the_dispute_is_filed_on_its_day_and_no_other_moves():
    settle()
    k.took_as("RD-000007")
    mine, other = (dict(id=i, ready=date(2024, 9, 30), amount=5.0) for i in ("RD-000007", "RD-000008"))
    assert k.filed_on_its_day(mine) == dict(mine, ready=date(2024, 10, 7)) and k.filed_on_its_day(other) is other


# ---------------------------------------------------------------- Sprouts' match
def sprouts(monkeypatch, step=1):
    monkeypatch.setattr(k, "item", lambda: (step, SKU))


def test_the_match_is_one_tpr_at_the_resellers_price(monkeypatch, seeded):
    sprouts(monkeypatch)
    shelf = c.shelf_price("Sprouts", SKU, 1)
    ordinary = [(SKU, k.SPROUTS, date(2024, 10, 1), date(2024, 10, 14), .2, "TPR", "billback"), (SKU, k.KROGER, date(2024, 9, 25), date(2024, 10, 8), .2, "TPR", "billback"),
                (OTHER, k.SPROUTS, date(2024, 9, 25), date(2024, 10, 8), .2, "TPR", "billback"), (SKU, k.SPROUTS, date(2024, 11, 24), date(2024, 12, 7), .2, "TPR", "billback")]
    got = k.match_event(ordinary)
    new = got[-1]
    assert new[:3] == (SKU, k.SPROUTS, date(2024, 9, 22)) and new[5:] == ("TPR", "billback")           # never off-invoice
    assert round(shelf * (1 - new[4]), 2) == 5.49 and new[3].isoweekday() == 6 and 14 <= (new[3] - new[2]).days + 1 <= 28
    assert ordinary[1:] == got[:-1] if new[3] >= date(2024, 10, 1) else ordinary == got[:-1]


def test_no_match_where_sprouts_does_not_list_it_and_none_beside_the_promo_lift(monkeypatch):
    sprouts(monkeypatch, step=2)
    assert k.match_event([]) == []
    sprouts(monkeypatch)
    import seed_promo_response
    monkeypatch.setattr(seed_promo_response, "RESPONSE_ON", True)
    with pytest.raises(k.ComesBack, match="lift is on"):
        k.match_event([])


# ---------------------------------------------------------------- the own site
def order(i, at, **changes):
    lines = [(SKU, 2, 999)] if i % 2 else [(OTHER, 1, 999)]
    return {**dict(order_id=f"SO-{i:07d}", number=i, at=at, email=f"{i:012x}@mail.example", state="OH", subtotal=999 * lines[0][1], discount=0, first=False,
                   subscription=None, lines=lines), **changes}


def site_plan(n=600):
    rng = Random(3)
    ats = sorted(datetime(2024, 7, 1, 12) + timedelta(minutes=rng.randrange(60 * 24 * 183)) for _ in range(n))
    return [order(i, at, subscription="SUB-1" if i % 11 == 0 else None, first=i % 5 == 0) for i, at in enumerate(ats, site.FIRST_NUMBER)]


def site_faults(before, after, most=2000):
    key = lambda o: (o["email"], o["subtotal"], tuple(o["lines"]))  # noqa: E731
    was, out = {key(o): o["at"] for o in before}, []
    held = [o for o in before if S.site_from <= o["at"].date() <= S.site_to and any(s == SKU for s, *_ in o["lines"])]
    gone = [o for o in after if was.get(key(o)) != o["at"]]
    if len(gone) != round(.3 * len(held)):
        out.append("not 30% of the size's orders")
    if any(not S.site_from <= was[key(o)].date() <= S.site_to or all(s != SKU for s, *_ in o["lines"]) or o["subscription"] for o in gone if key(o) in was):
        out.append("an order that is not the size's, or a subscription's")
    if any(not S.site_to < o["at"].date() <= date(2024, 12, 31) for o in gone):
        out.append("landed outside the rest of the year")
    if Counter(map(key, before)) != Counter(map(key, after)):
        out.append("an order added or lost")
    if [o["order_id"] for o in after] != [o["order_id"] for o in before] or [o["at"] for o in after] != sorted(o["at"] for o in after):
        out.append("numbers out of order")
    return out


def test_thirty_percent_of_the_sizes_orders_land_later_and_the_year_holds(seeded):
    assert site_faults(site_plan(), k.move_orders(site_plan(), SKU)) == []


SITE_FAULTS = {
    "not 30%": lambda a: a[-1].update(at=a[-1]["at"] + timedelta(minutes=1)),
    "landed outside": lambda a: next(o for o in a if o["at"].date() > S.site_to).update(at=datetime(2025, 1, 2)),
    "added or lost": lambda a: a.pop(),
    "out of order": lambda a: a.reverse(),
}


@pytest.mark.parametrize("name", SITE_FAULTS)
def test_each_site_rule_finds_its_fault(name):
    after = k.move_orders(site_plan(), SKU)
    SITE_FAULTS[name](after)
    assert any(name in x for x in site_faults(site_plan(), after))


def test_the_sites_limits_come_back(monkeypatch):
    lost = sum(q for o in k.lost_orders(site_plan(), SKU) for s, q, _ in o["lines"] if s == SKU)
    at = lambda n: k.replace(S, most_jars=n)  # noqa: E731
    k.move_orders(site_plan(), SKU, at(lost))
    with pytest.raises(k.ComesBack, match="lose more jars"):
        k.move_orders(site_plan(), SKU, at(lost - 1))
    with pytest.raises(k.ComesBack, match="too few one-time"):
        k.move_orders([dict(o, subscription="SUB-1") for o in site_plan()], SKU)


def cancels(n=30):
    subs = [(f"SUB-{i:06d}", "x", SKU if i % 3 else OTHER, 30, f"2024-0{1 + i % 5}-{1 + i % 28:02d}", "cancelled") for i in range(n)]
    rows = [(f"SCN-{i:06d}", s[0], str(date(2024, 7, 20) + timedelta(days=i)), site.REASONS[i % 2]) for i, s in enumerate(subs, 1)]
    return rows, subs


def test_twelve_of_the_years_cancellations_move_into_the_week(seeded):
    rows, subs = cancels()
    _, after, gone = k.leave(rows, subs, [], SKU)
    assert gone == []
    in_week = [r for r in after if S.cancel_from <= date.fromisoformat(r[2]) <= S.cancel_to]
    was = {r[1]: r for r in rows}
    changed = [r for r in after if was[r[1]][2:] != r[2:]]
    assert len(after) == len(rows) and {r[1] for r in after} == set(was) and [r[0] for r in after] == [f"SCN-{i:06d}" for i in range(1, len(rows) + 1)]
    size = {s[0]: s[2] for s in subs}
    assert sum(size[r[1]] == SKU and r[3] == site.REASONS[1] for r in in_week) >= 12 and len(changed) <= 12 and all(size[r[1]] == SKU for r in changed)


def test_no_cancellation_crosses_a_box_and_eleven_come_back():
    rows, subs = cancels()
    can = k.movable(rows, subs, [], SKU)
    assert can == sorted(can) and all(S.cancel_from <= low <= high <= S.cancel_to for *_, low, high in can)
    sub = can[0][1]
    boxed = k.movable(rows, subs, [order(1, datetime(2024, 8, 18, 9), subscription=sub)], SKU)
    assert sub not in [x[1] for x in boxed]
    with pytest.raises(k.ComesBack, match="can be cancelled in the week"):
        k.leave(rows, subs, [], SKU, k.replace(S, cancels=len(can) + 1))


def subscribers(leavers=20, movable=2):
    """(cancellations, subscriptions, their boxes). `movable` can move and cross no box; `leavers` leave on days from 1 September on, a box on the 5th or the 15th
    of each month until then. One was begun in the week, one is another size's, one leaves in 2025, and one still runs."""
    subs, rows, boxes = [], [], []

    def add(size, began, box, on, months):
        sub = f"SUB-{len(subs):06d}"
        subs.append((sub, f"{len(subs):012x}@mail.example", size, 30, began, "cancelled" if on else "active"))
        if on:
            rows.append((on, sub, site.REASONS[len(subs) % 2]))
        for month in months:
            boxes.append(dict(at=datetime(2024, month, box, 9, len(subs)), subscription=sub, email=subs[-1][1], subtotal=2700 + len(boxes)))
    for i in range(leavers):
        month = 9 + i % 4
        add(SKU, f"2024-0{1 + i % 6}-{(5, 15)[i % 2]:02d}", (5, 15)[i % 2], str(date(2024, month, 1 + i % 4)), range(1 + i % 6, month))
    for i in range(movable):
        add(SKU, "2024-03-20", 20, f"2024-08-{8 + i:02d}", range(3, 8))
    add(SKU, "2024-08-13", 13, "2024-09-20", [8, 9])
    add(OTHER, "2024-02-05", 5, "2024-09-02", range(2, 9))
    add(SKU, "2024-02-05", 5, "2025-01-03", range(2, 13))
    add(SKU, "2024-02-05", 5, None, range(2, 13))
    rows = [(f"SCN-{i:06d}", sub, on, why) for i, (on, sub, why) in enumerate(sorted(rows), 1)]
    ones = [{x: v for x, v in order(i, datetime(2024, 1 + i % 12, 3, 8, i)).items() if x not in ("order_id", "number")} for i in range(24)]
    made = sorted([*ones, *({**order(0, o["at"]), **o} for o in boxes)], key=lambda o: o["at"])
    return rows, subs, [{**o, "order_id": f"SO-{n:07d}", "number": n} for n, o in enumerate(made, site.FIRST_NUMBER)]


def leave_faults(rows, subs, before, orders, after, gone) -> set[str]:
    """What the owner asked for and the ruling's conditions 1 to 3, read off the rows alone."""
    out, was = set(), {r[1]: r for r in rows}
    now = {r[1]: r for r in after}
    began, size = {s[0]: date.fromisoformat(s[4]) for s in subs}, {s[0]: s[2] for s in subs}
    day = lambda r: date.fromisoformat(r[2])  # noqa: E731
    changed = [s for s in was if now.get(s, was[s])[2:] != was[s][2:]]
    if set(now) != set(was) or len(after) != len(rows):
        out.add("a cancellation added or lost")
    if len([s for s in now if size[s] == SKU and S.cancel_from <= day(now[s]) <= S.cancel_to]) != 12:
        out.add("not twelve in the week")
    if any(size[s] != SKU or began[s] >= S.cancel_from or day(was[s]).year != 2024 or now[s][3] != site.REASONS[1] for s in changed):
        out.add("someone the ruling does not take")
    late = sorted((day(was[s]), s) for s in was if size[s] == SKU and began[s] < S.cancel_from and S.cancel_to < day(was[s]) <= date(2024, 12, 31))
    took = [s for _, s in late if s in changed]
    if took != [s for _, s in late][:len(took)]:
        out.add("not the nearest first")
    key = lambda o: (o["at"], o["email"], o["subtotal"])  # noqa: E731
    due = Counter(key(o) for o in before if o["subscription"] in now and o["at"].date() > day(now[o["subscription"]]))
    if due != Counter(map(key, gone)):
        out.add("the boxes named are not the ones that stop")
    if Counter(map(key, before)) - Counter(map(key, orders)) != due or Counter(map(key, orders)) - Counter(map(key, before)):
        out.add("the plan is not short of exactly those")
    if any(o["at"].date() == day(now[o["subscription"]]) for o in orders if o["subscription"] in changed):
        out.add("left on a box day")
    if [o["number"] for o in orders] != list(range(site.FIRST_NUMBER, site.FIRST_NUMBER + len(orders))) or [o["order_id"] for o in orders] != [f"SO-{o['number']:07d}" for o in orders]:
        out.add("a gap in the numbers")
    if [r[0] for r in after] != [f"SCN-{i:06d}" for i in range(1, len(after) + 1)] or [r[2] for r in after] != sorted(r[2] for r in after):
        out.add("cancellations not numbered by day")
    return out


def left(**kw):
    rows, subs, before = subscribers(**kw)
    return (rows, subs, copy.deepcopy(before), *k.leave(rows, subs, before, SKU))


def test_the_subscribers_who_would_have_left_later_leave_that_week_and_their_boxes_stop(seeded):
    got = left()
    assert leave_faults(*got) == set() and got[5]
    assert k.boxes_agree(got[2], got[3], got[4], got[5])
    assert not {s for _i, s, on, _w in got[4] if S.cancel_from <= date.fromisoformat(on) <= S.cancel_to} & {f"SUB-{i:06d}" for i in range(22, 26)}
    assert any(S.cancel_from <= o["at"].date() <= S.cancel_to for c_ in (2600, 2601, 2602, 2603, 2604) for o in with_seed(c_)[5]), "no box inside the week ever stops"


def with_seed(seed):
    was, c.RUN_SEED = c.RUN_SEED, seed
    try:
        return left()
    finally:
        c.RUN_SEED = was


def test_the_ones_who_can_move_come_first_and_no_box_of_theirs_stops():
    rows, subs, before, orders, after, gone = left(movable=14)
    assert gone == [] and len(orders) == len(before) and leave_faults(rows, subs, before, orders, after, gone) == set()
    nearest = [sub for _away, sub, *_ in k.movable(rows, subs, before, SKU)][:12]
    assert {s for s in nearest} == {r[1] for r in after if S.cancel_from <= date.fromisoformat(r[2]) <= S.cancel_to and r[1] in nearest}


@pytest.mark.parametrize("said, harm", [
    ("the plan is not short of exactly those", lambda g: g[3].append(dict(g[5][0], number=0))),
    ("the plan is not short of exactly those", lambda g: g[3].pop(3)),
    ("the boxes named are not the ones that stop", lambda g: g[5].pop()),
    ("a gap in the numbers", lambda g: g[3][5].update(number=g[3][5]["number"] + 1)),
    ("not twelve in the week", lambda g: g[4].__setitem__(slice(None), [(i, s, "2024-08-19" if on[:7] == "2024-08" and on > "2024-08-11" else on, w) for i, s, on, w in g[4]])),
    ("a cancellation added or lost", lambda g: g[4].pop()),
    ("cancellations not numbered by day", lambda g: g[4].reverse())])
def test_each_fault_in_who_leaves_is_found(said, harm):
    got = left()
    harm(got)
    assert said in leave_faults(*got)


def test_an_order_or_a_choice_the_ruling_does_not_give_is_found(monkeypatch):
    real = k.early
    monkeypatch.setattr(k, "early", lambda *a: real(*a)[::-1])
    assert "not the nearest first" in leave_faults(*left())
    monkeypatch.setattr(k, "early", lambda *a: ["SUB-000022", *real(*a)])                  # begun in the week
    assert "someone the ruling does not take" in leave_faults(*left())


def test_too_few_to_leave_comes_back():
    left(leavers=10)
    with pytest.raises(k.ComesBack, match="can be cancelled in the week"):
        left(leavers=9)


def test_the_builds_own_count_is_pass_or_fail_and_a_wrong_one_stops_it(monkeypatch, capsys):
    monkeypatch.setattr(k, "item", lambda: (1, SKU))
    monkeypatch.setattr(k, "move_orders", lambda orders, _sku, amazon: orders)
    monkeypatch.setattr(k, "lost_on_amazon", lambda *_a: [])
    plan = lambda: dict(zip(("cancellations", "subscriptions", "orders"), subscribers()))  # noqa: E731
    before = plan()
    after = k.own_site(plan())
    assert capsys.readouterr().out == "  disaster 1's own count of the boxes never sent: pass\n"
    assert len(after["orders"]) < len(before["orders"]) and after["subscriptions"] == before["subscriptions"]
    assert {tuple(o) for o in after["orders"]} == {tuple(o) for o in before["orders"]}, "a column an ordinary order does not have"
    real = k.leave
    for harm in (lambda o, r, g: (o, r, g[1:]), lambda o, r, g: (o[1:], r, g), lambda o, r, g: ([*o, g[0]], r, g), lambda o, r, g: ([*o, g[0]], r, g[1:])):
        monkeypatch.setattr(k, "leave", lambda *a, harm=harm: harm(*real(*a)))
        with pytest.raises(RuntimeError, match="own count of the boxes never sent: fail$"):
            k.own_site(plan())
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    assert k.own_site(same := plan()) is same and same == before


# ---------------------------------------------------------------- the ledger's entry
def entry(**changes):
    given = dict(deduction=("RD-1", 27000.0), dispute=("RDISP-1", 1000.0), moved=[("SO-1", 7.1), ("SO-2", 3.55)], promo=("PR-1", 210.0),
                 cuts=[("raw.po_revisions", {"order_id": "RO-2", "sku": SKU, "revision_number": 1}, 240.0), ("raw.retailer_shipment_lines", {"shipment_id": "RS-2", "sku": SKU}, 400.0)], silent=[("raw.scan_data", {"sku": SKU, "store_id": "S1", "week_ending": k.SURGE_WEEK})])
    return k.error(SKU, **{**given, **changes})


def test_the_entry_is_one_error_and_its_cost_is_the_sum_of_its_rows():
    n = entry()
    assert n.error.cost == 26860.65 == round(sum(q.amount for q in n.consequences), 2)
    assert (n.error.stream, n.error.occurred, n.error.actor, n.error.magnitude) == ("case_pack_keystroke", S.keyed, "cinderhaven_staff", 12)
    assert n.error.always_found == S.found and k.STREAM in inj.STREAMS and k.STREAM in inj.COSTS_FIRST
    more = entry(boxes=[("SCN-000009", date(2024, 9, 5), 2712, 1.3), ("SCN-000009", date(2024, 10, 5), 2713, 1.3)])
    assert more.error.cost == round(n.error.cost + 2.6, 2) == round(sum(q.amount for q in more.consequences), 2)
    named = [q for q in more.consequences if q.table == "raw.shopify_subscription_cancellations"]
    assert [q.key for q in named] == [{"cancellation_id": "SCN-000009"}] * 2 and [q.amount for q in named] == [1.3, 1.3]
    assert [q.not_in_raw.split(": ")[1] for q in named] == ["2024-09-05, 2712 cents", "2024-10-05, 2713 cents"]
    assert entry(moved=[("SO-1", 7.1)]).error.cost == round(n.error.cost - 3.55, 2)
    assert [q.table for q in n.consequences if q.not_in_raw] == ["raw.shopify_orders"] * 2 + ["raw.po_revisions", "raw.retailer_shipment_lines"]


def test_the_ledger_takes_it_and_its_finder_is_a_retailer(monkeypatch):
    monkeypatch.setattr(inj, "STREAMS", ("mixed", k.STREAM))
    from test_error_injection import many
    n = entry()
    (fate, rows), = k.settle(None, [(n, inj.draw([*many(400, stream="mixed"), n.error])[-1])])
    inj.check_planted(n.error, fate, rows)
    assert (fate.detected, fate.detected_by, fate.resolution, fate.never_detected) == (S.found, "retailer", "corrected_after_consequence", False)
    assert fate.preventable_by == k.CONTROL and fate.recurs_on is None and "retailer" in c.A630_DETECTED_BY


def test_the_margins_are_the_registrys():
    assert .3 < k.site_margin(B, 1) < .4                                  # a one-time order's, before marketing
    for account in (k.KROGER, k.SPROUTS):
        price = c.wholesale_price(account, SKU, S.plant_week)
        assert 0 < k.wholesale_margin(B, account, SKU, S.plant_week) < price * .7


def test_no_message_of_the_script_names_the_item_or_a_value():
    text = Path(k.__file__).read_text(encoding="utf-8")
    raised = [line for line in text.splitlines() if "ComesBack(" in line or "print(" in line]
    assert raised and not any("{sku" in line or "found.sku" in line for line in raised)


def test_the_five_ways_to_count_the_cancellations():
    sys.path.insert(0, str(ROOT / "docs" / "sizing"))
    import keystroke_cancels as sizing
    subs = [(f"SUB-{i}", "x", SKU if i < 30 else OTHER, 30, "2024-03-10", "cancelled") for i in range(40)]
    # by day: 5 on 15 August, 20 on 1 October, 5 in 2025, and 10 of another size on 14 August
    on = ["2024-08-15"] * 5 + ["2024-10-01"] * 20 + ["2025-02-01"] * 5 + ["2024-08-14"] * 10
    rows = [(f"SCN-{i}", sub[0], day, "cancelled by customer") for i, (sub, day) in enumerate(zip(subs, on))]
    boxes = [order(i, datetime(2024, month, 10, 12), subscription=f"SUB-{i}") for i in range(5, 25) for month in (8, 9)]
    got = sizing.counts({"orders": boxes, "subscriptions": subs, "cancellations": rows}, SKU, 10.0)
    assert (got["a"], got["b"], got["c"], got["d"]) == (25, 5, 25, 15)
    assert (got["boxes"], got["margin"]) == (7, 70)                      # seven more are cut short, and each loses its September box
    assert got["on"] == 30 == got["either"]                              # 11 September, the day after October's last box: the first day the twenty can move to
    lines = sizing.said({0: got, 1: None, 2: {}})
    assert "could not be read" in lines[2] and "no item" in lines[3] and "CHP-" not in "".join(lines) and len(lines) == 4


# ---------------------------------------------------------------- docs/sizing/keystroke_site.py: which run seeds' own sites can carry it
def test_the_site_check_names_the_seeds_and_what_each_fails(monkeypatch, capsys):
    sys.path.insert(0, str(ROOT / "docs" / "sizing"))
    import keystroke_site as check
    rows, subs = cancels()
    whole = lambda **changes: {"orders": site_plan(), "cancellations": rows, "subscriptions": subs, **changes}  # noqa: E731
    assert check.failed(whole(), SKU) == []
    assert check.failed(whole(cancellations=rows[:5]), SKU) == ["cancels"]
    assert check.failed(whole(orders=[dict(o, subscription="SUB-1") for o in site_plan()]), SKU) == ["orders"]
    assert check.failed(whole(), SKU, lambda: [("AZ-1", 1), ("AZ-2", 1999)]) == ["jars"]              # Amazon's count with the site's

    def back(why):
        raise k.ComesBack(why)
    assert check.failed(whole(), SKU, lambda: back("landing")) == ["landing"]
    with monkeypatch.context() as m:
        m.setattr(k, "printed_periods", lambda: {(date(2024, 7, 1), date(2024, 8, 31))})
        assert check.failed(whole(), SKU) == ["printed"]
    assert set(check.ASKS) <= set(k.WHY)
    monkeypatch.setattr(k, "SCRIPTED", k.replace(S, most_jars=1))
    monkeypatch.setattr(k.move_orders, "__defaults__", (k.SCRIPTED, 0))
    assert check.failed(whole(), SKU) == ["jars"]
    stores = [dict(store_id=f"S{i:03d}", retailer_id=k.WALMART, region="S", state="TX" if i < 100 else "OH") for i in range(200)]
    listed = [(SKU, s["store_id"], date(2023, 1, 1), None) for s in stores]
    from seed_void_patterns import never_stocked
    void = {store for _, store in never_stocked(listed, {s["store_id"]: (s["retailer_id"], s["region"], s["state"]) for s in stores})}
    ohio = {s["store_id"] for s in stores if s["state"] == "OH"}
    served = [len(set(run) - void) for run in k.runs([(s["region"], s["state"], s["store_id"]) for s in stores], 2)]
    assert check.fewest(SKU, stores, listed, 2) == min(served) and 0 < min(served) <= 100
    late = [(a, b_, date(2024, 8, 20) if b_ in sorted(ohio)[:60] else c_, d) for a, b_, c_, d in listed] + [(OTHER, s["store_id"], date(2023, 1, 1), None) for s in stores]
    assert check.fewest(SKU, stores, late, 2) <= 40                       # open, and without the size
    monkeypatch.setattr(check, "read", {0: ([], ["disaster", "amazon"]), 1: (["cancels"], ["disaster"]), 2: None}.get)
    assert (check.main(["0"]), check.main(["0-2"])) == (0, 1)
    out = capsys.readouterr().out
    assert "worlds with the disaster: 0, 1\n" in out and "worlds with its Amazon leg: 0\n" in out
    assert "cancelled in the week: 1\n" in out and "could not be read: 2\n" in out and "CHP-" not in out
