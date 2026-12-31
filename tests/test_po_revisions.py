"""The PO lifecycle (plan U10, origin-R6; spec 05): generation/seed_po_revisions.py, through the writers that use it.

Fast tier: both seeders run offline on made-up sales (tests/po_world.py), so every row here is one they would write.
Database tier: the same check on the built world, against the warehouse's own decomposition.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

import po_world
import r6_reconciliation as r6
import realism_bundle
import seed_config
import seed_orders
import seed_error_injection
import seed_orders
import seed_plant_stockouts as plant
import seed_po_revisions as po
import seed_retailer
from seed_error_injection import SetupError

ROOT = Path(__file__).resolve().parents[1]
B = realism_bundle.load()
SEVERAL_SD = 4          # contract: not a registry value -- how far a drawn share may sit from its rate
WHOLESALE = [(c, k) for c, k in r6.CHANNELS if c != "small_account"]


def g10(name):
    return B.constant("group10_floors", name)


def _built(mp) -> dict:
    """The world with the plant's calendar it was written on, {size: weeks out}."""
    world = po_world.build(mp)
    return {**world, "calendar": plant._CALENDAR}


@pytest.fixture(scope="module")
def world():
    with pytest.MonkeyPatch.context() as mp:
        return _built(mp)


@pytest.fixture(scope="module")
def unrevised():
    """The same world with no revision drawn."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(po, "_draw", lambda *_a: [])
        return _built(mp)


def _problems(world) -> list[str]:
    bad = []
    for channel, key in r6.CHANNELS:
        lines, revs = po_world.channel_lines(world, channel, key)
        assert lines and revs
        for ln in lines:
            t = r6.terms(ln, revs.get(ln.po, []))
            bad += r6.problems(ln, revs.get(ln.po, []), {k: getattr(t, k) for k in r6.FIVE})
    return bad


def _near(n: int, of: int, p: float) -> bool:
    return abs(n - of * p) <= SEVERAL_SD * (of * p * (1 - p)) ** 0.5


# ---------------------------------------------------------------- the identity
def test_the_five_terms_reconcile_to_zero_on_every_line_of_every_channel(world):
    assert _problems(world) == []


def _first(world, table, pick):
    rows = [dict(r) for r in world[table]]
    row = next(r for r in rows if pick(r))
    return {**world, table: rows}, row, rows


def test_a_lost_revision_fails(world):
    broken, row, rows = _first(world, "raw.po_revisions", lambda r: r["revision_type"] == "cut")
    rows.remove(row)
    assert any("the revisions rebuild" in p for p in _problems(broken))


def test_a_current_quantity_off_by_one_fails(world):
    broken, row, _ = _first(world, "raw.distributor_order_lines", lambda r: r["revision_count"] != "0")
    row["units_current"] = str(int(row["units_current"]) + 1)
    assert len(_problems(broken)) == 1


def test_a_shipment_on_a_cancelled_line_fails(world):
    dead = next(r for r in world["raw.retailer_order_lines"] if r["is_cancelled"] == "True" and any(
        s["order_id"] == r["order_id"] for s in world["raw.retailer_shipments"]))
    sid = next(s["shipment_id"] for s in world["raw.retailer_shipments"] if s["order_id"] == dead["order_id"])
    broken = {**world, "raw.retailer_shipment_lines": world["raw.retailer_shipment_lines"] + [
        {"shipment_id": sid, "sku": dead["sku"], "units_shipped": "12"}]}
    assert any("cancelled to 0 and shipped 12" in p for p in _problems(broken))


# ---------------------------------------------------------------- what a revision may not move
def test_revisions_move_no_order_count_and_no_invoiced_dollar(world, unrevised):
    for channel, _ in r6.CHANNELS:
        who = {"small_account": "ordering_channel"}.get(channel, f"{channel}_id")
        for w in (world, unrevised):
            w[channel] = Counter(), defaultdict(int)
            for o in w[f"raw.{channel}_orders"]:
                k = o[who], o["po_date"][:4]
                w[channel][0][k] += 1
                w[channel][1][k] += round(float(o["total_value"]) * 100)
        assert world[channel][0] == unrevised[channel][0]
        # the own-file stale price is struck a line, so a taken-over line can only move whole lines between POs of a year
        assert dict(world[channel][1]) == dict(unrevised[channel][1])


def test_revisions_move_no_other_streams_draw(world, unrevised):
    """Every line both worlds ship at the same units has the same fill, reason, carrier and receipt; the draws that no
    order's dollars enter are the same rows. A cut or an increase can decide whether a size's shelf empties in a drawn
    week (seed_plant_calendar), so a few size-weeks are out in one world alone: a line's short may differ there and
    nowhere else, and there it must."""
    moved = 0
    out = [{(s, w) for s, weeks in x["calendar"].items() for w in weeks} for x in (world, unrevised)]
    one_world_alone = out[0] ^ out[1]
    assert out[0] & out[1]
    for channel, _ in r6.CHANNELS:
        t = f"raw.{channel}_shipment_lines"
        mine, theirs = ({(r["shipment_id"], r["sku"]): r for r in w[t]} for w in (world, unrevised))
        units = {}
        for w, name in ((world, "a"), (unrevised, "b")):
            order = {s["shipment_id"]: s for s in w[f"raw.{channel}_shipments"]}
            at = {(r["order_id"], r["sku"]): r["units_current"] for r in w[f"raw.{channel}_order_lines"]}
            units[name] = {k: at[order[k[0]]["order_id"], k[1]] for k in (mine if name == "a" else theirs)}
        same = [k for k in mine.keys() & theirs.keys() if units["a"][k] == units["b"][k]]
        turned = {k for k in same if (mine[k]["shortfall_reason"] is None) != (theirs[k]["shortfall_reason"] is None)}
        order_of = {s["shipment_id"]: s["order_id"] for s in world[f"raw.{channel}_shipments"]}
        week_of = {o["order_id"]: plant.week_ending(date.fromisoformat(o["po_date"])) for o in world[f"raw.{channel}_orders"]}
        assert turned == {k for k in same if (k[1], week_of[order_of[k[0]]]) in one_world_alone}
        same = sorted(set(same) - turned)
        assert len(same) > 0.9 * len(theirs)
        moved += len(theirs) - len(same)
        assert all((mine[k]["units_shipped"], mine[k]["shortfall_reason"])
                   == (theirs[k]["units_shipped"], theirs[k]["shortfall_reason"]) for k in same)
        ships = [{s["shipment_id"]: (s["carrier"], s.get("asn_sent"), s.get("asn_sent_late"))
                  for s in w[f"raw.{channel}_shipments"]} for w in (world, unrevised)]
        assert all(ships[0][k] == ships[1][k] for k in ships[0].keys() & ships[1].keys())
        if channel != "distributor":
            got = [{(r["shipment_id"], r["sku"]): (r["units_received"], r["discrepancy_reason"])
                    for r in w[f"raw.{channel}_receipt_lines"]} for w in (world, unrevised)]
            assert all(got[0][k] == got[1][k] for k in same if k in got[0] and k in got[1])
    assert moved, "the two worlds are the same, so this proves nothing"
    # a label charge is its line's own: the same dollars in both worlds on every line that ships on one day in both
    for channel, _ in r6.CHANNELS[:2]:
        day = [{s["shipment_id"]: (s["ship_date"], s["delivery_date"]) for s in w[f"raw.{channel}_shipments"]} for w in (world, unrevised)]
        out = [{(r["shipment_id"], r["sku"]) for r in w[f"raw.{channel}_shipment_lines"] if r["units_shipped"] != "0"} for w in (world, unrevised)]
        fined = [{(r["shipment_id"], r["sku"]): (r["month"], r["amount"]) for r in w[f"raw.{channel}_chargebacks"] if r["reason"] == "label_fine"}
                 for w in (world, unrevised)]
        held = [k for k in out[0] & out[1] if day[0][k[0]] == day[1][k[0]]]
        same_fines = all(fined[0].get(k) == fined[1].get(k) for k in held)
        assert same_fines


def test_the_same_seed_writes_the_same_revisions(world, monkeypatch):
    assert po_world.build(monkeypatch)["raw.po_revisions"] == world["raw.po_revisions"]


# ---------------------------------------------------------------- the rows
def test_the_original_is_what_the_plan_would_have_shipped_plus_what_was_taken_off(world):
    for channel, _ in r6.CHANNELS:
        for r in world[f"raw.{channel}_order_lines"]:
            cut = int(r["units_current"]) == 0
            assert (r["is_cancelled"] == "True") == cut and int(r["units_originally_requested"]) >= 1
            if r["revision_count"] == "0":
                assert not cut and r["units_current"] == r["units_originally_requested"]
            assert r.get("units_ordered", r["units_current"]) == r["units_current"]


def test_no_over_ship_is_written_yet(world):
    for channel, key in r6.CHANNELS:
        lines, revs = po_world.channel_lines(world, channel, key)
        assert all(r6.terms(ln, revs.get(ln.po, [])).over_ship == 0 for ln in lines)


# ---------------------------------------------------------------- data_defect: a charged setup error, then the reason (U11 slice 6a)
def cause_problems(world) -> set[str]:
    """Every label charge against the line it names, and every data_defect row against the charges. It names no row."""
    bad = set()
    for channel, key in r6.CHANNELS[:2]:
        who = {o["order_id"]: o[f"{channel}_id"] for o in world[f"raw.{channel}_orders"]}
        ship = {s["shipment_id"]: s for s in world[f"raw.{channel}_shipments"]}
        out = {(r["shipment_id"], r["sku"]) for r in world[f"raw.{channel}_shipment_lines"] if int(r["units_shipped"])}
        on = defaultdict(set)
        for r in world[f"raw.{channel}_order_lines"]:
            on[r["order_id"]].add(r["sku"])
        fines = [r for r in world[f"raw.{channel}_chargebacks"] if r["reason"] == "label_fine"]
        for r in fines:
            s = ship.get(r["shipment_id"])
            if not s or (r["shipment_id"], r["sku"]) not in out or s["order_id"] != r["order_id"] or who[r["order_id"]] != r[f"{channel}_id"]:
                bad.add("a label charge on a line that did not ship")
            elif r["month"][:7] != s["delivery_date"][:7]:
                bad.add("a label charge in another month than its load's")
        if len({(r["shipment_id"], r["sku"]) for r in fines}) != len(fines):
            bad.add("a line charged twice")
        if {r["reason"] for r in world[f"raw.{channel}_chargebacks"]} & {"damaged", "pricing_error"}:
            bad.add("an old random chargeback")
        charged = {(r[f"{channel}_id"], r["sku"]) for r in fines}
        for r in world["raw.po_revisions"]:
            if r[key] and r["reason_code"] == "data_defect" and not any(
                    (who[r[key]], s) in charged for s in ([r["sku"]] if r["sku"] else on[r[key]])):
                bad.add("a data_defect row with no charged size behind it")
    if any(r["reason_code"] == "data_defect" for r in world["raw.po_revisions"] if r["n37_order_id"]):
        bad.add("a data_defect row at a small shop, which has no setup")
    return bad


def test_every_label_charge_has_its_line_and_every_data_defect_row_its_charge(world):
    clean = cause_problems(world) == set()
    assert clean


def test_the_cause_check_fails_on_each_broken_world(world):
    table = "raw.retailer_chargebacks"
    fines = [r for r in world[table] if r["reason"] == "label_fine"]
    others = [r for r in world[table] if r["reason"] != "label_fine"]
    revs = world["raw.po_revisions"]
    at_retail = next(i for i, r in enumerate(revs) if r["order_id"] and r["sku"])
    broken = {
        "a line charged twice": {table: world[table] + fines[:1]},
        "a label charge on a line that did not ship": {table: others + [{**fines[0], "shipment_id": "nowhere"}]},
        "a label charge in another month than its load's": {table: others + [{**fines[0], "month": "2020-01-01"}]},
        "an old random chargeback": {table: world[table] + [{**fines[0], "reason": "damaged"}]},
        "a data_defect row with no charged size behind it": {
            table: others, "raw.po_revisions": [{**revs[at_retail], "reason_code": "data_defect"}]},
        "a data_defect row at a small shop, which has no setup": {
            "raw.po_revisions": [{**next(r for r in revs if r["n37_order_id"]), "reason_code": "data_defect"}]},
    }
    for why, change in broken.items():
        caught = why in cause_problems({**world, **change})
        assert caught, why


def test_the_pre_injection_world_has_no_label_charge_and_no_data_defect_row(monkeypatch):
    monkeypatch.setenv(seed_error_injection.WORLD_VAR, "pre_injection")
    w = po_world.build(monkeypatch)
    none = (all(r["reason_code"] != "data_defect" for r in w["raw.po_revisions"])
            and all(r["reason"] != "label_fine" for c, _ in r6.CHANNELS[:2] for r in w[f"raw.{c}_chargebacks"]))
    assert none


DAY = date(2024, 3, 1)
WRONG, FINE, OTHER = list(po.PACK)[:3]


def _one(line=None, days=0, **errors):
    """A PO of WRONG and FINE with one Cinderhaven data_defect cut on `line`, or a date change of the whole order, and one of the
    retailer's rows. WRONG's setup is live on DAY and corrected ten days later, unless `errors` says which sizes are."""
    o = po.Order(DAY, 0, [po.Line(s, 10 * po.PACK[s], 100) for s in (WRONG, FINE)], DAY + timedelta(days=40), 2)
    o.wrong = {s: SetupError("A", s, DAY, ("case_pack",), DAY + timedelta(days=10)) for s in errors.get("wrong", (WRONG,))}
    at = next((ln for ln in o.lines if ln.sku == line), None)
    o.rows = [po.Row(DAY, po.RETAILER, "cut", "overstock_at_dc", o.lines[1]),
              po.Row(DAY + timedelta(days=days), po.CINDERHAVEN, "cut" if at else "date_change", "data_defect", at)]
    po._need_a_cause(o, "t", 1)
    return o


@pytest.mark.parametrize("line, days, wrong, on", [
    (WRONG, 0, (WRONG,), WRONG), (WRONG, 9, (WRONG,), WRONG),      # its own line, to the last wrong day
    (FINE, 0, (WRONG,), WRONG),                                    # another line of the PO: the row belongs on that one
    (FINE, 0, (WRONG, FINE), FINE), (WRONG, 0, (WRONG, FINE), WRONG),      # both wrong: its own
    (None, 0, (WRONG,), WRONG),                                    # the whole order
    (WRONG, -1, (WRONG,), None), (WRONG, 10, (WRONG,), None),      # before go-live, and on the day it is put right
    (WRONG, 0, (OTHER,), None), (None, 0, (OTHER,), None), (WRONG, 0, (), None)])   # the PO carries no size in error
def test_a_data_defect_row_keeps_its_reason_only_with_a_charged_error_on_its_po(line, days, wrong, on):
    """On the wrong size's line, with its units and its day, and only if that error was charged; renamed otherwise."""
    for charged in (True, False):
        o = _one(line, days, wrong=wrong)
        row = o.rows[1]
        assert [causes for _, causes, _ in o.held] == ([[on]] if on else [])
        po.name_the_causes([("A", o)], {("A", on)} if charged else {("B", on)})
        assert len(o.rows) == 2 and o.rows[0].reason == "overstock_at_dc"
        assert (row.reason == "data_defect") == (charged and on is not None)
        if row.line:
            assert row.line.sku == (on or line)


