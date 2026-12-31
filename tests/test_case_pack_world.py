"""Disaster 1 through the retailers' own seeder and the plant's own calendar, on po_world's made-up sales. No database, no world of any seed.

One build with the switch on, read as rows: what each part of seed_case_pack.py does once the writers have run."""
from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import bucket3 as b3  # noqa: E402
import disaster_1_linked as linked  # noqa: E402
import po_world as w  # noqa: E402
import seed_case_pack as k  # noqa: E402
import seed_config as c  # noqa: E402
import seed_deductions  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_orders  # noqa: E402
import seed_payment_carry  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
import seed_plant_stockouts as plant  # noqa: E402
import seed_retailer as r  # noqa: E402
import seed_shared  # noqa: E402

S, SPENT = k.SCRIPTED, 2600                       # a run seed already used up
SKU = "CHP-SC-006-S"
A_WEEK, STORES = 900, 1100                        # made up: every size's units a week at an account, and Walmart's stores
MOVED_FROM = date(2024, 6, 15)                    # the plant's own week of the size that year, by hand


def made_up(accounts) -> dict:
    out = {}
    for a in accounts:
        skus = [p for p in c.ALL_SKUS + c.CLUB_SKUS if w._plan.__globals__["takes"](a, p)]
        out[a] = seed_orders.Sales(a, {p["sku"]: {e: A_WEEK - 20 * j for e in seed_orders.week_ends() if p["available_from"] < e < c.DISCONTINUED.get(p["sku"], date.max)}
                                       for j, p in enumerate(skus)}, {p["sku"]: p["available_from"] for p in skus},
                                   {p["sku"]: c.DISCONTINUED[p["sku"]] for p in skus if p["sku"] in c.DISCONTINUED})
    return out


