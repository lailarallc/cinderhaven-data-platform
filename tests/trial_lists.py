"""Which sizes are on sale when, read off the pinned trial, for the checks on the online channels (R4). PYTEST_DONT_REWRITE

The seeder's own reading is generation/channel_mix.py and seed_config.DISCONTINUED; this one starts again from the trial's
quarters, and solves the own site's one-figure mix by bisection, so neither grades itself.
"""
from __future__ import annotations

import math
from datetime import date

START, QUARTERS = 2023, 12   # contract: not a registry value -- the window's first year and its quarters
WINDOW_LAUNCH = 2000         # the trial's ids: a window launch is 2000 and up


def quarter_day(q: int) -> date:
    return date(START + q // 4, 3 * (q % 4) + 1, 1)


def window_start(bundle, products) -> list:
    """The sizes the window opens with, in slot order: `products` less the trial's launches at its end."""
    n = len(bundle.trial()["window_start"]["skus"])
    if len(products) != n + len(bundle.trial()["launches"]):
        raise ValueError(f"{len(products)} sizes against the trial's {n} and {len(bundle.trial()['launches'])} launches")
    return products[:n]


def spans(bundle, products) -> dict[str, tuple[date, date]]:
    """{size: (first day on sale in the window, first day off)}."""
    trial = bundle.trial()
    slots = window_start(bundle, products)
    name = {i: slots[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    name |= {x["id"]: p["sku"] for x, p in zip(trial["launches"], products[len(slots):], strict=True)}
    first = dict.fromkeys(name, 0) | {x["id"]: x["quarter"] for x in trial["launches"]}
    # a pruned size is gone on its quarter's first day; a launch that exits sells its quarter out
    gone = dict.fromkeys(name, QUARTERS) | {x["id"]: x["quarter"] + (x["source"] != "A11.26 pruning") for x in trial["exits"]}
    return {name[i]: (quarter_day(first[i]), quarter_day(gone[i])) for i in name}


def days_on_sale(bundle, products) -> list[dict[str, int]]:
    """By window year, {size: days on sale}, those with none left out."""
    out = []
    for y in range(START, START + QUARTERS // 4):
        days = {s: (min(b, date(y + 1, 1, 1)) - max(a, date(y, 1, 1))).days for s, (a, b) in spans(bundle, products).items()}
        out.append({s: n for s, n in days.items() if n > 0})
    return out


def dollar_shares(days: dict[str, int], price: dict[str, int], average: float) -> dict[str, float]:
    """{size: share of the year's list dollars}: equal dollars a day on sale, tilted by exp(k x price / average) so that a jar averages
    `average`. The average rises with k, so bisection finds it."""
    def shares(k):
        jars = {s: n / price[s] * math.exp(k * (price[s] / average - 1)) for s, n in days.items()}
        total = sum(jars.values())
        return {s: j / total for s, j in jars.items()}

    def mean(k):
        return sum(j * price[s] for s, j in shares(k).items())

    lo, hi = -50.0, 50.0     # contract: not a registry value -- past any tilt a year needs; the line below checks it
    if not mean(lo) < average < mean(hi):
        raise ValueError("no mix of the sizes on sale averages that price")
    for _ in range(200):   # contract: not a registry value -- halvings, past a float's precision
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if mean(mid) < average else (lo, mid)
    return {s: j * price[s] / average for s, j in shares((lo + hi) / 2).items()}