def test_a_renamed_row_takes_the_same_reason_whenever_it_is_renamed():
    early, late = _one(WRONG, wrong=()), _one(WRONG)
    po.name_the_causes([("A", late)], set())
    assert early.rows[1].reason == late.rows[1].reason != "data_defect"


def test_a_row_moves_to_no_line_that_is_already_cancelled():
    """Nothing follows a line's cancel. The PO's own size in error is cancelled first, so the row has no line to go on."""
    o = po.Order(DAY, 0, [po.Line(s, 10 * po.PACK[s], 100) for s in (WRONG, FINE)], DAY + timedelta(days=40), 2)
    o.wrong = {WRONG: SetupError("A", WRONG, DAY, ("case_pack",), DAY + timedelta(days=10))}
    o.rows = [po.Row(DAY, po.RETAILER, "cancel_line", "overstock_at_dc", o.lines[0]), po.Row(DAY, po.CINDERHAVEN, "cut", "data_defect", o.lines[1])]
    po._need_a_cause(o, "t", 1)
    assert not o.held and o.rows[1].line is o.lines[1] and o.rows[1].reason != "data_defect"


def test_a_second_reason_is_drawn_at_the_other_reasons_weights():
    n, got = 6000, Counter()
    for i in range(n):
        o = po.Order(DAY, 0, [po.Line(FINE, 12, 100)])
        o.rows = [po.Row(DAY, po.CINDERHAVEN, "cut", "data_defect", o.lines[0])]
        po._need_a_cause(o, "t", i)
        got[o.rows[0].reason] += 1
    weights = {"allocation_shortage": 30, "production_shortfall": 20, "ingredient_shortage": 10, "capacity_constraint": 8,
               "minimum_order_not_met": 7, "credit_risk": 5}                                       # A5.10, less data_defect
    assert set(got) == set(weights)
    assert all(_near(got[k], n, w / sum(weights.values())) for k, w in weights.items())


