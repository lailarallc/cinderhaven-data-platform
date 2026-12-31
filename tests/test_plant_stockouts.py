"""U10: the plant's stockout weeks (generation/seed_plant_stockouts.py), the fill they cause and the production that empties the
shelf in them. Fast tier, no database: the draw, seed_plant_calendar's one calendar, seed_costing.simulate on made-up sales, and
the two wholesale seeders end to end on tests/po_world.py's made-up sales."""
from __future__ import annotations

import random
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import seed_plant_calendar as cal
import seed_over_ship
import seed_plant_stockouts as ps
import realism_bundle
import seed_costing as sc

ROOT = Path(__file__).resolve().parents[1]
RATE = ps.STOCKOUT_RATE or realism_bundle.load().constant("group10_floors", "STOCKOUT")
WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(156)]


def test_a_week_is_saturday_ending_as_the_scans():
    assert ps.week_ending(date(2023, 1, 1)) == date(2023, 1, 7) == ps.week_ending(date(2023, 1, 7))
    assert ps.week_ending(date(2023, 1, 8)) == date(2023, 1, 14)
    assert all(ps.drawn("X", w) == ps.drawn("X", w - timedelta(days=d)) for w in WEEKS[:20] for d in range(7))


def test_the_drawn_share_by_year_is_the_rates_within_the_draw():
    """5,000 made-up sizes a year: the drawn share sits within four standard errors of the rate."""
    for t, year in enumerate((2023, 2024, 2025)):
        weeks = [w for w in WEEKS if w.year == year]
        n = 5000 * len(weeks)
        got = sum(ps.drawn(f"S{i}", w) for i in range(5000) for w in weeks) / n
        assert abs(got - RATE[t]) < 4 * (RATE[t] * (1 - RATE[t]) / n) ** 0.5, (year, got, RATE[t])


def test_a_weeks_draw_is_its_own():
    """Keyed by size and week: which other sizes or weeks are asked moves nothing (principle 11)."""
    first = [ps.drawn("A", w) for w in WEEKS]
    [ps.drawn("B", w) for w in reversed(WEEKS)]
    assert [ps.drawn("A", w) for w in WEEKS] == first


def _sales(mean, seed=3):
    rng = random.Random(seed)
    return [dict(sold_on=date(2023, 1, 1) + timedelta(days=d), channel="dtc", order_id=str(d), units=rng.randint(1, 2 * mean))
            for d in range(0, 1097)]


def _world(means, min_run, outs):
    products = {s: {"product_line": "Artisan Sauces", "cogs_per_unit": 2.10} for s in means}
    sales = {s: _sales(m) for s, m in means.items()}
    demand = {s: {w: 1 for w in WEEKS} for s in means}
    runs, lots, balances, snaps, issues = sc.simulate(products, demand, sales, outs, [], min_run)
    empty = {(s, d) for d, s, oh, *_ in snaps if oh == 0}
    return runs, snaps, issues, empty, sales


OUTS = {"big": {WEEKS[i] for i in (3, 30, 31, 60, 100, 150)}, "slow": {WEEKS[i] for i in (10, 12, 80, 81, 120)}}


def test_the_shelf_is_empty_at_a_stockout_weeks_end_and_nowhere_else():
    """A size selling far above its minimum run each stretch ends every stockout week at nothing, consecutive weeks too
    when the second week's sales reach the minimum; no other week ends empty."""
    runs, snaps, issues, empty, sales = _world({"big": 900, "slow": 15}, {"big": 2000, "slow": 2000}, OUTS)
    assert {(s, w) for s, w in empty if s == "big"} == {("big", w) for w in OUTS["big"]}
    assert all(w in OUTS["slow"] for s, w in empty if s == "slow"), "the shelf ran empty outside a stockout week"


def test_a_cut_under_the_minimum_run_leaves_stock_in_the_week():
    """A size selling under its minimum between two stockout weeks cannot empty the shelf in the second: the run is raised
    to the minimum (A5.29) and the remainder stays. It is why seed_plant_calendar refuses such a week."""
    runs, snaps, issues, empty, sales = _world({"big": 900, "slow": 15}, {"big": 2000, "slow": 2000}, OUTS)
    missed = [w for w in OUTS["slow"] if ("slow", w) not in empty]
    assert missed, "a slow size emptied every stockout week"
    assert all(r[5] >= 2000 for r in runs)


