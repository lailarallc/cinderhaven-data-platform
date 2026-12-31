"""Generator parity (plan U15): the generated world reproduces the spec generators' printed outputs.

Every key every entry function returns has a route in parity_routes.json, and
a key with none fails (the coverage test). A route is one of:
- `arm`: an exact or draw arm in this file, named by its test;
- `owed`: an arm pre-registered here, its class, assertion and writer unit
  fixed before generation; the writer writes it as SQL when it gives the table
  the shape the assertion reads. While the vendored plan marks the writer
  not DONE the row is red by design; once DONE, an owed route fails here;
- `suite`: checked by another named suite and assertion (the landings table's
  Suite column), its writer named;
- `unread`: read by no seeder, with why.
Each key is classed as exact or a draw by the generator's own form, never by
what generation produces. The keys that land in truth stay with the R7 ledger
suite, so this file never reads truth. The four ladder checks ask the generator which lines it keyed at a wrong
tier (tests/right_price.py), which truth holds too: their problems name an account and a year and never a gap.

Perturbation: every bundle output a seeder reads, moved one unit in a patched
bundle, must change that seeder's planned rows (the probe method).
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))
import amazon_gap  # noqa: E402
import own_site  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config  # noqa: E402
import seed_costing  # noqa: E402
import trial_lists  # noqa: E402

HERE = Path(__file__).resolve().parent
ROUTES = json.loads((HERE / "parity_routes.json").read_text(encoding="utf-8"))
UNITS = json.loads((ROOT / "vendor" / "realism" / "unit_status.json").read_text(encoding="utf-8"))
AP = realism_bundle.AP_SCHEDULE


@pytest.fixture(scope="module")
def bundle():
    return realism_bundle.load()


# ---------------------------------------------------------------- coverage
def keys(outputs) -> set[str]:
    """Every key the entry functions return: each printed entry, each series, the pinned trial."""
    out = set()
    for gen, o in outputs["generators"].items():
        for anchor, labels in o["printed"].items():
            out |= {"|".join((gen, "printed", anchor, label)) for label in labels}
        out |= {f"{gen}|series|{name}" for name in o.get("series", {})}
        if "trial" in o:
            out.add(f"{gen}|trial")
    return out


def route_problems(keyset, routes, units, module) -> list[str]:
    bad = [f"no route: {k}" for k in sorted(keyset - set(routes))]
    bad += [f"route for a key no entry function returns: {k}" for k in sorted(set(routes) - keyset)]
    for k, r in sorted(routes.items()):
        kind = r.get("route")
        if kind == "arm" and not callable(getattr(module, r.get("test", ""), None)):
            bad.append(f"{k}: its arm {r.get('test')} is not in this file")
        elif kind in ("owed", "suite") and not (r.get("writer") in units and r.get("assertion")):
            bad.append(f"{k}: a {kind} route names no window unit and assertion")
        elif kind == "owed" and r.get("class") not in ("exact", "draw", "tolerance"):
            bad.append(f"{k}: an owed arm is classed exact, draw or tolerance")
        elif kind == "unread" and not r.get("why"):
            bad.append(f"{k}: an unread key says why")
        elif kind not in ("arm", "owed", "suite", "unread"):
            bad.append(f"{k}: no such route {kind!r}")
    return bad


def test_every_key_every_entry_function_returns_has_a_route(bundle):
    assert route_problems(keys(bundle.outputs), ROUTES, UNITS, sys.modules[__name__]) == []


def test_a_key_added_to_an_entry_function_with_no_route_fails_the_coverage_test(bundle):
    added = keys(bundle.outputs) | {"group9_ledger|printed|A9.11|a new entry"}
    assert route_problems(added, ROUTES, UNITS, sys.modules[__name__]) == [
        "no route: group9_ledger|printed|A9.11|a new entry"]


def test_a_writer_that_has_landed_leaves_no_owed_arm():
    landed = sorted({r["writer"] for r in ROUTES.values() if r["route"] == "owed" and UNITS[r["writer"]]["done"]})
    assert landed == [], f"{landed} are DONE in the vendored plan; write their owed arms as tests here"


#: The owed arms as U15 registered them (owner, 2026-11-15): a list that only shrinks, each tied to the unit that
#: creates its columns and turned into SQL when that unit lands. Only ever lower a count.
OWED_CEILING = {"U7": 0, "U9": 0, "U10": 26, "U13": 0}   # U9 86 -> 27 -> 0: its close-out's arms (2026-12-15), then
# A9.16 / A3.01's three as SQL and A10.07 / A10.19's 24 to U10 with the slipped runs (owner, 2026-12-16). U10 67 -> 52: the own site's 12 and the
# fill figures the 30-seed gates are centred on (2026-12-24); -> 50, A9.11's days to pay; -> 39, bucket 3's mix and amounts, already judged; -> 36, scored fill; -> 32, the trial, first orders and the stock; -> 26, A9.12's cash cycle


def test_the_owed_arms_only_shrink():
    owed = {}
    for r in ROUTES.values():
        if r["route"] == "owed":
            owed[r["writer"]] = owed.get(r["writer"], 0) + 1
    over = {u: (n, OWED_CEILING.get(u, 0)) for u, n in owed.items() if n > OWED_CEILING.get(u, 0)}
    assert over == {}, f"owed arms beyond the ceiling (now, ceiling): {over}; an owed arm leaves as SQL, never joins"
    assert sum(OWED_CEILING.values()) == 26  # contract: not a registry value -- U15's 142, less U7's 8, U9's 62, U13's 5, U10's 35


def test_the_paid_date_rule_is_on_once_u9_lands():
    """Off until U9 rebuilds the invoices from the ledger's purchases (owner, 2026-11-15); U9 turns it on."""
    assert seed_costing.PAID_DATES_FROM_LEDGER or not UNITS["U9"]["done"]


# ---------------------------------------------------------------- perturbation
def _invoices():
    """A fixed invoice set across the window, mixed sizes, so a moved run or share moves whole invoices."""
    rows, d, n = [], date(2022, 12, 20), 0
    while d < date(2026, 1, 1):
        n += 1
        rows.append((f"SINV-{n:06d}", "SUP-COPACK-01", f"RUN-{n:05d}", d, None, None, "copack",
                     1000.0 + 37.0 * (n % 23), 0.0, 0.0, 0.0))
        d += timedelta(days=3)
    return rows


def _moved(b):
    """Each output seed_costing reads through the bundle, moved one unit (a day; a day of DPO or terms; one AP-run
    day of the month; $0.01M of a part-held run's held)."""
    sched = b.ap_schedule()
    return {
        "the AP-run schedule's days": b.patched(("printed",) + AP, [dict(r, day=r["day"] + timedelta(1))
                                                                    for r in sched]),
        # $0.01M at each part-held run: a $1K move falls below one whole invoice of the fixture and moves nothing
        "the AP-run schedule's held": b.patched(("printed",) + AP, [dict(r, held=r["held"] + 0.01) if r["held"] > 0
                                                                    else r for r in sched]),
        "A9.11's DPO": b.patched(("constant", "group9_ledger", "DPO"), b.constant("group9_ledger", "DPO") + 1),
        "A9.11's AP-run days": b.patched(("constant", "group9_ledger", "AP_RUN_DAYS"), (2, 17)),
        "A9.11's co-packer terms": b.patched(("constant", "group10_floors", "SUPPLIER_TERMS"),
                                             dict(b.constant("group10_floors", "SUPPLIER_TERMS"), **{
                                                 "co-packers": b.supplier_terms("co-packers") + 1})),
    }


@pytest.mark.parametrize("output", ["the AP-run schedule's days", "the AP-run schedule's held", "A9.11's DPO",
                                    "A9.11's AP-run days", "A9.11's co-packer terms"])
def test_each_output_seed_costing_reads_moves_its_planned_rows(bundle, output):
    import seed_costing
    if "AP-run days" in output:      # a moved run day must still find a run in the ledger's schedule
        sched = [dict(r, day=r["day"] + timedelta(1)) for r in bundle.ap_schedule()]
        base = bundle.patched(("printed",) + AP, sched)
        moved = base.patched(("constant", "group9_ledger", "AP_RUN_DAYS"), (2, 17))
        assert seed_costing.plan(moved, _invoices()) != seed_costing.plan(base, _invoices())
        return
    assert seed_costing.plan(_moved(bundle)[output], _invoices()) != seed_costing.plan(bundle, _invoices())


def test_the_co_packers_terms_move_their_supplier_rows(bundle):
    p = bundle.patched(("constant", "group10_floors", "SUPPLIER_TERMS"),
                       dict(bundle.constant("group10_floors", "SUPPLIER_TERMS"), **{"co-packers": 31}))
    products = {"S1": {"product_line": "Sauces"}}
    assert seed_costing.build_suppliers(products, p) != seed_costing.build_suppliers(products, bundle)


# ---------------------------------------------------------------- U15's exact arm: paid dates
def paid_date_problems(bundle, rows) -> list[str]:
    """rows: (invoice_id, supplier_id, invoice_date, due_date, paid_date, goods, surcharge, moq, credit) as written.

    Exact: each paid date equals the one the daily ledger's schedule and U18's oldest-first rule give. Then, read
    from the rows alone, each is a run day of the schedule (or the invoice's own run past the window), never before
    the invoice's run, and at every run the invoices paid are older than every invoice left waiting. An invoice the
    ledger orders cash-in-advance after a release (A10.07) is paid the day it is raised, outside the queue. Co-pack and
    materials invoices share the queue (owner, 2026-12-10), so the rows are both classes."""
    import seed_costing
    bad = []
    given = [(i, sid, None, d, None, None, "copack", g, s, m, c) for i, sid, d, _, _, g, s, m, c in rows]
    want = {r[0]: (r[4], r[5]) for r in seed_costing.plan(bundle, given)}
    days = [r["day"] for r in bundle.ap_schedule()]
    last = days[-1]
    role = {v: "co-pack " + k for k, v in seed_costing.COPACKER_ID.items()} | {seed_costing.MATERIALS_ID: "materials"}
    advance = {(d["day"], c) for d in bundle.copack_purchases()["days"] for c in d["cia"]}
    advance |= {(d["day"], "materials") for d in bundle.materials_purchases()["days"] if d["cia"]}
    ahead = {i for i, sid, d, *_ in rows if (d, role.get(sid, "")) in advance}
    rows = [(i, d, due, paid) for i, _sid, d, due, paid, *_ in rows]
    for i, d, due, paid in rows:
        if (due, paid) != want[i]:
            bad.append(f"{i}: due {due}, paid {paid}; the ledger gives due {want[i][0]}, paid {want[i][1]}")
        if i in ahead:
            if paid != d:
                bad.append(f"{i}: ordered cash-in-advance on {d}, paid {paid}")
            continue
        run = bundle.ap_run(d)
        if paid < run:
            bad.append(f"{i}: paid {paid}, before its AP run {run}")
        if paid not in days and not (run > last and paid == run):
            bad.append(f"{i}: paid {paid}, not an AP run of the ledger's schedule")
    rows = [r for r in rows if r[0] not in ahead]
    order = {i: (d, i) for i, d, *_ in rows}
    run_of = {i: bundle.ap_run(d) for i, d, *_ in rows}
    paid_of = {r[0]: r[3] for r in rows}
    for day in days:
        due_by = [i for i in paid_of if run_of[i] <= day and paid_of[i] >= day]
        paid_now = [order[i] for i in due_by if paid_of[i] == day]
        waiting = [order[i] for i in due_by if paid_of[i] > day]
        if paid_now and waiting and max(paid_now) > min(waiting):
            bad.append(f"{day}: paid {max(paid_now)[1]} while the older {min(waiting)[1]} waits")
    return bad


def _written(db):
    with db.cursor() as cur:
        cur.execute("SELECT invoice_id, supplier_id, invoice_date, due_date, paid_date, goods_amount, freight_surcharge, moq_fee, "
                    "short_ship_credit FROM costing.fct_supplier_invoices WHERE invoice_type IN ('copack', 'materials') "
                    "ORDER BY invoice_id")
        return cur.fetchall()


@pytest.mark.db
def test_every_copack_invoice_is_paid_on_the_daily_ledgers_schedule(db, bundle):
    rows = _written(db)
    assert rows, "costing.fct_supplier_invoices holds no copack invoice"
    assert paid_date_problems(bundle, rows) == []