def build(mp, pick=None) -> dict:
    """`pick`: the loads that ship over beside the disaster, chosen from every line that may; none without it."""
    mp.setattr(c, "RUN_SEED", SPENT)
    mp.setattr(k, "CASE_PACK_ON", True)
    mp.delenv(inj.WORLD_VAR, raising=False)
    for m, names in ((k, ("_SETTLED", "_READY", "_CUTS", "_DEDUCTION", "_LINES")), (plant, ("_CALENDAR", "_STANDING", "_SERVED"))):
        for name in names:
            mp.setattr(m, name, getattr(m, name))
    everyone = [x["retailer_id"] for x in c.RETAILERS]
    sales, plans = made_up(everyone), {}

    def ordered(_cur, accounts, price, sales_=None, surge=k.surge, **given):
        own, surge, out = given.get("sales") or sales, given.get("surge") or surge, []
        for a in accounts:
            key = a, id(own[a]), surge(a)
            if key not in plans:
                plans[key] = own[a], seed_orders.plan_account(c.init_rng(100 + everyone.index(a)), a, own[a], lambda s, d, a=a: price(a, s, d), surge=surge(a))
            out += [(a, o) for o in plans[key][1]]
        return sorted(out, key=lambda x: (x[1].day, x[0], x[1].ship_to))
    mp.setattr(r, "wholesale_orders", ordered)

    # step 2.4, with the reads in hand
    stores = [("S", "TX", f"S{i:04d}") for i in range(STORES)]
    weeks = [e for e in seed_orders.week_ends() if e.year == 2024]
    total = sales[k.WALMART].units[SKU]
    rows = {(s, e): (n := int(total[e] * (i + 1) // STORES) - int(total[e] * i // STORES), n * 700) for e in weeks for i, (*_, s) in enumerate(stores)}
    drift = r.stale_cells()

    def life(now, surge):
        units = defaultdict(int)
        for (_, e), (n, _) in now.items():
            units[e] += n
        mine = replace(sales[k.WALMART], units={**sales[k.WALMART].units, SKU: {**total, **units}})
        life.sales = mine
        return [o for _, o in r.standing_pos(None, drift, [k.WALMART], sales={k.WALMART: mine}, surge=lambda _a: surge)]
    found, changed = k.choose(SKU, 1, life, stores, seed_orders.ship_tos("Walmart", 1, r.realism_bundle.load()), rows)
    k.settle_on(found)
    sales[k.WALMART] = life.sales

    # the plant's calendar, the size out by its own draw in one week of the year
    def drawn(s, day):
        return s == SKU and plant.week_ending(day) == MOVED_FROM
    mp.setattr(plant, "drawn", drawn)
    mp.setattr(cal.resolve, "__defaults__", (drawn, *cal.resolve.__defaults__[1:]))            # it holds the plant's own draw as its default
    retailers = r.standing_pos(None, drift)
    who = {cal.seed_over_ship.order_id("retailer", i): a for i, (a, _) in enumerate(retailers, 1)}
    standing = cal.standing([o for _, o in retailers], [], [], w.online_sales())
    mp.setattr(cal.seed_over_ship, "ON", bool(pick))
    mp.setattr(cal.seed_over_ship, "_SETTLED", None)
    loads = pick(cal.over_shipped(([(cal.SHARE_ACCOUNT[a], o) for a, o in retailers], [], []))) if pick else None
    verdicts = cal.settle(standing, set(seed_orders.week_ends()), [], loads, who=who)

    mp.setattr(r.seed_price_inversion, "INVERSION_ON", False)     # no own site here, so no shop of disaster 2's
    cur = w.Cursor()
    seed_shared.seed_retailer_deduction_codes(cur, c.init_rng(1))
    seed_shared.seed_retailer_rules(cur, c.init_rng(2))
    mp.setattr(r.psycopg2, "connect", lambda *_a, **_k: w.Connection(cur))
    mp.setattr(r.psycopg2.extras, "execute_values", lambda *_a, **_k: None)
    mp.setattr(r, "populate_truth", lambda _conn, table, columns, rows_: cur.tables[f"truth.{table}"].extend(dict(zip(columns, x)) for x in rows_))
    mp.setattr(seed_payment_carry, "execute_values", lambda *_a, **_k: None)      # as po_world.build: the rows name their payment already
    mp.setattr(seed_payment_carry, "populate_truth", r.populate_truth)
    r.main()
    short, billed, year = defaultdict(list), defaultdict(float), {o["order_id"]: int(o["po_date"][:4]) for o in cur.tables["raw.retailer_orders"]}
    price = {(x["order_id"], x["sku"]): float(x["unit_price"]) for x in cur.tables["raw.retailer_order_lines"]}
    order = {s["shipment_id"]: s["order_id"] for s in cur.tables["raw.retailer_shipments"]}
    for x in cur.tables["raw.retailer_shipment_lines"]:
        at = order[x["shipment_id"]]
        billed[year[at]] += int(x["units_shipped"]) * price[at, x["sku"]]
        if int(x["units_shipped"]) < int(x["units_ordered"]):
            short[x["shipment_id"]].append(x["sku"])
    base = seed_deductions.pool_base(billed, w.ONLINE_GROSS, "retailer", r.realism_bundle.load())
    return dict(cur.tables, short=short, base=base, found=found, verdicts=verdicts, cuts=k._CUTS, took=k._DEDUCTION, standing=standing)


@pytest.fixture(scope="module")
def world():
    with pytest.MonkeyPatch.context() as mp:      # undone when the build fails too, or every later test runs on what it left
        yield build(mp)


def lines(world):
    order = {o["order_id"]: o for o in world["raw.retailer_orders"]}
    return [(order[x["order_id"]], x) for x in world["raw.retailer_order_lines"]]


def week(o):
    return plant.week_ending(date.fromisoformat(o["po_date"]))


def test_one_line_carries_the_wrong_cost_and_it_is_the_centers(world):
    low = [(o, x) for o, x in lines(world) if x["sku"] == SKU and float(x["po_unit_price"]) == k.wrong_cost(SKU)]
    (o, x), = low
    assert (o["retailer_id"], date.fromisoformat(o["po_date"])) == (k.WALMART, world["found"].order[0])
    assert float(x["unit_price"]) > 5 * float(x["po_unit_price"])                              # the invoice keeps the list


def test_the_deduction_is_its_received_units_and_truth_names_it_once(world):
    (o, x), = [(o, x) for o, x in lines(world) if x["sku"] == SKU and float(x["po_unit_price"]) == k.wrong_cost(SKU)]
    shipment = next(s["shipment_id"] for s in world["raw.retailer_shipments"] if s["order_id"] == o["order_id"])
    received = next(int(x["units_received"]) for x in world["raw.retailer_receipt_lines"] if (x["shipment_id"], x["sku"]) == (shipment, SKU))
    d = next(d for d in world["raw.retailer_deductions"] if d["deduction_id"] == world["took"])
    assert received and d["order_id"] == o["order_id"] and (d["deduction_type"], d["deduction_date"]) == ("pricing_error", "2024-09-09")
    assert float(d["amount"]) == k.shortfall(SKU, float(x["unit_price"]), received)
    truth = [t for t in world["truth.deduction_errors"] if t["error_type"] == k.STREAM]
    assert [(t["deduction_id"], t["actor"], t["sku"]) for t in truth] == [(world["took"], "cinderhaven_staff", SKU)]
    assert len({d["deduction_id"] for d in world["raw.retailer_deductions"]}) == len(world["raw.retailer_deductions"])


# ---------------------------------------------------------------- the rows its deduction took the place of (ruling 20261225-1300)
def answers(world, taken=None):
    """linked.mix_failed's `ask`, on what the seeder wrote."""
    amount = {d["deduction_id"]: d["amount"] for d in world["raw.retailer_deductions"]}
    rows = [(t["pool"], t["deduction_type"], t["amount"], date.fromisoformat(t["deduction_date"]), t["deduction_id"]) for t in world["truth.displaced_deductions"]]
    return {linked.TAKEN_SQL: rows if taken is None else taken,
            linked.DUE_SQL: [(amount[t["deduction_id"]],) for t in world["truth.deduction_errors"] if t["error_type"] == k.STREAM]}


def structural(world):
    """bucket3.structural_with_ids' rows, off what the seeder wrote."""
    named = {t["deduction_id"] for t in world["truth.deduction_errors"]}
    short = {s["order_id"] for s in world["raw.retailer_shipments"] if s["shipment_id"] in world["short"]}
    return [(d["deduction_id"], d["deduction_type"], float(d["amount"]), date.fromisoformat(d["deduction_date"])) for d in world["raw.retailer_deductions"]
            if d["deduction_id"] not in named and not (d["deduction_type"] == b3.seed_assessment.SHORT and d["order_id"] in short)]


def mix(world, taken=None, rows=None, due=None):
    """What fails of the retailers' mix, as the acceptance test reads it, the pool's base off what was invoiced."""
    said = answers(world, taken) | ({linked.DUE_SQL: [(due,)]} if due else {})
    return linked.mix_failed(structural(world) if rows is None else rows, lambda sql, _args: said[sql], world["base"], r.realism_bundle.load())


def test_the_mix_holds_with_the_rows_taken_put_back(world):
    assert mix(world) == [] and linked.TAKEN in mix(world, [])
    assert not {t["deduction_id"] for t in world["truth.displaced_deductions"]} & {t["deduction_id"] for t in world["truth.deduction_errors"] if t["error_type"] == k.STREAM}


def test_a_deduction_that_takes_a_third_of_the_year_fails_the_mix_until_its_rows_are_back(world):
    """This world's own is too small to show in the mix, whose limit is one deduction."""
    account = {d["deduction_id"]: d["retailer_id"] for d in world["raw.retailer_deductions"]}
    pool = [(i, account[i], "RO-1", None, kind, None, amount, str(day)) for i, kind, amount, day in structural(world)]
    pool += [(f"back {n}", k.WALMART, "RO-1", None, kind, None, float(v), str(day)) for n, (p, kind, v, day, _) in enumerate(answers(world)[linked.TAKEN_SQL]) if p == k.POOLS[0]]
    due = round(sum(d[6] for d in pool if d[1] == k.WALMART and d[7].startswith("2024")) / 3, 2)
    (left, _), taken = k.net((pool, []), due)
    rows = [(d[0], d[4], d[6], date.fromisoformat(d[7])) for d in left]
    said = [(p, kind, amount, date.fromisoformat(day), i) for p, _, kind, day, amount, i in k.displaced(taken, {id(d): d[0] for d in left})]
    assert mix(world, said, rows, due) == [] and mix(world, [], rows, due) == [linked.TAKEN, linked.MIX]
    assert all(mix(world, said[:n] + said[n + 1:], rows, due) for n in range(len(said)))


def test_one_row_left_out_of_the_rows_taken_is_found(world):
    rows = answers(world)[linked.TAKEN_SQL]
    assert all(linked.TAKEN in mix(world, rows[:n] + rows[n + 1:]) for n in range(len(rows)))


def test_a_rest_that_is_no_row_is_found(world):
    rows = answers(world)[linked.TAKEN_SQL]
    assert linked.TAKEN in mix(world, [(k.POOLS[0], *rows[0][1:4], "RD-none"), *rows[1:]])


def test_with_the_switch_off_no_row_is_taken(world, monkeypatch):
    monkeypatch.setattr(k, "CASE_PACK_ON", False)
    assert linked.TAKEN in mix(world)                                          # rows there with no disaster to take them
    assert linked.mix_failed([], lambda *_: [], {y: 0 for y in (2023, 2024, 2025)}, r.realism_bundle.load()) == []


def test_the_moved_week_is_the_plants_and_the_old_one_is_not(world):
    assert world["cuts"] == S.plant_week
    assert {e for e, why in world["verdicts"][SKU].items() if why is None} == {S.plant_week}


def test_walmart_is_served_and_the_two_chains_are_cut_and_then_short(world):
    sent = {(s["shipment_id"], s["sku"]): int(s["units_shipped"]) for s in world["raw.retailer_shipment_lines"]}
    shipment = {s["order_id"]: s["shipment_id"] for s in world["raw.retailer_shipments"]}
    there = [(o, x) for o, x in lines(world) if x["sku"] == SKU and week(o) == S.plant_week and x["is_cancelled"] in ("f", "False", "false") and o["cancelled_date"] is None]
    walmart = [(o, x) for o, x in there if o["retailer_id"] == k.WALMART]
    others = [(o, x) for o, x in there if o["retailer_id"] in (k.KROGER, k.SPROUTS)]
    assert walmart and all(sent[shipment[o["order_id"]], SKU] == int(x["units_ordered"]) > 0 for o, x in walmart)
    assert others and all(int(x["units_current"]) > 0 == sent[shipment[o["order_id"]], SKU] for o, x in others)            # an ordinary plant short of the rest
    last = {o["order_id"]: max((v for v in world["raw.po_revisions"] if (v["order_id"], v["sku"]) == (o["order_id"], SKU)), key=lambda v: int(v["revision_number"])) for o, _ in others}
    for o, x in others:
        v = last[o["order_id"]]
        assert (v["revision_type"], v["reason_code"], v["initiated_by"]) == ("cut", "allocation_shortage", "cinderhaven")
        assert int(v["units_after"]) == int(x["units_current"]) == k.cut_to(o["order_id"], int(v["units_before"])) and .1 <= 1 - int(v["units_after"]) / int(v["units_before"]) <= .5
    assert not [v for v in world["raw.po_revisions"] if v["revision_type"] == "cut" and v["units_after"] == "0"]            # no ordinary cut takes a line to none
    assert set(k._LINES) == {o["order_id"] for o, _ in others}


def test_costing_will_read_the_orders_the_calendar_was_settled_on(world):
    sales = defaultdict(list)
    for o, x in lines(world):
        if int(x["units_current"]) > 0:
            sales[x["sku"]].append(dict(sold_on=date.fromisoformat(o["po_date"]), channel="retailer", units=int(x["units_current"])))
    for x in w.online_sales():
        sales[x["sku"]].append(x)
    plant.check(sales)
    (o, x) = next((o, x) for o, x in lines(world) if o["retailer_id"] == k.WALMART and int(x["units_current"]) > 0)
    sales[x["sku"]].append(dict(sold_on=date.fromisoformat(o["po_date"]), channel="retailer", units=12))
    with pytest.raises(RuntimeError, match="settled on other orders"):
        plant.check(sales)
