"""Short-dated deductions (plan U11 slice 6b; ruling 20261225-1130): the event, the chance nobody has set, the money, and that off changes nothing.

No database. Every chance here is made up for the test, and so is every order: nothing below is a figure of any built world."""
from __future__ import annotations

import inspect
import math
import re
import sys
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import ci_seeds  # noqa: E402
import po_world  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_lot_errors as lots  # noqa: E402
import test_lot_errors as misprint  # noqa: E402
from probes import short_dated as probe  # noqa: E402

B = sa.realism_bundle.load()
MADE_UP = 0.5                              # a chance for the tests alone
KIND, DAY = "spoilage_shortdated", timedelta(days=1)
MADE, ARRIVED = date(2024, 1, 1), date(2024, 6, 1)
STATE = ("_WALKED", "_WRONG", "_FROM", "_CHARGED")
CHANNELS = ("retailer", "distributor")


def switch_on(mp, chance=MADE_UP):
    mp.setattr(sa, "SHORT_DATED_ON", True)
    mp.setattr(sa, "SHORT_DATED_CHANCE", chance)
    mp.delenv(inj.WORLD_VAR, raising=False)
    for name in STATE:
        mp.setattr(lots, name, getattr(lots, name))


@pytest.fixture
def on(monkeypatch):
    switch_on(monkeypatch)


def load(account="RET-SPROUTS", i=0, arrived=ARRIVED, units=500):
    return sa.Load(account, f"O{i}", f"S{i}", arrived - 3 * DAY, arrived, 0, (("A", units, units), ("B", units, units)), {"A": 6.0, "B": 6.0})


def lot(share, day=ARRIVED, life=1000):
    """(made, expires, units) of a lot with `share` of its life left on `day`."""
    made = day - timedelta(days=round(life * (1 - share)))
    return made, made + timedelta(days=life), 100


# ---------------------------------------------------------------- the switch and the chance
def test_the_switch_ships_off_and_the_chance_has_no_value():
    assert sa.SHORT_DATED_ON is False and sa.SHORT_DATED_CHANCE is None


def test_off_nothing_is_drawn_or_walked(monkeypatch):
    monkeypatch.setattr(sa, "keyed_rng", lambda *_k: pytest.fail("it drew"))
    monkeypatch.setattr(lots, "walk", lambda *_a: pytest.fail("it walked the lots"))
    lots.settle({}, [], [])
    lots.check([], [], [])
    assert lots.filled() == {} and sa.short_dated([load()], {("O0", "A"): [lot(0.1)]}, B) == [] and KIND not in sa.event_types()


def test_the_pre_injection_world_has_none(on, monkeypatch):
    assert sa.short_dating() and KIND in sa.event_types()
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert not sa.short_dating()


@pytest.mark.parametrize("chance", [None, 0, -0.1, 1.1])
def test_a_run_with_the_switch_on_and_no_chance_is_refused_before_the_lots_are_walked(monkeypatch, chance):
    switch_on(monkeypatch, chance)
    monkeypatch.setattr(lots, "walk", lambda *_a: pytest.fail("it went on"))
    for call in (lambda: lots.settle({}, [], []), lambda: sa.chance(sa.SHORT_DATED, "RET-KROGER")):
        with pytest.raises(RuntimeError, match="holds no chance"):
            call()


def test_the_lift_is_a6_22s_and_a_chance_is_never_over_one(on, monkeypatch):
    assert sa.chance(sa.SHORT_DATED, "RET-WALMART") == pytest.approx(MADE_UP * c.A622_LIFT) and sa.chance(sa.SHORT_DATED, "RET-COSTCO") == MADE_UP
    monkeypatch.setattr(sa, "SHORT_DATED_CHANCE", 0.9)
    assert sa.chance(sa.SHORT_DATED, "RET-KROGER") == 1


# ---------------------------------------------------------------- the event
def test_the_cuts_are_the_rows_and_every_account_has_one():
    rows = {r["anchor_id"]: " ".join(str(r["value"]).split()) for r in yaml.safe_load((ROOT / "vendor/realism/anchors.yml").read_text(encoding="utf-8"))}
    national, regional = re.search(r"(\d+)% national, (\d+)% regional/distributor", rows["A2.12"]).groups()
    assert sa.A212_LIFE_LEFT == {"national": int(national) / 100, "regional": int(regional) / 100}
    assert {a for a in sa.SHARE_ACCOUNT if sa.least_life(a) == 0.66} == {"RET-REGIONAL"} | {a for a in sa.SHARE_ACCOUNT if a.startswith("DIST-")}