def _lives(mp=None):
    """Two hundred small POs at each of two accounts, through live(). With `mp`, data_defect rows stay as drawn."""
    if mp:
        mp.setattr(po, "_need_a_cause", lambda *_a: None)
    out = []
    for name in ("Walmart", "UNFI"):
        pos = [po.Order(date(2024, 1, 1) + timedelta(days=i), 0, [po.Line(s, 20 * po.PACK[s], 100) for s in (WRONG, FINE, OTHER)])
               for i in range(200)]
        out += po.live(name, pos, B, po.LEAD[name], po.TRANSIT[name])
    return out


def test_a_renamed_row_keeps_its_units_and_dates_and_moves_no_other_draw(monkeypatch):
    renamed, kept = _lives(), _lives(monkeypatch)
    full = lambda o: [(x.day, x.who, x.kind, x.before, x.after, x.ship_before, x.ship_after, x.number) for x in o.rows]  # noqa: E731
    changed = 0
    for a, b in zip(renamed, kept, strict=True):
        assert full(a) == full(b)
        assert [ln.columns for ln in a.lines] == [ln.columns for ln in b.lines]
        assert (a.requested, a.due, a.ship, a.arrives, a.late) == (b.requested, b.due, b.ship, b.arrives, b.late)
        for x, y in zip(a.rows, b.rows):
            assert x.reason != "data_defect" and (x.reason == y.reason) == (y.reason != "data_defect")
            changed += x.reason != y.reason
    assert changed > 10


