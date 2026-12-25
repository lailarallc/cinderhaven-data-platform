"""The world with disaster 1 in it, read with the disaster's link (ruling 20261225-1230, section 2 and condition 4). PYTEST_DONT_REWRITE

The own site: the world plus the boxes never sent, and each order that landed later read on the day it was planned. The promo calendar: the world less
the disaster's event, with any ordinary event that gave way to it. The checks and their limits are the unlinked tests' own; none is changed here.
The ledger has no entry of the disaster until its last step is on, so both links are made again from the script (seed_case_pack), as lost_on_the_site is.
In a world without the disaster there is nothing to put back or set aside, and the checks read the world alone.

What is put back is the answer key's: a problem names the check that failed, and never a figure, a size, an order or a count."""
from __future__ import annotations

import contextlib
import io
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "generation"), str(HERE / "acceptance")) if p not in sys.path]
import own_site as site  # noqa: E402
import own_site_after as after  # noqa: E402
import promo_calendar as pc  # noqa: E402
import seed_case_pack as k  # noqa: E402
import seed_dtc  # noqa: E402
import seed_own_site  # noqa: E402
import seed_promo_calendar  # noqa: E402
from seed_config import ALL_SKUS, LAUNCH_SKUS, SKU_PACKAGING  # noqa: E402

#: which order is which: disaster 2 numbers the site's orders again, so one is known by its time, its buyer and its dollars
WHO_SQL = "SELECT order_id, created_at, email, subtotal FROM raw.shopify_orders WHERE discount_code IS DISTINCT FROM 'BUSINESS25'"
LANDED = "an order that landed later is in the world, once"
EVENT = "the disaster's event is in the calendar, once"
SITE = ("orders by month and type", "orders by type", "parcels and 3PL", "size shares", "dollars", "jars")
CALENDAR = ("counts", "promoted weeks")


# ---------------------------------------------------------------- the own site
def _known(o: dict) -> tuple:
    return o["at"], o["email"], o["subtotal"]


def site_link(b, doors) -> tuple[list[tuple[tuple, date]], list[dict]]:
    """([(how the world knows an order that landed later, the day it was planned)], the boxes never sent). `doors`: seed_dtc.DOORS_SQL's rows."""
    sku = k.item()[1] if k.active() else None
    if not sku:
        return [], []
    plan = seed_own_site.plan(b, doors)
    lost = k.lost_orders(plan["orders"], sku)
    planned = [o["at"].date() for o in lost]         # first: the orders are moved where they stand
    with contextlib.redirect_stdout(io.StringIO()):
        moved = k.move_orders(plan["orders"], sku)
        unsent = k.leave(plan["cancellations"], plan["subscriptions"], moved, sku)[2]
    return [(_known(o), day) for o, day in zip(lost, planned)], unsent


def read_site(query) -> dict:
    """own_site.read's world, with who each order is."""
    return {**site.read(query), "who": {i: (at, email, site.whole(v)) for i, at, email, v in query(WHO_SQL)}}


def put_back(w: dict, moved: list, unsent: list) -> tuple[dict, dict, list[str]]:
    """(the world as it was planned, {order: its planned day}, problems)."""
    by_who, days = {}, {i: at.date() for i, (at, *_) in w["who"].items()}
    for i, who in w["who"].items():
        by_who.setdefault(who, []).append(i)
    orders, lines, bad = dict(w["orders"]), list(w["lines"]), []
    for who, day in moved:
        found = by_who.get(who, [])
        if len(found) != 1:
            bad = [LANDED]
            continue
        days[found[0]] = day
        orders[found[0]] = (day.year, *orders[found[0]][1:])
    for n, o in enumerate(unsent):
        i = f"never sent {n}"
        days[i] = o["at"].date()
        orders[i] = (o["at"].year, "subscription", o["subtotal"], o["shipping"], 0, o["total"], o["discount"])
        lines += [(i, sku, q, price, q * price) for sku, q, price in o["lines"]]
    return {"orders": orders, "lines": lines}, days, bad


def site_problems(w: dict, days: dict, b) -> dict[str, list[str]]:
    """{each of SITE: its unlinked test's own problems}. They hold figures: only their names may leave (site_failed)."""
    import test_generator_parity as parity
    reg, terms = site.registry(b, ALL_SKUS + LAUNCH_SKUS), after.registry(b, ALL_SKUS + LAUNCH_SKUS, SKU_PACKAGING)
    each = {i: [] for i in w["orders"]}
    for i, sku, q, _price, total in w["lines"]:
        each[i].append((sku, q, total))
    sent = {"orders": {i: {"day": days[i], "lines": each[i]} for i in w["orders"]}}
    kind = {i: o[1] for i, o in w["orders"].items()}
    return dict(zip(SITE, (
        parity.order_month_problems(b, Counter((kind[i], f"{day:%Y-%m}") for i, day in days.items())),
        parity.order_type_problems(b, Counter((day.year, kind[i]) for i, day in days.items())),
        after.bill_problems(sent, terms), site.unit_problems(w, reg), site.dollar_problems(w, reg), site.jar_problems(w, reg)), strict=True))


def site_failed(query, b) -> list[str]:
    """The names of the checks that fail on the site as it was planned."""
    w, days, bad = put_back(read_site(query), *site_link(b, query(seed_dtc.DOORS_SQL)))
    return bad + [name for name, found in site_problems(w, days, b).items() if found]


# ---------------------------------------------------------------- the promo calendar
def ordinary(events: list[tuple]) -> tuple[list[tuple], list[str]]:
    """(raw.promotions' rows as pc.EVENT names them, less the disaster's event and with what gave way to it; problems)."""
    step, sku = k.item() if k.active() else (None, None)
    if not sku or not k.legs(step)[k.SPROUTS]:
        return list(events), []
    s, named = k.SCRIPTED, [dict(zip(pc.EVENT, e)) for e in events]
    mine = [n for n, e in enumerate(named) if (e["sku"], e["account"], e["first"], e["type"], e["funding"]) == (sku, k.SPROUTS, s.match_from, "TPR", k.MATCH_FUNDED)]
    if len(mine) != 1:
        return list(events), [EVENT]
    drawn = [e for y in sorted(seed_promo_calendar.account_targets(k.SPROUTS)) for e in seed_promo_calendar.account_year(k.SPROUTS, y)]
    gone = k.gives_way(drawn, sku, named[mine[0]]["last"])
    return ([e for n, e in enumerate(events) if n != mine[0]]
            + [(f"gave way {n}", *e[:6], None, e[6]) for n, e in enumerate(gone)]), []


def calendar_failed(w: dict, b) -> list[str]:
    """The names of the checks that fail on the ordinary calendar. `w`: promo_calendar.built's world."""
    events, bad = ordinary(w["events"])
    w = {**w, "events": events}
    return bad + [name for name, found in zip(CALENDAR, (pc.count_problems(w, b), pc.promoted_week_problems(w, b)), strict=True) if found]
