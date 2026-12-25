"""Disaster 2's record, the parts no open question touches (plan U11, slice 12; spec docs/plans/u11-working/scripted-disasters.md). PYTEST_DONT_REWRITE

Three gift shops are moved from the own site to wholesale, pay more landed than they paid on the site, and stop ordering. `problems` reads rows given as
plain dicts, named as the tables name their columns, so it runs on made-up rows today and on a built world when the writer lands. It names no table.

`site_problems` reads what the shops did on the site: the owner's four choices of 2026-12-24, each on the days and at the size the answer gives.
The ledger entry's dollars are the frame's to hold (`seed_error_injection.check_planted`: a cost is what its rows add up to).

A message says which rule broke and never an amount, a name or an id."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

MOVED = date(2025, 3, 31)                # the script: the first shop's account and first wholesale order
CALLED = date(2025, 4, 7)                # the script: it calls the rep, and the error is found
LAST_MOVED = date(2025, 7, 27)           # the script: the other two follow by then
COMPLAINT = date(2025, 5, 26)            # the script: a Faire shop complains
SHOPS = 3  # contract: A11.04's accounts converted from the own site in 2025; none in 2023 or 2024
LANDED = (683, 717)  # contract: A3.17's tier 3 landed, cents a jar
KIND, CONTROL = "channel_price_inversion", "price_book_governance"


@dataclass
class World:
    accounts: list[dict] = field(default_factory=list)        # small_account_id, origin, dtc_customer_id, rep, first_order_date, last_order_date
    orders: list[dict] = field(default_factory=list)          # small_account_id, po_date, freight, handling (cents), lines: [(sku, units, cents a jar)]
    events: list[dict] = field(default_factory=list)          # marketplace events: event_type, event_date, small_account_id, resolution
    entries: list[dict] = field(default_factory=list)         # the ledger's rows of this kind, and the finder on its raw row


def problems(w: World, tier_3: dict[str, int], case_pack: dict[str, int], caught: float, benchmark: float, finders) -> list[str]:
    """`tier_3`: cents a jar by size at A3.17's one-case tier. `caught`: A6.12's ratio at order. `benchmark`: A6.13's rate for the control. `finders`:
    A6.30's words."""
    out, placed = [], defaultdict(list)
    for o in w.orders:
        placed[o["small_account_id"]].append(o)
    moved = [a for a in w.accounts if a["origin"] == "converted_from_dtc"]
    if len(moved) != SHOPS:
        out.append("not A11.04's number of converted accounts")
    if len({a["dtc_customer_id"] for a in moved if a["dtc_customer_id"]}) != len(moved) or not all(a["rep"] for a in moved):
        out.append("a converted account without a site customer of its own, or without a rep")
    days = sorted(a["first_order_date"] for a in moved)
    if days and (days[0] != MOVED or days[-1] > LAST_MOVED or any(d <= CALLED for d in days[1:])):
        out.append("the first shop does not move on its day, or the others not after it called")
    for a in moved:
        mine = placed[a["small_account_id"]]
        if len(mine) != 1:
            out.append("a converted shop does not place one wholesale order and stop")
            continue
        o, = mine
        if not o["po_date"] == a["first_order_date"] == a["last_order_date"]:
            out.append("a converted shop's first and last order dates are not its one order's")
        if any(units != case_pack[sku] for sku, units, _ in o["lines"]):
            out.append("a converted shop's order is not one case a size")
        if any(price != tier_3[sku] for sku, _, price in o["lines"]):
            out.append("a converted shop's order is not at the one-case tier")
        jars = sum(units for _, units, _ in o["lines"])
        landed = (sum(units * price for _, units, price in o["lines"]) + o["freight"] + o["handling"]) / jars
        if not LANDED[0] <= round(landed) <= LANDED[1]:
            out.append("a converted shop's jar does not land in A3.17's band")

    said = [e for e in w.events if e["event_type"] == "channel_conflict_complaint"]
    origin = {a["small_account_id"]: a["origin"] for a in w.accounts}
    if [e["event_date"] for e in said] != [COMPLAINT]:
        out.append("not one complaint on its day")
    for e in said:
        who = e["small_account_id"]
        if origin.get(who) != "faire":
            out.append("the complaint is not a Faire account's")
            continue
        if not e["resolution"]:
            out.append("the complaint has no answer")
        if any(o["po_date"] >= e["event_date"] for o in placed[who]):
            out.append("the shop that complained orders again")
        if who != min((i for i, kind in origin.items() if kind == "faire" and any(date(COMPLAINT.year, 1, 1) <= o["po_date"] < COMPLAINT for o in placed[i])), default=None):
            out.append("the shop that complained is not the first by id with an order that year before it")     # ruling 20261224-1215

    if len(w.entries) != 1:
        out.append("not one ledger entry for the inversion")
    for e in w.entries:
        if (e["row_class"], e["actor"], e["error_type"], e["cost_borne_by"]) != ("injected_error", "cinderhaven_staff", KIND, "cinderhaven"):
            out.append("the entry does not say whose error it is, or whom it costs")
        if (e["preventable_by"], e["cost_if_caught"], e["benchmark_detection_rate"]) != (CONTROL, caught, benchmark):
            out.append("the entry's control, caught cost or benchmark is not the row's")
        if (e["occurred_date"], e["detected_date"]) != (MOVED, CALLED) or e["never_detected"]:
            out.append("the entry does not happen when the first shop moves, or is not found when it calls")
        if e["detected_by"] not in finders:
            out.append("the entry's finder is no word of A6.30's")
        if not e["expected_cost"] > 0:
            out.append("the entry costs nothing")
    return out