@pytest.mark.parametrize("account, share, is_one", [("RET-SPROUTS", 0.74, True), ("RET-SPROUTS", 0.75, False), ("RET-REGIONAL", 0.74, False),
                                                    ("RET-REGIONAL", 0.65, True), ("DIST-KEHE", 0.66, False), ("DIST-KEHE", 0.65, True)])
def test_an_order_is_one_below_its_partners_cut_and_not_at_it(on, account, share, is_one):
    assert bool(sa.short_dated([load(account)], {("O0", "A"): [lot(0.99), lot(share)]}, B)) == is_one


def test_one_event_an_order_at_its_shortest_dated_line_with_that_lines_units(on):
    got, = sa.short_dated([load()], {("O0", "A"): [lot(0.7)], ("O0", "B"): [lot(0.5), lot(0.6), lot(0.9)]}, B)
    assert (got.sku, got.units, got.reason, got.occurred) == ("B", 200, sa.SHORT_DATED, ARRIVED) and sa.BEHIND[got.reason] == "cinderhaven_staff"


def test_an_order_in_two_loads_stops_the_run(on):
    with pytest.raises(RuntimeError, match="two loads"):
        sa.short_dated([load(), replace(load(), shipment_id="S1")], {}, B)


def test_a_load_that_did_not_arrive_or_came_after_the_last_day_is_none(on):
    for arrived in (None, inj.LEDGER_END + DAY):
        assert sa.short_dated([replace(load(), arrived=arrived)], {("O0", "A"): [lot(0.1)]}, B) == []
    last = inj.LEDGER_END
    assert sa.short_dated([load(arrived=last)], {("O0", "A"): [lot(0.1, last)]}, B)[0].amount is None       # it would be deducted in January


# ---------------------------------------------------------------- the money
def many(account, units=5000, n=8000):
    some = [load(account, i, units=units) for i in range(n)]
    return some, {(x.order_id, "A"): [lot(0.5)] for x in some}


def money_problems(got, account) -> set[str]:
    low, high = B.constant("group10_floors", "A1017_BAND")[KIND]
    mean, sigma = B.constant("group10_floors", "A1017_MEAN")[KIND], math.log(high / low) / B.constant("group10_floors", "P10_P90_Z")
    paid, share = [x.amount for x in got if x.amount], MADE_UP * (c.A622_LIFT if account in c.A622_LIFTED else 1)
    bad = set() if abs(len(paid) / len(got) - share) < 0.03 else {"not the chance"}
    if abs(sum(paid) / len(paid) - mean) > 5 * mean * math.sqrt((math.exp(sigma ** 2) - 1) / len(paid)):
        bad.add("not A10.17's dollars")
    return bad


@pytest.mark.parametrize("account", ["RET-KROGER", "RET-COSTCO", "DIST-UNFI"])
def test_the_chance_and_the_dollars_and_each_is_seen_to_break(on, monkeypatch, account):
    some, filled = many(account)
    assert money_problems(sa.short_dated(some, filled, B), account) == set()
    size = sa.size
    monkeypatch.setattr(sa, "size", lambda *a: 1.3 * size(*a))
    assert money_problems(sa.short_dated(some, filled, B), account) == {"not A10.17's dollars"}
    monkeypatch.setattr(sa, "size", size)
    monkeypatch.setattr(sa, "SHORT_DATED_CHANCE", MADE_UP - 0.1)
    assert money_problems(sa.short_dated(some, filled, B), account) == {"not the chance"}


def test_no_deduction_is_more_than_its_line_was_invoiced(on):
    some, filled = many("RET-SPROUTS", units=20, n=400)
    paid = [x.amount for x in sa.short_dated(some, filled, B) if x.amount]
    assert paid and max(paid) == 120


def test_an_order_keeps_its_draw_whatever_orders_are_beside_it(on):
    some, filled = many("RET-KROGER", n=400)
    every = {x.load.order_id: (x.amount, x.day) for x in sa.short_dated(some, filled, B)}
    assert {x.load.order_id: (x.amount, x.day) for x in sa.short_dated(some[::2], filled, B)} == {x.order_id: every[x.order_id] for x in some[::2]}


# ---------------------------------------------------------------- the lots: every size, and no misprint moves
@pytest.fixture(scope="module")
def built():
    """The two seeders' tables with the switch off and on, and the walk; then the misprints as the walk of every size and one of the co-packed alone give them."""
    with pytest.MonkeyPatch.context() as mp:
        off = po_world.build(mp)
    with pytest.MonkeyPatch.context() as mp:
        switch_on(mp)
        held, real = {}, lots.settle
        mp.setattr(lots, "settle", lambda sales, weeks, slug: (held.update(sales=sales, weeks=weeks, slug=slug), real(sales, weeks, slug))[1])
        on = po_world.build(mp)
        yield SimpleNamespace(off=off, on=on, walked=lots._WALKED, filled=lots.filled(), **held)


