"""U10: the plant's stockout weeks (generation/seed_plant_stockouts.py), the fill they cause and the production that empties the
shelf in them. Fast tier, no database: the draw, seed_costing.simulate on made-up sales, and the two wholesale seeders end to
end on tests/po_world.py's made-up sales."""
from __future__ import annotations

import random
from collections import Counter
from datetime import date, timedelta

import pytest

import seed_plant_stockouts as ps
import realism_bundle
import seed_costing as sc

STOCKOUT = realism_bundle.load().constant("group10_floors", "STOCKOUT")
WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(156)]


def test_a_week_is_saturday_ending_as_the_scans():
    assert ps.week_ending(date(2023, 1, 1)) == date(2023, 1, 7) == ps.week_ending(date(2023, 1, 7))
    assert ps.week_ending(date(2023, 1, 8)) == date(2023, 1, 14)
    assert all(ps.out("X", w) == ps.out("X", w - timedelta(days=d)) for w in WEEKS[:20] for d in range(7))


def test_the_share_by_year_is_a521s_within_the_draw():
    """5,000 made-up sizes a year: the drawn share sits within four standard errors of A5.21's."""
    for t, year in enumerate((2023, 2024, 2025)):
        weeks = [w for w in WEEKS if w.year == year]
        n = 5000 * len(weeks)
        got = sum(ps.out(f"S{i}", w) for i in range(5000) for w in weeks) / n
        assert abs(got - STOCKOUT[t]) < 4 * (STOCKOUT[t] * (1 - STOCKOUT[t]) / n) ** 0.5, (year, got, STOCKOUT[t])


def test_a_weeks_draw_is_its_own():
    """Keyed by size and week: which other sizes or weeks are asked moves nothing (principle 11)."""
    first = [ps.out("A", w) for w in WEEKS]
    [ps.out("B", w) for w in reversed(WEEKS)]
    assert [ps.out("A", w) for w in WEEKS] == first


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
    to the minimum (A5.29) and the remainder stays. This is the gap the plant's check reports."""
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
    """And a short carries one of the plant's causes, never `carrier` or `data_defect`; a full line carries none."""
    orders = {o["order_id"]: o for o in world[f"raw.{channel}_orders"]}
    ships = {s["shipment_id"]: s for s in world[f"raw.{channel}_shipments"]}
    current = {(l["order_id"], l["sku"]): int(l["units_current"]) for l in world[f"raw.{channel}_order_lines"]}
    wrong = []
    for l in world[f"raw.{channel}_shipment_lines"]:
        oid = ships[l["shipment_id"]]["order_id"]
        out = ps.out(l["sku"], date.fromisoformat(orders[oid]["po_date"]))
        want = 0 if out else current[oid, l["sku"]]
        if int(l["units_shipped"]) != want or (l["shortfall_reason"] in ps.PLANT_CAUSES) != out:
            wrong.append((oid, l["sku"], out, l["units_shipped"], want))
    assert not wrong, f"{len(wrong)} lines off the plant's weeks: {wrong[:3]}"


@pytest.mark.parametrize("channel", ("retailer", "distributor", "small_account"))
def test_no_shipment_carries_nothing(world, channel):
    """A PO whose every size is out at the plant writes no shipment: nothing left the dock."""
    assert all(int(s["units_shipped"]) > 0 for s in world[f"raw.{channel}_shipments"]), "a shipment of nothing"


def test_a_plant_reason_is_one_draw_on_the_accounts_mix_over_the_plants_causes():
    mix = {"allocation": 0.6, "production": 0.2, "carrier": 0.15, "data_defect": 0.05}
    rng, twin = random.Random(5), random.Random(5)
    got = Counter(ps.reason(rng, mix) for _ in range(20000))
    [twin.random() for _ in range(20000)]
    assert rng.random() == twin.random(), "one draw a short"
    assert set(got) == set(ps.PLANT_CAUSES)
    assert abs(got["allocation"] / 20000 - 0.75) < 0.01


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
        assert not any(ps.out(sku, d) for d in after if ps.week_ending(d) >= gone), sku
    assert any(ps.out(sku, w) for sku, gone in DISCONTINUED.items() for w in WEEKS if w < gone)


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
        assert not any(ps.out(sku, d) for d in before if ps.week_ending(d) < ps.week_ending(opens)), sku
    assert any(ps.out(sku, w) for sku, opens in late.items() for w in WEEKS if w >= ps.week_ending(opens))
