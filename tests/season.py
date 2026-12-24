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
SCAN_TOLERANCE = 0.03  # contract: not a registry value -- set before any build: covers one world's noise and its own outage
#                        draws. The tilt every world shares is in the centre, not here (ruling 20261221-0700)
SIGMAS = 4  # contract: not a registry value -- the width of the order-month and line-mix tests
#: The scan check's width at one seed (ruling 20261221-0400): max(SCAN_TOLERANCE, SIGMAS x the month index's own standard
#: error), the se from the judged rows' counts, the trend each is divided by and A11.28's week sigma (`month_se`), never from
#: the index's deviations. A thin category (seed 8's gifting: four sizes at the independents alone) is that much wider.

#: The rows the scan check judges: door-SKUs on shelf the whole window (authorized by its first day, never deauthorized),
#: launches and Costco out, years 1-3; per (size, retailer, week) the units and the sum of their squares.
SCAN_SQL = """
    WITH ws AS (SELECT sku, store_id FROM raw.distribution_log WHERE sku <> ALL (%s)
                GROUP BY 1, 2 HAVING min(authorized_date) <= %s AND bool_and(deauthorized_date IS NULL))
    SELECT d.sku, s.retailer_id, d.week_ending, sum(d.units_sold), sum(d.units_sold::float8 * d.units_sold)
    FROM raw.scan_data d JOIN ws USING (sku, store_id) JOIN raw.stores s USING (store_id)
    WHERE d.week_ending < %s AND s.retailer_id IS DISTINCT FROM 'RET-COSTCO' GROUP BY 1, 2, 3"""


def scan_cells(rows, category_of, trend, week_sigma: float):
    """({category: {week: units, trends divided out}}, {category: {week: their variance}}) from SCAN_SQL's rows.
    `trend(sku, retailer_id, week)` is the story trend the generator multiplied in. A door-SKU-week's units are Poisson on a
    rate carrying a mean-one log-normal week term, so their variance is u + expm1(sigma^2) u^2, read off the counts."""
    k = math.expm1(week_sigma ** 2)
    units, var = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: defaultdict(float))
    for sku, rid, week, n, n2 in rows:
        t = trend(sku, rid, week)
        cat = category_of[sku]
        units[cat][week] += float(n) / t
        var[cat][week] += (float(n) + k * float(n2)) / (t * t)
    return units, var


def scan_units(query):
    """scan_cells() of the built world, story trends divided out. `query(sql, args)` returns the rows."""
    import realism_bundle
    from seed_config import ALL_PRODUCTS, LAUNCH_SKUS, WINDOW_END, WINDOW_START
    from seed_scan_data import get_week_endings, story_trend
    weeks = get_week_endings(WINDOW_START, WINDOW_END)

    def trend(sku, rid, week):
        return story_trend(sku, rid, (week - weeks[0]).days // 7 / len(weeks))
    rows = query(SCAN_SQL, ([p["sku"] for p in LAUNCH_SKUS], WINDOW_START, date(WINDOW_START.year + 3, 1, 1)))
    return scan_cells(rows, {p["sku"]: category(p) for p in ALL_PRODUCTS}, trend,
                      realism_bundle.load().constant("group10_floors", "SIGMA_WEEK"))


def month_se(units: dict, var: dict) -> dict:
    """{category: {month: se of by_month's index}}: each week's variance over its year's mean squared, summed over the
    month's weeks, over their count squared. The year means' own noise is left out (they average 52 weeks)."""
    out = {}
    for cat, rates in units.items():
        year = defaultdict(list)
        for w, r in rates.items():
            year[w.year].append(r)
        mean = {y: sum(v) / len(v) for y, v in year.items()}
        s, n = defaultdict(float), defaultdict(int)
        for w in rates:
            s[w.month] += var[cat][w] / mean[w.year] ** 2
            n[w.month] += 1
        out[cat] = {m: math.sqrt(s[m]) / n[m] for m in s}
    return out


def ratios(reg, units) -> dict[str, float]:
    """{"category Mon": the three-year month index over A7.19's}, the statistic ruling 20261221-0400's mean gates judge."""
    out = {}
    for cat in reg["lift"]:
        if units.get(cat):
            got, want = by_month(units[cat]), by_month({w: week_rate(reg, cat, w) for w in units[cat]})
            out.update({f"{cat} {calendar.month_abbr[m]}": got[m] / want[m] for m in MONTHS})
    return out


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


def scan_problems(reg, units, se: dict | None = None, centre: dict | None = None) -> list[str]:
    """`units` is {category: {week ending: units, story trends divided out}} over full window years; `se` is month_se's,
    which widens a month past SCAN_TOLERANCE where the category is thin (ruling 20261221-0400). `centre` is
    season_expectation.tilt(): what an honest world's month reads over A7.19's, all twelve months, because the outage
    rate steps each 1 January and takes months to fill in (ruling 20261221-0700). It moves where the band sits, never its width."""
    bad = []
    for cat in reg["lift"]:
        if not units.get(cat):
            bad.append(f"{cat}: no scan units")
            continue
        got, want = by_month(units[cat]), by_month({w: week_rate(reg, cat, w) for w in units[cat]})
        lo, hi = reg["range"]
        for m in MONTHS:
            width = max(SCAN_TOLERANCE, SIGMAS * se[cat][m] / want[m]) if se else SCAN_TOLERANCE
            at = centre[f"{cat} {calendar.month_abbr[m]}"] if centre else 1.0
            if abs(got[m] / (want[m] * at) - 1) > width:
                bad.append(f"{cat} {calendar.month_abbr[m]}: index {got[m]:.3f}, A7.19 gives {want[m]:.3f}"
                           + (f", {want[m] * at:.3f} with the outage tilt" if centre else ""))
            if not lo <= got[m] <= hi:
                bad.append(f"{cat} {calendar.month_abbr[m]}: index {got[m]:.3f} outside {lo}-{hi}")
        if cat == "gifting":
            ratio = sum(got[m] for m in (10, 11, 12)) / sum(got[m] for m in (1, 2, 3)) * 92 / 90.25
            if not reg["gift_band"][0] <= ratio <= reg["gift_band"][1]:
                bad.append(f"gifting Q4/Q1 {ratio:.3f} outside {reg['gift_band']}")
    return bad


def register_row(query) -> list[str]:
    """The Seasonality row of 03's register: each category's months on A7.19's index, and gifting's Q4/Q1 in its band."""
    import season_expectation
    units, var = scan_units(query)
    return scan_problems(registry(), units, month_se(units, var), season_expectation.tilt())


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