def test_the_log_says_nothing_of_the_drawn_errors():
    """How many rows have a cause or were renamed, and which errors have a row, are truth's (DECISIONS 2026-11-09): the log reads the same
    with them and without."""
    def printed(tell):
        lives = [("Walmart", _one(WRONG)), ("UNFI", _one(None, wrong=(OTHER,)))]
        assert lives[0][1].held and all(o.wrong for _, o in lives)
        for _, o in () if tell else lives:
            po.name_the_causes([("A", o)], set())
            o.held, o.wrong = [], {}
        return po.report(lives, B)
    assert printed(True) == printed(False)
    assert not any(word in line for line in printed(True) for word in ("held", "renamed", "setup error"))


def test_the_wholesale_plan_reads_its_errors_off_each_accounts_shelf(monkeypatch):
    """A setup error at one account is no cause at another."""
    seen = {}
    monkeypatch.setattr(seed_error_injection, "setup_errors", lambda made: seen.update(made=made) or [
        SetupError("RET-WALMART", WRONG, DAY, ("case_pack",), DAY + timedelta(days=10))])
    plan = [(a, seed_orders.PO(DAY, DAY, DAY, 0, 1.0, 1, [(FINE, 12)], {WRONG: date(2023, 7, 1)})) for a in ("RET-WALMART", "RET-KROGER")]
    lives = dict(po.wholesale(plan, lambda *_a: 1.0, B))
    assert seen["made"] == [("RET-KROGER", WRONG, date(2023, 7, 1)), ("RET-WALMART", WRONG, date(2023, 7, 1))]
    assert (set(lives["RET-WALMART"].wrong), set(lives["RET-KROGER"].wrong)) == ({WRONG}, set())


def test_every_planned_po_carries_its_accounts_first_days():
    packs = [p["sku"] for p in seed_config.CLUB_SKUS if seed_config.takes("RET-COSTCO", p)]
    since = {s: seed_config.CLUB_FROM for s in packs}
    sales = seed_orders.Sales("RET-COSTCO", {s: {w: 900 for w in seed_orders.week_ends() if w > since[s]} for s in packs}, since)
    pos = seed_orders.plan_account(seed_config.init_rng(1), "RET-COSTCO", sales,
                                   lambda s, d: seed_config.wholesale_price("RET-COSTCO", s, d), B)
    assert packs and pos and all(p.first == since for p in pos)


def test_a_change_is_dated_inside_its_po_and_only_a_late_cancel_after_the_ship_date(world):
    placed = {o["order_id"]: o for c, _ in r6.CHANNELS for o in world[f"raw.{c}_orders"]}
    seen = 0
    for r in world["raw.po_revisions"]:
        o = placed[next(r[k] for _, k in r6.CHANNELS if r[k])]
        assert sum(r[k] is not None for _, k in r6.CHANNELS) == 1
        assert o["po_date"] <= r["revision_date"] <= str(seed_config.WINDOW_END)
        assert (int(r["days_before_requested_ship"]) < 0) == (r["reason_code"] == "late_cancel")
        if r["reason_code"] == "late_cancel":
            seen += 1
            assert (r["initiated_by"], r["revision_type"], r["sku"]) == ("retailer", "cancel_order", None)
        if r["revision_type"] == "increase":
            assert r["initiated_by"] == "retailer" and r["sku"]
        if r["sku"] is None:
            assert r["revision_type"] in ("cancel_order", "date_change")
        assert (r["requested_ship_after"] is not None) == (r["revision_type"] == "date_change")
    assert seen


def test_a_cancelled_po_ships_nothing_and_is_deducted_and_charged_nothing(world):
    for channel, _ in r6.CHANNELS:
        gone = {o["order_id"] for o in world[f"raw.{channel}_orders"] if o["order_status"] == "cancelled"}
        assert gone
        for table in (f"raw.{channel}_shipments", f"raw.{channel}_deductions", "raw.retailer_pack_records"):
            assert not gone & {r["order_id"] for r in world.get(table, [])}
        for o in world[f"raw.{channel}_orders"]:
            assert (o["order_id"] in gone) == (o["cancelled_date"] is not None) == (o["total_units"] == "0")


