"""Disaster 2's record, the parts no open question touches (plan U11, slice 12; spec docs/plans/u11-working/scripted-disasters.md). PYTEST_DONT_REWRITE

Three gift shops are moved from the own site to wholesale, pay more landed than they paid on the site, and stop ordering. `problems` reads rows given as
plain dicts, named as the tables name their columns, so it runs on made-up rows today and on a built world when the writer lands. It names no table.

Not read here, because the owner has not answered (owner queue 20261224-1500): the 25% code and its days, the shops' orders on the site, the price-policy
flags they raise, and the floor. The ledger entry's dollars are the frame's to hold (`seed_error_injection.check_planted`: a cost is what its rows add up to).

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
        if who != min((i for i, kind in origin.items() if kind == "faire" and any(o["po_date"] < COMPLAINT for o in placed[i])), default=None):
            out.append("the shop that complained is not the first by id with an order before it")     # ruling 20261224-1215, section 4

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
