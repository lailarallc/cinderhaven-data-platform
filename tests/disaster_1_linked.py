"""The world with disaster 1 in it, read with the disaster's link (ruling 20261225-1230, section 2 and condition 4). PYTEST_DONT_REWRITE

The own site: the world plus the boxes never sent, and each order that landed later read on the day it was planned. The promo calendar: the world less
the disaster's event, with any ordinary event that gave way to it. Scan revenue: each unit truth.surge_sales says was sold at the wrong price, read at its
row's right one. The retailers' deduction mix: with the rows of truth.displaced_deductions put back (both, ruling 20261225-1300). The checks and their limits are the unlinked tests' own; none is changed here.
The ledger has no entry of the disaster until its last step is on, so the first two links are made again from the script (seed_case_pack), as lost_on_the_site is.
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
import bucket3 as b3  # noqa: E402
import own_site as site  # noqa: E402
import own_site_after as after  # noqa: E402
import promo_calendar as pc  # noqa: E402
import scan_revenue as sr  # noqa: E402
import seed_case_pack as k  # noqa: E402
import seed_dtc  # noqa: E402
import seed_own_site  # noqa: E402
import seed_promo_calendar  # noqa: E402
from seed_config import ALL_SKUS, LAUNCH_SKUS, RETAILER_BANNER, SKU_PACKAGING, WINDOW_START  # noqa: E402

#: which order is which: disaster 2 numbers the site's orders again, so one is known by its time, its buyer and its dollars
WHO_SQL = "SELECT order_id, created_at, email, subtotal FROM raw.shopify_orders WHERE discount_code IS DISTINCT FROM 'BUSINESS25'"
LANDED = "an order that landed later is in the world, once"
EVENT = "the disaster's event is in the calendar, once"
SURGE = "the surge's sales are in the world, one for each store named"
PRICES = "scan revenue"
TAKEN = "the rows taken out add up to the disaster's deduction"
MIX = "the retailers' deduction mix"
#: the week's rows of the size at the chain, each with the units truth says went at the wrong price; and truth's own rows, whatever size or week they name
SURGE_SQL = ("SELECT d.units_sold, d.dollars_sold, t.units FROM raw.scan_data d JOIN raw.stores s USING (store_id) LEFT JOIN truth.surge_sales t"
             " ON (t.store_id, t.sku, t.week_ending) = (d.store_id, d.sku, d.week_ending) WHERE s.retailer_id = %s AND d.sku = %s AND d.week_ending = %s")
NAMED_SQL = "SELECT count(*) FROM truth.surge_sales"
TAKEN_SQL = "SELECT pool, deduction_type, amount, deduction_date, deduction_id FROM truth.displaced_deductions"
DUE_SQL = ("SELECT amount FROM raw.retailer_deductions WHERE deduction_id IN (SELECT deduction_id FROM truth.deduction_errors WHERE error_type = %s)")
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


# ---------------------------------------------------------------- scan revenue
def at_the_right_price(w: dict, sku: str, rows: list[tuple]) -> dict:
    """scan_revenue.read's world with the surge's units at their row's right price: the event's where that is what the rest of the row went for, or the
    everyday shelf. `rows`: SURGE_SQL's. Every row of the week is then judged on its own, so one that no surge explains stands out."""
    banner, week = RETAILER_BANNER[k.WALMART], k.SURGE_WEEK
    t, wrong = week.year - WINDOW_START.year, sr._cents(k.wrong_shelf(sku))
    everyday = sr._cents(w["shelf"](banner, sku, t))
    prices = (everyday, sr._cents(w["deals"].get((sku, banner, week), everyday / 100)))
    mine = []
    for units, dollars, surged in rows:
        back = [sr._cents(dollars) + (surged or 0) * (price - wrong) for price in prices]
        mine.append((sku, banner, t, week, units, next((v for v, price in zip(back, prices) if v == units * price), back[0]) / 100))
    return {**w, "sold": [r for r in w["sold"] if (r[0], r[1], r[3]) != (sku, banner, week)] + mine}


def scan_failed(w: dict, ask) -> list[str]:
    """The names of what fails. `w`: scan_revenue.read's; `ask(sql, args)`: rows."""
    sku, ((named,),) = k.item()[1] if k.active() else None, ask(NAMED_SQL, ())
    if not sku:
        return [SURGE] * bool(named) + [PRICES] * bool(sr.world_problems(w))
    rows = ask(SURGE_SQL, (k.WALMART, sku, k.SURGE_WEEK))
    surged = [(units, n) for units, _dollars, n in rows if n is not None]
    whole = named == len(surged) and any(n for _, n in surged) and all(n <= units for units, n in surged)
    return [SURGE] * (not whole) + [PRICES] * bool(sr.world_problems(at_the_right_price(w, sku, rows)))


# ---------------------------------------------------------------- the retailers' deduction mix
def rows_back(rows: list[tuple], taken: list[tuple]) -> tuple[list[tuple], bool]:
    """(bucket 3's rows as they were drawn, whether each row said to hold a rest was there). `rows`: bucket3.structural_with_ids'; `taken`: TAKEN_SQL's."""
    out, there = {i: (kind, float(amount), day) for i, kind, amount, day in rows}, True
    for n, (pool, kind, amount, day, rest) in enumerate(taken):
        if pool != k.POOLS[0]:
            continue                                 # the retailer's own mistakes are no part of bucket 3
        if rest is None:
            out["taken", n] = kind, float(amount), day
        elif rest in out:
            out[rest] = kind, out[rest][1] + float(amount), day
        else:
            there = False
    return list(out.values()), there


def mix_failed(rows: list[tuple], ask, gross: dict, b) -> list[str]:
    """The names of what fails. `rows`: bucket3.structural_with_ids' of the retailers; `gross`: what they carry (bucket3.carried)."""
    taken, due = ask(TAKEN_SQL, ()), ask(DUE_SQL, (k.STREAM,))
    here = bool(k.active() and k.item()[1])
    back, there = rows_back(rows, taken)
    even = sum(sr._cents(t[2]) for t in taken) == sum(sr._cents(a) for a, in due) and len(due) == here
    return [TAKEN] * (not (there and even)) + [MIX] * bool(b3.mix_problems(b, gross, back))