def _bases(world) -> dict:
    """{carrier: {year: the gross its deductions sit on}}, read off the whole built world."""
    import bucket3 as b3
    built = {c: dict.fromkeys(b3.YEARS, 0.0) for c, _ in r6.CHANNELS}
    for c in built:
        price = {(r["order_id"], r["sku"]): float(r["unit_price"]) for r in world[f"raw.{c}_order_lines"]}
        placed = {r["order_id"]: int(r["po_date"][:4]) for r in world[f"raw.{c}_orders"]}
        order = {r["shipment_id"]: r["order_id"] for r in world[f"raw.{c}_shipments"]}
        for r in world[f"raw.{c}_shipment_lines"]:
            o = order[r["shipment_id"]]
            built[c][placed[o]] += int(r["units_shipped"]) * price[o, r["sku"]]
    return b3.carried(built | {"own_site": {y: v * 0.7 for y, v in po_world.ONLINE_GROSS.items()},
                               "amazon": {y: v * 0.3 for y, v in po_world.ONLINE_GROSS.items()}})


def test_both_seeders_put_their_deductions_on_every_channels_gross(world):
    """Ruling 20261223-0015, end to end: the types no event writes (bucket 3's and the partners' own errors), and the short-ship
    dollars (those two and the plant's), sit on the base read off the whole built world. The seeders split the online dollars and
    the small tier at A5.38's shares, so built and drawn differ by what the fills moved."""
    import bucket3 as b3
    import seed_assessment
    import seed_deductions
    own = set(B.constant("group10_floors", "A1017_MEAN")) - set(seed_assessment.NOT_OWN)
    bases = _bases(world)
    events = seed_assessment.event_types() - set(seed_assessment.TYPE.values())       # what is fined draws no deduction
    for c in b3.CARRIERS:
        rows = [(r["deduction_type"], float(r["amount"]), date.fromisoformat(r["deduction_date"])) for r in world[f"raw.{c}_deductions"]]
        bad = [x for x in b3.mix_problems(B, bases[c], rows, own) if not any(k in x for k in events)]
        assert not bad, f"{c}: a type no event writes is off its dollars"
        got = sum(v for k, v, d in rows if k == "short_ship" and d.year in b3.YEARS)
        plant = sum(bases[c][y] * share for y, share in zip(b3.YEARS, seed_deductions.plant_short_share(B)))
        structural = sum(v for (_, k), v in b3.want(B, bases[c], own).items() if k == "short_ship")
        assert got == pytest.approx(plant + structural, rel=0.01), c


def test_bucket_3_alone_is_on_the_mix_once_the_errors_rows_are_taken_out(world):
    """tests/acceptance/test_structural_deductions.py's reading of a world with errors in it, and what it must still catch."""
    import bucket3 as b3
    errors, built = {e["deduction_id"] for e in world["truth.deduction_errors"]}, _bases(world)
    exact = lambda c, rows: {x.split(":")[0] for x in b3.mix_problems(B, built[c], rows)}  # noqa: E731
    for c in b3.CARRIERS:
        order = {s["shipment_id"]: s["order_id"] for s in world[f"raw.{c}_shipments"]}
        short = {order[r["shipment_id"]] for r in world[f"raw.{c}_shipment_lines"] if int(r["units_shipped"]) < int(r["units_ordered"])}
        plants = {r["deduction_id"] for r in world[f"raw.{c}_deductions"] if r["deduction_type"] == "short_ship" and r["order_id"] in short}
        named = errors | plants
        rows = [(r["deduction_id"], r["deduction_type"], float(r["amount"]), date.fromisoformat(r["deduction_date"])) for r in world[f"raw.{c}_deductions"]]
        ours = b3.less_named(rows, named)
        assert exact(c, ours) == set(), f"{c}: a type of bucket 3's is off its dollars"
        assert exact(c, b3.less_named(rows, ())), f"{c}: the errors' rows moved nothing"
        assert {eval(x)[1] for x in exact(c, b3.less_named(rows, errors))} == {"short_ship"}, f"{c}: the plant's short-pays moved something else, or nothing"
        amounts = lambda named: {x.split(":")[0] for x in b3.amount_problems(B, b3.less_named(rows, named))}  # noqa: E731
        assert amounts(named) == set(), f"{c}: a type of bucket 3's is off A10.17"
        stale = {e["deduction_id"] for e in world["truth.deduction_errors"] if e["error_type"] == "stale_price_retailer_file"}
        assert amounts(named - stale) == ({"pricing_error"} if c == "retailer" else set())                     # a PO caps the stale file's deductions
        other = next(r for r in ours if r[0] == "other")
        assert exact(c, [*ours, ("late_otif", *other[1:])]) == {str((other[2].year, "late_otif"))}, f"{c}: a late fine with no late load passed"
        for kind in ("pricing_error", "receiving_miscount", "damaged_unsaleables"):       # the mix broken with the errors in
            moved = [("spoilage_shortdated" if k == kind and d.year == 2024 else k, v, d) for k, v, d in ours]
            assert exact(c, moved) == {str((2024, kind)), str((2024, "spoilage_shortdated"))}, f"{c} {kind}: a broken mix passed"
        assert not any(ch.isdigit() for x in b3.mix_problems(B, built[c], []) for ch in x.split(":")[1]), "a problem prints a figure"


def test_a_cancelled_shop_order_is_charged_no_freight_and_pays_nothing(world):
    gone = {o["order_id"]: o for o in world["raw.small_account_orders"] if o["order_status"] == "cancelled"}
    assert all(float(o[c]) == 0 for o in gone.values() for c in ("freight_amount", "handling_amount", "trade_allowance"))
    assert not {o[3:] for o in gone} & {r["remittance_id"][3:] for r in world["raw.small_account_remittances"]}


