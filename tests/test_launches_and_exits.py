"""The trial's launches and exits on the shelves, in the submissions and on the online channels (R4; rulings 20261220-0110 and
-1045). No database: the plan is checked before any world is built from it."""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import channel_mix  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402
import seed_submissions as sub  # noqa: E402
import shelf_plan  # noqa: E402
import trial_lists  # noqa: E402
from seed_ladder import MILLION, cents  # noqa: E402

CHAINS = ("Walmart", "Kroger", "WF", "Sprouts", "Regional")
LAUNCH_CHAINS = ("Walmart", "Kroger", "WF")
QUARTER_DAYS = [trial_lists.quarter_day(q) for q in range(trial_lists.QUARTERS)]
ENDS = date(2026, 1, 1)


def shelf_on(shelf, day):
    return [s for s, first, gone, _why in shelf if first <= day and (gone is None or gone > day)]


def count_problems(shelf, counts) -> list[str]:
    """A7.26's count on the shelf every quarter from the chain's first year, each size once and only while it is on sale."""
    bad = []
    for day in QUARTER_DAYS:
        want, on = counts[day.year - 2023], shelf_on(shelf, day)
        if want and (len(on), len(set(on))) != (want, want):
            bad.append(f"{day}: {len(on)} sizes, {len(set(on))} of them different, against {want}")
        bad += [f"{day}: {s} is out of the catalogue" for s in on if c.DISCONTINUED.get(s, date.max) <= day]
    again = [s for s, n in Counter(r[0] for r in shelf).items() if n > 1]
    return bad + [f"{s}: put back after it was taken off" for s in again]


@pytest.mark.parametrize("chain", CHAINS)
def test_every_chain_holds_its_registered_count_every_quarter(chain):
    assert count_problems(shelf_plan.chain_shelf(chain), c.ASSORTMENT_COUNTS[chain]) == []


def test_a_slot_left_empty_a_size_kept_past_its_end_and_one_put_back_all_fail():
    shelf, counts = shelf_plan.chain_shelf("Kroger"), c.ASSORTMENT_COUNTS["Kroger"]
    refill = next(r for r in shelf if r[3] == "refill")
    assert count_problems([r for r in shelf if r != refill], counts)
    ended = next(r for r in shelf if r[2] and r[0] in c.DISCONTINUED and r[2] == c.DISCONTINUED[r[0]])
    assert any("out of the catalogue" in b for b in count_problems([(*r[:2], None, r[3]) if r == ended else r for r in shelf], counts))
    assert any("put back" in b for b in count_problems([*shelf, shelf[0]], counts))


def test_a_launch_is_on_the_shelves_and_days_the_trial_lists_it_and_no_other_chains():
    trial = realism_bundle.load().trial()
    want = {(chain, c.LAUNCH_CODE[x["id"]]): trial_lists.quarter_day(q0) for x in trial["listings"] if x["id"] in c.LAUNCH_CODE
            for chain, q0, *_ in x["listings"]}
    got = {(chain, s): first for chain in CHAINS for s, first, _g, why in shelf_plan.chain_shelf(chain) if why == "launch"}
    assert got == want and len(want) == len(LAUNCH_CHAINS) * len(trial["launches"]) == 27
    assert {chain for chain, _s in got} == set(LAUNCH_CHAINS)


def test_the_catalogue_is_39_as_the_window_opens_and_the_trials_count_as_it_closes():
    trial = realism_bundle.load().trial()
    opens, after = date(2023, 1, 1), ENDS - timedelta(days=1)
    launched = set(c.LAUNCH_CODE.values())
    assert len([p for p in c.catalogue_on(opens) if p["sku"] not in launched]) == 39      # one launch lists that same day
    assert len(c.catalogue_on(after)) == 39 + len(trial["launches"]) - len(trial["exits"]) == 37
    assert len(c.DISCONTINUED) == len(trial["exits"]) == 11 and len(c.ALL_PRODUCTS) == 50


def test_each_independent_door_holds_its_count_and_a_launch_reaches_the_doors_group_9_charges():
    names = [p["sku"] for p in c.ALL_SKUS]
    n = [[12, 14, 16], [10, 12, 14]]
    doors = [{"store_id": f"D{i:04d}", "start": date(2023, 1, 1), "entry": 0, "counts": n[i % 2],
              "order": [s for k in range(len(names)) for s in [names[(i * 7 + k) % len(names)]]][:n[i % 2][0]]} for i in range(600)]
    got = shelf_plan.door_shelves(doors)
    on = defaultdict(list)
    for s, store, first, gone, why in got:
        on[store].append((s, first, gone, why))
    for d in doors:
        assert count_problems(on[d["store_id"]], d["counts"]) == []
    took = Counter((s, first) for s, _st, first, _g, why in got if why == "launch")
    assert {s for s, _d in took} == set(c.LAUNCH_CODE.values())
    assert all(k == shelf_plan.taking_doors(first.year - 2023) for (_s, first), k in took.items())


def test_an_order_ahead_of_a_launch_is_on_the_launchs_first_list():
    sku = next(p["sku"] for p in c.LAUNCH_SKUS if p["available_from"] == date(2024, 1, 1))
    price = lambda d: c.wholesale_price("DIST-UNFI", sku, d)  # noqa: E731
    assert price(date(2023, 12, 20)) == price(date(2024, 1, 1)) != c.WHOLESALE_BY_YEAR[sku, c.PRICE_ACCOUNT["DIST-UNFI"], 0]
    old = c.ALL_SKUS[0]["sku"]
    assert c.wholesale_price("DIST-UNFI", old, date(2023, 12, 20)) != c.wholesale_price("DIST-UNFI", old, date(2024, 1, 1))