def test_one_invoice_paid_a_day_off_the_ledger_fails_the_arm(bundle):
    import seed_costing
    given = _invoices()[:200]
    planned = seed_costing.plan(bundle, given)
    rows = [(r[0], r[1], r[3], r[4], r[5], r[7], r[8], r[9], r[10]) for r in planned]
    assert paid_date_problems(bundle, rows) == []
    i, sid, d, due, paid, *rest = rows[57]
    rows[57] = (i, sid, d, due, paid + timedelta(1), *rest)
    assert any(p.startswith(f"{i}:") for p in paid_date_problems(bundle, rows))


# ---------------------------------------------------------------- U9: the ledger's worst days, and the slipped runs
def worst_days_problems(bundle, rows) -> list[str]:
    """rows: (invoice_id, supplier_id, invoice_date, paid_date). No co-pack or materials invoice is past the noted
    ledger's worst days (owner, 2026-11-15 and 2026-12-10), counted as the ledger counts them: an invoice held past
    its AP run is past terms by its last day open less its invoice day less A9.11's terms for its class, against the
    ledger's worst for its co-packer, or the materials, in that day's window year. An invoice paid at its own run is
    not held, as in the ledger."""
    import seed_costing
    role = {v: k for k, v in seed_costing.COPACKER_ID.items()} | {seed_costing.MATERIALS_ID: "materials"}
    worst = dict(bundle.copack_purchases()["max_past"], materials=bundle.materials_purchases()["max_past"])
    terms = {r: bundle.supplier_terms("ingredients" if r == "materials" else "co-packers") for r in worst}
    bad = []
    for i, sid, d, paid in rows:
        if paid <= bundle.ap_run(d):
            continue
        last_open = paid - timedelta(1)
        past, t = (last_open - d).days - terms[role[sid]], last_open.year - YEARS[0]
        if 0 <= t < 3 and past > worst[role[sid]][t]:
            bad.append(f"{i}: {past} days past terms in {last_open.year}, the ledger's worst {worst[role[sid]][t]}")
    return bad


def test_an_invoice_a_day_past_the_ledgers_worst_fails_the_arm(bundle):
    import seed_costing
    planned = seed_costing.plan(bundle, _ledger_invoices(bundle))
    rows = [(r[0], r[1], r[3], r[5]) for r in planned]
    assert worst_days_problems(bundle, rows) == []
    for materials, owed in ((False, bundle.copack_purchases()["max_past"]["larger"]),
                            (True, bundle.materials_purchases()["max_past"])):
        held = max((r for r in rows if r[3] > bundle.ap_run(r[2]) and (r[1] == seed_costing.MATERIALS_ID) == materials),
                   key=lambda r: (r[3] - r[2]).days)
        at_worst = held[2] + timedelta(bundle.supplier_terms("ingredients" if materials else "co-packers")
                                       + owed[held[3].year - YEARS[0]] + 1)   # last open on the ledger's worst day
        for late, caught in ((0, False), (1, True)):
            moved = list(rows)
            moved[rows.index(held)] = held[:3] + (at_worst + timedelta(late),)
            assert bool(worst_days_problems(bundle, moved)) is caught, (materials, late)


def test_fees_ahead_of_the_cut_do_not_hold_an_invoice_past_the_ledgers_worst(bundle):
    """The ledger pays goods; a fee rides with its invoice. Seed 12 put fees on the queue ahead of a held run's cut
    and one materials invoice waited a run, a day past the ledger's worst: the room is measured in goods."""
    import seed_costing
    inv = _ledger_invoices(bundle)
    # $20K on each invoice raised after the 15th: under room measured in invoice dollars, three invoices breach
    inv = [r[:8] + (Decimal("20000.00"),) + r[9:] if r[3].day > 15 else r for r in inv]  # contract: not a registry value -- a calendar half-month
    planned = seed_costing.plan(bundle, inv)
    assert worst_days_problems(bundle, [(r[0], r[1], r[3], r[5]) for r in planned]) == []


@pytest.mark.db
def test_no_copack_invoice_is_past_the_ledgers_worst_days(db, bundle):
    with db.cursor() as cur:
        cur.execute("SELECT invoice_id, supplier_id, invoice_date, paid_date FROM costing.fct_supplier_invoices "
                    "WHERE invoice_type = 'copack' ORDER BY invoice_id")
        rows = cur.fetchall()
    assert rows and worst_days_problems(bundle, rows) == []


@pytest.mark.db
def test_no_materials_invoice_is_past_the_ledgers_worst_days(db, bundle):
    with db.cursor() as cur:
        cur.execute("SELECT invoice_id, supplier_id, invoice_date, paid_date FROM costing.fct_supplier_invoices "
                    "WHERE invoice_type = 'materials' ORDER BY invoice_id")
        rows = cur.fetchall()
    assert rows and worst_days_problems(bundle, rows) == []


def slip_problems(bundle, runs) -> list[str]:
    """runs: (run_id, supplier_id, completed_date). Runs at a held co-packer complete no earlier than its release plus
    A5.29's co-pack lead: none completes on or after its A10.07 hold and before that day."""
    import seed_costing
    role = {v: k for k, v in seed_costing.COPACKER_ID.items()}
    hold = bundle.copack_purchases()["hold"]
    lead = timedelta(weeks=seed_costing.A529_LEAD_WEEKS["co"])
    bad = []
    for rid, sid, done in runs:
        if sid in role and hold[role[sid]][0] and hold[role[sid]][0] <= done < hold[role[sid]][1] + lead:
            bad.append(f"{rid} at {sid} completes {done}, inside its hold {hold[role[sid]][0]} to the release "
                       f"{hold[role[sid]][1]} plus {lead.days} days")
    return bad


def test_a_run_completing_inside_the_hold_fails_the_arm(bundle):
    hold = bundle.copack_purchases()["hold"]["larger"]
    assert hold[0], "the noted ledger holds no co-packer"
    assert slip_problems(bundle, [("RUN-1", "SUP-COPACK-01", hold[0] - timedelta(1))]) == []
    assert slip_problems(bundle, [("RUN-1", "SUP-COPACK-01", hold[1])])
    assert slip_problems(bundle, [("RUN-1", "SUP-ING-01", hold[1])]) == []


# The slip's database arm waits for seed_costing.SLIP_HELD_RUNS: sales do not fall during the hold (2026-12-10).


# ---------------------------------------------------------------- the costing checks 2 and 3 (owner, 2026-12-10)
#: Checks 2 and 3's room, a window year at a time: $1K (owner, 2026-12-10 and 2026-12-24)
ROOM = 1000.0
COPACK_LOTS_SHOWS = "co-pack invoices off the co-packed lots' cost, by window year:"


def _class_of(sid):
    return "materials" if sid == seed_costing.MATERIALS_ID else "co-pack" if sid in seed_costing.COPACKER_ID.values() \
        else None


def ledger_problems(bundle, rows) -> list[str]:
    """Check 2: rows (supplier_id, invoice_date, goods). "Supplier invoices match the ledger within $1K a year in total"
    (owner, 2026-12-24; until then each class matched alone). The co-packers bill the world's own lots (check 3), so the
    materials supplier carries the rest of the ledger's spend; neither class alone is the ledger's."""
    want, got = {}, {}
    for d in bundle.copack_purchases()["days"]:
        want[d["day"].year] = want.get(d["day"].year, 0.0) + (d["larger"] + d["smaller"]) * 1e6
    for d in bundle.materials_purchases()["days"]:
        want[d["day"].year] = want.get(d["day"].year, 0.0) + d["materials"] * 1e6
    for _sid, day, goods in rows:
        got[day.year] = got.get(day.year, 0.0) + float(goods)
    return [f"{y}: invoiced ${got.get(y, 0.0):,.2f}, the ledger's ${want.get(y, 0.0):,.2f}"
            for y in sorted(set(want) | set(got)) if abs(got.get(y, 0.0) - want.get(y, 0.0)) > ROOM]


class _Same(dict):
    """bill_shares() for a world whose co-packed lots cost exactly what the ledger buys."""
    def __missing__(self, _key):
        return 1.0


def _ledger_invoices(bundle):
    inv = seed_costing.copack_invoices(bundle, [], {}, _Same())
    return inv + seed_costing.materials_invoices(bundle, [], len(inv), _Same())


def test_an_invoice_a_thousand_dollars_off_the_ledger_fails_check_2(bundle):
    rows = [(r[1], r[3], r[7]) for r in _ledger_invoices(bundle)]
    assert ledger_problems(bundle, rows) == []
    for cls in ("co-pack", "materials"):
        i = next(i for i, r in enumerate(rows) if _class_of(r[0]) == cls)
        # past the room by more than a year of cent rounding (365 days x half a cent, three suppliers)
        moved = rows[:i] + [rows[i][:2] + (rows[i][2] + ROOM + 6.0,)] + rows[i + 1:]
        assert [p.split(":")[0] for p in ledger_problems(bundle, moved)] == [str(rows[i][1].year)]
        assert ledger_problems(bundle, rows[:i] + rows[i + 1:]), cls     # a day's invoice missing


@pytest.mark.parametrize("times", [(0.6, 1.4), (1.5, 0.5), (1.0, 1.0)], ids=["less larger", "less smaller", "the ledger's"])
def test_a_worlds_own_lots_set_the_co_pack_bills_and_materials_carry_the_rest(bundle, monkeypatch, times):
    """Option A (owner, 2026-12-24): whatever the lots cost, checks 2 and 3 hold and every bill falls on a ledger day."""
    want = {}
    for d in bundle.copack_purchases()["days"]:
        for role, t in zip(("larger", "smaller"), times):
            want[role, d["day"].year] = want.get((role, d["day"].year), 0.0) + d[role] * 1e6 * t
    cost = {f"RUN-{r}-{y}": round(c, 2) for (r, y), c in want.items()}
    late = ("RUN-late", "s", seed_costing.COPACKER_ID["larger"], date(2025, 12, 1), date(2026, 1, 9), 1, "x")
    runs = [(f"RUN-{r}-{y}", "s", seed_costing.COPACKER_ID[r], date(y, 1, 1), date(y, 6, 1), 1, "x") for r, y in want] + [late]
    monkeypatch.setattr(seed_costing, "goods_billed", lambda _prices, run: cost.get(run[0], 5e5))
    share = seed_costing.bill_shares(bundle, runs, {})
    inv = seed_costing.copack_invoices(bundle, runs, {}, share)
    inv += seed_costing.materials_invoices(bundle, runs, len(inv), share)
    rows = [(r[1], r[3], r[7]) for r in inv]
    assert ledger_problems(bundle, rows) == []
    assert copack_lot_problems(rows, [(r[2], r[4], cost.get(r[0], 5e5)) for r in runs]) == []   # the 2026 run bills outside
    assert {r[3] for r in inv} <= {d["day"] for d in bundle.copack_purchases()["days"]}


@pytest.mark.db
def test_supplier_invoices_match_the_daily_ledger_within_1k_a_year_in_total(db, bundle):
    with db.cursor() as cur:
        cur.execute("SELECT supplier_id, invoice_date, goods_amount FROM costing.fct_supplier_invoices "
                    "WHERE invoice_type IN ('copack', 'materials')")
        rows = cur.fetchall()
    assert rows and ledger_problems(bundle, rows) == []


def copack_lot_problems(invoices, runs) -> list[str]:
    """Check 3: invoices (supplier_id, invoice_date, goods), runs (supplier_id, completed_date, lot_cost). The co-pack
    invoices equal the co-packed lots' cost window year by window year, within $1K, in every world (owner, 2026-12-24)."""
    years = range(YEARS[0], YEARS[-1] + 1)
    bill = {y: sum(float(g) for s, d, g in invoices if _class_of(s) == "co-pack" and d.year == y) for y in years}
    lots = {y: sum(float(c) for s, d, c in runs if _class_of(s) == "co-pack" and d.year == y) for y in years}
    return [f"{y}: invoiced ${bill[y]:,.2f}, lots ${lots[y]:,.2f}" for y in years if abs(bill[y] - lots[y]) > ROOM]