def test_the_shops_acknowledge_nothing_and_a_partner_acknowledges_only_cinderhavens_changes(world):
    assert all(r["units_acknowledged"] is None for r in world["raw.small_account_order_lines"])
    changed = 0
    for channel, key in WHOLESALE:
        touched = {(r[key], r["sku"]) for r in world["raw.po_revisions"] if r[key] and r["initiated_by"] == "cinderhaven"}
        for r in world[f"raw.{channel}_order_lines"]:
            if int(r["units_acknowledged"]) != int(r["units_originally_requested"]):
                changed += 1
                assert int(r["units_acknowledged"]) < int(r["units_originally_requested"])
                assert (r["order_id"], r["sku"]) in touched or (r["order_id"], None) in touched
    assert changed


# ---------------------------------------------------------------- the rates, read off the bundle
def _expected(t: int) -> dict:
    """{(who, kind): rows a PO} in window year t, off the rows alone and not off po.rates: A5.07's order cancels are A5.08's 5%
    of y1's rows; the retailer's stay there, Cinderhaven's grow to A5.03's share in cuts and date changes."""
    mix, rate = g10("A508_MIX"), g10("A507_RATE")
    first, last = g10("A503_RETAILER")
    share, y1 = first + (last - first) * t / 2, 100 * sum(rate.values()) / (mix["cancel_order"] / 100)     # y1's rows per 100 POs
    line = y1 * mix["cancel_line"] / 100
    retailer = {"cancel_order": 100 * rate["order_retailer"], "increase": y1 * mix["increase"] / 100,
                "cancel_line": line * g10("A507_LINE_SPLIT")["line_retailer"] / 100}
    ours = {"cancel_order": 100 * rate["order_cinderhaven"], "cancel_line": line * g10("A507_LINE_SPLIT")["line_cinderhaven"] / 100}
    rows = y1 * first / 100
    for d, total in ((retailer, rows), (ours, rows * (100 - share) / share)):
        left = total - sum(d.values())
        d.update({k: left * mix[k] / (mix["cut"] + mix["date_change"]) for k in ("cut", "date_change")})
    return {(who, k): n / 100 for who, d in (("retailer", retailer), ("cinderhaven", ours)) for k, n in d.items()}


def _off(rows, pos: int, t: int) -> list:
    """The kinds whose count sits over SEVERAL_SD Poisson sds from the registry's."""
    got = Counter((r["initiated_by"], r["revision_type"]) for r in rows)
    return [(k, got[k], round(n * pos, 1)) for k, n in _expected(t).items() if abs(got[k] - n * pos) > SEVERAL_SD * (n * pos) ** 0.5]


def _by_year(world, t: int):
    year = str(seed_config.WINDOW_START.year + t)
    placed = {o["order_id"]: o for c, _ in r6.CHANNELS for o in world[f"raw.{c}_orders"] if o["po_date"][:4] == year}
    return placed, [r for r in world["raw.po_revisions"] if next(r[k] for _, k in r6.CHANNELS if r[k]) in placed]


@pytest.mark.parametrize("t", range(3))
def test_rows_by_type_and_initiator_are_the_registrys(world, t):
    placed, rows = _by_year(world, t)
    assert _off(rows, len(placed), t) == []


def test_increases_turned_into_cuts_or_lost_cancels_fail_the_rows(world):
    placed, rows = _by_year(world, 2)
    turned = [{**r, "revision_type": "cut" if r["revision_type"] == "increase" else r["revision_type"]} for r in rows]
    assert ("retailer", "increase") in [k for k, *_ in _off(turned, len(placed), 2)]
    lost = [r for r in rows if r["revision_type"] != "cancel_line"]
    assert {k for k, *_ in _off(lost, len(placed), 2)} >= {("retailer", "cancel_line"), ("cinderhaven", "cancel_line")}


def test_the_retailers_rows_a_po_are_flat_and_cinderhavens_grow_to_a5_03():
    for name in g10("POS"):
        by = [po.rates(name, t, B)["expected"] for t in range(3)]
        totals = [[sum(n for (w, _), n in e.items() if w == who) for who in ("retailer", "cinderhaven")] for e in by]
        assert len({round(r, 12) for r, _ in totals}) == 1
        first, last = g10("A503_RETAILER")
        assert [100 * r / (r + c) for r, c in totals] == pytest.approx([first, (first + last) / 2, last])
        for t, e in enumerate(by):
            assert {k: n for k, n in e.items() if n} == pytest.approx(_expected(t))


def test_the_whole_order_cancel_split_is_a5_07s_whatever_group_10s_constant_says(monkeypatch):
    """A5.07's 1.0 and 0.5% of POs make the split 66.7 / 33.3; A503_ORDER_CANCEL_RETAILER (70 on spec main) never reaches
    the generator (owner, 2026-12-21, condition 4)."""
    rate = g10("A507_RATE")
    before = {name: [po.rates(name, t, B)["expected"] for t in range(3)] for name in g10("POS")}
    for planted in (0, 50, 100):
        monkeypatch.setitem(B._overrides, ("constant", "group10_floors", "A503_ORDER_CANCEL_RETAILER"), planted)
        assert {name: [po.rates(name, t, B)["expected"] for t in range(3)] for name in g10("POS")} == before
    for name, years in before.items():
        for e in years:      # cancel_order rows a PO, the retailer's late cancels inside its own
            assert (e["retailer", "cancel_order"], e["cinderhaven", "cancel_order"]) == pytest.approx(
                (rate["order_retailer"], rate["order_cinderhaven"])), name


def test_the_whole_order_rows_are_a5_08s_share(world):
    _, rows = _by_year(world, 0)
    assert _near(sum(r["sku"] is None for r in rows), len(rows), po.WHOLE_SHARE / 100)


@pytest.mark.parametrize("t", range(3))
def test_the_on_time_share_is_the_years(world, t):
    placed, _ = _by_year(world, t)
    ships = [s for c, _ in r6.CHANNELS for s in world[f"raw.{c}_shipments"] if s["order_id"] in placed]
    late = sum(s["ship_date"] > placed[s["order_id"]]["requested_ship_date"] for s in ships)
    # a month's own rate is drawn too, at A5.17's spread, a month an account
    assert abs(late / len(ships) - (1 - g10("ONTIME")[t] / 100)) < 0.03   # contract: not a registry value


