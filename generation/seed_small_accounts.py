"""The small-account channel's order-to-cash (plan U13; N37): background accounts, their orders, shipments, receipts
and remittances.

The dollars and the order count are group 9's (A5.38's share of A1.01's ladder, over A11.04's Faire-typical order),
split 40 / 10 / 50 over the Faire marketplace, Faire Direct and direct (A11.04). The tier takes no deduction,
chargeback or dispute (owner, 2026-12-17, spec DECISIONS#u13-start) but does carry A11.29's trade (owner, 2026-12-18), so no legacy per-retailer path reaches it. An
order is whole cases at A3.17's tier for its size; each channel's last order of a year also carries loose units, so
the year's dollars close to the cent. seed_retailer.py writes the rows.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date, timedelta

from seed_config import (
    ALL_SKUS, CARRIERS, FULFILLMENT_SEED, LAUNCH_SKUS,
    WINDOW_END, WINDOW_START, init_rng,
)
from seed_ladder import CENTS, cents, close_exactly, order_dollars, order_days
import seed_assessment
import seed_deductions
import seed_over_settlement
import seed_over_ship
import seed_plant_hold
import seed_plant_stockouts
import seed_po_revisions as po
import seed_price_inversion
from seed_season import pick

SMALL_SEED = 990
FILL_SEED = FULFILLMENT_SEED + SMALL_SEED   # the fill draw's stream; the days' is the one after it
#: orders an account places a year, and the share of a year's accounts that place none the next (owner, 2026-12-17,
#: Tier B, provisional until U13's signature table; bands 3-5 and 20-30%)
ORDERS_A_YEAR = 4
ORDERS_A_YEAR_BAND = (3, 5)
DORMANT_SHARE = 0.25
TIERS = ((1, 5.00), (10, 4.60))          # A3.17: from 1 case, from 10 cases; a pallet's 4.20 is past a $450 order
NATURAL_LIST = 5.00                      # A3.04: the natural list the tiers are struck off
HANDLING = 6.00                          # A3.17: an order under the pallet minimum
PARCEL_PER_CASE = (20, 24)               # A3.26
FREIGHT_FREE_AT = 1500                   # A2.15
MOQ_CASES = 1                            # A2.15
LEAD_DAYS, TRANSIT_DAYS = (3, 7), (2, 5)  # A5.06: order to ship, and by parcel to the door
CHANNELS = (("marketplace", "faire_marketplace"), ("direct_program", "faire_direct"), ("direct", "direct"))
SIZE_SPREAD = (0.6, 1.2)    # an order's draw about the mean its channel has left
COLUMNS = {
    "raw.small_accounts": ["small_account_id", "name", "account_type", "origin", "dtc_customer_id", "rep", "price_tier",
                           "moq_cases", "freight_policy", "payment_terms_days", "first_order_date", "last_order_date",
                           "banner_type"],
    "raw.small_account_orders": ["order_id", "small_account_id", "ordering_channel", "po_date", "requested_ship_date",
                                 "total_units", "total_value", "freight_amount", "handling_amount", "order_status",
                                 "cancelled_date", "cancelled_by", "trade_allowance"],
    "raw.small_account_order_lines": ["order_id", "sku", "units_originally_requested", "units_current",
                                      "units_acknowledged", "revision_count", "is_cancelled", "unit_price", "line_total"],
    "raw.small_account_shipments": ["shipment_id", "order_id", "ship_date", "delivery_date", "carrier", "units_shipped"],
    "raw.small_account_shipment_lines": ["shipment_id", "sku", "units_originally_requested", "units_shipped",
                                         "shortfall_reason"],
    "raw.small_account_receipt_lines": ["shipment_id", "sku", "units_received", "discrepancy_reason"],
    "raw.small_account_remittances": ["remittance_id", "small_account_id", "ordering_channel", "received_date",
                                      "gross_amount", "fees_amount", "trade_allowance", "net_amount"],
    "raw.po_revisions": po.COLUMNS,
}
SHAPES = ("gift shop", "specialty grocer", "cheese shop", "farm store", "cafe market")
FIRST = ("Alder", "Bluestem", "Copper Kettle", "Dogwood", "Elm Street", "Foxglove", "Gristmill", "Harbor Lane",
         "Ironwood", "Juniper", "Kestrel", "Larkspur", "Mill Pond", "Nutmeg", "Orchard Row", "Pine Hollow",
         "Quarry Road", "Red Barn", "Saltbox", "Thistle", "Upland", "Violet Hill", "Whistle Stop", "Yarrow")
SECOND = ("Cupboard", "Dry Goods", "General Store", "Gifts", "Larder", "Market", "Mercantile", "Pantry", "Provisions",
          "Table", "Corner", "Trading Post", "Foods", "Kitchen", "Basket", "Cellar", "Porch", "Grocer", "Shelf",
          "Supply", "Station", "Counter")


def roster(rng, orders_by_year: list[int], share: dict) -> list[dict]:
    """The background accounts. A year's accounts are its orders over ORDERS_A_YEAR; DORMANT_SHARE of them place no
    order the next year, and new ones make up that year's count. An account stays on the channel it opened on."""
    names = [f"{a} {b}" for a in FIRST for b in SECOND]
    rng.shuffle(names)
    accounts = []
    for key, channel in CHANNELS:
        live = []
        for t, n in enumerate(orders_by_year):
            want = round(n / ORDERS_A_YEAR * share[key])
            keep = sorted(rng.sample(range(len(live)), len(live) - round(DORMANT_SHARE * len(live))))
            live = [live[i] for i in keep]
            while len(live) < want:
                a = {"channel": channel, "years": []}
                a["origin"] = "faire" if channel != "direct" else rng.choice(("inbound", "broker"))
                a["type"], a["name"] = rng.choice(SHAPES), names.pop()
                accounts.append(a)
                live.append(a)
            for a in live:
                a["years"].append(t)
    for i, a in enumerate(accounts, 1):
        a["id"] = f"SA-{i:04d}"
    return accounts


