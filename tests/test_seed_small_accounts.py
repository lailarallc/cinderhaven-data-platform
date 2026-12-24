"""The small-account writer (plan U13): the tier's dollars, orders, accounts and fees by year, and its own order shape."""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import po_world  # noqa: E402
import realism_bundle  # noqa: E402
import seed_assessment  # noqa: E402
import seed_over_ship  # noqa: E402
import seed_small_accounts as ss  # noqa: E402
from seed_ladder import order_dollars  # noqa: E402

G9 = "group9_ledger"


@pytest.fixture(scope="module")
def bundle():
    return realism_bundle.load()


@pytest.fixture(scope="module", autouse=True)
def calendar():
    """The plant's weeks on po_world's made-up sales, for every plan in this file."""
    with pytest.MonkeyPatch.context() as mp:
        for module in (po_world.seed_retailer, po_world.seed_distributor):
            mp.setattr(module, "wholesale_orders", lambda _cur, accounts, price: po_world.plans(accounts, price))
        po_world.settle(mp)
        yield


@pytest.fixture(scope="module")
def rows(bundle, calendar):
    got = ss.plan(bundle)
    return {t: [dict(zip(ss.COLUMNS[t], r, strict=True)) for r in rs] for t, rs in got.items()}


def _cents(x) -> int:
    return round(float(x) * 100)


def _year(row) -> int:
    return int(row["po_date"][:4])


def test_each_years_dollars_by_channel_are_the_tiers_share_split_as_a11_04_splits_it(bundle, rows):
    """The tier's ordered dollars: its A1.01 dollars over A5.11's fill (seed_ladder.order_dollars), to the cent."""
    got = Counter()
    for o in rows["raw.small_account_orders"]:
        got[_year(o), o["ordering_channel"]] += _cents(o["total_value"])
    split = bundle.constant(G9, "FAIRE_SPLIT")
    for t in range(len(bundle.constant(G9, "GROSS"))):
        y, total = ss.WINDOW_START.year + t, _cents(order_dollars("small", t, bundle))
        assert sum(v for (yy, _), v in got.items() if yy == y) == total
        assert all(abs(got[y, ch] - total * split[key]) <= 1 for key, ch in ss.CHANNELS)


def test_the_order_count_and_the_orders_an_account_places_are_the_registered_ones(bundle, rows):
    by = defaultdict(Counter)
    for o in rows["raw.small_account_orders"]:
        by[_year(o)][o["small_account_id"]] += 1
    lo, hi = ss.ORDERS_A_YEAR_BAND
    for t, y in enumerate(sorted(by)):
        assert sum(by[y].values()) == round(bundle.constant(G9, "small_orders")(t))
        assert lo <= min(by[y].values()) and max(by[y].values()) <= hi
        assert abs(sum(by[y].values()) / len(by[y]) - ss.ORDERS_A_YEAR) < 0.1
    for y in sorted(by)[1:]:
        gone = set(by[y - 1]) - set(by[y])
        assert abs(len(gone) / len(by[y - 1]) - ss.DORMANT_SHARE) < 0.01


def test_lines_sum_to_their_order_at_their_tiers_price(rows):
    lines = defaultdict(list)
    for ln in rows["raw.small_account_order_lines"]:
        lines[ln["order_id"]].append(ln)
    for o in rows["raw.small_account_orders"]:
        mine = lines[o["order_id"]]
        assert sum(_cents(x["line_total"]) for x in mine) == _cents(o["total_value"])
        assert sum(x["units_current"] for x in mine) == o["total_units"]
        assert all(x["units_acknowledged"] is None and x["is_cancelled"] == (x["units_current"] == 0) for x in mine)
        assert all(x["units_current"] == x["units_originally_requested"] for x in mine if not x["revision_count"])


