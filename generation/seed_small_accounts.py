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
from collections import defaultdict
from datetime import date, timedelta

from seed_config import (
    ALL_SKUS, CARRIERS, FULFILLMENT_SEED, RECEIVING_DISCREPANCY_MIX, RECEIVING_DISCREPANCY_RATE, LAUNCH_SKUS, RETAILER_FILL_TARGET,
    SHORTFALL_REASON_MIX, WINDOW_END, WINDOW_START, init_rng,
)
from seed_ladder import CENTS, account_dollars, cents, close_exactly, order_days
from seed_season import pick

SMALL_SEED = 990
FILL_SEED = FULFILLMENT_SEED + SMALL_SEED   # the fill draw's stream; the days' and the dock's sit either side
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
}
LIKE = "regional"    # fill, its reasons and receiving read Regional's rates until U10 and U11 register the tier's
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


def plan(b) -> dict[str, list[tuple]]:
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    rng = init_rng(SMALL_SEED)
    fill_rng, time_rng, dock_rng = init_rng(FILL_SEED), init_rng(FILL_SEED + 1), init_rng(FILL_SEED - 1)
    index = g9("_price_index")(g9("ASK"), g9("GIVEBACK"))["small"]
    natural = {p["sku"]: float(p["list_price"]) for p in ALL_SKUS + LAUNCH_SKUS}
    split = g9("FAIRE_SPLIT")
    counts = [round(g9("small_orders")(t)) for t in range(len(index))]
    accounts = roster(rng, counts, split)
    days = order_days(lambda: 1.0)

    drafts = []
    for t, total in enumerate(counts):
        year = WINDOW_START.year + t
        dollars = cents(account_dollars("small", t, b))
        money = [round(dollars * split[k]) for k, _ in CHANNELS[:-1]]
        money.append(dollars - sum(money))
        here = [[a for a in accounts if a["channel"] == ch and t in a["years"]] for _, ch in CHANNELS]
        number = [round(total * split[k]) for k, _ in CHANNELS[:-1]]
        number.append(total - sum(number))
        for (_, channel), left, live, n in zip(CHANNELS, money, here, number):
            buyers = [a for a, k in zip(live, orders_per_account(rng, len(live), n)) for _ in range(k)]
            rng.shuffle(buyers)

            def price(sku, cases):
                tier = [p for at, p in TIERS if cases >= at][-1]
                return cents(natural[sku] * tier / NATURAL_LIST * index[t])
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

    out = defaultdict(list)
    first, last = {}, {}
    carriers = [c for c in CARRIERS if c in PARCEL]
    faire_from = date(WINDOW_START.year, 1, 1) + timedelta(days=g9("FAIRE_TERMS_FROM"))
    short = 1 - RETAILER_FILL_TARGET[LIKE]
    card = [g9("trade_rate_card")(t)["small"] for t in range(len(index))]   # A11.29's, on the order's dollars
    for num, (day, channel, account, lines, cases) in enumerate(sorted(drafts), 1):
        oid, sid = f"SAO-{num:06d}", f"SAS-{num:06d}"
        first.setdefault(account, day)
        last[account] = day
        value = sum(u * p for _, u, p in lines)
        freight = 0 if value >= cents(FREIGHT_FREE_AT) else cases * cents(time_rng.uniform(*PARCEL_PER_CASE))
        handling = 0 if value >= cents(FREIGHT_FREE_AT) else cents(HANDLING)
        ask = day + timedelta(days=time_rng.randint(*LEAD_DAYS))
        ship, door = ask, ask + timedelta(days=time_rng.randint(*TRANSIT_DAYS))
        carrier = time_rng.choice(carriers)
        gone = ship > WINDOW_END                      # placed in the window's last days, not shipped inside it
        trade = cents(value / CENTS * float(card[day.year - WINDOW_START.year]))   # owed once ordered; the payment copies it
        out["raw.small_account_orders"].append((oid, account, channel, str(day), str(ask), sum(u for _, u, _ in lines),
                                                value / CENTS, freight / CENTS, handling / CENTS,
                                                "open" if gone else "shipped", None, None, trade / CENTS))
        shipped = []
        for sku, units, p in lines:
            out["raw.small_account_order_lines"].append((oid, sku, units, units, None, 0, False, p / CENTS, units * p / CENTS))
            cut = fill_rng.random() < short           # a short line is a case short: the tier buys single cases
            sent = max(0, units - PACK[sku]) if cut else units
            mix = SHORTFALL_REASON_MIX[LIKE]
            shipped.append((sku, units, sent, fill_rng.choices(list(mix), weights=mix.values())[0] if cut else None, p))
        if not any(s[2] for s in shipped):            # a one-case order is never cut to nothing
            shipped = [(sku, units, units, None, p) for sku, units, _, _, p in shipped]
        if gone:
            continue
        out["raw.small_account_shipments"].append((sid, oid, str(ship), str(door) if door <= WINDOW_END else None, carrier,
                                                   sum(s[2] for s in shipped)))
        for sku, units, sent, reason, _ in shipped:
            out["raw.small_account_shipment_lines"].append((sid, sku, units, sent, reason))
            lost = sent and dock_rng.random() < RECEIVING_DISCREPANCY_RATE[LIKE]
            mix = RECEIVING_DISCREPANCY_MIX["default"]
            why = dock_rng.choices(list(mix), weights=mix.values())[0] if lost else None
            if door <= WINDOW_END:
                out["raw.small_account_receipt_lines"].append((sid, sku, sent - (dock_rng.randint(1, sent) if lost else 0), why))
        goods = sum(sent * p for _, _, sent, _, p in shipped)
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
    for a in accounts:
        policy = f"parcel, prepaid and added; freight-free at ${FREIGHT_FREE_AT:,}"
        out["raw.small_accounts"].append((a["id"], a["name"], a["type"], a["origin"], None, None, "by order size",
                                          MOQ_CASES, policy, g9("DAYS_TO_PAY")["small"], str(first[a["id"]]),
                                          str(last[a["id"]]), "independent"))
    return {table: out[table] for table in COLUMNS}


PACK = {p["sku"]: p["case_pack_qty"] for p in ALL_SKUS + LAUNCH_SKUS}
PARCEL = ("FedEx", "UPS", "USPS")