def orders_per_account(rng, accounts: int, orders: int) -> list[int]:
    """`orders` over `accounts`, each inside the band."""
    lo, hi = ORDERS_A_YEAR_BAND
    n = [rng.randint(lo, hi) for _ in range(accounts)]
    while sum(n) != orders:
        step = 1 if sum(n) < orders else -1
        i = rng.choice([i for i, x in enumerate(n) if lo <= x + step <= hi])
        n[i] += step
    return n


def draw_order(rng, aim: int, price, day: date) -> list[tuple[str, int]]:
    """[(sku, units)] in whole cases, about A5.37's lines a PO, up to `aim` cents, the products in season on `day`."""
    skus = pick(rng, rng.randint(LINES - 1, LINES + 1), day)
    cases = [1] * len(skus)
    value = lambda: sum(c * p["case_pack_qty"] * price(p["sku"], sum(cases)) for c, p in zip(cases, skus))  # noqa: E731
    while value() < aim:
        cases[rng.randrange(len(cases))] += 1
    return [(p["sku"], c * p["case_pack_qty"]) for c, p in zip(cases, skus)]


LINES = 4     # A5.37: mean lines a small-account PO


def _cases(o) -> int:
    return sum(math.ceil(ln.planned / PACK[ln.sku]) for ln in o.lines if not ln.cancelled)


def _fits(o, units: int, price: int) -> bool:
    """An order takes over a cancelled case only where that moves neither its price tier nor its free freight."""
    tier = lambda n: sum(n >= at for at, _ in TIERS)  # noqa: E731
    value = sum(ln.planned * ln.price for ln in o.lines)
    return (tier(_cases(o)) == tier(_cases(o) + 1)
            and (value >= cents(FREIGHT_FREE_AT) or value + units * price < cents(FREIGHT_FREE_AT)))


def convert(accounts: list[dict], shops) -> list[dict]:
    """Disaster 2's shops (seed_price_inversion.converted) take the places of the last accounts the direct channel opened that year."""
    if not shops:
        return []
    took = accounts[-len(shops):]
    if any(a["channel"] != "direct" or a["years"] != [slot.moved.year - WINDOW_START.year] for a, (_, _, slot) in zip(took, shops)):
        raise ValueError("fewer direct accounts open in the year than shops move to wholesale")
    for a, (customer, name, slot) in zip(took, shops):
        a.update(name=name, type="gift shop", origin="converted_from_dtc", customer=customer, rep=seed_price_inversion.REP, slot=slot)
    return took