def test_nothing_ships_more_than_ordered_but_a_load_or_is_received_more_than_shipped(rows):
    ordered = {(x["order_id"], x["sku"]): x["units_current"] for x in rows["raw.small_account_order_lines"]}
    order_of = {s["shipment_id"]: s["order_id"] for s in rows["raw.small_account_shipments"]}
    sent = {(x["shipment_id"], x["sku"]): x for x in rows["raw.small_account_shipment_lines"]}
    for (sid, sku), x in sent.items():
        asked = ordered[order_of[sid], sku]
        assert 0 <= x["units_shipped"] <= max(asked, seed_over_ship.shipped(order_of[sid], sku, asked))
        assert (x["shortfall_reason"] is None) == (x["units_shipped"] >= asked)
    for r in rows["raw.small_account_receipt_lines"]:
        assert 0 <= r["units_received"] <= sent[r["shipment_id"], r["sku"]]["units_shipped"]
    assert all(s["units_shipped"] for s in rows["raw.small_account_shipments"])


def receipt_problems(rows) -> set[str]:
    """A6.21 at a shop's dock: a miscount on 1.0% of the lines received, the carrier's damage on a line of 0.8% of shipments (A6.04), nothing else.
    Each rate is held to four standard errors. It names the rule, never a count."""
    lines, bad = rows["raw.small_account_receipt_lines"], set()
    sent = {(x["shipment_id"], x["sku"]): x["units_shipped"] for x in rows["raw.small_account_shipment_lines"]}
    came = [r for r in lines if sent[r["shipment_id"], r["sku"]]]
    why = Counter(r["discrepancy_reason"] for r in lines)
    if set(why) - {None, "receiving_miscount", "carrier_damage"}:
        bad.add("a reason A6.21 has no share for")
    for reason, rate, n in (("receiving_miscount", .010, len(came)), ("carrier_damage", .008, len({r["shipment_id"] for r in came}))):
        if abs(why[reason] - rate * n) > 4 * (rate * n) ** .5:
            bad.add(f"{reason}: not the row's rate")
    if any((r["discrepancy_reason"] is None) != (r["units_received"] == sent[r["shipment_id"], r["sku"]]) for r in lines):
        bad.add("a reason with nothing missing, or units missing with no reason")
    if max(Counter(r["shipment_id"] for r in lines if r["discrepancy_reason"] == "carrier_damage").values(), default=0) > 1:
        bad.add("a load spoiled twice")
    return bad


def test_a_shops_receipts_follow_a6_21(rows):
    assert receipt_problems(rows) == set()


@pytest.mark.parametrize("name, value, said", [("A604_MISCOUNT", {"retailer": .02, "distributor": .015}, "receiving_miscount: not the row's rate"),
                                               ("A604_DAMAGE", .02, "carrier_damage: not the row's rate"),
                                               ("DAMAGE", "quality_rejection", "a reason A6.21 has no share for")])
def test_a_shops_receipts_off_the_row_fail(bundle, calendar, monkeypatch, name, value, said):
    monkeypatch.setattr(seed_assessment, name, value)
    if name == "DAMAGE":
        monkeypatch.setitem(seed_assessment.DEDUCTED_AS, value, "damaged_unsaleables")
    assert said in receipt_problems({t: [dict(zip(ss.COLUMNS[t], r, strict=True)) for r in rs] for t, rs in ss.plan(bundle).items()})


def test_payments_come_at_the_tiers_days_and_only_faire_takes_fees(bundle, rows):
    ship = {s["order_id"]: date.fromisoformat(s["ship_date"]) for s in rows["raw.small_account_shipments"]}
    terms = date(ss.WINDOW_START.year, 1, 1).toordinal() + bundle.constant(G9, "FAIRE_TERMS_FROM")
    for r in rows["raw.small_account_remittances"]:
        shipped = ship["SAO" + r["remittance_id"][3:]]
        early = r["ordering_channel"] != "direct" and shipped.toordinal() < terms
        days = bundle.constant(G9, "FAIRE_DAYS_BEFORE") if early else bundle.constant(G9, "DAYS_TO_PAY")["small"]
        assert (date.fromisoformat(r["received_date"]) - shipped).days == days
        assert r["ordering_channel"] != "direct" or r["fees_amount"] == 0
        assert r["ordering_channel"] != "faire_marketplace" or r["fees_amount"] > 0
        assert _cents(r["gross_amount"]) - _cents(r["fees_amount"]) - _cents(r["trade_allowance"]) == _cents(r["net_amount"])