def test_co_pack_invoices_a_thousand_dollars_off_their_lots_fail_check_3():
    sid, d = seed_costing.COPACKER_ID["larger"], date(2024, 3, 1)
    inv, runs = [(sid, d, 5000.0)], [(sid, d, 5000.0), (seed_costing.MATERIALS_ID, d, 9000.0)]
    assert copack_lot_problems(inv, runs) == []
    assert copack_lot_problems(inv, [(sid, d, 3999.99)]) == ["2024: invoiced $5,000.00, lots $3,999.99"]


@pytest.mark.db
def test_co_pack_invoices_equal_the_co_packed_lots_cost(db):
    with db.cursor() as cur:
        cur.execute("SELECT supplier_id, invoice_date, goods_amount FROM costing.fct_supplier_invoices "
                    "WHERE invoice_type = 'copack'")
        inv = cur.fetchall()
        cur.execute("SELECT supplier_id, completed_date, lot_cost FROM costing.fct_production_runs")
        runs = cur.fetchall()
    bad = copack_lot_problems(inv, runs)
    assert inv and runs and not bad, COPACK_LOTS_SHOWS + " " + "; ".join(bad)

# ---------------------------------------------------------------- U7's exact arms on U8's tables (red until U10, U13)
YEARS = (2023, 2024, 2025)
#: group 9's component name -> raw.amazon_fees.fee_type
FEE_TYPES = {"referral": "referral", "fulfilment": "fba_fulfillment", "returnless": "returnless_refund",
             "storage": "storage", "inbound": "inbound_placement", "advertising": "advertising", "plan": "selling_plan"}
FEES = ("group9_ledger", "A9.01", "marketplace_fees(t)'s seven components by year, $M")
OWN_SITE = ("group8_dtc", "A8.02", "A8.02's own-site orders: one-time, S&S, then total, the row and group 8's doc")


def cents(dollars) -> int:
    return round(float(dollars) * 100)


def fee_problems(bundle, got: dict) -> list[str]:
    """got: {(year, fee_type): dollars}. Every component of every year, to the cent, and no other fee row."""
    parts = bundle.printed(*FEES)
    assert set(parts) == set(FEE_TYPES), "group 9's fee components changed"
    want = {(y, FEE_TYPES[k]): v * 1e6 for k, vs in parts.items() for y, v in zip(YEARS, vs)}
    return sorted(f"{k}: {got.get(k)} against {want.get(k)}" for k in set(want) | set(got)
                  if k not in want or k not in got or cents(got[k]) != cents(want[k]))


def ordered(bundle, account: str, t: int) -> float:
    """An account's order dollars in window year t (owner, 2026-12-21): A1.01 is shipped and invoiced gross, and orders
    are derived from it and the fill row, never typed. Its A1.01 dollars through A5.38's share, over A5.11's registered
    internal fill (generation/seed_ladder.order_dollars, recomputed here from the bundle). The exact arms below check
    that derivation; A1.01 read on shipped and invoiced dollars is the company-character suite's (CHANNELS)."""
    c = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    fill = bundle.constant("group10_floors", "A511_INTERNAL")[t] / 100.0
    return c("GROSS")[t] * (1 - c("S_DTC")) * c("SHARE")[account][t] / 100.0 * 1e6 / fill


def small_account_problems(bundle, got: dict) -> list[str]:
    """got: {year: dollars}. A5.38's small-account share of wholesale on A1.01's ladder, ordered over A5.11's fill
    (ordered), to the cent."""
    want = {y: ordered(bundle, "small", t) for t, y in enumerate(YEARS)}
    return sorted(f"{y}: {got.get(y)} against {want.get(y)}" for y in set(want) | set(got)
                  if y not in want or y not in got or cents(got[y]) != cents(want[y]))


#: The order tables' accounts, as group 9's SHARE names them.
WHOLESALE_ACCOUNT = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-REGIONAL": "Regional",
                     "RET-SPROUTS": "Sprouts", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE",
                     "DIST-DPI": "DPI"}


