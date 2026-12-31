"""tests/order_plan.py's checks, each proven able to fail, and the builder on a made-up account."""
from __future__ import annotations

import math
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import order_plan as op  # noqa: E402
import order_slopes as osl  # noqa: E402
import realism_bundle  # noqa: E402
import seed_ladder as lv  # noqa: E402
import seed_orders as so  # noqa: E402
import seed_runs  # noqa: E402
from seed_config import ALL_SKUS, CLUB_SKUS, wholesale_price  # noqa: E402

B = realism_bundle.load()
POS = B.constant("group10_floors", "POS")
DAY = date(2024, 3, 4)


def test_the_whole_foods_leg_in_units_is_the_rulings():
    assert [round(x, 3) for x in op.leg_units(B)] == [0.216, 0.348, 0.473]
    assert so.leg_units(B) == pytest.approx(op.leg_units(B))


def test_a_missing_po_fails():
    good = {(a, 2023 + t): n for a, k in op.ACCOUNT.items() for t, n in enumerate(POS[k]) if n}
    assert op.count_problems(good, POS) == []
    assert op.count_problems({**good, ("RET-KROGER", 2024): 155}, POS) == ["RET-KROGER 2024: 155 POs, A5.02 gives 156"]


def test_a_size_never_carried_not_yet_carried_or_dropped_fails():
    reach = {v: 10 for v in op.ACCOUNT.values()}
    first = {("RET-KROGER", "a"): DAY, ("RET-KROGER", "b"): DAY + timedelta(days=11), ("RET-KROGER", "c"): DAY}
    last = {("RET-KROGER", "c"): DAY - timedelta(days=1)}
    got = op.carried_problems([("RET-KROGER", "1", DAY, k) for k in "abcd"], first, last, reach)
    assert [x.split(" ")[3].strip(",") for x in got] == ["b", "c", "d"]


def test_only_an_unopened_accounts_opening_sizes_may_be_ordered_a_cycle_further_ahead():
    reach, line = {v: 10 for v in op.ACCOUNT.values()}, lambda days, k="a": [("RET-COSTCO", "1", DAY - timedelta(days=days), k)]
    first = {("RET-COSTCO", "a"): DAY, ("RET-COSTCO", "b"): DAY + timedelta(days=1)}
    opens = {"RET-COSTCO": (DAY, 30)}
    assert op.carried_problems(line(40), first, {}, reach, opens) == []
    assert op.carried_problems(line(41), first, {}, reach, opens) and op.carried_problems(line(40), first, {}, reach)
    assert op.carried_problems(line(10, "b"), first, {}, reach, opens)          # a size that comes later is no opening stock


def test_a_size_ordered_out_of_step_with_its_sales_fails():
    sold = {("A", "x"): 1000, ("A", "y"): 100, ("A", "tiny"): 5}
    assert op.size_problems(dict(sold), sold) == []
    assert len(op.size_problems({("A", "x"): 550, ("A", "y"): 550}, sold)) == 2


def test_a_second_broken_case_in_a_year_fails():
    pack = {"a": 12}
    one = [("A", "1", DAY, "a", 24, False), ("A", "2", DAY, "a", 25, False)]
    assert op.case_problems(one, pack) == []
    assert op.case_problems(one + [("A", "3", DAY, "a", 13, False)], pack) == ["A 2024: 2 orders break a case"]


def test_a_zero_line_is_skipped_only_where_it_is_cancelled():
    pack = {"a": 12}
    assert op.case_problems([("A", "1", DAY, "a", 0, True)], pack) == []
    assert op.case_problems([("A", "1", DAY, "a", 0, False)], pack) == ["1 a: 0 units, not cancelled"]
    assert op.case_problems([("A", "1", DAY, "a", 24, True)], pack) == ["1 a: 24 units, cancelled"]


def _season(what="all", lift=1.25, months=(11, 12)):
    return {(what, y, m): 100 * (lift if m in months else 1) for y in (2023, 2024, 2025) for m in range(1, 13)}


def test_a_flat_december_fails_the_months():
    sold = _season()
    assert op.month_problems(dict(sold), sold) == []
    assert {x.split(":")[0] for x in op.month_problems(dict.fromkeys(sold, 100), sold)} == {"all month 11", "all month 12"}