def _invoiced(rows) -> Counter:
    """{order: $ it shipped and was invoiced}: each shipped unit the line ordered at its price (A1.01, owner 2026-12-21)."""
    asked = {(ln["order_id"], ln["sku"]): ln["units_current"] for ln in rows["raw.small_account_order_lines"]}
    price = {(ln["order_id"], ln["sku"]): float(ln["unit_price"]) for ln in rows["raw.small_account_order_lines"]}
    got = Counter()
    for ln in rows["raw.small_account_shipment_lines"]:
        order = "SAO" + ln["shipment_id"][3:]
        got[order] += min(ln["units_shipped"], asked[order, ln["sku"]]) * price[order, ln["sku"]]
    return got


def test_every_order_paid_or_not_carries_the_cards_trade_on_what_it_invoiced(bundle, rows):
    card, invoiced = bundle.constant(G9, "trade_rate_card"), _invoiced(rows)
    assert invoiced
    for o in rows["raw.small_account_orders"]:
        rate = card(date.fromisoformat(o["po_date"]).year - 2023)["small"]
        assert float(o["trade_allowance"]) == pytest.approx(invoiced[o["order_id"]] * float(rate), abs=0.0051)


def test_an_order_that_ships_nothing_owes_no_trade(rows):
    invoiced = _invoiced(rows)
    none = [o for o in rows["raw.small_account_orders"] if not invoiced[o["order_id"]]]
    assert none and all(o["trade_allowance"] == 0 for o in none)


def test_each_payment_carries_the_cards_trade_on_what_its_order_invoiced(bundle, rows):
    order, invoiced = {o["order_id"]: o for o in rows["raw.small_account_orders"]}, _invoiced(rows)
    for r in rows["raw.small_account_remittances"]:
        o = order["SAO" + r["remittance_id"][3:]]
        rate = bundle.constant(G9, "trade_rate_card")(date.fromisoformat(o["po_date"]).year - 2023)["small"]
        assert float(r["trade_allowance"]) == pytest.approx(invoiced[o["order_id"]] * float(rate), abs=0.0051)


def test_every_account_is_a_distinct_shop_that_ordered_on_the_channel_it_opened_on(rows):
    names = [a["name"] for a in rows["raw.small_accounts"]]
    assert len(set(names)) == len(names)
    channels = defaultdict(set)
    for o in rows["raw.small_account_orders"]:
        channels[o["small_account_id"]].add(o["ordering_channel"])
    assert set(channels) == {a["small_account_id"] for a in rows["raw.small_accounts"]}
    assert all(len(c) == 1 for c in channels.values())


def test_the_same_seed_writes_the_same_rows(bundle):
    assert ss.plan(bundle) == ss.plan(bundle)


# ---------------------------------------------------------------- disaster 2's shops (seed_price_inversion, off): the same year with them in it
SHOPS = [(f"{i:012x}@planted-shop-{i}.example", f"Planted Shop {i}", slot) for i, slot in enumerate(ss.seed_price_inversion.script())]


@pytest.fixture(scope="module")
def with_shops(bundle, calendar):
    got = ss.plan(bundle, SHOPS)
    return {t: [dict(zip(ss.COLUMNS[t], r, strict=True)) for r in rs] for t, rs in got.items()}


def test_with_the_shops_each_channels_year_holds_to_the_cent_and_the_order(rows, with_shops):
    def by(world):
        out = Counter()
        for o in world["raw.small_account_orders"]:
            out["orders", _year(o), o["ordering_channel"]] += 1
            out["cents", _year(o), o["ordering_channel"]] += _cents(o["total_value"])
        return out
    assert by(with_shops) == by(rows)
    assert len(with_shops["raw.small_accounts"]) == len(rows["raw.small_accounts"])


