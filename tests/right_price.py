"""Gross invoiced, and gross at the right price (owner queue 20261223-1930, ruled by the reviewer). PYTEST_DONT_REWRITE

PROVISIONAL: a changed check on A1.01, A5.38 and A9.11, for the owner's signature in U11's close table.

"Gross invoiced" is what raw holds, a wrong price tier included: A1.03's figure, and A4.01's and A4.14's denominator. "Gross at the right
price" is the ladder's: the same lines at the price they were ordered at. The one difference is the wrong tiers, a slip keyed on a line after its
order exists. The brand's own old price file (U9) is no difference: it stands before the order is placed, and the ladder reads it.

The wrong tiers come from the generator's own list, never from a comparison with the list price: under it, a line may be U9's. A gap is that
world's drawn slips, so a problem names an account and a year and no dollars. The ladder is on order dollars, so both sides are read at the
order's units; a line's price is the same on what ships of it.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_assessment  # noqa: E402
import seed_retailer  # noqa: E402
from seed_config import wholesale_price  # noqa: E402
from seed_ladder import CENTS, cents  # noqa: E402

CHANNELS = ("retailer", "distributor")
ORDERS = "SELECT order_id, {c}_id, po_date::text, total_value FROM raw.{c}_orders ORDER BY 1"
LINES = "SELECT l.order_id, l.sku, l.units_ordered, l.unit_price, l.line_total FROM raw.{c}_order_lines l ORDER BY 1, 2"


@dataclass(repr=False)
class Slips:
    """`off` {(account, year)} whose lines or orders are not what the ladder and the wrong tiers give; `cents` {(account, year): what the
    wrong tiers add to the ordered dollars}, less than nothing for an underbill; `prices` {(account, year): its right prices, in cents};
    `right` {(order, size): the right price in cents} of the lines keyed at a wrong tier alone."""
    off: set
    cents: dict
    prices: dict
    right: dict = field(default_factory=dict)


def read(channel: str, orders, lines) -> Slips:
    """`orders` [(order, account id, PO day, dollars)] and `lines` [(order, size, units, price, dollars)], as raw holds them."""
    at = {o: (a, day) for o, a, day, _ in orders}
    listed = [(o, sku, units, p := wholesale_price(at[o][0], sku, date.fromisoformat(at[o][1])), round(units * p, 2)) for o, sku, units, *_ in lines]
    planned, wrong = [(o, a, None, day, None, None, 0.0) for o, a, day, _ in orders], {}
    if channel == "retailer":           # both slips are the retailers' alone: the seeder's own two steps, on the ladder's lines
        _, listed, _ = seed_retailer.stale_price_own_file(planned, listed)
        wrong = seed_assessment.wrong_tiers(planned, listed)
    off, slip, total, prices = set(), defaultdict(int), defaultdict(int), defaultdict(set)
    for (o, sku, units, right, _), (*_, price, dollars) in zip(listed, lines, strict=True):
        where = at[o][0], int(at[o][1][:4])
        keyed = wrong[o, sku][1] if (o, sku) in wrong else right
        if cents(price) != cents(keyed) or cents(dollars) != units * cents(price):
            off.add(where)
        slip[where] += units * (cents(keyed) - cents(right))
        total[o] += cents(dollars)
        if units:
            prices[where].add(cents(right))
    return Slips(off | {(a, int(day[:4])) for o, a, day, v in orders if cents(v) != total[o]}, dict(slip), dict(prices),
                 {k: cents(v[0]) for k, v in wrong.items()})


def built(db, channel: str) -> Slips:
    with db.cursor() as cur:
        cur.execute(ORDERS.format(c=channel))
        orders = cur.fetchall()
        cur.execute(LINES.format(c=channel))
        return read(channel, orders, cur.fetchall())


def at_the_right_price(dollars: float, slips: Slips, account: str, year: int) -> float:
    """An account-year's ordered dollars less what its wrong tiers added."""
    return float(dollars) - slips.cents.get((account, year), 0) / CENTS