def test_widening_the_walk_moves_no_co_packed_lot_and_no_misprint(built, monkeypatch):
    monkeypatch.setattr(lots, "A604_MISPRINT", misprint.OFTEN)
    every = built.walked
    alone = lots.walk({s: v for s, v in built.sales.items() if s in lots.LINE_OF}, built.weeks, built.slug)
    mine = lambda w: ({x: n for x, n in w.lots.items() if x.sku in lots.LINE_OF}, {k: n for k, n in w.lines.items() if k[2] in lots.LINE_OF},  # noqa: E731
                      {x: d for x, d in w.dates.items() if x.sku in lots.LINE_OF})
    assert mine(every) == (alone.lots, alone.lines, alone.dates) and len(every.lots) > len(alone.lots) > 0
    wrong = lots.misprinted(every.lots)
    assert wrong and wrong == lots.misprinted(alone.lots)
    monkeypatch.setattr(lots, "LINE_OF", lots.EVERY)                       # a draw on every size is seen
    assert lots.misprinted(every.lots) != wrong


def test_costing_stops_the_build_unless_it_made_these_lots(built, monkeypatch):
    switch_on(monkeypatch)
    monkeypatch.setattr(lots, "_WALKED", built.walked)
    runs, made, issues = misprint.costings_walk(built)
    lots.check(runs, made, issues)
    in_house = next(i for i, x in enumerate(made) if x[1] not in lots.LINE_OF)
    stale = [*made[:in_house], (*made[in_house][:4], made[in_house][4] + DAY, made[in_house][5]), *made[in_house + 1:]]
    with pytest.raises(RuntimeError, match="^costing's lots are not"):
        lots.check(runs, stale, issues)


# ---------------------------------------------------------------- the two seeders, off and on
MAY_MOVE = {f"raw.{ch}_{t}" for ch in CHANNELS for t in ("deductions", "remittances", "disputes", "dispute_evidence")} | {
    "raw.placement_costs", "raw.retailer_post_audit_claims", "raw.deduction_type_changes", "truth.deduction_errors", "truth.remittance_residual"}


def dollars(world) -> Counter:
    out = Counter()
    for ch in CHANNELS:
        for r in world[f"raw.{ch}_deductions"]:
            out[r["deduction_type"], r["deduction_date"][:4]] += round(float(r["amount"]) * 100)
        for r in world[f"raw.{ch}_chargebacks"]:
            out[r["reason"], r["month"][:4]] += round(float(r["amount"]) * 100)
    return out


def aged(world):
    ids = {e["deduction_id"] for e in world["truth.deduction_errors"] if e["error_type"] == sa.SHORT_DATED}
    return [r for ch in CHANNELS for r in world[f"raw.{ch}_deductions"] if r["deduction_id"] in ids]


def test_the_switch_moves_only_the_tables_named_before_the_build(built):
    moved = {t for t in built.off.keys() | built.on.keys() if built.off.get(t) != built.on.get(t)}
    assert {"raw.retailer_deductions", "truth.deduction_errors"} <= moved <= MAY_MOVE


def test_every_short_dated_dollar_is_on_top_and_no_other_type_gives_one_up(built):
    """The trace DECISIONS gives: the pool grows by all of it. When a ruling makes room for these dollars, this test changes with it."""
    off, on, new = dollars(built.off), dollars(built.on), Counter()
    for r in aged(built.on):
        new[KIND, r["deduction_date"][:4]] += round(float(r["amount"]) * 100)
    assert new and not aged(built.off)
    assert {k: on[k] - off[k] for k in on | off if on[k] != off[k]} == dict(new)


def test_each_is_cinderhavens_and_no_other_deduction_of_the_type_is_on_such_an_order(built):
    errors = [e for e in built.on["truth.deduction_errors"] if e["error_type"] == sa.SHORT_DATED]
    assert errors and {e["actor"] for e in errors} == {"cinderhaven_staff"} and all((e["shipment_id"], e["sku"]) != (None, None) for e in errors)
    came = {s["shipment_id"]: s for ch in CHANNELS for s in built.on[f"raw.{ch}_shipments"]}
    mine = {came[e["shipment_id"]]["order_id"] for e in errors}
    on_them = [r for ch in CHANNELS for r in built.on[f"raw.{ch}_deductions"] if r["deduction_type"] == KIND and r["order_id"] in mine]
    assert len(on_them) == len(errors) == len(aged(built.on))