def stop_ordering(accounts: list[dict], drafts: list[tuple]) -> list[tuple]:
    """The Faire shop that complains orders no more: its later orders are the tier's others', on its own channel, so the year still holds to the cent.
    Each goes to the shop with the fewest orders that year, inside the band."""
    faire = {a["id"]: a for a in accounts if a["origin"] == "faire"}
    since = seed_price_inversion.SCRIPTED.complaint
    gone = seed_price_inversion.churned([(who, day) for day, _, who, _, _ in drafts if who in faire])
    t = since.year - WINDOW_START.year
    n = Counter({i: 0 for i, a in faire.items() if i != gone and t in a["years"] and a["channel"] == faire[gone]["channel"]})
    n.update(who for day, _, who, _, _ in drafts if who in n and day.year == since.year)
    out = []
    for day, channel, who, lines, cases in sorted(drafts):
        if who == gone and day >= since:
            who = min(n, key=lambda i: (n[i], i))
            n[who] += 1
        out.append((day, channel, who, lines, cases))
    if max(n.values()) > ORDERS_A_YEAR_BAND[1]:
        raise ValueError("no room at the tier's other shops for the orders of the one that left")
    return out


def standing_pos(b, shops=()) -> tuple[list, list, list]:
    """The accounts, their orders, and each order's (freight a case, carrier, seed_po_revisions.Order) as it stands after
    every revision, before any ships. `shops`: disaster 2's, none while it is off."""
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    rng, time_rng = init_rng(SMALL_SEED), init_rng(FILL_SEED + 1)
    index = g9("_price_index")(g9("ASK"), g9("GIVEBACK"))["small"]
    natural = {p["sku"]: float(p["list_price"]) for p in ALL_SKUS + LAUNCH_SKUS}
    split = g9("FAIRE_SPLIT")
    counts = [round(g9("small_orders")(t)) for t in range(len(index))]
    accounts = roster(rng, counts, split)
    came = convert(accounts, shops)
    days = order_days(lambda: 1.0)

    drafts = []
    for t, total in enumerate(counts):
        year = WINDOW_START.year + t
        dollars = cents(order_dollars("small", t, b))
        money = [round(dollars * split[k]) for k, _ in CHANNELS[:-1]]
        money.append(dollars - sum(money))
        here = [[a for a in accounts if a["channel"] == ch and t in a["years"]] for _, ch in CHANNELS]
        number = [round(total * split[k]) for k, _ in CHANNELS[:-1]]
        number.append(total - sum(number))
        for (_, channel), left, live, n in zip(CHANNELS, money, here, number):
            new = [a for a in live if "slot" in a]           # disaster 2's: one order each, drawn there, out of the channel's own
            live, n = [a for a in live if "slot" not in a], n - len(new)
            buyers = [a for a, k in zip(live, orders_per_account(rng, len(live), n)) for _ in range(k)]
            rng.shuffle(buyers)

            def price(sku, cases):
                tier = [p for at, p in TIERS if cases >= at][-1]
                return cents(natural[sku] * tier / NATURAL_LIST * index[t])
            for a in new:
                sizes = a["slot"].sizes
                drafts.append((a["slot"].moved, channel, a["id"], [(s, PACK[s], price(s, len(sizes))) for s in sizes], len(sizes)))
                left -= sum(u * p for _, u, p in drafts[-1][3])
            while buyers:
                day = rng.choices(days[year][0], cum_weights=days[year][1])[0]
                lines = draw_order(rng, rng.uniform(*SIZE_SPREAD) * left / len(buyers), price, day) if len(buyers) > 1 else None
                tiered = lambda ls: sum(math.ceil(u / PACK[s]) for s, u in ls)  # noqa: E731
                if lines is None:                     # the channel's last order of the year closes it to the cent
                    while lines is None:
                        drawn = draw_order(rng, left, price, day)
                        at = {s: price(s, tiered(drawn)) for s, _ in drawn}
                        lines = close_exactly(drawn, at, left)
                        if lines and any(price(s, tiered(lines)) != at[s] for s in at):
                            lines = None
                priced = [(s, u, price(s, tiered(lines))) for s, u in lines]
                left -= sum(u * p for _, u, p in priced)
                drafts.append((day, channel, buyers.pop()["id"], priced, tiered(lines)))

    carriers = [c for c in CARRIERS if c in PARCEL]
    drafts = stop_ordering(accounts, drafts) if came else sorted(drafts)
    # every order's draws in the order they were always made, before any order is revised
    lives = []
    for day, _, _, lines, cases in drafts:
        value = sum(u * p for _, u, p in lines)
        a_case = 0 if value >= cents(FREIGHT_FREE_AT) else cents(time_rng.uniform(*PARCEL_PER_CASE))
        ask = day + timedelta(days=time_rng.randint(*LEAD_DAYS))
        transit, carrier = time_rng.randint(*TRANSIT_DAYS), time_rng.choice(carriers)
        lives.append((a_case, carrier, po.Order(day, 0, [po.Line(s, u, p) for s, u, p in lines], ask, transit)))
    as_placed = {a["id"] for a in came}              # their one order ships as it was placed: no revision, never late
    for (_, _, o), d in zip(lives, drafts):
        if d[2] in as_placed:
            po.as_placed(o, TRANSIT_DAYS[1], b)
    for _, channel in CHANNELS:                       # a channel keeps its own dollars, so its orders take each other's
        po.live("small", [o for (_, _, o), d in zip(lives, drafts) if d[1] == channel and d[2] not in as_placed], b, reach=TRANSIT_DAYS[1],
                edi=False, fits=_fits, key=channel)
    seed_plant_hold.apply("small_account", [o for _, _, o in lives])   # A10.07's cuts, once the plant's calendar has settled them
    return accounts, drafts, lives


