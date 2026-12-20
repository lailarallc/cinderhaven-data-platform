"""A7.19's seasonality, measured (plan U10, origin-R3). Planted failures: tests/test_season.py. PYTEST_DONT_REWRITE

The expected shape is worked out here from the registry row's own text, never from the generator: the Census month index
spread over the month's days, times the category's lift. Scan weeks are read as a rate a week on the doors authorized at
window start, with the interim story trends divided out (tests/scan_draws.py does the same), so door growth is not read as
season. The small shops' orders are read two ways: how many fall in each calendar month, and which products the lines name.
Retailers' and distributors' orders follow their stores' sales, so tests/order_plan.py holds them to those sales instead
(corrected 2026-12-19, ruling 20261220-0030: door growth inside a year read as season, and an account ordering nearly all
its sizes every time cannot show one in its line counts).
"""
from __future__ import annotations

import calendar
import math
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import yaml

ANCHORS = Path(__file__).resolve().parents[1] / "vendor" / "realism" / "anchors.yml"
MONTHS = range(1, 13)  # contract: not a registry value -- the calendar
SCAN_TOLERANCE = 0.03  # contract: not a registry value -- set before any build: scan noise by category and month is under 1%,
#                        and an outage or a door gone dark late in y3 can move a month by another point
SIGMAS = 4  # contract: not a registry value -- the width of the order-month and line-mix tests


def registry() -> dict:
    """{"index": month index, "lift": {category: (months, lift)}, "range", "gift_band", "ratio"} from A7.19's text."""
    text = next(r["value"] for r in yaml.safe_load(ANCHORS.read_text(encoding="utf-8")) if r["anchor_id"] == "A7.19")
    index = {m: float(re.search(rf"\b{calendar.month_abbr[m]} (\d\.\d+)", text).group(1)) for m in MONTHS}
    number = {calendar.month_abbr[m]: m for m in MONTHS}

    def lift(pattern):
        pct, first, last = re.search(pattern + r"\+(\d+)% (\w{3})-(\w{3})", text).groups()
        return frozenset(range(number[first], number[last] + 1)), 1 + int(pct) / 100
    lo, hi = re.search(r"per-category monthly range ([\d.]+)-([\d.]+)", text).groups()
    glo, ghi = re.search(r"ratio band ([\d.]+)-([\d.]+) FOR PANTRY GIFTING", text).groups()
    return {"index": index, "range": (float(lo), float(hi)), "gift_band": (float(glo), float(ghi)),
            "lift": {"sauces": lift("sauces & marinades summer "), "gifting": lift(r"pantry gifting \(honey, maple, oils\) "),
                     "condiments": lift("condiments "), "flat": (frozenset(), 1.0)}}


def category(product) -> str:
    """The overlay's four groups. Dried goods and the spice are named by no lift, so they keep the baseline."""
    if product["kind"] in ("oil", "honey", "maple"):
        return "gifting"
    return {"Artisan Sauces": "sauces", "Specialty Condiments": "condiments"}.get(product["product_line"], "flat")


def day_rate(reg, cat: str, d: date) -> float:
    months, lift = reg["lift"][cat]
    return reg["index"][d.month] / calendar.monthrange(d.year, d.month)[1] * (lift if d.month in months else 1.0)


def week_rate(reg, cat: str, end: date) -> float:
    return sum(day_rate(reg, cat, end - timedelta(days=i)) for i in range(7))


def by_month(rates: dict[date, float]) -> dict[int, float]:
    """{calendar month: mean weekly rate}, each week first put over its own year's mean, the whole averaging one."""
    year = defaultdict(list)
    for w, r in rates.items():
        year[w.year].append(r)
    mean = {y: sum(v) / len(v) for y, v in year.items()}
    got = defaultdict(list)
    for w, r in rates.items():
        got[w.month].append(r / mean[w.year])
    return {m: sum(v) / len(v) for m, v in got.items()}


def scan_problems(reg, units) -> list[str]:
    """`units` is {category: {week ending: units, story trends divided out}} over full window years."""
    bad = []
    for cat in reg["lift"]:
        if not units.get(cat):
            bad.append(f"{cat}: no scan units")
            continue
        got, want = by_month(units[cat]), by_month({w: week_rate(reg, cat, w) for w in units[cat]})
        lo, hi = reg["range"]
        for m in MONTHS:
            if abs(got[m] / want[m] - 1) > SCAN_TOLERANCE:
                bad.append(f"{cat} {calendar.month_abbr[m]}: index {got[m]:.3f}, A7.19 gives {want[m]:.3f}")
            if not lo <= got[m] <= hi:
                bad.append(f"{cat} {calendar.month_abbr[m]}: index {got[m]:.3f} outside {lo}-{hi}")
        if cat == "gifting":
            ratio = sum(got[m] for m in (10, 11, 12)) / sum(got[m] for m in (1, 2, 3)) * 92 / 90.25
            if not reg["gift_band"][0] <= ratio <= reg["gift_band"][1]:
                bad.append(f"gifting Q4/Q1 {ratio:.3f} outside {reg['gift_band']}")
    return bad


def mean_lift(reg, products, month: int) -> float:
    """The catalogue's lift in a month: the drawn lines name every size equally often."""
    at = [reg["lift"][category(p)] for p in products]
    return sum(lift if month in months else 1.0 for months, lift in at) / len(at)


def order_month_problems(reg, products, orders) -> list[str]:
    """`orders` is {(year, month): orders placed}: each month's share of them against the index."""
    want = {m: reg["index"][m] * mean_lift(reg, products, m) for m in MONTHS}
    total = sum(orders.values())
    bad = []
    for m in MONTHS:
        got = sum(n for (_, k), n in orders.items() if k == m) / total
        share = want[m] / sum(want.values())
        if abs(got - share) > SIGMAS * math.sqrt(share * (1 - share) / total):
            bad.append(f"{calendar.month_abbr[m]}: {got:.1%} of the orders, A7.19 gives {share:.1%}")
    return bad


def kept(products) -> list:
    """The sizes of `products` the trial never takes out: a size that joins or leaves mid-year moves its category's share of
    a month with no season in it."""
    import seed_config
    return [p for p in products if p["sku"] not in seed_config.DISCONTINUED]


def line_mix_problems(reg, lines) -> list[str]:
    """`lines` is {(category, month): order lines}: a category's odds in its lifted months over the rest, against flat's."""
    bad = []
    for cat, (months, lift) in reg["lift"].items():
        if cat == "flat":
            continue
        n = {(c, up): sum(k for (x, m), k in lines.items() if x == c and (m in months) == up)
             for c in (cat, "flat") for up in (True, False)}
        if not all(n.values()):
            bad.append(f"{cat}: no lines to compare")
            continue
        ratio = math.log(n[cat, True] * n["flat", False] / n[cat, False] / n["flat", True])
        se = math.sqrt(sum(1 / k for k in n.values()))
        if abs(ratio - math.log(lift)) > SIGMAS * se:
            bad.append(f"{cat}: {math.exp(ratio):.2f}x as likely on an order in its months, A7.19 gives {lift:.2f}x "
                       f"(se {se:.3f})")
    return bad