def test_a_last_order_after_a_size_leaves_is_on_its_last_list():
    sku, gone = next((s, d) for s, d in sorted(c.DISCONTINUED.items()) if d == date(2024, 1, 1) and s in {p["sku"] for p in c.ALL_SKUS})
    price = lambda d: c.wholesale_price("DIST-KEHE", sku, d)  # noqa: E731
    assert price(date(2024, 1, 5)) == price(date(2023, 12, 31)) != c.WHOLESALE_BY_YEAR[sku, c.PRICE_ACCOUNT["DIST-KEHE"], 1]


# ---------------------------------------------------------------- submissions and what a placement costs
def test_one_submission_a_size_with_a_line_for_each_account():
    heads, lines = sub.submissions()
    by = {h[0]: h for h in heads}
    sizes = [h[1] for h in heads]
    pruned = set(c.DISCONTINUED) - set(c.LAUNCH_CODE.values()) - set(c.LAUNCHED_2022)
    assert len(sizes) == len(set(sizes)) and set(sizes) == set(c.LAUNCH_CODE.values()) | set(c.LAUNCHED_2022) | pruned
    of = defaultdict(list)
    for sid, retailer, outcome, reason, listed in lines:
        of[by[sid][1]].append(retailer)
        assert (outcome == "accepted") == (listed is not None) == (reason is None)
        assert listed is None or listed > by[sid][3] > by[sid][2]
    assert all(len(of[s]) == len(set(of[s])) == 3 for s in (*c.LAUNCH_CODE.values(), *c.LAUNCHED_2022))
    assert set(c.DISCONTINUED) <= set(sizes)


#: slotting(t)'s lines, each rounded to the cent; its other keys are sums and splits of these
LINES = ("deducted", "invoiced", "in_kind", "wf", "sprouts", "distributors")


def placement_problems(rows) -> list[str]:
    """Each year's rows against group 9's slotting(t), in cents."""
    got = Counter()
    for _s, _a, day, _how, _n, amount in rows:
        got[day.year - 2023] += amount
    want = [sum(cents(s[k] * MILLION) for k in LINES) for s in realism_bundle.load().constant("group9_ledger", "pnl")()["slotting"]]
    return [f"y{t + 1}: {got[t]} against {v}" for t, v in enumerate(want) if got[t] != v]


def test_placements_sum_to_group_9s_slotting_to_the_cent_and_a_cent_off_fails():
    doors = {s: {"DIST-UNFI": 100, "DIST-KEHE": 80} for s in c.LAUNCH_CODE.values()}
    rows = sub.placements(doors)
    assert placement_problems(rows) == [] and min(r[5] for r in rows) > 0
    for s in realism_bundle.load().constant("group9_ledger", "pnl")()["slotting"]:
        assert sum(s[k] for k in LINES) == pytest.approx(s["total"])
    assert placement_problems([(*rows[0][:5], rows[0][5] + 1), *rows[1:]]) and placement_problems(rows[1:])
    refills = {s for chain in CHAINS for s, _f, _g, why in shelf_plan.chain_shelf(chain) if why == "refill"}
    assert not {r[0] for r in rows if r[1] in ("RET-KROGER", "RET-WHOLEFOODS")} & (refills - set(c.LAUNCH_CODE.values()))


def test_the_deducted_share_goes_on_orders_that_bring_the_size_in_and_never_past_their_dollars():
    day = date(2023, 4, 1)
    rows = [("S", "RET-KROGER", day, "deducted", 1, 600), ("S", "RET-KROGER", day, "deducted", 1, 600)]
    orders = [(day, "A", "RET-KROGER", 1000, {"S"}), (day, "B", "RET-KROGER", 1000, {"S"}), (day, "X", "RET-KROGER", 9000, {"T"})]
    assert [r[0] for r in sub.deductions(rows, orders, {})] == ["A", "B"]
    assert [r[0] for r in sub.deductions(rows[:1], orders, {"A": 500})] == ["B"]
    with pytest.raises(RuntimeError):
        sub.deductions(rows, orders[:1], {"A": 900})


# ---------------------------------------------------------------- the online channels' mix
def test_the_online_mix_keeps_the_years_averages_and_moves_each_size_by_one_rule():
    weight = {"a": 3.0, "b": 2.0, "c": 1.0, "d": 1.0}
    figures = {"a": (10.0, 1.0), "b": (12.0, 3.0), "c": (20.0, 2.0), "d": (30.0, 5.0)}
    got = channel_mix.jar_shares(weight, figures, (15.0, 2.5))
    assert sum(got.values()) == pytest.approx(1) and min(got.values()) > 0
    assert [sum(got[s] * figures[s][i] for s in got) for i in (0, 1)] == pytest.approx([15.0, 2.5])
    same = channel_mix.jar_shares(weight, figures, tuple(sum(weight[s] * figures[s][i] for s in weight) / 7 for i in (0, 1)))
    assert same == pytest.approx({s: w / 7 for s, w in weight.items()})          # on target already: nothing moves
    with pytest.raises((RuntimeError, ZeroDivisionError, OverflowError)):
        channel_mix.jar_shares(weight, figures, (40.0, 2.5))                     # dearer than every size