def test_an_increase_on_a_small_line_is_one_case_and_never_a_cut():
    sku, pack = next(iter(po.PACK.items()))
    least = g10("A504_INCREASE")[0] / 100
    for cases, one in ((2, True), *((n, False) for n in range(3, 60))):
        row = po.Row(date(2024, 3, 1), "retailer", "increase", "forecast_change", po.Line(sku, cases * pack, 100))
        before = po._before(seed_config.keyed_rng(7, "x"), row, cases * pack, B)
        assert (row.kind, row.one_case) == ("increase", one) and 0 < before < cases * pack
        assert before == pack if one else least <= cases * pack / before - 1 <= g10("A504_INCREASE")[1] / 100


def test_half_the_cuts_are_below_the_registered_median():
    sku = next(iter(po.PACK))
    rng = seed_config.keyed_rng(8, "x")
    for who, median in (("retailer", g10("CUT_DEPTH")[1]), ("cinderhaven", po.CINDERHAVEN_CUT / 100)):
        n, after = 4000, 100_000 * po.PACK[sku]
        below = 0
        for _ in range(n):
            before = po._before(rng, po.Row(date(2024, 3, 1), who, "cut", "x", po.Line(sku, after, 100)), after, B)
            below += 1 - after / before < median
        assert _near(below, n, 0.5)


def test_what_is_not_kept_as_drawn_is_counted_and_printed():
    sku, pack = next(iter(po.PACK.items()))
    o = po.Order(date(2024, 3, 1), 0, [po.Line(sku, pack, 100)], date(2024, 3, 8), 2)
    o.rows = [po.Row(o.day, "retailer", "increase", "forecast_change", o.lines[0]),
              po.Row(o.asked, "retailer", "cancel_order", "overstock_at_dc")]
    o.ship = o.asked
    po._settle_cancels([o], None, 5)                            # no other PO can take its units
    po._write_lines(seed_config.keyed_rng(9, "x"), o, True, B)
    assert o.rows == [] and o.cancel is None and o.lost == [("retailer", "cancel_order"), ("retailer", "increase")]
    printed = "\n".join(po.report([("Walmart", o)], B))
    assert "not kept as drawn: Walmart retailer cancel_order 2024: 1" in printed
    assert "not kept as drawn: Walmart retailer increase 2024: 1" in printed


@pytest.mark.parametrize("part_lines, kept", ((1, True), (2, False)))
def test_a_cancel_never_leaves_part_cases_on_two_pos(part_lines, kept):
    """One PO an account-year may break a case (tests/order_plan.py). At seed 0 a cancelled line took its part case to another."""
    skus = list(po.PACK)[:2]
    day = date(seed_config.WINDOW_START.year, 5, 1)
    units = [po.PACK[s] * 3 + (i < part_lines) for i, s in enumerate(skus)]
    odd = po.Order(day, 1, [po.Line(s, n, 100) for s, n in zip(skus, units)])
    whole = po.Order(day + timedelta(days=7), 1, [po.Line(s, po.PACK[s] * 5, 100) for s in skus])
    odd.rows = [po.Row(day, po.RETAILER, "cancel_line", "forecast_change", odd.lines[0])]
    po._settle_cancels([odd, whole], None, 7)
    assert odd.lines[0].cancelled is kept and bool(odd.lost) is not kept
    broken = [any(x.planned % po.PACK[x.sku] for x in o.lines if not x.cancelled) for o in (odd, whole)]
    assert sum(broken) == 1


def test_leads_and_transits_are_a5_06s(world):
    moved = {(r["order_id"] or r["distributor_order_id"]) for r in world["raw.po_revisions"]
             if r["revision_type"] == "date_change" and r["sku"] is None}
    for channel, who in (("retailer", "retailer_id"), ("distributor", "distributor_id")):
        ship = {s["order_id"]: s for s in world[f"raw.{channel}_shipments"]}
        seen = defaultdict(set)
        for o in world[f"raw.{channel}_orders"]:
            name = seed_orders.SHARE_ACCOUNT[o[who]]
            asked, day = date.fromisoformat(o["requested_ship_date"]), date.fromisoformat(o["po_date"])
            if o["order_id"] not in moved:
                seen[name].add((asked - day).days)
            s = ship.get(o["order_id"])
            if s and s["delivery_date"]:
                low, high = seed_orders.TRANSIT[name]
                assert low <= (date.fromisoformat(s["delivery_date"]) - date.fromisoformat(s["ship_date"])).days <= high
        assert all({min(d), max(d)} == set(seed_orders.LEAD[n]) for n, d in seen.items() if len(d) and n != "DPI")