def test_every_sale_is_still_made_by_its_date():
    runs, snaps, issues, empty, sales = _world({"big": 900, "slow": 15}, {"big": 2000, "slow": 5000}, OUTS)
    made = Counter()
    for _lc, s, x, n in issues:
        made[s, x["order_id"]] += n
    assert made == Counter({(s, x["order_id"]): x["units"] for s, v in sales.items() for x in v})


@pytest.fixture(scope="module")
def world():
    import po_world
    from _pytest.monkeypatch import MonkeyPatch
    mp = MonkeyPatch()
    try:
        yield po_world.build(mp)
    finally:
        mp.undo()


@pytest.mark.parametrize("channel", ("retailer", "distributor", "small_account"))
def test_a_line_ships_none_of_a_size_out_at_the_plant_and_all_of_any_other(world, channel):
    """And a short carries one of the plant's causes, never `carrier` or `data_defect`; a full line carries none. `shipped` says
    what an over-shipped load makes of a line; with none, the line."""
    orders = {o["order_id"]: o for o in world[f"raw.{channel}_orders"]}
    ships = {s["shipment_id"]: s for s in world[f"raw.{channel}_shipments"]}
    current = {(l["order_id"], l["sku"]): int(l["units_current"]) for l in world[f"raw.{channel}_order_lines"]}
    wrong = []
    for l in world[f"raw.{channel}_shipment_lines"]:
        oid = ships[l["shipment_id"]]["order_id"]
        out = ps.out(l["sku"], date.fromisoformat(orders[oid]["po_date"]))
        asked = current[oid, l["sku"]]
        want = 0 if out else seed_over_ship.shipped(oid, l["sku"], asked)
        if int(l["units_shipped"]) != want or (l["shortfall_reason"] in ps.PLANT_CAUSES) != (want < asked):
            wrong.append((oid, l["sku"], out, l["units_shipped"], want))
    assert not wrong, f"{len(wrong)} lines off the plant's weeks: {wrong[:3]}"


@pytest.mark.parametrize("channel", ("retailer", "distributor", "small_account"))
def test_no_shipment_carries_nothing(world, channel):
    """A PO whose every size is out at the plant writes no shipment: nothing left the dock."""
    assert all(int(s["units_shipped"]) > 0 for s in world[f"raw.{channel}_shipments"]), "a shipment of nothing"


def test_a_plant_reason_is_one_draw_by_a5_10s_split():
    [row] = [r["value"] for r in yaml.safe_load((ROOT / "vendor/realism/anchors.yml").read_text(encoding="utf-8")) if r["anchor_id"] == "A5.10"]
    short, made = (int(re.search(rf"{code} (\d+)", row).group(1)) for code in ("allocation_shortage", "production_shortfall"))
    rng, twin = random.Random(5), random.Random(5)
    got = Counter(ps.reason(rng) for _ in range(20000))
    [twin.random() for _ in range(20000)]
    assert rng.random() == twin.random(), "one draw a short"
    assert set(got) == set(ps.PLANT_CAUSES)
    assert abs(got["allocation"] / 20000 - short / (short + made)) < 0.01


def test_a_stretch_selling_at_least_a_minimum_run_ends_its_stockout_week_empty():
    """No run leaves less than a minimum run to make before a stockout week, so a size selling about 300 a week empties
    every stockout week whose stretch sells 2,000 or more, however the reorders fall."""
    outs = {"mid": {WEEKS[i] for i in (12, 30, 41, 70, 95, 130)}}
    runs, snaps, issues, empty, sales = _world({"mid": 43}, {"mid": 2000}, outs)
    assert {w for s, w in empty} >= outs["mid"]
    assert all(r[5] >= 2000 for r in runs)