def test_it_waits_for_a_caught_cost_with_carrier_damage():
    """Ruling 20261223-0130: A6.26's map gives spoilage a receiving audit, and A6.12 has no cost for goods lost either way. The frame refuses it."""
    assert "SHORT_DATED" in inspect.getsource(sa.errors)
    with pytest.raises(ValueError, match="registers no cost_if_caught"):
        inj.caught_ratio("receiving_audit", KIND, "short_ship")


# ---------------------------------------------------------------- the sizing
def side(on, extra=0.0, smaller=0.0):
    out = {}
    for y in (2023, 2024):
        out |= {f"{y} events": 200, f"{y} deductions expected": 160.0 * on, f"{y} rows": 40 + 158 * on, f"{y} share": 53_000.0, f"{y} gross": 32e6,
                f"{y} A4.01": 1.4e6, f"{y} type {KIND}": 70_000 + 99_000.0 * on, f"{y} type short_ship": 300_000.0 - smaller * on + extra}
    return out


def test_the_sizing_prints_what_the_owner_asked_for_and_is_red_while_the_pool_grows():
    found, bad = probe.moves(side(0), side(1))
    assert {k[5:]: v for k, v in found.items() if k.startswith("2023")} == {
        "events": 200, "deductions expected": 160.0, "deductions built, to 10": 160, "built $K": 99.0, "the pool's share $K": 53.0, "over its share $K": 46.0,
        "pool built, on less off $K": 99.0, "A4.01's pool $K": 1400.0, "of other types, smaller by $K": 0.0}
    assert bad == ["MOVED: 2023 the pool's built total", "MOVED: 2024 the pool's built total"]
    found, bad = probe.moves(side(0), side(1, smaller=99_000.0))
    assert bad == [] and found["2024 of other types, smaller by $K"] == 99.0 and found["2024 short_ship moved $K"] == -99.0


def test_no_built_level_is_sent():
    """The pool's built total, less its structural part, is the errors' own (tests/rate_queries.py)."""
    sent = [abs(v) for v in probe.moves(side(0), side(1))[0].values()]
    assert not {370, 469, 70, 169, 300, 40, 198} & {round(v) for v in sent}


def test_two_worlds_with_the_switch_the_same_way_are_no_sizing():
    for sides in ((side(0), side(0)), (side(1), side(1)), (side(1), side(0))):
        assert probe.moves(*sides) == ({}, ["the worlds are not one with the switch off and one with it on"])


def test_the_sizing_reads_no_truth_and_only_compare_runs_it():
    assert "truth." not in probe.SQL + probe.COUNT_SQL
    with pytest.raises(ci_seeds.NotPublic):
        ci_seeds._refuse_levels(["short_dated"])


def test_a_setting_without_a_value_is_lent_one_in_a_runners_copy_alone(monkeypatch, tmp_path):
    (tmp_path / "generation").mkdir()
    path = tmp_path / "generation" / "seed_thing.py"
    path.write_bytes(b"CHANCE: float | None = None     # nobody's\r\nPLAIN = None\r\nTAKEN = 0.4\r\n")
    monkeypatch.setattr(ci_seeds, "ROOT", tmp_path)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(RuntimeError, match="runner's copy"):
        ci_seeds.setting("seed_thing.CHANCE=0.80")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    for bad in ("seed_thing.TAKEN=0.80", "seed_thing.NONE=0.80", "seed_none.CHANCE=0.80", "seed_thing.CHANCE=2", "seed_thing.CHANCE=x()", ""):
        with pytest.raises(RuntimeError, match="no such setting"):
            ci_seeds.setting(bad)
    assert ci_seeds.setting("seed_thing.CHANCE=0.80") == 0 == ci_seeds.setting("seed_thing.PLAIN=1")
    assert path.read_bytes() == b"CHANCE: float | None = 0.80     # nobody's\r\nPLAIN = 1\r\nTAKEN = 0.4\r\n"


def test_the_shipped_switch_and_setting_are_the_ones_a_runner_can_turn():
    text = (ROOT / "generation" / "seed_assessment.py").read_text(encoding="utf-8")
    assert re.search(r"(?m)^SHORT_DATED_ON = False\b", text) and re.search(r"(?m)^SHORT_DATED_CHANCE: float \| None = None\b", text)
    steps = yaml.safe_load(ci_seeds.ROOT.joinpath(".github/workflows/seed-runs.yml").read_text(encoding="utf-8"))["jobs"]["compare"]["steps"]
    said = [next((w for w in ("switch", "setting", "compare") if f"ci_seeds.py {w} " in s.get("run", "")), None) for s in steps]
    assert [w for w in said if w] == ["switch", "setting", "compare"]