def test_the_shops_place_one_order_each_as_the_script_has_it(with_shops):
    shops = {a["small_account_id"]: a for a in with_shops["raw.small_accounts"] if a["origin"] == "converted_from_dtc"}
    assert [(a["dtc_customer_id"], a["name"]) for a in shops.values()] == [(who, name) for who, name, _ in SHOPS] and all(a["rep"] for a in shops.values())
    placed = {i: [o for o in with_shops["raw.small_account_orders"] if o["small_account_id"] == i] for i in shops}
    lines = defaultdict(list)
    for ln in with_shops["raw.small_account_order_lines"]:
        lines[ln["order_id"]].append(ln)
    for (i, (order,)), (_, _, slot) in zip(placed.items(), SHOPS, strict=True):
        assert (order["po_date"], order["ordering_channel"], order["order_status"]) == (str(slot.moved), "direct", "shipped")
        assert [(ln["sku"], ln["units_current"], ln["revision_count"], ln["unit_price"]) for ln in lines[order["order_id"]]] == [
            (sku, ss.PACK[sku], 0, ss.TIERS[0][1]) for sku in slot.sizes]


def test_the_shop_that_complains_orders_no_more_and_the_others_stay_in_the_band(with_shops):
    complaint = ss.seed_price_inversion.SCRIPTED.complaint
    faire = {a["small_account_id"] for a in with_shops["raw.small_accounts"] if a["origin"] == "faire"}
    days = [(o["small_account_id"], date.fromisoformat(o["po_date"])) for o in with_shops["raw.small_account_orders"] if o["small_account_id"] in faire]
    gone = ss.seed_price_inversion.churned(days)
    assert max(d for who, d in days if who == gone) < complaint
    n = Counter(who for who, d in days if d.year == complaint.year and who != gone)
    assert ss.ORDERS_A_YEAR_BAND[0] <= min(n.values()) and max(n.values()) <= ss.ORDERS_A_YEAR_BAND[1]


def test_no_other_shop_has_a_customer_on_the_site(rows, with_shops):
    assert not any(a["dtc_customer_id"] or a["rep"] for a in rows["raw.small_accounts"])
    assert sum(a["dtc_customer_id"] is not None for a in with_shops["raw.small_accounts"]) == len(SHOPS)


def test_shops_that_moved_in_a_year_too_few_accounts_opened_are_refused():
    accounts = [{"channel": "direct", "years": [1, 2]}] * len(SHOPS)
    with pytest.raises(ValueError, match="fewer direct accounts"):
        ss.convert(accounts, SHOPS)


def test_the_disasters_checker_passes_the_channel_as_built(with_shops):
    """tests/channel_inversion.py on the writer's own rows. The ledger's entry is tests/test_price_inversion.py's."""
    import channel_inversion as ci
    lines = defaultdict(list)
    for ln in with_shops["raw.small_account_order_lines"]:
        lines[ln["order_id"]].append((ln["sku"], ln["units_current"], _cents(ln["unit_price"])))
    w = ci.World(accounts=[a | {k: date.fromisoformat(a[k]) for k in ("first_order_date", "last_order_date")} for a in with_shops["raw.small_accounts"]],
                 orders=[{"small_account_id": o["small_account_id"], "po_date": date.fromisoformat(o["po_date"]), "freight": _cents(o["freight_amount"]),
                          "handling": _cents(o["handling_amount"]), "lines": lines[o["order_id"]]} for o in with_shops["raw.small_account_orders"]])
    faire = {a["small_account_id"] for a in w.accounts if a["origin"] == "faire"}
    gone = ss.seed_price_inversion.churned([(o["small_account_id"], o["po_date"]) for o in w.orders if o["small_account_id"] in faire])
    w.events.append({"event_type": "channel_conflict_complaint", "event_date": ci.COMPLAINT, "small_account_id": gone, "resolution": "declined"})
    said = ci.problems(w, dict.fromkeys(ss.PACK, _cents(ss.TIERS[0][1])), ss.PACK, 0, 0, ())
    assert said == ["not one ledger entry for the inversion"]
