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
import seed_po_revisions as po
import seed_retailer

ROOT = Path(__file__).resolve().parents[1]
B = realism_bundle.load()
SEVERAL_SD = 4          # contract: not a registry value -- how far a drawn share may sit from its rate
WHOLESALE = [(c, k) for c, k in r6.CHANNELS if c != "small_account"]


def g10(name):
    return B.constant("group10_floors", name)


@pytest.fixture(scope="module")
def world():
    with pytest.MonkeyPatch.context() as mp:
        return po_world.build(mp)


@pytest.fixture(scope="module")
def unrevised():
    """The same world with no revision drawn."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(po, "_draw", lambda *_a: [])
        return po_world.build(mp)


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
    order's dollars enter are the same rows."""
    moved = 0
    for channel, _ in r6.CHANNELS:
        t = f"raw.{channel}_shipment_lines"
        mine, theirs = ({(r["shipment_id"], r["sku"]): r for r in w[t]} for w in (world, unrevised))
        units = {}
        for w, name in ((world, "a"), (unrevised, "b")):
            order = {s["shipment_id"]: s for s in w[f"raw.{channel}_shipments"]}
            at = {(r["order_id"], r["sku"]): r["units_current"] for r in w[f"raw.{channel}_order_lines"]}
            units[name] = {k: at[order[k[0]]["order_id"], k[1]] for k in (mine if name == "a" else theirs)}
        same = [k for k in mine.keys() & theirs.keys() if units["a"][k] == units["b"][k]]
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
def test_the_types_the_whole_order_share_and_the_cancels_are_a5_07s_and_a5_08s(world):
    rows = world["raw.po_revisions"]
    kinds, mix = Counter(r["revision_type"] for r in rows), g10("A508_MIX")
    # the few cases on a shop's line leave little room for an increase, so those become cuts: read at the wholesale lines
    wide = [r for r in rows if not r["n37_order_id"]]
    for kind, share in mix.items():
        n = Counter(r["revision_type"] for r in wide)[kind]
        assert _near(n, len(wide), share / 100), (kind, n / len(wide))
    assert _near(sum(r["sku"] is None for r in rows), len(rows), po.WHOLE_SHARE / 100)
    orders = sum(len(world[f"raw.{c}_orders"]) for c, _ in r6.CHANNELS)
    assert _near(kinds["cancel_order"], orders, sum(g10("A507_RATE").values()))


@pytest.mark.parametrize("t", range(3))
def test_the_retailers_share_of_changes_and_the_on_time_share_are_the_years(world, t):
    """Cinderhaven's side is short of A5.03 by A5.10's data_defect rows, U11's to write."""
    year = str(seed_config.WINDOW_START.year + t)
    first, last = g10("A503_RETAILER")
    share = (first + (last - first) * t / 2) / 100
    held = po.CINDERHAVEN_REASONS["data_defect"] / sum(po.CINDERHAVEN_REASONS.values())
    placed = {o["order_id"]: o for c, _ in r6.CHANNELS for o in world[f"raw.{c}_orders"] if o["po_date"][:4] == year}
    rows = [r for r in world["raw.po_revisions"] if next(r[k] for _, k in r6.CHANNELS if r[k]) in placed]
    assert _near(sum(r["initiated_by"] == "retailer" for r in rows), len(rows), share / (1 - held * (1 - share)))
    ships = [s for c, _ in r6.CHANNELS for s in world[f"raw.{c}_shipments"] if s["order_id"] in placed]
    late = sum(s["ship_date"] > placed[s["order_id"]]["requested_ship_date"] for s in ships)
    # a month's own rate is drawn too, at A5.17's spread, a month an account
    assert abs(late / len(ships) - (1 - g10("ONTIME")[t] / 100)) < 0.03   # contract: not a registry value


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
                assert least - 1e-9 <= after / before - 1 <= most + 1e-9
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
