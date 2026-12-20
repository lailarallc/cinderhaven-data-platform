"""Wholesale orders against what each account sells (ruling 20261220-0030, for owner review). PYTEST_DONT_REWRITE

A5.02's PO counts, sizes the account carries, units that follow its own stores' sales, whole cases, and months that follow
the sales each PO covers. DPI's doors are tagged KeHE in raw.stores, so the two distributors are read as one here. Planted
failures: tests/test_order_plan.py. Tolerances were set before the first build.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

SIZE_TOLERANCE = 0.15  # contract: not a registry value -- a size's ordered-to-sold ratio against its account's
SMALL_SIZE = 0.02  # contract: not a registry value -- a size under 2% of its account's units is all rounding to cases
MONTH_TOLERANCE = 0.15  # contract: not a registry value -- a month's ordered-to-sold ratio against the window's
FIRST_MONTH, LAST_MONTH = (2023, 2), (2025, 11)  # contract: not a registry value -- months whose covered sales are all in the window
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


def carried_problems(lines, first: dict, last: dict, reach: dict) -> list[str]:
    """`lines` [(account, order, PO date, size)]. The size is on the account's shelf by the PO's latest arrival, and no PO
    for it follows the day its last door closed."""
    bad = []
    for a, order, day, sku in lines:
        since = first.get((JOIN.get(a, a), sku))
        if since is None or since > day + timedelta(days=reach[ACCOUNT[a]]):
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
    """`lines` [(account, order, PO date, size, units)]: only one order an account-year may break a case."""
    broken = defaultdict(set)
    for a, order, day, sku, units in lines:
        if units <= 0 or units % pack[sku]:
            broken[a, day.year].add(order)
    return [f"{a} {y}: {len(o)} orders break a case" for (a, y), o in sorted(broken.items()) if len(o) > 1]


def month_problems(ordered: dict, sold: dict) -> list[str]:
    """{(what, year, month): units}, `sold` already moved back to the month its POs were placed."""
    inside = lambda k: FIRST_MONTH <= (k[1], k[2]) <= LAST_MONTH  # noqa: E731
    bad = []
    for what in sorted({k[0] for k in sold}):
        o, s = defaultdict(float), defaultdict(float)
        for src, out in ((ordered, o), (sold, s)):
            for k, v in src.items():
                if k[0] == what and inside(k):
                    out[k[2]] += v
        ratio = sum(o.values()) / sum(s.values())
        bad += [f"{what} month {m}: orders {o[m] / s[m]:.2f} a unit sold, the window {ratio:.2f}" for m in sorted(s)
                if abs(o[m] / s[m] / ratio - 1) > MONTH_TOLERANCE]
    return bad


def placed(week_end: date, days: int) -> tuple[int, int]:
    """The month the PO behind a week's sales was placed, `days` before the week's middle."""
    d = week_end - timedelta(days=3 + days)
    return d.year, d.month