def test_a_category_with_no_gift_season_fails_over_two_months():
    sold = _season("gifting", 1.4)
    assert op.month_problems(dict(sold), sold) == []
    assert [x.split(":")[0] for x in op.month_problems(dict.fromkeys(sold, 100), sold)] == ["gifting months 11 and 12"]


def test_units_that_cross_a_months_end_pass_a_category_and_fail_all_units():
    """The correction itself: a category's single month may move by the side of a month's end its POs fall on."""
    for what, bad in (("gifting", 0), ("all", 2)):
        sold = _season(what, 1.0)
        moved = {k: v + {5: 18, 6: -18}.get(k[2], 0) for k, v in sold.items()}
        assert len(op.month_problems(moved, sold)) == bad


def test_the_slope_is_one_for_the_same_season_and_none_for_a_flat_year():
    sold = _season()
    half = {k: (v + 100) / 2 for k, v in sold.items()}
    assert op.season_slopes(dict(sold), sold)["all"] == pytest.approx(1)
    assert 0.45 < op.season_slopes(half, sold)["all"] < 0.6
    flat = {(w, y, m): 100 for w, y, m in sold}
    assert op.season_slopes(flat, sold)["all"] == pytest.approx(0, abs=1e-9)


def test_each_month_is_read_by_the_years_it_appears():
    """January and December sit in two of the window's years and the rest in three, so a raw sum would read as a season."""
    flat = _season(lift=1.0)
    sold = {k: v * (1.2 if k[2] in (6, 7) else 1) for k, v in flat.items()}
    assert op.season_slopes({k: v * 3 for k, v in sold.items()}, sold)["all"] == pytest.approx(1)
    assert op.season_slopes(flat, sold)["all"] == pytest.approx(0, abs=1e-9)


# ---------------------------------------------------------------- the season slope's band (tests/order_slopes.py)
def test_the_bands_are_the_rules_and_catch_half_a_season():
    found = osl.load()
    judged = {w: b for w, b in osl.bands(found).items() if b}
    assert found["worlds"] >= 100 and {"all", "sauces", "gifting", "condiments"} <= set(judged)
    for what, (low, high) in judged.items():
        full, half = (found["series"][what][k][0] for k in ("full", "half"))
        assert half < low < full < high and low - half == pytest.approx(full - low) == pytest.approx(high - full)


def test_a_series_whose_readings_sit_together_is_not_judged():
    made = lambda half: {"series": {"x": {"full": [0.90, 0.05], "half": [half, 0.05]}}}  # noqa: E731
    assert osl.bands(made(0.60))["x"] == pytest.approx((0.75, 1.05))
    assert osl.bands(made(0.87))["x"] is None


def test_the_gates_take_the_bands_and_fail_a_run_at_half_season():
    found = osl.load()
    gates = {g.name: g for g in seed_runs._platform_gates()}
    for what, band in osl.bands(found).items():
        name = f"order_season_slope[{what}]"
        assert (name in gates) == (band is not None)
        if band:
            read = lambda k: [{"seed": i, "passed": True, "statistic": found["series"][what][k][0]} for i in range(30)]  # noqa: E731
            assert seed_runs.judge(gates[name], read("full"))["passed"]
            assert not seed_runs.judge(gates[name], read("half"))["passed"]


def test_the_spike_and_the_slowest_quarter_are_judged_across_the_seeds():
    gates = {g.name: g for g in seed_runs._platform_gates()}
    spikes = [g for n, g in gates.items() if n.startswith("bucket3_spike[")]
    assert len(spikes) == 4 and all(g.apart and g.centre == 1.4 for g in spikes)
    at = lambda vs: [{"seed": i, "passed": True, "statistic": v} for i, v in enumerate(vs)]  # noqa: E731
    half = [1.2 + 0.02 * (i % 5 - 2) for i in range(30)]
    assert not seed_runs.judge(spikes[0], at(half), k=seed_runs.family_size(list(gates.values()), spikes[0]))["passed"]
    slow = gates[seed_runs.SLOWEST]
    assert seed_runs.judge(slow, at([0.06] * 5 + [0.04] * 25))["passed"]         # worlds over it are counted, not failed
    assert not seed_runs.judge(slow, at([0.05] * 30))["passed"]                  # the target is under 5%, not at it