def test_cut_and_increase_depths_stay_inside_a5_04(world):
    cuts, low, high = defaultdict(list), *(g10("CUT_DEPTH")[i] for i in (0, 2))
    for r in world["raw.po_revisions"]:
        if r["revision_type"] in ("cut", "increase"):
            before, after = int(r["units_before"]), int(r["units_after"])
            if r["revision_type"] == "cut":
                cuts[r["initiated_by"]].append(1 - after / before)
                assert low - 1e-9 <= cuts[r["initiated_by"]][-1] <= high + 1e-9
            else:
                least, most = (x / 100 for x in g10("A504_INCREASE"))
                one_case = after - before == po.PACK[r["sku"]]       # the smallest rise there is, where the line is small
                assert least - 1e-9 <= after / before - 1 and (one_case or after / before - 1 <= most + 1e-9)
    middle = {k: sorted(v)[len(v) // 2] for k, v in cuts.items()}
    assert middle["cinderhaven"] > middle["retailer"]


# ---------------------------------------------------------------- the copies of the due date in SQL
def _due() -> dict:
    return {rid: seed_orders.TRANSIT[seed_orders.SHARE_ACCOUNT[rid]][1] + seed_config.RETAILER_OTIF_WINDOW_DAYS[key]
            for rid, key in seed_retailer.RETAILER_KEY.items()}


def test_the_sql_that_reads_lateness_counts_the_generators_days():
    gather = (ROOT / "sql" / "canonical_gather.sql").read_text(encoding="utf-8")
    block = gather[gather.index("mabd(retailer_id, days)"):gather.index("sl AS (")]
    assert {k: int(v) for k, v in re.findall(r"\('(RET-\w+)', (\d+)\)", block)} == _due()
    tests = ROOT / "cinderhaven" / "tests"
    text = (tests / "assert_operational_chargebacks_have_triggering_event.sql").read_text(encoding="utf-8")
    got = {k: int(a) + int(b) for k, a, b in re.findall(r"\('(RET-\w+)', (\d+), (\d+)\)", text)}
    assert got == _due()


def test_an_on_time_shipment_is_never_past_due_and_a_late_one_always_is(world):
    who = {o["order_id"]: o for o in world["raw.retailer_orders"]}
    for s in world["raw.retailer_shipments"]:
        if s["delivery_date"]:
            o = who[s["order_id"]]
            asked = date.fromisoformat(o["requested_ship_date"])
            late = date.fromisoformat(s["delivery_date"]) > asked + timedelta(days=_due()[o["retailer_id"]])
            assert late == (date.fromisoformat(s["ship_date"]) > asked)


# ---------------------------------------------------------------- the built world
@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_every_line_of_the_built_world_reconciles_with_the_stored_decomposition(db):
    assert r6.world_problems(db) == []


# ---------------------------------------------------------------- two bad quarters running (ruling 20261225-2130)
def _account(name, key, b=B):
    """Three years of one account's POs, one every second day, through their life; b sets the registry it reads."""
    sku = next(iter(po.PACK))
    orders = [po.Order(date(2023, 1, 2) + timedelta(days=2 * i), 0, [po.Line(sku, 40 * po.PACK[sku], 500)]) for i in range(540)]
    return po.live(name, orders, b, po.LEAD[name], po.TRANSIT[name], key=key)


def _shares(orders):
    """{quarter of the requested ship date: % on time}, read off the finished POs as the check reads the shipments."""
    out = defaultdict(list)
    for o in orders:
        if not o.cancel and o.arrives <= seed_config.WINDOW_END and o.requested <= seed_config.WINDOW_END:
            out[po._quarter(o.requested.year, o.requested.month)].append(not o.late)
    return {q: 100 * sum(v) / len(v) for q, v in sorted(out.items())}


KEYS = [f"Walmart {n}" for n in range(12)]


def test_the_drop_line_is_a10_02s_and_only_walmart_has_one():
    assert {n: po._drop_line(n, B) for n in g10("POS") if po._drop_line(n, B) is not None} == {"Walmart": 80}


def test_a_pair_is_two_quarters_running_across_a_year_end_too():
    q4, q1 = po._quarter(2024, 12), po._quarter(2025, 1)
    assert q1 == q4 + 1 and [po._quarter(2024, m) - po._quarter(2024, 1) for m in (3, 4, 9, 10)] == [0, 1, 2, 3]
    assert po._pair({q4: 79.9, q1: 79.9}, 80) == q1
    assert po._pair({q4: 79.9, q1: 80, q1 + 1: 79.9}, 80) is None      # on the line is not below it, and a gap is no pair
    assert po._pair({q4: 79.9, q1 + 1: 79.9}, 80) is None


def test_no_walmart_pair_is_left_and_a_world_without_one_keeps_every_draw(monkeypatch):
    ruled = {k: _account("Walmart", k) for k in KEYS}
    monkeypatch.setattr(po, "_drop_line", lambda *_a: None)
    plain = {k: _account("Walmart", k) for k in KEYS}
    had = {k for k in KEYS if po._pair(_shares(plain[k]), 80) is not None}
    assert had and set(KEYS) - had, "the made-up accounts must hold some of each, or this proves nothing"
    assert [k for k in KEYS if po._pair(_shares(ruled[k]), 80) is not None] == []
    late = {k: [[(o.late, o.arrives) for o in w[k]] for w in (ruled, plain)] for k in KEYS}
    assert {k for k in KEYS if late[k][0] != late[k][1]} == had


def test_only_the_later_quarters_months_are_drawn_again(monkeypatch):
    seen = []
    draw = po._late_days
    monkeypatch.setattr(po, "_late_days", lambda key, y, m, attempt, *a: seen.append((y, m, attempt)) or draw(key, y, m, attempt, *a))
    for k in KEYS:
        seen.clear()
        _account("Walmart", k)
        again = [(y, m, n) for y, m, n in seen if n]
        for q, n in {(po._quarter(y, m), n) for y, m, n in again}:
            assert sorted(m for y, m, i in again if (po._quarter(y, m), i) == (q, n)) == [3 * (q % 4) + i for i in (1, 2, 3)]


def test_the_log_counts_the_quarters_drawn_again(monkeypatch, capsys):
    seen = set()
    draw = po._late_days
    monkeypatch.setattr(po, "_late_days", lambda key, y, m, attempt, *a: (attempt and seen.add(po._quarter(y, m))) or draw(key, y, m, attempt, *a))
    counts = []
    for k in KEYS:
        seen.clear()
        _account("Walmart", k)
        counts.append(len(seen))
        assert f"Walmart: quarters drawn again: {counts[-1]}\n" in capsys.readouterr().out
    assert min(counts) == 0 < max(counts)


def test_a_quarter_that_never_clears_stops_the_build(monkeypatch):
    monkeypatch.setattr(po, "_drop_line", lambda *_a: 101)
    with pytest.raises(RuntimeError, match="stay below the drop line"):
        _account("Walmart", "Walmart")
