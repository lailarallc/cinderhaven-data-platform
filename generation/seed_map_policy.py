"""The advertised-price policy on the own site (plan U11, slice 12; A3.12): what it asks of each size from 2025, and which own-site lines break it.

seed_price_inversion.py writes raw.map_policy in every world (ruling 20261224-2230). Disaster 2's promo orders are the only own-site lines priced under
the policy (spec 07, invariant 5's registered exception), so raw.map_violations stays empty while its switch is off. raw.map_price_monitor holds the readings
of other sellers' Amazon listings in every world (seed_listings.py) and, from the policy's first day, of the own site's everyday prices against it
(`everyday`, ruling 20261225-0330); the disaster's join them, all numbered together by day.

A3.12 prints one price, $7.49 on the $8.99 jar, and how it was made: about 85% of MSRP, rounded down to a .49 ending. The other sizes are made the same
way (session reading, for review). The codes and Subscribe & Save take 15%, so no ordinary order goes under it."""
from __future__ import annotations

from datetime import date, timedelta

from seed_config import ALL_SKUS, LAUNCH_SKUS, WINDOW_END, on_sale
from seed_ladder import CENTS, PERCENT, cents
from seed_plant_stockouts import WEEK_DAYS, week_ending

STARTS = date(2025, 1, 1)                # A3.12: the start of window year 3
INTENT, ENDING = 85, 49                  # A3.12: % of MSRP, and the cents every price ends in
POLICY_COLUMNS = ("sku", "effective_date", "map_price")
READING_COLUMNS = ("reading_id", "sku", "reading_date", "basis", "observed_price", "reference_price", "listing_id", "map_effective_date", "fired")
VIOLATION_COLUMNS = ("violation_id", "reading_id", "order_id", "sku", "violation_date", "observed_price", "map_effective_date")


def map_price(msrp: int) -> int:
    """Cents: the highest price ending in .49 at or under 85% of `msrp` cents."""
    return (msrp * INTENT // PERCENT - ENDING) // CENTS * CENTS + ENDING


def policy(products=(*ALL_SKUS, *LAUNCH_SKUS)) -> list[tuple]:
    """raw.map_policy's rows: every size the own site sells, from the policy's first day or its own first day on sale."""
    return [(p["sku"], max(STARTS, p["available_from"]), map_price(cents(p["msrp"])) / CENTS) for p in products]


def everyday(products=(*ALL_SKUS, *LAUNCH_SKUS)) -> list[tuple]:
    """raw.map_price_monitor's rows with no id yet: the own site's everyday price of each size against its policy, on every Saturday the size is on sale from
    the policy's first day. The day is the one the monitor reads other sellers' listings on. The price is MSRP (A3.18), so none is in breach."""
    out = []
    for p, (sku, since, least) in zip(products, policy(products)):
        day = week_ending(since)
        while day <= WINDOW_END:
            if on_sale(p, day):
                out.append((sku, str(day), "dtc_vs_map", p["msrp"], least, None, str(since), p["msrp"] < least))
            day += timedelta(days=WEEK_DAYS)
    return out


def numbered(readings) -> list[tuple]:
    """raw.map_price_monitor's rows from `readings` with no id yet, numbered by day. Every reading is numbered here, so an id says nothing but the day's order."""
    return [(f"MPR-{i:05d}", *r) for i, r in enumerate(sorted(readings, key=lambda r: (str(r[1]), r[0], r[2], float(r[3]), r[5] or "")), 1)]


def together(others, readings, violations) -> tuple[list[tuple], list[tuple]]:
    """(raw.map_price_monitor's rows, raw.map_violations') once `readings`, which `violations` name, join the `others` already there: all numbered again."""
    rows = numbered([r[1:] for r in (*others, *readings)])
    now = {r[1:]: r[0] for r in rows}
    was = {r[0]: now[r[1:]] for r in readings}
    return rows, [(v[0], was[v[1]], *v[2:]) for v in violations]


def breaches(lines, rows) -> tuple[list[tuple], list[tuple]]:
    """(raw.map_price_monitor's rows, raw.map_violations') for own-site `lines`, (order_id, sku, day, cents a unit after any discount). One reading a size,
    day and price under the policy, and one violation for each order it was sold on."""
    asked = {sku: (since, cents(price)) for sku, since, price in rows}
    under = {}
    for order, sku, day, paid in sorted(lines, key=lambda x: (x[2], x[1], x[3], x[0])):
        since, least = asked.get(sku, (date.max, 0))
        if day >= since and paid < least:
            under.setdefault((day, sku, paid), []).append(order)
    readings, violations = [], []
    for i, ((day, sku, paid), orders) in enumerate(under.items(), 1):
        since, least = asked[sku]
        readings.append((f"MPR-{i:05d}", sku, day, "dtc_vs_map", paid / CENTS, least / CENTS, None, since, True))
        for order in dict.fromkeys(orders):
            violations.append((f"MPV-{len(violations) + 1:05d}", readings[-1][0], order, sku, day, paid / CENTS, since))
    return readings, violations