def test_the_plant_restocks_after_a_stockout_week_even_when_nothing_sells_before_the_next():
    """A run completes in the stockout week whose shelf ends empty, though the size sells nothing up to the next one."""
    quiet = range(WEEKS[20].toordinal() - 6, WEEKS[60].toordinal() + 1)
    sales = {"s": [x for x in _sales(40) if x["sold_on"].toordinal() not in quiet]}
    outs = {"s": {WEEKS[10], WEEKS[19], WEEKS[60]}}
    products = {"s": {"product_line": "Artisan Sauces", "cogs_per_unit": 2.10}}
    runs, lots, balances, snaps, issues = sc.simulate(products, {"s": {w: 1 for w in WEEKS}}, sales, outs, [], {"s": 2000})
    empty = {d for d, s, oh, *_ in snaps if oh == 0}
    done = {r[4] for r in runs}
    assert WEEKS[19] in empty and WEEKS[19] in done
    assert all(w in done for w in empty if w < WEEKS[-1]), "an empty week with no run completing in it"


def test_a_size_is_never_out_at_the_plant_once_it_has_left_the_catalogue():
    from seed_config import DISCONTINUED
    for sku, gone in DISCONTINUED.items():
        after = [gone + timedelta(days=d) for d in range(0, 700, 3)]
        assert not any(ps.drawn(sku, d) for d in after if ps.week_ending(d) >= gone), sku
    assert any(ps.drawn(sku, w) for sku, gone in DISCONTINUED.items() for w in WEEKS if w < gone)


def test_a_run_ordered_before_the_window_nets_what_the_launch_build_leaves():
    """A stockout week in the window's first weeks: the launch build is raised to the minimum and leaves stock, and the run
    ordered for the week after is cut by what is left, so a stretch selling more than a minimum run still ends empty."""
    outs = {"s": {WEEKS[0], WEEKS[15]}}
    runs, snaps, issues, empty, sales = _world({"s": 43}, {"s": 2000}, outs)
    assert ("s", WEEKS[0]) not in empty, "the launch build was not left with stock: the case is not exercised"
    assert ("s", WEEKS[15]) in empty


def test_a_size_is_never_out_at_the_plant_before_its_first_catalogue_week():
    """A chain may order a size ahead of its catalogue date (seed_costing.opens_on); the plant has made none of it yet, so
    its shelf has no week to end empty: those weeks are no size-weeks of the plant's."""
    from seed_config import ALL_PRODUCTS, WINDOW_START
    late = {p["sku"]: p["available_from"] for p in ALL_PRODUCTS if p["available_from"] > WINDOW_START}
    assert late
    for sku, opens in late.items():
        before = [opens - timedelta(days=d) for d in range(1, 400, 3)]
        assert not any(ps.drawn(sku, d) for d in before if ps.week_ending(d) < ps.week_ending(opens)), sku
    assert any(ps.drawn(sku, w) for sku, opens in late.items() for w in WEEKS if w >= ps.week_ending(opens))


# ---------------------------------------------------------------- the one calendar (owner, 2026-12-21: no short unless the shelf is empty)
LINE = "Artisan Sauces"


def _made_up(wholesale: int, online: int) -> list[dict]:
    """A flat week: `wholesale` units on a PO each Tuesday, `online` units each Friday."""
    return [dict(sold_on=w - timedelta(days=back), channel=ch, units=n) for w in WEEKS
            for back, ch, n in ((4, "retailer", wholesale), (1, "dtc", online)) if n]


SALES = {"fast": _made_up(2500, 300), "slow": _made_up(12, 3), "club": _made_up(2500, 0)}
DRAWN = {"fast": {WEEKS[i] for i in (3, 30, 31, 60, 100, 150)}, "slow": {WEEKS[i] for i in (10, 30, 31, 80, 120)},
         "club": {WEEKS[i] for i in (40, 90)}}


def _resolved(asked=None):
    asked = DRAWN if asked is None else asked
    return cal.resolve(SALES, WEEKS, [], dict.fromkeys(SALES, LINE), dict.fromkeys(SALES, 2000), lambda s, w: w in asked[s])


