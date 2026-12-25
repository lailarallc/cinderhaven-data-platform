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
import seed_plant_stockouts as plant
import seed_po_revisions as po
import seed_retailer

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
    defects = [[r for r in w["raw.retailer_chargebacks"] if r["triggered_by_field"]] for w in (world, unrevised)]
    assert defects[0] == defects[1]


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


def test_what_belongs_to_u11_is_not_written(world):
    assert all(r["reason_code"] != "data_defect" for r in world["raw.po_revisions"])
    for channel, key in r6.CHANNELS:
        lines, revs = po_world.channel_lines(world, channel, key)
        assert all(r6.terms(ln, revs.get(ln.po, [])).over_ship == 0 for ln in lines)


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
    of y1's rows; the retailer's stay there, Cinderhaven's grow to A5.03's share in cuts and date changes; its data_defect
    share is U11's."""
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
    kept = 1 - po.CINDERHAVEN_REASONS["data_defect"] / sum(po.CINDERHAVEN_REASONS.values())
    return {(who, k): n * part / 100 for who, d, part in (("retailer", retailer, 1), ("cinderhaven", ours, kept))
            for k, n in d.items()}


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
            kept = 1 - po.CINDERHAVEN_REASONS["data_defect"] / sum(po.CINDERHAVEN_REASONS.values())
            assert {k: n * (kept if k[0] == "cinderhaven" else 1) for k, n in e.items() if n} == pytest.approx(_expected(t))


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
    text = (tests / "assert_distributor_operational_chargebacks_have_triggering_event.sql").read_text(encoding="utf-8")
    assert {int(re.search(r"requested_ship_date \+ (\d+)", text).group(1))} == {
        seed_orders.TRANSIT[n][1] for n in seed_orders.DISTRIBUTORS}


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


def test_a_quarter_that_never_clears_stops_the_build(monkeypatch):
    monkeypatch.setattr(po, "_drop_line", lambda *_a: 101)
    with pytest.raises(RuntimeError, match="stay below the drop line"):
        _account("Walmart", "Walmart")