def _over_settle(orders: list[tuple], payments: list[tuple]) -> None:
    """A4.15's excess on the payments, in place. A month is paid when the last of its orders that owe trade is; one the window leaves open is
    never taken, nor is one with no payment 30 to 60 days on."""
    day_of = {r[0].removeprefix("SAR-"): date.fromisoformat(r[3]) for r in payments}
    owed, paid = defaultdict(int), defaultdict(list)
    for r in orders:
        if r[-1]:
            key = r[1], int(r[3][:4]), int(r[3][5:7])
            owed[key] += cents(r[-1])
            paid[key].append(day_of.get(r[0].removeprefix("SAO-")))
    more, _ = seed_over_settlement.taken(
        [seed_over_settlement.Month(*k, v, None if None in paid[k] else max(paid[k])) for k, v in owed.items()],
        [seed_over_settlement.Payment(r[0], r[1], date.fromisoformat(r[3]), cents(r[-1])) for r in payments], seed_over_settlement.A430_LAG_DAYS[1])
    for i, (*row, trade, net) in enumerate(payments):
        extra = more.get(row[0], 0)
        payments[i] = (*row, (cents(trade) + extra) / CENTS, (cents(net) - extra) / CENTS)


def _received(name: str, shipment: str, order: str, ship: date, door: date, shipped: list[tuple], b) -> list[tuple]:
    """What the shop's dock counted, by A6.21 as at a retailer: the carrier spoils a line of 0.8% of shipments and 1.0% of lines are miscounted, each on
    its own stream and sized as the retailers' are (seed_assessment). No line is refused on quality. The tier takes no deduction, so what would have
    been one is dropped and the shop is out of pocket (DECISIONS, 2026-12-24: owed)."""
    load = seed_assessment.Load("small", order, shipment, ship, door, 0, tuple((ln.sku, ln.planned, sent) for ln, sent, _ in shipped),
                                {ln.sku: ln.price / CENTS for ln, *_ in shipped}, name)
    spoiled = seed_assessment.damages([load], b)
    counted = seed_assessment.miscounts([load], "retailer", b, {(shipment, c.sku) for c in spoiled})
    return seed_assessment.receipts([(shipment, ln.sku, sent, None) for ln, sent, _ in shipped], spoiled + counted)


