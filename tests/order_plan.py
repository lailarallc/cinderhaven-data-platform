"""Wholesale orders against what each account sells (ruling 20261220-0030, for owner review). PYTEST_DONT_REWRITE

A5.02's PO counts, sizes the account carries, units that follow its own stores' sales, whole cases, and months that follow
the sales each PO covers. DPI's doors are tagged KeHE in raw.stores, so the two distributors are read as one here. Planted
failures: tests/test_order_plan.py. Tolerances were set before the first build.

The month check was corrected by ruling 20261220-1230 after a 30-seed run. A week's sales are put back by one average lag an
account, and PO dates are the same at every seed, so the ruler misplaces the same months every time, September high and
October low, besides the chance of which side of a month's end a PO falls. Two months running cancel most of it, so a
category is read that way; all units together are read a month at a time. What that gives up, the season slope catches across
the seeds (tests/order_slopes.py).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

SIZE_TOLERANCE = 0.15  # contract: not a registry value -- a size's ordered-to-sold ratio against its account's
SMALL_SIZE = 0.02  # contract: not a registry value -- a size under 2% of its account's units is all rounding to cases
MONTH_TOLERANCE = 0.15  # contract: not a registry value -- a month's ordered-to-sold ratio against the window's
FIRST_MONTH, LAST_MONTH = (2023, 2), (2025, 11)  # contract: not a registry value -- months whose covered sales are all in the window
MONTHS = range(1, 13)  # contract: not a registry value -- the calendar
JOIN = {"DIST-DPI": "DIST-KEHE"}
ACCOUNT = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-SPROUTS": "Sprouts",
           "RET-REGIONAL": "Regional", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE", "DIST-DPI": "DPI"}


def leg_units(bundle) -> list[float]:
    """UNFI's share of Whole Foods' units by window year: the leg's dollars at UNFI's price over both legs' units."""
    share, price = (bundle.constant("group9_ledger", n) for n in ("SHARE", "PRICE"))
    out = []
    for t, part in enumerate(bundle.constant("group10_floors", "wf_leg_share")()):
        via, direct = float(part) * share["UNFI"][t] / price["UNFI"], share["WF"][t] / price["WF"]
        out.append(via / (via + direct))
    return out


def count_problems(got: dict, want: dict, start: int = 2023) -> list[str]:
    """`got` {(account, year): POs}; `want` A5.02's POS by account."""
    keys = {(a, start + t) for a in ACCOUNT for t in range(3)} | set(got)
    return [f"{a} {y}: {got.get((a, y), 0)} POs, A5.02 gives {want[ACCOUNT[a]][y - start]}" for a, y in sorted(keys)
            if got.get((a, y), 0) != want[ACCOUNT[a]][y - start]]


def carried_problems(lines, first: dict, last: dict, reach: dict, opens=None) -> list[str]:
    """`lines` [(account, order, PO date, size)]. The size is on the account's shelf by the PO's latest arrival, and no PO
    for it follows the day its last door closed. `opens` {account: (the day its first door opens inside the window, its order cycle's days)}:
    what such an account sells from that day is its opening stock, which its depots order in turn, so a cycle more ahead."""
    bad, opens = [], opens or {}
    for a, order, day, sku in lines:
        since = first.get((JOIN.get(a, a), sku))
        opened, cycle = opens.get(a, (None, 0))
        ahead = reach[ACCOUNT[a]] + (cycle if since == opened else 0)
        if since is None or since > day + timedelta(days=ahead):
            bad.append(f"{order}: {a} orders {sku}, " + ("never carried" if since is None else f"carried from {since}"))
        elif last.get((JOIN.get(a, a), sku)) and day > last[JOIN.get(a, a), sku]:
            bad.append(f"{order}: {a} orders {sku} after its last door closed")
    return bad


def size_problems(ordered: dict, sold: dict) -> list[str]:
    """{(account, size): units}: each size's share of what its account orders is its share of what it sells."""
    bad = []
    for a in sorted({a for a, _ in sold}):
        o, s = ({k: v for (x, k), v in d.items() if x == a} for d in (ordered, sold))
        ratio = sum(o.values()) / sum(s.values())
        for k in sorted(s):
            if s[k] >= SMALL_SIZE * sum(s.values()) and abs(o.get(k, 0) / s[k] / ratio - 1) > SIZE_TOLERANCE:
                bad.append(f"{a} {k}: orders {o.get(k, 0) / s[k]:.2f} a unit sold, the account {ratio:.2f}")
    return bad