# ---------------------------------------------------------------- the builder on made-up sales
def _sales(acct, rates, opens=None, closes=None, until=so.LAST_FULL_WEEK):
    """Flat weekly units by size, from the size's first day."""
    units, first = {}, {}
    for sku, n in rates.items():
        start = (opens or {}).get(sku, so.WINDOW_START)
        first[sku] = start
        end = min(until, (closes or {}).get(sku, until))
        units[sku] = {w: n for w in so.week_ends() if start <= w - timedelta(days=6) and w <= end}
    return so.Sales(acct, units, first, closes or {})


RATES = {p["sku"]: 4000 - 450 * i for i, p in enumerate(ALL_SKUS[:8])}


def _plan(sales, acct="RET-WALMART", seed=5):
    return so.plan_account(so.init_rng(seed), acct, sales, lambda s, d: wholesale_price(acct, s, d), B)


@pytest.fixture(scope="module")
def walmart():
    return _plan(_sales("RET-WALMART", RATES))


def test_the_builder_lands_the_count_the_dollars_and_whole_cases(walmart):
    pack = {p["sku"]: p["case_pack_qty"] for p in ALL_SKUS}
    n, cents = {}, {}
    for po in walmart:
        n[po.day.year] = n.get(po.day.year, 0) + 1
        cents[po.day.year] = cents.get(po.day.year, 0) + sum(
            u * lv.cents(wholesale_price("RET-WALMART", s, po.day)) for s, u in po.lines)
    assert n == dict(zip((2023, 2024, 2025), POS["Walmart"]))
    # to the cent, or as near as these eight sizes' prices come where they share a divisor
    step = {y: math.gcd(*(lv.cents(wholesale_price("RET-WALMART", s, date(y, 6, 1))) for s in RATES)) for y in n}
    assert all(abs(cents[y] - c) <= step[y] / 2 for y, c in lv.account_targets("RET-WALMART").items())
    assert op.case_problems([("W", i, po.day, s, u, False) for i, po in enumerate(walmart) for s, u in po.lines], pack) == []
    assert all(len({s for s, _ in po.lines}) == len(po.lines) and po.day.weekday() < 5 for po in walmart)


def test_a_year_whose_every_price_is_even_lands_a_cent_off_an_odd_target_and_no_plan_can_do_better(monkeypatch):
    """Where no size an account orders has a list in odd cents, whole units cannot make an odd target. The builder lands on
    the nearest amount the year's prices can make. The target is made odd here: the registry's own parity moves with A5.11."""
    acct = "RET-WHOLEFOODS"
    odd = {y: c | 1 for y, c in lv.account_targets(acct).items()}
    monkeypatch.setattr(so, "account_targets", lambda account_id, bundle=None: odd)
    even = [p["sku"] for p in ALL_SKUS if all(lv.cents(wholesale_price(acct, p["sku"], date(2023, m, 1))) % 2 == 0
                                              for m in (1, 12))][:8]
    lines = [(lv.cents(wholesale_price(acct, s, po.day)), u) for po in _plan(_sales(acct, {s: 900 for s in even}), acct)
             if po.day.year == 2023 for s, u in po.lines]
    step, target = math.gcd(*(c for c, _ in lines)), odd[2023]
    off = abs(sum(c * u for c, u in lines) - target)
    assert step > 1 and target % step and off == min(target % step, step - target % step)


def test_the_builder_orders_each_size_as_it_sells(walmart):
    got = {}
    for po in walmart:
        for s, u in po.lines:
            got["W", s] = got.get(("W", s), 0) + u
    assert op.size_problems(got, {("W", s): n * 156 for s, n in RATES.items()}) == []