def wholesale_gross_problems(bundle, got: dict) -> list[str]:
    """got: {(account, year): dollars}, account as group 9's SHARE names it. The wholesale orders of every direct
    and distributor account in every window year are A1.01's ladder less DTC through A5.38's share, over A5.11's fill
    (ordered), to the cent; the small-account channel is its own arm (U7, on N37's tables). Costco's packs share one
    price, so its year can land only on a whole pack: it is held to the nearest one, which no plan of whole packs can
    beat."""
    c = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    want = {(a, y): ordered(bundle, a, t) for a in c("SHARE") if a != "small" for t, y in enumerate(YEARS)}
    return sorted(f"{a} {y}: off" for a, y in set(want) | set(got)          # never by how much: see right_price
                  if (a, y) not in want or abs(cents(got.get((a, y), 0)) - cents(want[(a, y)]))
                  > (cents(c("PRICE_CLUB")) // 2 if a == "Costco" and want[(a, y)] else 0))


def cent_evidence(target: int, prices: set) -> str:
    """What says whether an account-year's miss, in cents, is its price list's: the greatest common divisor of the year's
    right prices and what it leaves of the target. Whole units can only make a multiple of the divisor, so a
    remainder is a miss no plan avoids, and the nearest it can land is the smaller of the remainder and the rest. The gap itself
    is not told: it can be the world's drawn overbills."""
    step = math.gcd(*prices)
    if not step:
        return "no line stands"
    left = target % step
    return f"the line prices share a divisor of {step} cents, which leaves {left} of the target; nearest reachable {min(left, step - left)} away"


def order_type_problems(bundle, got: dict) -> list[str]:
    """got: {(year, 'one_time' | 'subscription'): orders}, each the whole number nearest group 8's count."""
    v = bundle.printed(*OWN_SITE)
    want = {(y, kind): round(v[3 * k + t]) for k, kind in enumerate(("one_time", "subscription"))
            for t, y in enumerate(YEARS)}
    return sorted(f"{k}: {got.get(k)} against {want.get(k)}" for k in set(want) | set(got) if want.get(k) != got.get(k))


def order_month_problems(bundle, got: dict) -> list[str]:
    """got: {(kind, 'YYYY-MM'): orders}. Each window month is group 8's count split into whole orders, so it is off by less than
    one; December 2022 is group 8's own, for the disputes that follow it, and is not in the data."""
    want = {(k, ym): n for k, months in bundle.series("monthly_orders").items() for ym, n in months.items() if int(ym[:4]) in YEARS}
    return [f"{k}: {got.get(k)} against {want.get(k)}" for k in sorted(set(want) | set(got))
            if k not in want or k not in got or abs(got[k] - want[k]) >= 1]


def test_a_month_an_order_off_missing_or_outside_the_window_fails(bundle):
    months = {(k, f"{y}-{m:02d}") for k in ("one_time", "subscription") for y in YEARS for m in range(1, 13)}
    series = bundle.series("monthly_orders")
    good = {(k, ym): round(series[k][ym]) for k, ym in months}
    assert order_month_problems(bundle, good) == []
    key, before = ("one_time", "2024-11"), ("one_time", "2022-12")
    for at, bad in ((key, {**good, key: good[key] + 1.5}), (key, {k: v for k, v in good.items() if k != key}), (before, {**good, before: 1})):
        [says] = order_month_problems(bundle, bad)
        assert says.startswith(f"{at}: ")


def _grouped(db, sql):
    with db.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def test_a_fee_a_cent_off_a_missing_one_and_an_extra_one_each_fail(bundle):
    good = {(y, FEE_TYPES[k]): v * 1e6 for k, vs in bundle.printed(*FEES).items() for y, v in zip(YEARS, vs)}
    assert fee_problems(bundle, good) == []
    k = (2024, "storage")
    assert fee_problems(bundle, {**good, k: good[k] + 0.011})
    assert fee_problems(bundle, {x: v for x, v in good.items() if x != k})
    assert fee_problems(bundle, {**good, (2024, "late_fee"): 1.0})


def test_an_empty_or_moved_small_account_channel_fails(bundle):
    good = {y: ordered(bundle, "small", t) for t, y in enumerate(YEARS)}
    assert small_account_problems(bundle, good) == []
    assert small_account_problems(bundle, {}) and small_account_problems(bundle, {**good, 2025: good[2025] + 1})


def test_a_failing_account_years_message_says_whether_its_price_list_is_the_cause():
    even = cent_evidence(425054927, {436, 548, 770})
    assert "divisor of 2 cents, which leaves 1 of" in even and "reachable 1 away" in even
    other = cent_evidence(425054927, {436, 547, 770})
    assert "divisor of 1 cents, which leaves 0 of" in other and "reachable 0 away" in other
    assert cent_evidence(100, set()) == "no line stands"


def test_no_problem_of_the_four_ladder_checks_says_by_how_much(bundle):
    """A gap can be the world's drawn overbills, and the logs are public (owner queue 20261223-1930)."""
    assert set(wholesale_gross_problems(bundle, {("Walmart", 2023): 123456.78})) >= {"Walmart 2023: off", "Sprouts 2024: off"}
    good = ladder_dollars(bundle)
    moved = account_table_problems({**good, "Sprouts": [v + 98765 for v in good["Sprouts"]]}, account_table(good), account_tolerance(bundle))
    assert moved and all(p.split(" column ")[1] in "123456" for p in moved)


def test_an_account_a_cent_off_the_ladder_or_missing_fails(bundle):
    c = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    good = {(a, y): ordered(bundle, a, t) for a in c("SHARE") if a != "small" for t, y in enumerate(YEARS)}
    assert wholesale_gross_problems(bundle, good) == []
    k = ("Walmart", 2024)
    assert wholesale_gross_problems(bundle, {**good, k: good[k] + 0.01})
    assert wholesale_gross_problems(bundle, {x: v for x, v in good.items() if x != k})
    k = ("Costco", 2025)
    assert wholesale_gross_problems(bundle, {**good, k: good[k] + c("PRICE_CLUB") / 2 - 0.01}) == []
    assert wholesale_gross_problems(bundle, {**good, k: good[k] + c("PRICE_CLUB")})
    assert wholesale_gross_problems(bundle, {**good, ("Costco", 2024): 0.01})


def test_the_account_table_holds_half_a_pack_at_costco_and_no_more(bundle):
    """The ladder's own dollars pass. Costco's 2025 off by just under half a pack passes on every account's share and
    index, and just over it fails. Half a pack anywhere else fails: each account alone, and Costco in a year it does not
    order in."""
    c = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    good, tol = ladder_dollars(bundle), account_tolerance(bundle)
    want, last = account_table(good), len(YEARS) - 1
    half = c("PRICE_CLUB") / 2 * bundle.constant("group10_floors", "A511_INTERNAL")[last] / 100.0

    def problems(account: str, packs: float, t: int = last) -> list[str]:
        moved = {a: list(v) for a, v in good.items()}
        moved[account][t] += packs * 2 * half
        return account_table_problems(moved, want, tol)
    assert problems("Costco", 0) == [] and problems("Costco", 0.499) == [] and problems("Costco", -0.499) == []
    for a in good:
        assert any(p.startswith(f"{a} column") for p in problems(a, 0.51)), a
        if a != "Costco":
            assert problems(a, 0.4), f"{a} is given Costco's half pack"
    idle = [t for t, v in enumerate(good["Costco"]) if not v]
    assert idle and all(problems("Costco", 0.4, t) for t in idle), "a year Costco does not order in is given a half pack"
    assert account_table_problems({a: v for a, v in good.items() if a != "KeHE"}, want, tol)


def test_only_costcos_own_cells_are_wider_than_the_tables_room(bundle):
    """What half a pack moves in another account's share is under the room the table always had."""
    tol = account_tolerance(bundle)
    wide = {(a, i) for a, row in tol.items() for i, t in enumerate(row) if t > TABLE_ROOM}
    last = len(YEARS) - 1
    assert wide == {("Costco", last), ("Costco", last + len(YEARS))}


def test_an_order_moved_between_the_types_fails(bundle):
    v = bundle.printed(*OWN_SITE)
    good = {(y, kind): round(v[3 * k + t]) for k, kind in enumerate(("one_time", "subscription"))
            for t, y in enumerate(YEARS)}
    assert order_type_problems(bundle, good) == []
    a, b = (2024, "one_time"), (2024, "subscription")
    assert order_type_problems(bundle, {**good, a: good[a] - 1, b: good[b] + 1})


# ---- U7's eight keys, each its own arm. A key's test reads no other key of the eight, so a moved figure fails its own.
G9 = "group9_ledger"
REFERRAL = (G9, "A11.22", "A11.22's referral blended over A11.03's mix, $K")
ACOS = (G9, "A11.30", "A11.30's ACoS point")
NON_PEAK = (G9, "A11.31", "A11.31's FBA fulfilment at the non-peak rate, which the row publishes beside it")
PER_JAR = (G9, "A11.31", "A11.31's fee a jar, weighted over A11.03's mix")
PACK_FEES = (G9, "A11.31", "A11.31's three pack fees, single / 2-pack / 3-pack")
PRICE_SHARE = (G9, "A11.31", "A11.31's fee a jar against A3.18's price, and its share of it, the plausibility anchor")
THREEPL = (G9, "A11.31", "A8.13's own-site 3PL on a one-time order and a jar, and A8.12's y1 parcel rate, in A11.31's "
                         "plausibility anchor")
PEAK = (G9, "A9.01", "A11.31's peak charge on the window's days")     # not one of the eight
CENT = 0.01
TABLE_ROOM = 1e-5  # contract: not a registry value -- A5.38's account table is printed in full; its room is rounding


def by_year(want, got: dict, tol) -> list[str]:
    """want and tol: a value a window year; got: {year: value}. A year outside the window is a problem too."""
    ok = lambda t, y: y in got and abs(float(got[y]) - want[t]) <= tol[t] + 1e-9  # noqa: E731
    return ([f"{y}: {got.get(y)} against {want[t]}" for t, y in enumerate(YEARS) if not ok(t, y)]
            + [f"{y}: outside the window" for y in sorted(set(got) - set(YEARS))])


def referral_problems(bundle, w: dict) -> list[str]:
    return by_year([k * 1e3 for k in bundle.printed(*REFERRAL)], w["referral"], [CENT / 2] * 3)


def acos_problems(bundle, w: dict) -> list[str]:
    """The advertising charged, as a share of the year's order value, within half a cent of the dollars."""
    [pct] = bundle.printed(*ACOS)
    return by_year([float(w["value"].get(y, 0)) * pct / 100 for y in YEARS], w["advertising"], [CENT] * 3)


def _non_peak(bundle, w) -> dict:
    """Fulfilment charged less the peak uplift, by year."""
    return {y: float(v) - bundle.printed(*PEAK)[YEARS.index(y)] * 1e6 for y, v in w["fulfilment"].items() if y in YEARS}


def non_peak_problems(bundle, w: dict) -> list[str]:
    return by_year([m * 1e6 for m in bundle.printed(*NON_PEAK)], _non_peak(bundle, w), [CENT] * 3)


def _real(bundle, y) -> tuple[float, float]:
    """U9's real units (spec Table D, signed 2026-12-04): Amazon's jars are each listed product's own units, and each
    pays its own A11.31 band. Returns the year's real units over sauce-equivalent units, and its fee a real unit over
    the 12 oz sauce's card fee, which A11.31 prints as the fee a jar. Both from the vendored generator, never from a
    printed key, so a moved printed figure still fails its arm."""
    g = bundle.constant(G9, "amazon_mix")(YEARS.index(y))
    return g["ratio"], g["fee"] / bundle.constant(G9, "fba_per_jar")()[0]


def per_jar_problems(bundle, w: dict) -> list[str]:
    """Non-peak dollars against whole real jars times the fee, at the year's mix over the card: jars are whole, so
    half a jar's fee is the room."""
    [fee] = bundle.printed(*PER_JAR)
    want = [w["jars"].get(y, 0) * fee * _real(bundle, y)[1] for y in YEARS]
    return by_year(want, _non_peak(bundle, w), [fee * _real(bundle, y)[1] / 2 + CENT for y in YEARS])


SAUCE = ("sauce", 0)      # A2.08's 12 oz jar, whose three pack fees A11.31 prints
#: {SKU: (kind, size index)} for the catalogue's sellable sizes
SIZE_OF = {p["sku"]: (p["kind"], p["size_index"]) for p in seed_config.ALL_SKUS + seed_config.LAUNCH_SKUS}


def size_fees(bundle, size) -> dict[int, float]:
    """{jars: A11.31's non-peak fee} for a listed size other than the 12 oz sauce: group 9's card at the pack's weight
    (its filled weight over the jars, with A11.03's multipack packaging) and the pack's price, as amazon_mix builds
    them (ruled by the reviewer, 2026-12-17)."""
    g9, g10 = (lambda n: bundle.constant(G9, n)), (lambda n: bundle.constant("group10_floors", n))
    lists, lb = g10("A330_LIST"), g9("PACK_LB")
    price = g9("AMAZON_PRICE") * float(lists[size[0]][size[1]]) / float(lists["sauce"][0])
    filled = g10("A220_WEIGHT")[size][2]
    return {n: g9("fba_large_standard")(round(n * filled * lb[n] / round(n * lb[1], 2), 2), price * n)[0] for n in lb}


def unlisted(bundle) -> set:
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    return {(kind, g10("A203_SIZE")[kind].index(oz)) for kind, oz in g10("amazon_unlisted")()}


def pack_fee_problems(bundle, w: dict) -> list[str]:
    """w["orders"]: (SKU, SKUs in the order, jars, in peak, fulfilment fee), distinct. An Amazon order is one pack of
    one listed size, so outside the peak window its fee is that pack's card fee to the cent: the 12 oz sauce's as
    A11.31 prints it, any other size's off group 9's card. Every sauce pack is sold, and some other size is."""
    printed = dict(enumerate(bundle.printed(*PACK_FEES), 1))
    off, cards, bad, sold = unlisted(bundle), {SAUCE: printed}, [], set()
    for sku, skus, j, peak, f in sorted(w["orders"]):
        size = SIZE_OF.get(sku)
        if skus != 1 or size is None or size in off:
            bad.append(f"{sku}: " + (f"an order of {skus} SKUs" if skus != 1 else "no catalogue size" if size is None
                                     else "a size Amazon does not list"))
            continue
        if size not in cards:
            cards[size] = size_fees(bundle, size)
        card = cards[size]
        if j not in card:
            bad.append(f"{sku}: a {j}-jar order")
        elif not peak:
            sold.add((size, j))
            if cents(f) != cents(card[j]):
                bad.append(f"{sku}: a {j}-jar order charged {f}, its card fee {card[j]:.2f}")
    return (bad + [f"no {j}-jar order of the 12 oz sauce" for j in printed if (SAUCE, j) not in sold]
            + ([] if {s for s, _ in sold} - {SAUCE} else ["no order of any size but the 12 oz sauce"]))


def price_share_problems(bundle, w: dict) -> list[str]:
    """Three figures: the fee a jar, the price a jar (jars are whole: half a jar's room), and the fee's share of it.
    The jars are real units and the price is A3.18's sauce-equivalent price, so each figure is read through _real."""
    fee, price, share = bundle.printed(*PRICE_SHARE)
    got, value = _non_peak(bundle, w), {y: float(v) for y, v in w["value"].items()}
    jars = [w["jars"].get(y, 0) for y in YEARS]
    r = [_real(bundle, y) for y in YEARS]
    return (by_year([j * fee * f for j, (_, f) in zip(jars, r)], got, [fee * f / 2 + CENT for _, f in r])
            + by_year([j / k * price for j, (k, _) in zip(jars, r)], value, [price / k / 2 + CENT for k, _ in r])
            + by_year([value.get(y, 0) * share / 100 * k * f for y, (k, f) in zip(YEARS, r)], got, [2 * CENT] * 3))


def threepl_problems(bundle, w: dict) -> list[str]:
    """The four figures, printed for year 1. No table holds a 3PL bill or a parcel bill (N-list has none), so the rates are the
    generator's own constants; the jars an order are the rows', by year. The parcel rate is checked against the ledger's only.

    w["site"]: {year: (one-time orders, jars' worth)}; the unit fee is on real units, at the ledger's units to a jar's worth
    (owner, 2026-12-22). Jars are whole, so half a jar a year is the room."""
    order, jars, each, parcel = bundle.printed(*THREEPL)
    c = lambda n: bundle.constant(G9, n)  # noqa: E731
    bad = []
    each_year = [(c("threepl_order")("one_time", t), c("JARS_PER_ORDER")["one_time"][t]) for t in range(len(YEARS))]
    for what, a, b in (("3PL an order", each_year[0][0], order), ("jars an order", each_year[0][1], jars)):
        if abs(a - b) > 1e-9:
            bad.append(f"year 1's {what} is {a}, printed {b}")
    for t, y in enumerate(YEARS):
        order, jars = each_year[t]
        each = order / jars if t else each
        n, got = w["site"].get(y, (0, 0))
        if not n:
            bad.append(f"{y}: no one-time order")
            continue
        j, room = got / n, 0.5 / n + 1e-9
        cost = c("PICK") + c("PACK_MATERIAL") + j * c("FR")("flat", t) * c("PER_UNIT")
        bad += [f"{y}: {what} {a} against {b}" for what, a, b, tol in (
            ("jars an order", j, jars, room), ("3PL an order", cost, order, room * c("PER_UNIT")),
            ("3PL a jar", cost / j, each, room * cost / j)) if abs(a - b) > tol]
    if abs(c("shipping_net")(0) * 100 - parcel) > 1e-9:
        bad.append(f"the parcel rate {parcel} against {c('shipping_net')(0)}")
    return bad


def fee_component_problems(bundle, w: dict) -> list[str]:
    return fee_problems(bundle, w["fees"])


EIGHT = {FEES: fee_component_problems, REFERRAL: referral_problems, ACOS: acos_problems, NON_PEAK: non_peak_problems,
         PER_JAR: per_jar_problems, PACK_FEES: pack_fee_problems, PRICE_SHARE: price_share_problems,
         THREEPL: threepl_problems}
EIGHT_IDS = ["components", "referral", "acos", "non_peak", "per_jar", "pack_fees", "price_share", "threepl"]


#: the 12 oz sauce, the 18 oz, and a refrigerated tub Amazon does not list
S12, S18, TUB = (next(s for s, k in SIZE_OF.items() if k == size) for size in (SAUCE, ("sauce", 1), ("condiment tub", 0)))


def _good(bundle) -> dict:
    """What the rows must say, built as a writer would: dollars to the cent, whole jars, whole orders."""
    fees = {(y, FEE_TYPES[k]): round(v * 1e6, 2) for k, vs in bundle.printed(*FEES).items() for y, v in zip(YEARS, vs)}
    col = lambda t: {y: fees[y, t] for y in YEARS}  # noqa: E731
    fee, price, _ = bundle.printed(*PRICE_SHARE)
    value = {y: round(v / (bundle.printed(*ACOS)[0] / 100), 2) for y, v in col("advertising").items()}
    orders = 20000
    return {"fees": fees, "referral": col("referral"), "advertising": col("advertising"),
            "fulfilment": col("fba_fulfillment"), "value": value,
            "jars": {y: round(v / price * _real(bundle, y)[0]) for y, v in value.items()},
            "orders": [(S12, 1, j, False, f) for j, f in enumerate(bundle.printed(*PACK_FEES), 1)]
            + [(S12, 1, 1, True, 4.52)] + [(S18, 1, j, False, f) for j, f in size_fees(bundle, SIZE_OF[S18]).items()],
            "site": {y: (orders, round(orders * bundle.constant(G9, "JARS_PER_ORDER")["one_time"][t])) for t, y in enumerate(YEARS)}}


def _scaled(value, i, by):
    """The printed value with its i-th figure moved; FEES is a dict of series, the others are lists."""
    if isinstance(value, dict):
        k = sorted(value)[i // 3]
        return dict(value, **{k: [v * by if n == i % 3 else v for n, v in enumerate(value[k])]})
    return [v * by if n == i else v for n, v in enumerate(value)]


def _figures(bundle, key) -> int:
    v = bundle.printed(*key)
    return sum(len(x) for x in v.values()) if isinstance(v, dict) else len(v)


@pytest.mark.parametrize("key", list(EIGHT), ids=EIGHT_IDS)
def test_each_of_the_eight_passes_on_its_own_figures_and_fails_when_any_moves(bundle, key):
    """Every figure of the key, one at a time, up and down one part in a hundred; and no other key's arm moves with it,
    so no arm is another's test under a second name. FEES moves the peak's base too, and only its own arm reads it."""
    w = _good(bundle)
    assert EIGHT[key](bundle, w) == []
    for i in range(_figures(bundle, key)):
        for by in (1.01, 0.99):
            moved = bundle.patched(("printed",) + key, _scaled(bundle.printed(*key), i, by))
            assert EIGHT[key](moved, w), f"figure {i} x{by} moved and its arm passed"
            others = [k[2] for k in EIGHT if k != key and EIGHT[k](moved, w)]
            assert others == [], f"another arm reads this key: {others}"


def test_each_of_the_eight_routes_to_a_test_of_its_own():
    """All eight once routed to the fee-row test, which could fail for only one of them (owner, 2026-12-02)."""
    tests = [ROUTES["|".join((k[0], "printed", *k[1:]))]["test"] for k in EIGHT]
    assert sorted(tests) == sorted(set(tests))


def _moved_rows(w):
    """Rows moved in each place an arm reads, the arm named by its key."""
    y = YEARS[1]
    bump = lambda n, d: {**w, n: {**w[n], y: w[n][y] + d}}  # noqa: E731
    return {
        "components": (FEES, {**w, "fees": {**w["fees"], (y, "storage"): w["fees"][y, "storage"] + 0.02}}),
        "referral a cent over": (REFERRAL, bump("referral", 0.01)),
        "advertising two cents over": (ACOS, bump("advertising", 0.02)),
        "order value $1 over": (ACOS, bump("value", 1.0)),
        "fulfilment two cents over": (NON_PEAK, bump("fulfilment", 0.02)),
        "a year with no fulfilment": (NON_PEAK, {**w, "fulfilment": {}}),
        "one jar more": (PER_JAR, bump("jars", 1)),
        "a 2-pack charged as two singles": (PACK_FEES, {**w, "orders": w["orders"] + [(S12, 1, 2, False, 8.44)]}),
        "a 4-jar order": (PACK_FEES, {**w, "orders": w["orders"] + [(S12, 1, 4, False, 7.16)]}),
        "no 3-pack": (PACK_FEES, {**w, "orders": [o for o in w["orders"] if o[2] != 3]}),
        "an 18 oz jar at the 12 oz fee": (PACK_FEES, {**w, "orders": w["orders"] + [(S18, 1, 1, False, 4.22)]}),
        "an 18 oz 2-pack charged as two singles": (PACK_FEES, {**w, "orders": w["orders"] + [(S18, 1, 2, False, 11.04)]}),
        "a refrigerated tub": (PACK_FEES, {**w, "orders": w["orders"] + [(TUB, 1, 1, False, 4.22)]}),
        "an order of two SKUs": (PACK_FEES, {**w, "orders": w["orders"] + [(S12, 2, 2, False, 6.05)]}),
        "a SKU off the catalogue": (PACK_FEES, {**w, "orders": w["orders"] + [("CHP-XX-999", 1, 1, False, 4.22)]}),
        "only the 12 oz sauce": (PACK_FEES, {**w, "orders": [o for o in w["orders"] if o[0] == S12]}),
        "a jar sold at 2% less": (PRICE_SHARE, bump("value", -w["value"][y] * 0.02)),
        "one jar more an own-site year": (THREEPL, {**w, "site": {**w["site"], y: (w["site"][y][0], w["site"][y][1] + 1)}}),
        "an own-site year with no order": (THREEPL, {**w, "site": {}}),
    }


@pytest.mark.parametrize("what", ["components", "referral a cent over", "advertising two cents over",
                                  "order value $1 over", "fulfilment two cents over", "a year with no fulfilment",
                                  "one jar more", "a 2-pack charged as two singles", "a 4-jar order", "no 3-pack",
                                  "an 18 oz jar at the 12 oz fee", "an 18 oz 2-pack charged as two singles",
                                  "a refrigerated tub", "an order of two SKUs", "a SKU off the catalogue",
                                  "only the 12 oz sauce",
                                  "a jar sold at 2% less", "one jar more an own-site year",
                                  "an own-site year with no order"])
def test_a_moved_row_fails_its_arm(bundle, what):
    key, w = _moved_rows(_good(bundle))[what]
    assert EIGHT[key](bundle, w)


def _listed_jars(bundle, t) -> dict[str, float]:
    """{SKU: share of Amazon's jars in window year t}, rebuilt here from the slots group 9 holds, not from the writer:
    each listed slot's dollars over its price, a launch's spread over the listed sizes made where it is (A11.03)."""
    lists, off, jars = bundle.constant("group10_floors", "A330_LIST"), unlisted(bundle), {}
    live = [p for p in seed_config.ALL_SKUS if SIZE_OF[p["sku"]] not in off]
    for key, w in bundle.constant(G9, "REAL_UNITS")["amazon_slots"].items():
        year, slot = key.split("|")
        if int(year) != t:
            continue
        to = [p for p in live if (p["mode"] == slot.removeprefix("launch_") if slot.startswith("launch_")
                                  else p is seed_config.ALL_SKUS[int(slot)])]
        for p in to:
            jars[p["sku"]] = jars.get(p["sku"], 0.0) + w / len(to) / float(lists[p["kind"]][p["size_index"]])
    total = sum(jars.values())
    return {s: j / total for s, j in jars.items()}


def test_the_size_fees_weighted_as_group_10_weights_them_are_its_fee_a_unit(bundle):
    """The per-size cards the pack arm reads are amazon_mix's own: over its sizes and pack mix they give its fee."""
    mix = bundle.constant(G9, "PACK_MIX")
    sauce = dict(enumerate(bundle.printed(*PACK_FEES), 1))
    for t in range(len(YEARS)):
        fee = sum(share * sum(m * (sauce if SIZE_OF[s] == SAUCE else size_fees(bundle, SIZE_OF[s]))[n] / n
                              for n, m in mix.items()) for s, share in _listed_jars(bundle, t).items())
        assert fee == pytest.approx(bundle.constant(G9, "amazon_mix")(t)["fee"], abs=1e-9)


@pytest.mark.parametrize("name", ["PICK", "PER_UNIT", "PACK_MATERIAL"])
def test_a_moved_3pl_rate_fails_the_own_site_arm(bundle, name):
    moved = bundle.patched(("constant", G9, name), bundle.constant(G9, name) + 0.01)
    assert threepl_problems(moved, _good(bundle))


def test_a_moved_parcel_rate_fails_the_own_site_arm(bundle):
    ship = bundle.constant(G9, "shipping_net")
    moved = bundle.patched(("constant", G9, "shipping_net"), lambda t: ship(t) + 0.001)
    assert threepl_problems(moved, _good(bundle))


def _amazon(db) -> dict:
    """The Amazon rows every arm reads, or the named failure while U13 has written none."""
    fees = {(y, t): v for y, t, v in _grouped(
        db, "SELECT extract(year FROM fee_date)::int, fee_type, sum(amount) FROM raw.amazon_fees GROUP BY 1, 2")}
    assert fees, "not yet generated: raw.amazon_fees (U13)"
    col = lambda t: {y: v for (y, k), v in fees.items() if k == t}  # noqa: E731
    year = "extract(year FROM o.order_date)::int"
    return {
        "fees": fees, "referral": col("referral"), "advertising": col("advertising"),
        "fulfilment": col("fba_fulfillment"),
        "value": dict(_grouped(db, f"SELECT {year}, sum(total_value) FROM raw.amazon_orders o GROUP BY 1")),
        "jars": dict(_grouped(db, f"SELECT {year}, sum(l.quantity)::int FROM raw.amazon_orders o "
                                  "JOIN raw.amazon_order_lines l USING (order_id) GROUP BY 1")),
        # A11.31's peak: 15 October to 14 January
        "orders": _grouped(db, "SELECT DISTINCT j.sku, j.skus, j.n, (extract(month FROM o.order_date), extract(day FROM o.order_date)) "
                               ">= (10, 15) OR (extract(month FROM o.order_date), extract(day FROM o.order_date)) "
                               "<= (1, 14), f.amt FROM raw.amazon_orders o "
                               "JOIN (SELECT order_id, min(sku) sku, count(*)::int skus, sum(quantity)::int n "
                               "FROM raw.amazon_order_lines GROUP BY 1) j "
                               "USING (order_id) JOIN (SELECT order_id, sum(amount) amt FROM raw.amazon_fees "
                               "WHERE fee_type = 'fba_fulfillment' GROUP BY 1) f USING (order_id)"),
    }


def test_the_peak_window_is_the_generators_days(bundle):
    days = [date(2023, 1, 1) + timedelta(n) for n in range(365)]
    assert sum((d.month, d.day) >= (10, 15) or (d.month, d.day) <= (1, 14) for d in days) == bundle.constant(
        G9, "FBA_PEAK_DAYS")


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_amazons_fee_rows_equal_group_9s_components(db, bundle):
    assert fee_component_problems(bundle, _amazon(db)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_amazons_referral_rows_equal_a11_22(db, bundle):
    assert referral_problems(bundle, _amazon(db)) == []


def test_a1_04s_printed_revenue_is_the_built_shelves_mean_and_its_even_shelves_are_its_banners_own(bundle):
    """A1.04 (owner, 2026-12-22): the row prints the mean of tests/shelf_expectation.py's worlds, which the 30-seed gates are
    centred on. With every size as likely as any other, tests/scan_revenue.py adds it up banner by banner from the same rows. The
    size term is the gap between the two printed totals."""
    import scan_draws
    import scan_revenue
    import shelf_expectation
    printed = bundle.outputs["generators"]["group10_floors"]["printed"]["A1.04"]
    got, centre = printed["A1.04 measured scan revenue by window year, $M"], scan_draws.centres(bundle)
    own = [sum(y["units"][b] * y["shelf"][b] for b in y["units"]) for y in scan_revenue.identity(bundle)]
    even = [r["even_shelves"] for r in bundle.constant("group10_floors", "scan_revenue")()]
    built = shelf_expectation.centres()
    assert even == pytest.approx(own) and got == pytest.approx([centre[f"a104_scan_revenue[y{t}]"] for t in (1, 2, 3)])
    assert got == pytest.approx([built[f"{shelf_expectation.REVENUE}[y{t}]"][0] for t in (1, 2, 3)], abs=shelf_expectation.COPY_ROOM)
    at_12oz, size = printed["A1.04 the same units all at the 12 oz shelf, $M"], printed["A1.04 its size term by year, %"]
    assert size == pytest.approx([(a / b - 1) * 100 for a, b in zip(got, at_12oz)])


def test_a7_32s_printed_derivation_equals_door_maths_own(bundle):
    """A7.32 (owner, 2026-12-22): the row prints the mean of tests/shelf_expectation.py's worlds, and what its stocked pairs then
    sell nothing at. Its derivation with every size as likely as any other stays in group 10 and in tests/door_math.py,
    computed apart from the same rows. Those two must agree, year by year, and so must the pairs dark the whole quarter."""
    import door_math
    import shelf_expectation
    printed = bundle.outputs["generators"]["group10_floors"]["printed"]["A7.32"]
    derived = door_math.a732_derivation()
    dark = [[] for _ in range(3)]
    for t, _weeks, dist in door_math._a732_dark_days():
        dark[t].append(dist[-1])
    even = bundle.constant("group10_floors", "a732_no_sales")()
    assert [(x["stocked"], x["centre"]) for x in even] == [pytest.approx((s, c), abs=5e-6) for _v, s, c in derived]
    built, void = shelf_expectation.centres(), derived[0][0]
    share = [built[f"{shelf_expectation.NO_SALES}[y{t}]"][0] for t in (1, 2, 3)]
    ours = {"A7.32 the no-sales quarter share by year, %": [c * 100 for c in share],
            "A7.32 stocked pairs selling nothing in a quarter by year, %": [(c - void) / (1 - void) * 100 for c in share],
            "A7.32 stocked pairs dark the whole quarter by year, %": [sum(d) / len(d) * 100 for d in dark]}
    for label, mine in ours.items():
        assert printed[label] == pytest.approx(mine, abs=5e-4), f"{label}: group 10 {printed[label]}, door_math {mine}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_amazons_advertising_rows_equal_the_acos_point(db, bundle):
    assert acos_problems(bundle, _amazon(db)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_amazons_fulfilment_less_the_peak_equals_the_non_peak_line(db, bundle):
    assert non_peak_problems(bundle, _amazon(db)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_amazons_fulfilment_a_jar_equals_the_fee_a_jar(db, bundle):
    assert per_jar_problems(bundle, _amazon(db)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_each_amazon_pack_is_charged_its_card_fee(db, bundle):
    assert pack_fee_problems(bundle, _amazon(db)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_amazons_fee_a_jar_is_its_share_of_the_price(db, bundle):
    assert price_share_problems(bundle, _amazon(db)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_own_site_one_time_orders_cost_the_3pl_a8_13_prints(db, bundle):
    """Each size counts as its MSRP over the 12 oz sauce's (ruled by the reviewer, 2026-12-19, for owner review); the
    real units are judged by size in test_own_site_orders.py. Red until U10 writes group 8's orders."""
    one_time = ("o.subscription_id IS NULL AND o.created_at::date BETWEEN '2023-01-01' AND '2025-12-31' "
                "AND o.discount_code IS DISTINCT FROM 'BUSINESS25'")          # less disaster 2's orders, as tests/own_site.py reads the site
    n = dict(_grouped(db, "SELECT extract(year FROM o.created_at)::int, count(*)::int FROM raw.shopify_orders o "
                          f"WHERE {one_time} GROUP BY 1"))
    sold = defaultdict(list)
    for y, sku, q in _grouped(db, "SELECT extract(year FROM o.created_at)::int, l.sku, sum(l.quantity)::int "
                                  "FROM raw.shopify_orders o JOIN raw.shopify_order_lines l USING (order_id) "
                                  f"WHERE {one_time} GROUP BY 1, 2"):
        sold[y].append((sku, q))
    assert n, "not yet generated: raw.shopify_orders"
    reg = own_site.registry(bundle, seed_config.ALL_SKUS + seed_config.LAUNCH_SKUS)
    assert threepl_problems(bundle, {"site": {y: (n[y], float(own_site.sauce_units(reg, sold[y]))) for y in n}}) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_small_account_gross_equals_the_ladder(db, bundle):
    import hold_undone
    got = _wholesale(db, bundle, hold_undone.read(db), at_fill=False)
    assert "small" in got, "not yet generated: raw.small_account_orders (U13)"
    assert _grouped(db, "SELECT 1 FROM raw.small_account_orders WHERE po_date NOT BETWEEN '2023-01-01' AND '2025-12-31' LIMIT 1") == []
    assert small_account_problems(bundle, dict(zip(YEARS, got["small"]))) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_wholesale_gross_by_account_equals_the_ladder(db, bundle):
    """Owner, 2026-12-10: the wholesale-revenue parity arm (A1.01 through A5.38), red until U13 sets the volume. PROVISIONAL, for the owner's
    signature in U11's close table: it reads gross at the right price (right_price.py), as the three below do, with the
    co-packers' hold's moves undone."""
    import hold_undone
    slips = _slips(db)
    got = {(a, y): v for a, vs in _wholesale(db, bundle, hold_undone.read(db), at_fill=False).items() if a != "small"
           for y, v in zip(YEARS, vs)}
    bad = wholesale_gross_problems(bundle, got)
    told = []
    if bad:                      # the check is the line above; this says why, in the run's record
        prices = {(WHOLESALE_ACCOUNT[a], y): p for (a, y), p in slips.prices.items()}
        told = [f"{line} ({cent_evidence(cents(ordered(bundle, a, y - YEARS[0])), prices.get((a, y), set()))})"
                for line in bad[:4] for a, y in [(line.split(" ")[0], int(line.split(" ")[1].rstrip(":")))]]
    assert bad == [], "off A1.01's ladder through A5.38's shares, by account and year: " + "; ".join(told)


def _slips(db):
    """Both channels' wrong price tiers. Refused if any other line is not at the price the ladder gave it."""
    import right_price      # it reads the wrong price tiers, so what a test here says of a failure is not public
    parts = [right_price.built(db, c) for c in right_price.CHANNELS]
    off = sorted(f"{WHOLESALE_ACCOUNT[a]} {y}" for p in parts for a, y in p.off)
    assert off == [], "a line is not at its ladder price, nor at a wrong tier the generator names: " + ", ".join(off)
    return right_price.Slips(set(), {k: v for p in parts for k, v in p.cents.items()}, {k: v for p in parts for k, v in p.prices.items()})


# ---------------------------------------------------------------- U13's five owed arms, read off the built world
def _wholesale(db, bundle, undone=(), at_fill=True) -> dict:
    """{group 9's account: [dollars at the right price by window year]}, the small-account channel included: each account's orders at
    A5.11's registered fill, which are its A1.01 dollars when the orders are derived as `ordered` has them. With `at_fill` off, the
    orders themselves.

    The world as it is built, unless a test passes the co-packers' hold's moves to undo, (order, size, units, cents): the listed tests
    alone, whose checks are of the plan the orders were made on (ruling 20261225-1700), and disaster 1's linked checks."""
    import right_price      # it reads the wrong price tiers, so what a test here says of a failure is not public
    rows = _grouped(db, "SELECT retailer_id, po_date, total_value, order_id FROM raw.retailer_orders UNION ALL "
                        "SELECT distributor_id, po_date, total_value, order_id FROM raw.distributor_orders UNION ALL "
                        "SELECT 'small', po_date, total_value, order_id FROM raw.small_account_orders")
    fill = bundle.constant("group10_floors", "A511_INTERNAL") if at_fill else [100.0] * len(YEARS)
    back = defaultdict(int)
    for order, _sku, _units, moved in undone:
        back[order] += moved
    out: dict = {}
    for acct, day, v, order in rows + [(a, date(y, 1, 1), -v / right_price.CENTS, "") for (a, y), v in _slips(db).cents.items()]:
        if day.year in YEARS:
            t = day.year - YEARS[0]
            out.setdefault(WHOLESALE_ACCOUNT.get(acct, acct), [0.0] * len(YEARS))[t] += (float(v) + back[order] / 100.0) * fill[t] / 100.0
    return out


def account_table(got: dict) -> dict:
    """A5.38's table as its doc prints it: each account's % of wholesale by year, then its dollars on 2023's total."""
    total = [sum(v[t] for v in got.values()) for t in range(len(YEARS))]
    return {a: [100 * v[t] / total[t] for t in range(len(YEARS))] + [100 * x / total[0] for x in v]
            for a, v in got.items()}


def account_tolerance(bundle) -> dict[str, list[float]]:
    """{account: the tolerance of each of its columns}: TABLE_ROOM, or what half a club pack at Costco can move the cell by
    where that is more.

    Orders come in whole packs, so Costco's year can miss its dollars by half a pack (wholesale_gross_problems holds it
    there; owner, 2026-12-21). The effect is derived, never typed: Costco's dollars on the ladder are moved by half of
    group 9's pack price at A5.11's fill, up and down, in the years it orders, and the table is read again. A year it does
    not order in moves nothing, and another account feels only its own share of the half pack, through the total."""
    fill = bundle.constant("group10_floors", "A511_INTERNAL")
    good = ladder_dollars(bundle)
    half = [bundle.constant("group9_ledger", "PRICE_CLUB") / 2 * f / 100.0 if v else 0.0 for f, v in zip(fill, good["Costco"])]
    table = account_table(good)
    moved = [account_table({**good, "Costco": [v + s * h for v, s, h in zip(good["Costco"], signs, half)]})
             for signs in itertools.product((-1, 1), repeat=len(YEARS))]
    return {a: [max(TABLE_ROOM, *(abs(m[a][i] - x) for m in moved)) for i, x in enumerate(row)] for a, row in table.items()}


def ladder_dollars(bundle) -> dict:
    """{account: [its A1.01 dollars by window year]}, as `_wholesale` reads a world whose orders are exact."""
    fill = bundle.constant("group10_floors", "A511_INTERNAL")
    return {a: [ordered(bundle, a, t) * fill[t] / 100.0 for t in range(len(YEARS))]
            for a in bundle.constant("group9_ledger", "SHARE")}


def account_table_problems(got: dict, want: dict, tol: dict) -> list[str]:
    """Every cell of A5.38's table off by more than its own tolerance, shares and index alike."""
    table = account_table(got)
    bad = [f"{a}: in one table only" for a in sorted(set(table) ^ set(want))]
    return bad + [f"{a} column {i + 1}" for a in want if a in table
                  for i, (x, w, t) in enumerate(zip(table[a], want[a], tol[a], strict=True)) if abs(x - w) > t]


def declines(got: dict, order) -> list[float]:
    """The % fall of every account that sells in both years and falls, year by year, in the registry's account order."""
    return [100 * (1 - got[a][t] / got[a][t - 1]) for t in range(1, len(YEARS)) for a in order
            if got[a][t - 1] and got[a][t] and got[a][t] < got[a][t - 1]]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_account_table_and_the_accounts_that_decline_are_a5_38s(db, bundle):
    import hold_undone
    accounts_are_a5_38s(bundle, _wholesale(db, bundle, hold_undone.read(db)))


def accounts_are_a5_38s(bundle, got: dict) -> None:
    want = bundle.printed("group10_floors", "A5.38", "A5.38's account table in group 5's doc: shares, then dollars on "
                                                     "A1.01's index, by account")
    assert account_table_problems(got, want, account_tolerance(bundle)) == []
    falls = bundle.printed("group10_floors", "A5.38", "A5.38's surviving accounts that decline: small accounts in y2, "
                                                      "then Whole Foods direct in y3")
    same = declines(got, bundle.constant("group9_ledger", "SHARE")) == pytest.approx(falls, abs=1e-5)
    assert same, "the accounts that decline, or by how much"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_first_years_growth_held_takes_the_built_2023_to_a1_01s_band_top(db, bundle):
    """2023's gross is the built wholesale over its share of the ladder; own-site dollars are U10's."""
    start = bundle.constant("group9_ledger", "GROSS_PRE")
    first = sum(v[0] for v in _wholesale(db, bundle).values()) / (1 - bundle.constant("group9_ledger", "S_DTC")) / 1e6
    top = bundle.printed("group10_floors", "A1.01", "A1.01 the second endpoint's band top, sustained y1 growth, $M")
    same = first * (first / start) ** (len(YEARS) - 1) == pytest.approx(top[0], abs=1e-5)
    assert same, "2023 is off A1.01's band top"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_fees_the_pnl_reads_are_amazons_referral_and_plan_rows(db, bundle):
    got = _amazon(db)["fees"]
    want = bundle.printed("group9_ledger", "A11.01", "Amazon's fees the P&L reads, $K")
    assert [cents(got[y, "referral"] + got[y, "selling_plan"]) for y in YEARS] == [cents(k * 1e3) for k in want]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_dso_on_the_built_account_mix_is_a9_11s(db, bundle):
    """A9.11's blend with the world's wholesale mix and the days each small-account order took to pay; the consumer
    days and the open residual are group 9's own."""
    import hold_undone
    dso_is_a9_11s(db, bundle, _wholesale(db, bundle, hold_undone.read(db)))


def dso_is_a9_11s(db, bundle, wholesale: dict) -> None:
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    paid = _grouped(db, "SELECT DISTINCT payment_terms_days FROM raw.small_accounts")
    assert [d for d, in paid] == [g9("DAYS_TO_PAY")["small"]]
    got = mix_dso(bundle, wholesale)
    same = got == pytest.approx(bundle.printed("group9_ledger", "A11.04", "DSO, A9.11 at the ruled 60 days"), abs=1e-5)
    assert same, "a year's DSO is off A9.11's"


def mix_dso(bundle, wholesale: dict) -> list[float]:
    """DSO on gross by window year: `wholesale`'s account mix at A9.11's days; the consumer days and the residual are group 9's."""
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    table, dtc = account_table(wholesale), g9("S_DTC")
    return [(1 - dtc) * sum(v[t] / 100 * g9("DAYS_TO_PAY")[a] for a, v in table.items()) + dtc * g9("DAYS_DTC")
            + g9("RESIDUALS")[t] / g9("GROSS")[t] * 365 for t in range(len(YEARS))]


def receivable_problems(bundle, wholesale: dict) -> list[str]:
    """A9.12's receivables, the mean DSO Q4 collects at, and the months the Q4 build sits on the line (DPO plus that DSO), from
    `wholesale`, {account: [dollars by window year]}. Gross is the wholesale dollars over their share of the ladder."""
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    days = mix_dso(bundle, wholesale)
    mean = sum(days) / len(days)
    gross = [sum(v[t] for v in wholesale.values()) / (1 - g9("S_DTC")) / 1e6 for t in range(len(YEARS))]
    got = {"AR on the restated DSO": [g * d / 365 for g, d in zip(gross, days, strict=True)],
           "A9.12's trough: the mean DSO at which Q4 collects": [mean],
           "A9.12's build on the line, in months": [(g9("DPO") + mean) / 365 * 12]}
    want = {label: bundle.printed("group9_ledger", "A9.12", label) for label in got}
    return [f"{label}: {got[label]} against {want[label]}" for label in got if got[label] != pytest.approx(want[label], abs=1e-5)]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_receivables_and_the_builds_months_are_a9_12s(db, bundle):
    """On the built dollars and mix. The days are the world's own by test_the_days_payments_land_on_blend_to_a9_11s, and DPO by
    test_every_copack_invoice_is_paid_on_the_daily_ledgers_schedule."""
    import hold_undone
    assert receivable_problems(bundle, _wholesale(db, bundle, hold_undone.read(db))) == []


def test_a_tenth_of_a_percent_of_one_account_moves_the_receivables(bundle):
    good = ladder_dollars(bundle)
    assert receivable_problems(bundle, good) == []
    off = receivable_problems(bundle, {**good, "Walmart": [v * 1.001 for v in good["Walmart"]]})
    assert [x.split(":")[0] for x in off] == ["AR on the restated DSO", "A9.12's trough", "A9.12's build on the line, in months"]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_days_payments_land_on_blend_to_a9_11s(db, bundle):
    """A9.11's mix-weighted wholesale days, their blend with direct sales, and DSO on net sales: the world's mix with the hold's moves undone, as in
    the DSO test above, at the days its own payments land on. The days are the row's only while every payment is on its day (payment_days.problems),
    and the payments are read as they are built (owner, 2026-12-29)."""
    import hold_undone
    days_blend_to_a9_11s(db, bundle, _wholesale(db, bundle, hold_undone.read(db)))


def days_blend_to_a9_11s(db, bundle, wholesale: dict) -> None:
    import payment_days
    g9 = lambda n: bundle.constant("group9_ledger", n)  # noqa: E731
    days, dtc = g9("DAYS_TO_PAY"), g9("S_DTC")
    assert payment_days.problems(payment_days.read(lambda sql: _grouped(db, sql)), days) == []
    shops = _grouped(db, "SELECT DISTINCT r.received_date - s.ship_date FROM raw.small_account_remittances r JOIN raw.small_account_orders o "
                         "ON substr(o.order_id, 5) = substr(r.remittance_id, 5) JOIN raw.small_account_shipments s USING (order_id) "
                         "WHERE o.po_date >= '2024-01-01'")    # by then Faire's old terms are behind every order (FAIRE_DAYS_BEFORE)
    assert shops == [(days["small"],)]
    table = account_table(wholesale)
    whole = [sum(v[t] / 100 * days[a] for a, v in table.items()) for t in range(len(YEARS))]
    blend = [(1 - dtc) * w + dtc * g9("DAYS_DTC") for w in whole]
    assert whole + blend == pytest.approx(
        bundle.printed("group9_ledger", "A9.11", "A9.11's mix-weighted wholesale days, then blended at A8.01's DTC share"), abs=1e-5)
    net = [(b + g9("RESIDUALS")[t] / g9("GROSS")[t] * 365) * g9("GROSS")[t] / g9("pnl")()["net"][t] for t, b in enumerate(blend)]
    assert net == pytest.approx(bundle.printed("group9_ledger", "A9.11", "A9.11's DSO on net sales, the filers' basis"), abs=1e-5)


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_own_site_orders_by_type_equal_group_8s_counts(db, bundle):
    rows = _grouped(db, "SELECT extract(year FROM created_at)::int, CASE WHEN subscription_id IS NULL THEN 'one_time' "
                        "ELSE 'subscription' END, count(*) FROM raw.shopify_orders "
                        "WHERE created_at::date BETWEEN '2023-01-01' AND '2025-12-31' AND discount_code IS DISTINCT FROM 'BUSINESS25' GROUP BY 1, 2")
    assert any(k == "subscription" for _, k, _ in rows), "not yet generated: subscription orders (U10)"
    assert order_type_problems(bundle, {(y, k): n for y, k, n in rows}) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_own_site_orders_by_month_and_type_follow_group_8s(db, bundle):
    rows = _grouped(db, "SELECT CASE WHEN subscription_id IS NULL THEN 'one_time' ELSE 'subscription' END, "
                        "to_char(created_at, 'YYYY-MM'), count(*) FROM raw.shopify_orders "
                        "WHERE discount_code IS DISTINCT FROM 'BUSINESS25' GROUP BY 1, 2")
    assert order_month_problems(bundle, {(k, ym): n for k, ym, n in rows}) == []


# ---------------------------------------------------------------- U9's owed arms as SQL (U9 close-out, owner 2026-12-15)
#: raw.stores.chain_name -> group 10's banner key
BANNER = {chain: b for b, (_rid, chain, *_rest) in seed_config.STORE_BANNERS.items()}
#: a door's entry year and a door-SKU's: the window year of its first authorization
LIVE_PAIRS = ("SELECT s.chain_name, y.t, count(*) FROM raw.distribution_log d JOIN raw.stores s USING (store_id) "
              "CROSS JOIN generate_series(0, 2) AS y(t) WHERE d.authorized_date <= make_date(2023 + y.t, 12, 31) "
              "AND coalesce(d.deauthorized_date > make_date(2023 + y.t, 12, 31), true) GROUP BY 1, 2")
FIRST_AUTH = ("SELECT s.chain_name, extract(year FROM min(d.authorized_date))::int - 2023 AS t {extra}"
              "FROM raw.distribution_log d JOIN raw.stores s USING (store_id) GROUP BY s.chain_name, {by}")


def _cumulative(got: dict) -> dict:
    """{(banner, t): new that year} -> {(banner, t): live by that year}."""
    return {(b, t): sum(got.get((b, u), 0) for u in range(t + 1)) for b in {b for b, _ in got} for t in range(3)}


def _diff(want: dict, got: dict) -> list[str]:
    return sorted(f"{k}: {got.get(k, 0)} against {v}" for k, v in want.items() if got.get(k, 0) != v) + sorted(
        f"{k}: {got[k]} where A7.04 plans none" for k in set(got) - set(want) if got[k])


def door_plan_problems(bundle, got: dict) -> list[str]:
    """got: {(banner, window year index): doors live by then}. raw.stores by banner and year is A7.04's grown plan,
    and the printed door totals are the world's (A7.04's derived keys, %ACV and Supercenters per DC, are the plan's)."""
    doors = bundle.constant("group10_floors", "A704_DOORS")
    bad = _diff({(b, t): n for b, v in doors.items() for t, n in enumerate(v)}, got)
    totals = [sum(n for (b, u), n in got.items() if u == t) for t in range(3)]
    if totals != [round(x) for x in bundle.printed("group10_floors", "A7.04", "A7.04 the door totals")]:
        bad.append(f"door totals {totals} against the printed totals")
    return bad


def authorization_problems(bundle, got: dict) -> list[str]:
    """got: {(banner, window year index): door-SKUs authorized by then}. A7.26's assortments on A7.04's doors:
    a banner door carries AUTH_ALL's count (the independents' mean), and the printed door-SKU totals are the world's
    (the scan-row keys are the same totals times 52)."""
    doors, auth = (bundle.constant("group10_floors", n) for n in ("A704_DOORS", "AUTH_ALL"))
    bad = _diff({(b, t): doors[b][t] * auth[b][t] for b in doors for t in range(3)}, got)
    totals = [sum(n for (b, u), n in got.items() if u == t) for t in range(3)]
    if totals != [round(x) for x in bundle.printed("group10_floors", "A7.26", "A7.26 door-SKUs on the grown plan")]:
        bad.append(f"door-SKU totals {totals} against the printed totals")
    return bad


def catalogue_problems(bundle, got: dict) -> list[str]:
    """got: {sku: (base, net_content_value, uom, case_pack_qty, product_line)} for raw.product_master's single
    sizes. A2.01's catalogue SKU by SKU: every size slot of group 10's recipes, at its A2.03 size, A2.05 pack and
    line, under the platform's code for it; the printed SKU count is the world's (Test A's keys read this catalogue)."""
    want = {}
    for c in bundle.catalogue():
        if c["club"] is None:
            base = seed_config._RECIPE_BASE[c["recipe"]][0]
            want[base + seed_config._SIZE_SUFFIX[c["size_index"]]] = (base, float(c["size"]), c["uom"],
                                                                       c["case_pack"], c["line"])
    bad = sorted(f"{k}: {got.get(k)} against {v}" for k, v in want.items() if got.get(k) != v)
    bad += sorted(f"{k}: in product_master, in no slot" for k in set(got) - set(want))
    skus = bundle.printed("group10_floors", "A2.01", CATALOGUE_KEY)[-1]
    if round(skus) != len(got):
        bad.append(f"{len(got)} single sizes against the printed {skus:g}")
    return bad


CATALOGUE_KEY = "A2.01's window-start catalogue: recipes, those at two sizes, the spice at one, then the SKUs"


def _wholesale_list() -> dict:
    """A size has a list price in each window year it is on sale in, read off the trial (tests/trial_lists.py)."""
    sizes = seed_config.ALL_SKUS + seed_config.LAUNCH_SKUS
    sold = trial_lists.days_on_sale(realism_bundle.load(), sizes)
    return {(p["sku"], r, t): seed_config.WHOLESALE_BY_YEAR[(p["sku"], a, t)]
            for p in sizes + seed_config.CLUB_SKUS for r, a in seed_config.PRICE_ACCOUNT.items()
            if r.startswith("RET-") and (r == "RET-COSTCO") == (p in seed_config.CLUB_SKUS)
            for t in range(3) if (t == 2 if p in seed_config.CLUB_SKUS else p["sku"] in sold[t])}


def wholesale_list_problems(got: dict) -> list[str]:
    """got: {(sku, retailer_id, window year index): wholesale}. raw.price_history's list is A3.04's, by SKU, account
    and year, to the cent (the list R2 builds from group 9's index): the single sizes everywhere but Costco, its club packs there from 2025."""
    want = _wholesale_list()
    bad = sorted(f"{k}: {got.get(k)} against {v}" for k, v in want.items() if cents(got.get(k, -1)) != cents(v))
    return bad + sorted(f"{k}: priced, not on A3.04's list" for k in set(got) - set(want))


def test_a_door_off_the_plan_fails_the_door_arm(bundle):
    doors = bundle.constant("group10_floors", "A704_DOORS")
    good = {(b, t): n for b, v in doors.items() for t, n in enumerate(v)}
    assert door_plan_problems(bundle, good) == []
    assert door_plan_problems(bundle, {**good, ("Kroger", 2): good[("Kroger", 2)] - 1}) != []


def test_an_authorization_off_a7_26_fails_the_assortment_arm(bundle):
    doors, auth = (bundle.constant("group10_floors", n) for n in ("A704_DOORS", "AUTH_ALL"))
    good = {(b, t): doors[b][t] * auth[b][t] for b in doors for t in range(3)}
    assert authorization_problems(bundle, good) == []
    assert authorization_problems(bundle, {**good, ("WF", 0): good[("WF", 0)] + 1}) != []


def test_a_size_off_its_slot_fails_the_catalogue_arm(bundle):
    good = {}
    for c in bundle.catalogue():
        if c["club"] is None:
            base = seed_config._RECIPE_BASE[c["recipe"]][0]
            good[base + seed_config._SIZE_SUFFIX[c["size_index"]]] = (base, float(c["size"]), c["uom"],
                                                                       c["case_pack"], c["line"])
    assert catalogue_problems(bundle, good) == []
    sku = next(iter(good))
    assert catalogue_problems(bundle, {**good, sku: good[sku][:1] + (good[sku][1] + 1,) + good[sku][2:]}) != []
    assert catalogue_problems(bundle, {k: v for k, v in good.items() if k != sku}) != []


def test_a_list_price_a_cent_off_fails_the_wholesale_arm():
    good = _wholesale_list()
    assert wholesale_list_problems(good) == []
    k = next(iter(good))
    assert wholesale_list_problems({**good, k: good[k] + 0.01}) == [f"{k}: {good[k] + 0.01} against {good[k]}"]


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_raw_stores_by_banner_and_year_are_a7_04s_grown_plan(db, bundle):
    rows = _grouped(db, FIRST_AUTH.format(extra=", count(DISTINCT s.store_id) ", by="s.store_id"))
    got = {}
    for chain, t, _n in rows:
        got[(BANNER[chain], t)] = got.get((BANNER[chain], t), 0) + 1
    assert door_plan_problems(bundle, _cumulative(got)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_authorizations_by_account_and_year_are_a7_26s(db, bundle):
    got = defaultdict(int)
    for chain, t, n in _grouped(db, LIVE_PAIRS):      # on the shelf as the year closes: a size taken off is not counted
        got[(BANNER[chain], t)] += n
    assert authorization_problems(bundle, dict(got)) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_product_master_is_a2_01s_catalogue_sku_by_sku(db, bundle):
    rows = _grouped(db, "SELECT sku, base_product_id, net_content_value, net_content_uom, case_pack_qty, "
                        "product_line FROM raw.product_master WHERE pack_format = 'each' AND available_from < '2023-01-01' "
                        "AND coalesce(discontinued_date > '2023-01-01', true)")
    assert catalogue_problems(bundle, {r[0]: (r[1], float(r[2]), r[3], r[4], r[5]) for r in rows}) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_wholesale_list_prices_by_sku_and_year_are_a3_04s(db):
    rows = _grouped(db, "SELECT sku, retailer_id, extract(year FROM effective_date)::int - 2023, wholesale_price "
                        "FROM raw.price_history")
    assert wholesale_list_problems({(s, r, t): float(w) for s, r, t, w in rows}) == []


# ---------------------------------------------------------------- A9.16 / A3.01's cost path (owner, 2026-12-16):
# a run is billed at its SKU's standard x A9.16's cost level relative to 2025 x (1 + A9.17's tariff), by the year the
# run completed. The SKU's own scale effect cancels in the ratio to its 2025 bill, so the path is checked exactly.
def cost_path_from_bundle(bundle) -> list[float]:
    """A3.01's printed level x (1 + A9.17's tariff), read from the bundle here so the arm does not grade the seeder by
    its own arithmetic."""
    level = bundle.printed("group10_floors", "A3.01", "A9.16 cost level relative to 2025, as A3.01 prints it")
    tariff = bundle.constant("group9_ledger", "TARIFF")
    return [level[t] * (1 + tariff[t]) for t in range(3)]


def cost_path_problems(bundle, got: dict) -> list[str]:
    """got: {(sku, window year index): billed cost a unit}, every run's lot_cost / units, one value a SKU-year (a
    run past the window is the last year's). Each SKU-year over its last year's bill, 2025's while it is made, is the
    path's year over that year, to 0.05% (bills are to the fourth decimal). A size made in one year alone has no path."""
    path = cost_path_from_bundle(bundle)
    bad = []
    last = {}
    for sku, t in sorted(got):
        last[sku] = t
    if 2 not in last.values():
        return ["no 2025 bill to index against"]
    for (sku, t), v in sorted(got.items()):
        base = got[sku, last[sku]]
        want = path[t] / path[last[sku]]
        if abs(v / base - want) > 0.0005:   # contract: not a registry value -- the bill's rounding
            bad.append(f"{sku} y{t + 1}: {v / base:.5f} of its y{last[sku] + 1} bill against A9.16 x A9.17's {want:.5f}")
    return bad


def test_a_bill_off_a9_16s_index_fails_the_cost_path_arm(bundle):
    path = cost_path_from_bundle(bundle)
    good = {("S", t): round(3.0 * path[t], 4) for t in range(3)}   # contract: not a registry value -- any standard
    assert cost_path_problems(bundle, good) == []
    assert cost_path_problems(bundle, {**good, ("S", 0): good[("S", 0)] * 1.002}) != []
    gone = {("G", t): round(3.0 * path[t], 4) for t in range(2)}   # contract: not a registry value -- a size dropped before y3
    assert cost_path_problems(bundle, {**good, **gone}) == []
    assert cost_path_problems(bundle, {**good, **gone, ("G", 0): gone[("G", 0)] * 1.002}) != []
    assert cost_path_problems(bundle, gone) != []


def run_prices(runs) -> tuple[dict, list[str]]:
    """runs: (sku, window year index, lot_cost, units). A lot is billed to the cent, so a run's cost a unit is its
    price only to within a cent over its units: a one-unit run of a $2.8324 bill reads $2.83 (run seed 3, 2026-12-17).
    Returns ({(sku, year): the price, read from the year's largest run}, every run off that price by more than a cent
    and 0.05% of its lot)."""
    price = {}
    for s, t, cost, units in sorted(runs, key=lambda r: r[3]):
        price[s, t] = float(cost) / units   # the largest run last: the price the cent blurs least
    tol = lambda lot: 0.01 + 0.0005 * lot   # noqa: E731  # contract: not a registry value -- a cent, and the bill's rounding
    off = [f"{s} y{t + 1}: {units} units billed {cost}, not {price[s, t]:.4f} a unit" for s, t, cost, units in runs
           if abs(float(cost) - price[s, t] * units) > tol(price[s, t] * units)]
    return price, off


def test_a_one_unit_run_rounded_to_the_cent_passes_and_a_run_off_price_fails():
    runs = [("S", 1, Decimal("265936.87"), 93891), ("S", 1, Decimal("2.83"), 1)]  # contract: not a registry value -- seed 3's CHP-AS-003-L, 2024
    assert run_prices(runs)[1] == []
    assert run_prices(runs + [("S", 1, Decimal("10010.00"), 3530)])[1] != []  # contract: not a registry value -- 0.12% over


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_production_runs_are_billed_on_a9_16s_index_and_a9_17s_tariff(db, bundle):
    rows = _grouped(db, "SELECT sku, least(extract(year FROM completed_date)::int, 2025) - 2023, lot_cost, "
                        "units_produced FROM costing.fct_production_runs WHERE units_produced > 0")
    price, off = run_prices(rows)
    assert off == [], "a SKU-year billed at more than one price: " + "; ".join(off[:5])
    assert cost_path_problems(bundle, price) == []


# ---------------------------------------------------------------- A11.32's mart side (owner, 2026-12-15): the margin
# mart costs a unit at A3.29's rolled standard. The mart-vs-P&L gap check itself is U13's, on the expected-red list.
def rolled_standard(bundle) -> dict[str, float]:
    """{sku: A3.29's printed standard x A3.30's cost for the size over the 12 oz's}, read here from the bundle, not
    from seed_config, so the arm does not grade the seeder by its own arithmetic. The club packs at A3.30's cost for
    theirs: they sell from 2025 (U10)."""
    from fractions import Fraction
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    std = Fraction(str(bundle.printed("group9_ledger", "A3.29", "A3.29's rolled standard, the mart's cost a jar")[0]))
    cost12 = Fraction(str(bundle.constant("group9_ledger", "COST_12")))
    sizes = {(r["kind"], r["j"]): Fraction(r["cost"]) for r in g10("price_list")()}
    clubs = {c["kind"]: Fraction(c["cost"]) for c in g10("club_list")()}
    return ({p["sku"]: float(std * sizes[(p["kind"], p["size_index"])] / cost12) for p in seed_config.ALL_SKUS + seed_config.LAUNCH_SKUS}
            | {p["sku"]: float(std * clubs[p["kind"]] / cost12) for p in seed_config.CLUB_SKUS})


def mart_cost_problems(bundle, got: dict) -> list[str]:
    """got: {sku: dim_products.cogs_per_unit}. Every SKU at its rolled standard, to the cent; none missing or extra."""
    want = rolled_standard(bundle)
    bad = sorted(f"{k}: {got.get(k)} against A3.29's {cents(v)}" for k, v in want.items()
                 if cents(got.get(k, -1)) != cents(v))
    return bad + sorted(f"{k}: costed, not in the catalogue" for k in set(got) - set(want))


def test_a_mart_cost_a_cent_off_a3_29_fails_the_a11_32_arm(bundle):
    good = rolled_standard(bundle)
    assert mart_cost_problems(bundle, good) == []
    sku = sorted(good)[0]
    assert mart_cost_problems(bundle, {**good, sku: good[sku] + 0.01}) != []
    assert mart_cost_problems(bundle, {k: v for k, v in good.items() if k != sku}) != []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_the_margin_marts_cogs_per_unit_is_a3_29s_rolled_standard(db, bundle):
    rows = _grouped(db, "SELECT sku, cogs_per_unit FROM public_marts.dim_products")
    assert mart_cost_problems(bundle, {s: float(c) for s, c in rows}) == []


GAP_ROW = ("group9_ledger", "A11.32", "A11.32's gap in dollars, $K")


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_a11_32s_gap_is_landed_less_the_marts_standard_on_amazons_units(db, bundle):
    """Two halves (ruled by the reviewer, 2026-12-17, for owner review; tests/amazon_gap.py): the world's Amazon units
    at A3.01's layers give the row exactly, and the costing layer's own gap bridges to it by four named terms."""
    world, reg = amazon_gap.read(lambda sql: _grouped(db, sql)), amazon_gap.registry(bundle)
    assert amazon_gap.exact_problems(world, reg, bundle.printed(*GAP_ROW)) == []
    bad = amazon_gap.bridge_problems(world, reg)
    assert bad == [], "A11.32's gap does not bridge to the costing layer's: " + "; ".join(bad[:4])


# ---------------------------------------------------------------- U9's draw arms: recorded at every seed, tested across
# seeds by tests/seed_runs.py at 17(a)'s family-wise width (tests/scan_draws.py). Here: each estimator recovers the
# sigma a simulated world was drawn at, and moves when that sigma moves.
def _simulated(seed: int, cat: float, acct: float, door: float, week: float, doors: int = 40) -> dict:
    import math
    import random
    rng = random.Random(seed)
    lv = lambda s: rng.lognormvariate(-s * s / 2, s)  # noqa: E731

    def poisson(lam):
        if lam > 30:   # contract: not a registry value -- where the simulation's Poisson turns normal
            return max(0, round(rng.gauss(lam, math.sqrt(lam))))
        bound, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= rng.random()
            if p <= bound:
                return k
            k += 1

    mult = {s: lv(cat) for s in range(39)}
    pairs = {}
    for bn in "ABCDEF":
        for s in rng.sample(range(39), 20):
            a = lv(acct)
            for d in range(doors):
                rate = 3.0 * mult[s] * a * lv(door)
                pairs[(s, f"{bn}{d}")] = (bn, [(poisson(rate * c * lv(week)), c)
                                               for c in (1.0 + 0.3 * math.sin(w / 8.0) for w in range(52))])
    return pairs


def _estimates(pairs) -> tuple[float, float, float, float]:
    import scan_draws
    rates = scan_draws.pair_rates(pairs)
    week = scan_draws.sigma_week(pairs, rates)
    door = scan_draws.sigma_door(rates, week)
    acct, cat = scan_draws.two_way(rates, door)
    return week, door, acct, cat


DRAWN = (0.8, 0.6, 0.5, 0.25)   # contract: not a registry value -- a simulated world's catalogue, account, door, week


def test_the_scan_draw_estimators_recover_the_sigmas_a_world_was_drawn_at():
    week, door, acct, cat = _estimates(_simulated(7, *DRAWN))
    got = dict(week=week - DRAWN[3], door=door - DRAWN[2], acct=acct - DRAWN[1], cat=cat - DRAWN[0])
    tol = dict(week=0.02, door=0.03, acct=0.15, cat=0.3)   # contract: not a registry value -- one simulated world
    assert {k: round(v, 3) for k, v in got.items() if abs(v) > tol[k]} == {}


@pytest.mark.parametrize("term", [0, 1, 2, 3], ids=["catalogue", "account", "door", "week"])
def test_a_scan_draw_off_its_sigma_moves_its_estimate(term):
    moved = list(DRAWN)
    moved[term] *= 1.6
    at, off = _estimates(_simulated(7, *DRAWN)), _estimates(_simulated(7, *moved))
    which = (3, 2, 1, 0)[term]   # the estimates come back week, door, account, catalogue
    assert off[which] > at[which] * 1.25, (at, off)


# The costing characterization (U15 step 5) is in test_r7_ledger.py: it takes the corruption ledger back, and this file
# never reads truth.