def _shorts_and_shelf(sales: dict, calendar: dict, least: dict, weeks: list):
    """(shorted size-weeks, weeks the shelf ends empty, {size: days a run completes}), as the writers short and costing makes
    with `calendar`."""
    shorted = {(s, ps.week_ending(x["sold_on"])) for s, v in sales.items() for x in v
               if x["channel"] in ps.WHOLESALE and ps.week_ending(x["sold_on"]) in calendar.get(s, ())}
    made = {s: [dict(x, order_id=str(i)) for i, x in enumerate(v) if x["channel"] not in ps.WHOLESALE
                or ps.week_ending(x["sold_on"]) not in calendar.get(s, ())] for s, v in sales.items()}
    runs, _l, _b, snaps, _i = sc.simulate({s: {"product_line": LINE} for s in sales}, {}, made, calendar, [], least, weeks=weeks)
    done = {}
    for r in runs:
        done.setdefault(r[1], []).append(r[4])
    return shorted, {(s, d) for d, s, on_hand, *_ in snaps if not on_hand}, done


def _wrong(sales, calendar, least, weeks):
    """The plant's two acceptance tests, on what the calendar makes."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent / "acceptance"))
    from seed_config import DISCONTINUED
    from test_production_runs import unrefilled, unstocked_misses
    shorted, empty, done = _shorts_and_shelf(sales, calendar, least, weeks)
    sold = {(s, ps.week_ending(x["sold_on"])) for s, v in sales.items() for x in v
            if x["channel"] not in ps.WHOLESALE or ps.week_ending(x["sold_on"]) not in calendar.get(s, ())}
    assert shorted, "nothing is shorted: the case is not exercised"
    return unstocked_misses(shorted, empty), unrefilled(empty, done, weeks[-1], dict(DISCONTINUED), sold, shorted)


def test_every_short_falls_in_a_week_that_ends_empty_with_a_run_completing_in_it():
    assert _wrong(SALES, cal.honoured(_resolved()), dict.fromkeys(SALES, 2000), WEEKS) == ([], [])


def test_honouring_every_drawn_week_shorts_orders_with_stock_on_the_shelf():
    """The planted violation: the draw read as the calendar, as it was before 2026-12-21."""
    stocked, _ = _wrong(SALES, DRAWN, dict.fromkeys(SALES, 2000), WEEKS)
    assert stocked and all(m.startswith("slow ") or m == f"fast {WEEKS[31]}" for m in stocked)


def test_a_slow_size_that_cannot_empty_its_shelf_is_never_out():
    """It sells under a minimum run between its launch build and the window's end, so no drawn week of it is honoured."""
    assert sum(x["units"] for x in SALES["slow"]) > 2000, "it must sell its launch build, or it is not a slow size's case"
    early = {**DRAWN, "slow": {w for w in DRAWN["slow"] if w < WEEKS[100]}}
    assert set(_resolved(early)["slow"].values()) == {cal.STOCK}


def test_a_size_sold_on_wholesale_orders_alone_is_out_and_its_outage_starts_at_its_last_sale():
    """With its week's only orders shorted, its shelf empties at the sale before: the week before is empty too, and the
    run comes at the stockout week's end, late by the outage."""
    assert set(_resolved()["club"].values()) == {None}
    club = {"club": SALES["club"]}
    shorted, empty, done = _shorts_and_shelf(club, cal.honoured(_resolved()), {"club": 2000}, WEEKS)
    outs = {WEEKS[40], WEEKS[90]}
    assert {w for _s, w in shorted} == outs and outs <= set(done["club"])
    assert {w for _s, w in empty} == outs | {WEEKS[39], WEEKS[89]} and not {WEEKS[39], WEEKS[89]} & set(done["club"])


def test_quiet_weeks_between_the_last_sale_and_a_stockout_week_are_that_outages():
    """A size ordered every fourth week: three weeks end empty before the one it is shorted in."""
    sales = {"rare": [x for i, x in enumerate(_made_up(9000, 0)) if i % 4 == 0]}
    got = cal.resolve(sales, WEEKS, [], {"rare": LINE}, {"rare": 2000}, lambda s, w: w == WEEKS[40])
    assert got["rare"] == {WEEKS[40]: None}
    _short, empty, _done = _shorts_and_shelf(sales, cal.honoured(got), {"rare": 2000}, WEEKS)
    assert {w for _s, w in empty if w < WEEKS[-9]} == set(WEEKS[36:41])
    assert _wrong(sales, cal.honoured(got), {"rare": 2000}, WEEKS)[1] == []