def test_a_size_is_not_ordered_before_it_arrives_on_shelf_nor_after_it_is_dropped():
    late, gone = ALL_SKUS[0]["sku"], ALL_SKUS[1]["sku"]
    opens, closes = {late: date(2024, 6, 2)}, {gone: date(2024, 9, 14)}
    plan = _plan(_sales("RET-WALMART", RATES, opens, closes))
    days = {k: [po.day for po in plan for s, _ in po.lines if s == k] for k in (late, gone)}
    assert min(days[late]) >= opens[late] - timedelta(days=so.reach("Walmart"))
    assert min(days[late]) < opens[late]                       # the order precedes the shelf
    assert max(days[gone]) <= closes[gone]


def test_a_size_the_shelves_wait_on_is_on_the_accounts_opening_po_and_no_earlier_one():
    """It sells little, so by rank its first line would come later than the PO its shelves wait on: the plant with nothing waiting."""
    new = ALL_SKUS[8]["sku"]
    opening = so.first_po("Walmart", date(2025, 2, 1), date(2025, 1, 1), B)
    sales = _sales("RET-WALMART", {**RATES, **{p["sku"]: 900 for p in ALL_SKUS[9:16]}, new: 60}, {new: opening.arrives})
    first = lambda s: min(po.day for po in _plan(s) for x, _ in po.lines if x == new)  # noqa: E731
    assert first(sales) > opening.day
    sales.waited = frozenset({new})
    assert first(sales) == opening.day


def test_decembers_orders_do_not_shrink_because_the_scans_stop(walmart):
    units = {}
    for po in walmart:
        units[po.day.year, po.day.month] = units.get((po.day.year, po.day.month), 0) + sum(u for _, u in po.lines)
    assert units[2025, 12] > 0.8 * units[2025, 11]


def test_costcos_clubs_are_stocked_before_they_open_and_nothing_is_ordered_for_after_the_rotation():
    packs = {p["sku"]: 2600 for p in CLUB_SKUS}
    opens = dict.fromkeys(packs, date(2025, 4, 1))
    plan = _plan(_sales("RET-COSTCO", packs, opens), "RET-COSTCO")
    assert len(plan) == 36 and {s for po in plan for s, _ in po.lines} == set(packs)
    by_depot = {}
    for po in plan:
        by_depot.setdefault(po.ship_to, []).append(po)
    assert {len(pos) for pos in by_depot.values()} == {9} and {po.day.year for po in plan} == {2025}
    for pos in by_depot.values():
        assert pos[0].day + timedelta(days=so.reach("Costco")) <= date(2025, 4, 1) < pos[0].until      # in by the day, even on the longest lead
        assert pos[-1].arrives < date(2025, 12, 31) and pos[-1].until == date(2026, 1, 1)              # to December 31 and no later
        assert all(a.until == b.arrives for a, b in zip(pos, pos[1:]))
        assert all(24 <= (b.day - a.day).days <= 37 for a, b in zip(pos, pos[1:]))                      # monthly, moved off weekends


def test_costcos_deliveries_stay_ahead_of_its_sales_in_the_plan():
    """Every size, every week, before any shipment falls short: what is sold to date never passes what has arrived."""
    packs = {p["sku"]: 2600 for p in CLUB_SKUS}
    opens = dict.fromkeys(packs, date(2025, 4, 1))
    sales = _sales("RET-COSTCO", packs, opens)
    plan = _plan(sales, "RET-COSTCO")
    for sku in packs:
        out = 0.0
        for week in sorted(w for w in sales.units[sku] if w.year == 2025):
            out += sales.units[sku][week]
            assert out <= sum(u for po in plan if po.arrives <= week for s, u in po.lines if s == sku), (week, "sold ahead")


def test_an_opening_order_is_only_an_unopened_accounts():
    """A chain already open takes a new size on no order that arrives before the size's day, as before."""
    late = ALL_SKUS[0]["sku"]
    plan = _plan(_sales("RET-WALMART", RATES, {late: date(2024, 6, 2)}))
    assert min(po.arrives for po in plan for s, _ in po.lines if s == late) >= date(2024, 6, 2)


def test_the_same_seed_gives_the_same_plan(walmart):
    assert [(p.day, p.lines) for p in _plan(_sales("RET-WALMART", RATES))] == [(p.day, p.lines) for p in walmart]