# ---------------------------------------------------------------- the own site (owner, 2026-12-24)
CODE = "BUSINESS25"
#: The owner's four choices, copied from the answer and not from the seeder
WINDOWS = ((date(2025, 3, 17), date(2025, 3, 23)), (date(2025, 4, 14), date(2025, 4, 20)), (date(2025, 5, 19), date(2025, 5, 26)),
           (date(2025, 6, 30), date(2025, 7, 6)))
CODE_ENDS = date(2025, 7, 28)
BEFORE, BEFORE_ON_CODE, RESALE, JARS, DOLLARS = 4, 2, 2, 96, 647  # contract: the owner's answer: orders, orders, orders a shop, jars, whole $ an order


def code_problems(orders: list[dict], on: bool) -> list[str]:
    """`orders`: every order that carries the code: email, day. Other checks leave these orders out, so nothing else may carry it: none with the disaster
    off, and with it on the script's own number, on the code's days, from the shops alone."""
    want = (BEFORE_ON_CODE + RESALE * SHOPS, SHOPS) if on else (0, 0)
    bad = ["the orders on the code are not the disaster's"] * ((len(orders), len({o["email"] for o in orders})) != want)
    return bad + ["the code is used on a day it does not work"] * any(not any(a <= o["day"] <= z for a, z in WINDOWS) for o in orders)


def site_problems(orders: list[dict], moved: dict[str, date], flagged: set[tuple]) -> list[str]:
    """`orders`: every order of the business-email shops, and any on the code: order_id, email, day, code, subtotal (cents), lines [(sku, units)].
    `moved`: {a converted shop's address: the day of its wholesale order}. `flagged`: {(order_id, sku)} the price policy raised."""
    out, mine = [], defaultdict(list)
    for o in orders:
        mine[o["email"]].append(o)
    on_code = [o for o in orders if o["code"] == CODE]
    if any(not any(a <= o["day"] <= z for a, z in WINDOWS) or o["day"] >= CODE_ENDS for o in on_code):
        out.append("the code is used on a day it does not work")
    if {o["email"] for o in on_code} != set(moved):
        out.append("the code is not used by the three shops alone")
    if {(o["order_id"], sku) for o in on_code for sku, _ in o["lines"]} != flagged:
        out.append("the flags are not the lines sold on the code")
    first = min(moved, key=moved.get)
    before = [o for o in mine[first] if o["day"] < moved[first]]
    if len(before) != BEFORE or sum(o["code"] == CODE and WINDOWS[0][0] <= o["day"] <= WINDOWS[0][1] for o in before) != BEFORE_ON_CODE:
        out.append("the first shop's orders before it moves are not the four")
    for who, day in moved.items():
        back = [o for o in mine[who] if o["day"] > day]
        if len(back) != RESALE or any(o["code"] != CODE for o in back):
            out.append("a shop does not come back for its two orders on the code alone")
        if any(sum(n for _, n in o["lines"]) != JARS or o["subtotal"] // 100 != DOLLARS for o in back):
            out.append("a resale order is not its jars at its dollars")
    return out