def test_a_drawn_week_nobody_orders_in_shorts_nothing_and_is_not_honoured_on_empty_weeks_before_it():
    """The same size drawn out in a quiet week: no line is short, so weeks emptied before it belong to no outage."""
    sales = {"rare": [x for i, x in enumerate(_made_up(9000, 0)) if i % 4 == 0]}
    got = cal.resolve(sales, WEEKS, [], {"rare": LINE}, {"rare": 2000}, lambda s, w: w == WEEKS[38])
    assert got["rare"] == {WEEKS[38]: cal.LOOSE}


def test_a_fast_size_is_out_in_each_week_that_can_empty_and_a_refused_week_is_not_made_up_for():
    """The second of two weeks together sells less than a minimum run on its own, so it is refused; no other week moves."""
    got = _resolved()["fast"]
    assert {w for w, why in got.items() if why} == {WEEKS[31]}
    assert set(got) == DRAWN["fast"]


def test_a_later_drawn_week_moves_no_earlier_one():
    whole = _resolved()
    for cut in (31, 61, 101):
        part = _resolved({s: {w for w in ws if w < WEEKS[cut]} for s, ws in DRAWN.items()})
        assert all(whole[s][w] == why for s, v in part.items() for w, why in v.items())


def test_a_size_sold_in_rare_large_orders_ends_no_week_empty_when_none_is_drawn():
    """A launch build of exactly what the first weeks sell would run out on the last order in them, weeks before the next
    run: the run that would leave nothing over is ordered in time."""
    sales = {"rare": [x for i, x in enumerate(_made_up(9000, 0)) if i % 9 == 0]}
    runs, _l, _b, snaps, _i = sc.simulate({"rare": {"product_line": LINE}}, {}, {"rare": [dict(x, order_id="") for x in sales["rare"]]},
                                          {}, [], {"rare": 2000}, weeks=WEEKS)
    last = max(x["sold_on"] for x in sales["rare"])
    assert [d for d, _s, on_hand, *_ in snaps if not on_hand and d < last] == []


def test_the_calendar_must_be_settled_and_on_the_orders_costing_reads(monkeypatch):
    for name in ("_CALENDAR", "_STANDING"):
        monkeypatch.setattr(ps, name, None)
    for ask in (lambda: ps.out("fast", WEEKS[3]), lambda: ps.check(SALES)):
        with pytest.raises(RuntimeError, match="not settled"):
            ask()
    ps.settle(cal.honoured(_resolved()), SALES)
    ps.check(SALES)
    assert ps.out("fast", WEEKS[3] - timedelta(days=6)) and not ps.out("fast", WEEKS[4]) and not ps.out("unheard", WEEKS[3])
    with pytest.raises(RuntimeError, match="other orders"):
        ps.check({**SALES, "slow": SALES["slow"][1:]})


def test_every_short_the_writers_write_falls_in_a_week_costing_ends_empty(world):
    """End to end on the made-up world: the lines the seeders wrote short, against the production costing's walk makes of the
    orders they wrote. The planted violation, the draw itself, fails on the same orders."""
    import po_world
    from seed_config import A529_MIN_RUN_UNITS, ALL_PRODUCTS
    sales = {}
    for ch in ps.WHOLESALE:
        day = {o["order_id"]: date.fromisoformat(o["po_date"]) for o in world[f"raw.{ch}_orders"]}
        for l in world[f"raw.{ch}_order_lines"]:
            if int(l["units_current"]):
                sales.setdefault(l["sku"], []).append(dict(sold_on=day[l["order_id"]], channel=ch, units=int(l["units_current"])))
    for x in po_world.online_sales():
        sales.setdefault(x["sku"], []).append(x)
    ps.check(sales)
    least = {p["sku"]: A529_MIN_RUN_UNITS[p["mode"]] for p in ALL_PRODUCTS}
    weeks = sc.week_ends(set(po_world.seed_orders.week_ends()), max(x["sold_on"] for v in sales.values() for x in v))
    settled = {s: {w for w in weeks if ps.out(s, w)} for s in sales}
    draw = {s: {w for w in weeks if ps.drawn(s, w)} for s in sales}
    assert all(settled[s] <= draw[s] for s in sales) and settled != draw
    assert _wrong(sales, settled, least, weeks) == ([], [])
    assert _wrong(sales, draw, least, weeks)[0]