def plan(b, shops=()) -> dict[str, list[tuple]]:
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    fill_rng = init_rng(FILL_SEED)
    accounts, drafts, lives = standing_pos(b, shops)
    out = defaultdict(list)
    first, last = {}, {}
    faire_from = date(WINDOW_START.year, 1, 1) + timedelta(days=g9("FAIRE_TERMS_FROM"))
    card = [g9("trade_rate_card")(t)["small"] for t in range(len(g9("GROSS")))]   # A11.29's, on what the order invoiced
    revised = []
    # the tier is one account here, as it is where its orders are drawn
    names = seed_deductions.order_names((n, "small", d[0]) for n, d in enumerate(drafts, 1))
    for num, ((day, channel, account, _, _), (a_case, carrier, o)) in enumerate(zip(drafts, lives), 1):
        oid, sid = f"SAO-{num:06d}", f"SAS-{num:06d}"
        revised.append((oid, o))
        first.setdefault(account, day)
        last[account] = day
        value = sum(ln.current * ln.price for ln in o.lines)
        freight = _cases(o) * a_case
        handling = cents(HANDLING) if a_case and value else 0
        ship, door = o.ship, o.arrives
        gone = ship > WINDOW_END                      # placed in the window's last days, not shipped inside it
        row = len(out["raw.small_account_orders"])
        out["raw.small_account_orders"].append(None)   # its trade is owed on what it invoiced, known once it ships
        # the fill's draw is made for every line, on the units the plan placed, and dropped where the line
        # or its order is cancelled, ships past the window or is out at the plant: neither a revision nor a stockout moves
        # another order's shipment
        shipped = []
        for ln in o.lines:
            out["raw.small_account_order_lines"].append((oid, ln.sku, *ln.columns, ln.price / CENTS,
                                                         ln.current * ln.price / CENTS))
            cut = seed_plant_stockouts.out(ln.sku, day)    # U10, A5.21: none of a size out at the plant in the PO's week
            why = seed_plant_stockouts.reason(fill_rng)
            sent = 0 if cut else seed_over_ship.shipped(oid, ln.sku, ln.planned)   # U11: over, or short while a load is out
            shipped.append((ln, sent, why if sent < ln.planned else None))
        nothing = not any(sent for ln, sent, _ in shipped if not ln.cancelled)   # every size out: nothing leaves the dock
        goods = 0 if gone or nothing or o.cancel else sum(seed_over_ship.invoiced(sent, ln.planned) * ln.price for ln, sent, _ in shipped if not ln.cancelled)
        # A11.29's card on what the order shipped and was invoiced (owner, 2026-12-21: A1.01 is shipped and invoiced
        # gross); an order that ships nothing inside the window invoices nothing and owes none. The payment copies it
        trade = cents(goods / CENTS * float(card[day.year - WINDOW_START.year]))
        out["raw.small_account_orders"][row] = (oid, account, channel, str(day), str(o.requested),
                                                sum(ln.current for ln in o.lines), value / CENTS, freight / CENTS,
                                                handling / CENTS, *o.columns, trade / CENTS)
        if gone or nothing or o.cancel:
            continue
        out["raw.small_account_shipments"].append((sid, oid, str(ship), str(door) if door <= WINDOW_END else None, carrier,
                                                   sum(sent for ln, sent, _ in shipped if not ln.cancelled)))
        kept = {ln.sku for ln in o.lines if not ln.cancelled}
        out["raw.small_account_shipment_lines"] += [(sid, ln.sku, ln.original, sent, reason)
                                                    for ln, sent, reason in shipped if ln.sku in kept]
        if door <= WINDOW_END:
            out["raw.small_account_receipt_lines"] += _received(names[num], sid, oid, ship, door, [x for x in shipped if x[0].sku in kept], b)
        on_faire = channel != "direct"
        wait = g9("FAIRE_DAYS_BEFORE") if on_faire and ship < faire_from else g9("DAYS_TO_PAY")["small"]
        paid = ship + timedelta(days=wait)
        if paid <= WINDOW_END:
            rate, each = g9("FAIRE_PROCESSING")
            fees = cents(goods / CENTS * g9("FAIRE_COMMISSION")) if channel == "faire_marketplace" else 0
            fees += cents(goods / CENTS * rate + each) if on_faire and day >= faire_from else 0
            gross = goods + freight + handling
            out["raw.small_account_remittances"].append((f"SAR-{num:06d}", account, channel, str(paid), gross / CENTS,
                                                         fees / CENTS, trade / CENTS, (gross - fees - trade) / CENTS))
    if seed_over_settlement.OVERSETTLE_ON:
        _over_settle(out["raw.small_account_orders"], out["raw.small_account_remittances"])
    out["raw.po_revisions"] = po.table_rows("n37_order_id", revised)
    print("\n".join(po.report([("small", o) for _, o in revised], b)))
    for a in accounts:
        policy = f"parcel, prepaid and added; freight-free at ${FREIGHT_FREE_AT:,}"
        out["raw.small_accounts"].append((a["id"], a["name"], a["type"], a["origin"], a.get("customer"), a.get("rep"), "by order size",
                                          MOQ_CASES, policy, g9("DAYS_TO_PAY")["small"], str(first[a["id"]]),
                                          str(last[a["id"]]), "independent"))
    return {table: out[table] for table in COLUMNS}


PACK = {p["sku"]: p["case_pack_qty"] for p in ALL_SKUS + LAUNCH_SKUS}
PARCEL = ("FedEx", "UPS", "USPS")