def case_problems(lines, pack: dict) -> list[str]:
    """`lines` [(account, order, PO date, size, units, cancelled)]: only one order an account-year may break a case. A line is
    skipped only when it is both cancelled and at zero (ruling 20261221-1500, part 4); one without the other always fails."""
    broken, bad = defaultdict(set), []
    for a, order, day, sku, units, cancelled in lines:
        if cancelled or units == 0:
            if not (cancelled and units == 0):
                bad.append(f"{order} {sku}: {units} units, " + ("cancelled" if cancelled else "not cancelled"))
        elif units < 0 or units % pack[sku]:
            broken[a, day.year].add(order)
    return bad + [f"{a} {y}: {len(o)} orders break a case" for (a, y), o in sorted(broken.items()) if len(o) > 1]


def _by_month(units: dict, what: str) -> dict[int, float]:
    """{calendar month: units} of one series over the months whose covered sales are all in the window."""
    out = defaultdict(float)
    for (series, y, m), v in units.items():
        if series == what and FIRST_MONTH <= (y, m) <= LAST_MONTH:
            out[m] += v
    return out


def month_problems(ordered: dict, sold: dict) -> list[str]:
    """{(what, year, month): units}, `sold` already moved back to the month its POs were placed. All units a month at a time,
    each category over any two months running, December and January among them."""
    bad = []
    for what in sorted({k[0] for k in sold}):
        o, s = _by_month(ordered, what), _by_month(sold, what)
        ratio = sum(o.values()) / sum(s.values())
        spans = [(m,) for m in MONTHS] if what == "all" else [(m, m % 12 + 1) for m in MONTHS]
        for span in spans:
            got = sum(o[m] for m in span) / sum(s[m] for m in span)
            if abs(got / ratio - 1) > MONTH_TOLERANCE:
                bad.append(f"{what} month{'s' * (len(span) > 1)} {' and '.join(map(str, span))}: orders {got:.2f} a unit "
                           f"sold, the window {ratio:.2f}")
    return bad


def season_slopes(ordered: dict, sold: dict) -> dict[str, float]:
    """{what: how far orders move with the season}: each calendar month's units a year it appears, both sides over their own
    mean, orders on sales by least squares."""
    years = {m: sum(FIRST_MONTH <= (y, m) <= LAST_MONTH for y in range(FIRST_MONTH[0], LAST_MONTH[0] + 1)) for m in MONTHS}
    out = {}
    for what in sorted({k[0] for k in sold}):
        x, y = ([u[m] / years[m] for m in MONTHS] for u in (_by_month(sold, what), _by_month(ordered, what)))
        x, y = ([v / (sum(side) / len(side)) - 1 for v in side] for side in (x, y))
        out[what] = sum(a * b for a, b in zip(x, y)) / sum(a * a for a in x)
    return out


def units_by_month(cur, undone=()) -> tuple[dict, dict]:
    """(ordered, sold) as month_problems takes them, read from the built world. `undone`: the co-packers' hold's moves to add back, (order,
    size, units, cents), which only the test of the plan's own months passes (ruling 20261225-1700)."""
    import realism_bundle
    import season
    import seed_orders as so
    from seed_config import ALL_PRODUCTS
    groups = {p["sku"]: ("all", season.category(p)) for p in ALL_PRODUCTS}
    leg, lag = leg_units(realism_bundle.load()), {a: so.lag(n) for a, n in ACCOUNT.items()}
    ordered, sold = defaultdict(float), defaultdict(float)
    cur.execute("""
        SELECT order_id, o.po_date, l.sku, l.units_ordered FROM raw.retailer_order_lines l JOIN raw.retailer_orders o USING (order_id)
        UNION ALL
        SELECT order_id, o.po_date, l.sku, l.units_ordered FROM raw.distributor_order_lines l JOIN raw.distributor_orders o USING (order_id)""")
    back = defaultdict(int)
    for order, sku, units, _cents in undone:
        back[order, sku] += units
    for order, day, sku, n in cur.fetchall():
        for what in groups[sku]:
            ordered[what, day.year, day.month] += n + back[order, sku]
    cur.execute("SELECT coalesce(s.retailer_id, s.distributor_id), d.sku, d.week_ending, sum(d.units_sold)"
                " FROM raw.scan_data d JOIN raw.stores s USING (store_id) GROUP BY 1, 2, 3")
    for account, sku, week, n in cur.fetchall():
        via = leg[min(len(leg) - 1, week.year - 2023)] if account == "RET-WHOLEFOODS" else 0.0   # UNFI's leg
        for a, part in ((account, 1 - via), ("DIST-UNFI", via)):
            for what in groups[sku] if part else ():
                sold[(what, *placed(week, lag[a]))] += float(n) * part
    return ordered, sold


def placed(week_end: date, days: int) -> tuple[int, int]:
    """The month the PO behind a week's sales was placed, `days` before the week's middle."""
    d = week_end - timedelta(days=3 + days)
    return d.year, d.month
