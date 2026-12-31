"""Why built scan revenue misses A1.04's identity, beside the gate that judges it. PYTEST_DONT_REWRITE

Ruled by the reviewer, 2026-12-18, for owner review. `a104_scan_revenue` (tests/scan_draws.py) keeps its pass mark on
total dollars. This file names the gap and closes the count:

- **Door-SKU-weeks close exactly.** Authorized weeks, from the authorization dates, equal scanned rows + never-stocked
  weeks (seed_void_patterns.never_stocked) + went-dark weeks; the calendar difference is the identity's ramped grid less
  those dated weeks. No cutoff is stored, so a pair's dark weeks are the ones after its last row, held to the range a
  cutoff can be drawn from; a hole before the last row is in no class and fails.
- **Dollars, three terms a year, multiplying to the total gap:** units, banner mix, size mix. A7.03's units are 12 oz
  sauce units (wholesale dollars over the 12 oz list), so each size's real units are first put back into them, and units
  are priced at the banner's average over A1.04's equally likely sizes until the size-mix term, which is then what this
  world's own sizes add. Findings: they carry no pass mark.
- **Dollars are what was paid, to the cent:** units at the size's everyday shelf, or at the promoted price on an event's own weeks. The
  terms above price units at the everyday shelf, A1.04's own formula (owner queue 20261223-2023, for owner review). The bridge between
  the two is the promoted price cut (`bridge_problems`). Integrity of the rows only; no evidence for the identity.
- **A7.16's share of measured units on promotion** (`on_promotion`): units that sold under the everyday shelf.
"""
from __future__ import annotations

import re
import sys
from bisect import bisect_left
from pathlib import Path

_GEN = str(Path(__file__).resolve().parents[1] / "generation")
if _GEN not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
    sys.path.append(_GEN)

YEARS = range(3)


def identity(bundle) -> list[dict]:
    """Each window year of A1.04 with every size as likely as any other: its retail dollars ($M, `scan_revenue`'s `even_shelves`), measured door-SKU-weeks, and by banner the
    measured units (M) and a sauce unit's shelf dollars over the equally likely sizes (`size_shelf_ratio`). UNFI's Whole Foods leg (A7.30) is Whole Foods' own."""
    F = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    ledger, f = F("G"), F("G")._price_index(F("G").ASK, F("G").GIVEBACK)
    ratio, retail = F("size_shelf_ratio")(), F("scan_revenue")()
    shelf, of, report = F("shelf_series")(), F("SHELF_OF"), F("A728_DISTRIBUTOR_REPORTING")
    out = []
    for t in YEARS:
        dollars = F("GROSS")[t] * (1 - F("S_DTC"))
        units = dict.fromkeys(F("A704_DOORS"), 0.0)
        units.pop("Costco")
        for k in ("Walmart", "Kroger", "WF", "Sprouts", "Regional", "UNFI", "KeHE", "DPI"):
            u = dollars * F("SHARE")[k][t] / (ledger.PRICE[k] * f[k][t])
            leg = float(F("wf_leg_share")()[t]) if k == "UNFI" else 0.0
            if k in units:
                units[k] += u
            else:
                units["WF"] += u * leg
                units["independents"] += u * (1 - leg) * report
        row = F("scan_identity")()[t]
        out.append(dict(retail=float(retail[t]["even_shelves"]), weeks=float(row["live_meas"]), units=units,
                        shelf={b: shelf[of.get(b, "WF" if b == "independents" else b)]["shelf"][t] * ratio[b][t] for b in units}))
    return out


def count_problems(pairs: dict, never, end_week: int, dark_range: tuple[int, int], closed: dict | None = None) -> list[str]:
    """`pairs`: {(sku, store): (first week index authorized, rows, first row, last row)}, rows 0 and None without any.
    `closed`: {(sku, store): its last week index on the shelf}, for a size its store took off."""
    bad = []
    for p, (first, rows, lo, hi) in pairs.items():
        last_week = (closed or {}).get(p, end_week)
        if rows and hi > last_week:
            bad.append(f"{p}: scanned {hi - last_week} weeks after its store took it off")
            continue
        if p in never:
            if rows:
                bad.append(f"{p}: a never-stocked pair with {rows} scanned weeks")
            continue
        dark = last_week - hi if rows else 0
        if not rows or lo != first or rows != hi - first + 1:
            bad.append(f"{p}: {last_week - first + 1} weeks authorized, {rows} scanned, {dark} dark")
        elif dark and not dark_range[0] <= dark <= dark_range[1]:
            bad.append(f"{p}: dark {dark} weeks, outside the range a cutoff is drawn from")
    return bad


def week_classes(pairs: dict, never, weight: dict, year_of: list[int], closed: dict | None = None) -> list[dict]:
    """Measured door-SKU-weeks a year by class, each from its own source. `weight`: {store: reporting weight}."""
    out = [dict.fromkeys(("authorized", "scanned", "never_stocked", "went_dark"), 0.0) for _ in YEARS]
    for (sku, store), (first, rows, lo, hi) in pairs.items():
        for i in range(first, (closed or {}).get((sku, store), len(year_of) - 1) + 1):
            y, w = out[year_of[i]], weight[store]
            y["authorized"] += w
            if (sku, store) in never:
                y["never_stocked"] += w
            elif rows and lo <= i <= hi:
                y["scanned"] += w
            elif rows and i > hi:
                y["went_dark"] += w
    return out


def _cents(dollars) -> int:
    return round(float(dollars) * 100)


def price_problems(rows, shelf, deals=None) -> list[str]:
    """`rows`: (sku, banner, year, week, units, dollars), summed by what a unit went for; `shelf(banner, sku, year)`: the size's price;
    `deals`: {(sku, banner, week): the promoted price}."""
    bad = []
    for sku, b, t, w, u, d in rows:
        at = {_cents(shelf(b, sku, t)), _cents((deals or {}).get((sku, b, w), shelf(b, sku, t)))}
        if _cents(d) not in {int(u) * c for c in at}:
            bad.append(f"{sku} at {b}, {w or f'year {t + 1}'}: ${float(d):,.2f} for {u} units at ${shelf(b, sku, t):.2f}")
    return bad


def bridge_problems(rows, shelf, deals) -> list[str]:
    """Units at the everyday shelf less what was paid is the promoted price cut, a year, to the cent. The cut is counted on its own: the
    units that went for less, by their event's own cut."""
    out = []
    for t in YEARS:
        mine = [r for r in rows if r[2] == t]
        gap = sum(int(u) * _cents(shelf(b, sku, t)) - _cents(d) for sku, b, _t, _w, u, d in mine)
        cut = sum(int(u) * (_cents(shelf(b, sku, t)) - _cents(deals.get((sku, b, w), shelf(b, sku, t))))
                  for sku, b, _t, w, u, d in mine if _cents(d) < int(u) * _cents(shelf(b, sku, t)))
        if gap != cut:
            out.append(f"year {t + 1}: ${gap / 100:,.2f} between the everyday shelf and what was paid, ${cut / 100:,.2f} of price cuts")
    return out


def promoted_prices(events, shelf, wholesale, weeks, banner_of, year_of) -> dict:
    """{(sku, banner, week): the price of an event that week}, off raw.promotions' (sku, account, first day, last day, depth): the everyday
    shelf less the depth, to the cent, and never under the account's wholesale price (A3.10, A3.11)."""
    out = {}
    for sku, account, first, last, depth in events:
        for i, w in enumerate(weeks):
            if first <= w <= last:
                b = banner_of[account]
                out[sku, b, w] = max(_cents(shelf(b, sku, year_of[i]) * (1 - float(depth))), _cents(wholesale(account, sku, w))) / 100
    return out


def at_shelf(rows, shelf) -> list[tuple]:
    """`rows` as A1.04 prices them: (sku, banner, year, units, their dollars at the everyday shelf)."""
    return [(sku, b, t, u, float(u) * shelf(b, sku, t)) for sku, b, t, _w, u, _d in rows]


def on_promotion(rows, shelf, report: float) -> list[float]:
    """A7.16's share by year: measured units that went for less than the everyday shelf, over all of them. Costco out."""
    out = []
    for t in YEARS:
        mine = [(float(u) * (report if b == "independents" else 1.0), _cents(d) < int(u) * _cents(shelf(b, sku, t)))
                for sku, b, y, _w, u, d in rows if y == t and b != "Costco"]
        out.append(sum(u for u, less in mine if less) / sum(u for u, _less in mine))
    return out


def a716_printed(text: str) -> dict[int, str]:
    """A7.16's own shares, off the row's text: {window year: whole percent}. It prints y1 and y3."""
    return {int(y) - 1: p for p, y in re.findall(r"(\d+)% y([123])", text)}


def share_problems(shares: list[float], text: str) -> list[str]:
    """A year reads A7.16's when it rounds to the whole percent the row prints."""
    want = a716_printed(text)
    if set(want) != {0, 2}:
        raise ValueError("A7.16 no longer prints y1 and y3")
    return [f"y{t + 1} {100 * shares[t]:.1f}% against {p}%" for t, p in want.items() if f"{100 * shares[t]:.0f}" != p]


def terms(rows, ident: list[dict], report: float, real: dict[str, float]) -> list[dict]:
    """`real`: {sku: real units behind one 12 oz sauce unit}, so units are counted in A7.03's. The three factors a year and their product, and banner mix by banner: the share of units each banner has over the
    identity's, times what its shelf is above the identity's average, as a share of that average."""
    out = []
    for t in YEARS:
        want = ident[t]
        units, dollars = dict.fromkeys(want["units"], 0.0), 0.0
        for sku, b, y, u, d in rows:
            if y == t and b in units:
                w = report if b == "independents" else 1.0
                units[b] += w * float(u) / real[sku] / 1e6
                dollars += w * float(d) / 1e6
        u, wu = sum(units.values()), sum(want["units"].values())
        at_shelf, avg = sum(units[b] * want["shelf"][b] for b in units), want["retail"] / wu
        out.append({"units": u / wu, "banner_mix": at_shelf / u / avg, "size_mix": dollars / at_shelf,
                    "total": dollars / want["retail"],
                    "by_banner": {b: (units[b] / u - want["units"][b] / wu) * (want["shelf"][b] - avg) / avg
                                  for b in units}})
    return out


def read(cur, bundle) -> dict:
    """The world's side of every check, off the database once."""
    import seed_config as c
    import seed_scan_data as s
    import seed_void_patterns as v
    report = bundle.constant("group10_floors", "A728_DISTRIBUTOR_REPORTING")
    weeks = s.get_week_endings(c.WINDOW_START, c.WINDOW_END)
    at = {w: i for i, w in enumerate(weeks)}
    auth, stores = v.authorized_pairs(cur)
    banner = {k: c.RETAILER_BANNER[r] if r else "independents" for k, (r, _g, _st) in stores.items()}
    cur.execute("SELECT sku, store_id, count(*), min(week_ending), max(week_ending) FROM raw.scan_data GROUP BY 1, 2")
    rows = {(k, st): (n, at[lo], at[hi]) for k, st, n, lo, hi in cur.fetchall()}
    cur.execute("SELECT sku, store_id, max(deauthorized_date) FROM raw.distribution_log WHERE deauthorized_date IS NOT NULL "
                "GROUP BY 1, 2")
    closed = {(k, st): bisect_left(weeks, gone) - 1 for k, st, gone in cur.fetchall()}
    pairs = {}
    for sku, store, day, _gone in auth:
        first = next((i for i, w in enumerate(weeks) if w >= day), None)
        if first is not None and first <= closed.get((sku, store), first):
            pairs[sku, store] = (first, *rows.pop((sku, store), (0, None, None)))
    cur.execute("SELECT d.sku, s.retailer_id, extract(year FROM d.week_ending)::int - %s, d.week_ending, sum(d.units_sold), "
                "sum(d.dollars_sold) FROM raw.scan_data d JOIN raw.stores s USING (store_id) "
                "GROUP BY 1, 2, 3, 4, d.dollars_sold / nullif(d.units_sold, 0)", (c.WINDOW_START.year,))
    sold = [(k, c.RETAILER_BANNER[r] if r else "independents", t, w, u, d) for k, r, t, w, u, d in cur.fetchall()]
    cur.execute("SELECT sku, retailer_id, start_week, end_week, discount_depth_pct FROM raw.promotions")
    year_of = [min(w.year - c.WINDOW_START.year, YEARS[-1]) for w in weeks]
    deals = promoted_prices(cur.fetchall(), c.shelf_price, c.wholesale_price, weeks, c.RETAILER_BANNER, year_of)
    weight = {k: 0.0 if b == "Costco" else report if b == "independents" else 1.0 for k, b in banner.items()}
    return dict(deals=deals, pairs=pairs, closed=closed, stray=sorted(rows), never=v.never_stocked(auth, stores), weight=weight, sold=sold,
                year_of=[w.year - c.WINDOW_START.year for w in weeks], report=report, shelf=c.shelf_price, real=s.real_per_sauce_unit(bundle),
                dark_range=(v.WENT_DARK_MIN_WEEKS, v.WENT_DARK_MAX_WEEKS))


def world_problems(w: dict) -> list[str]:
    """The exact checks: the count closes, every dollar is a unit at its size's shelf or its event's price, and the bridge."""
    return ([f"{p}: scanned, never authorized" for p in w["stray"]]
            + count_problems(w["pairs"], w["never"], len(w["year_of"]) - 1, w["dark_range"], w["closed"])
            + price_problems(w["sold"], w["shelf"], w["deals"]) + bridge_problems(w["sold"], w["shelf"], w["deals"]))


def measure(w: dict, ident: list[dict]) -> dict[str, float]:
    """The record's flat form: each year's factors as gaps, the count's classes as shares of the identity's weeks. The
    runner's own process does not redraw a seed's voids, so a pair with no row counts as never stocked here; the
    acceptance test holds that set to the generator's draw at every seed (count_problems)."""
    out = {}
    unscanned = {p for p, (_first, rows, _lo, _hi) in w["pairs"].items() if not rows}
    share = on_promotion(w["sold"], w["shelf"], w["report"])
    classes = week_classes(w["pairs"], unscanned, w["weight"], w["year_of"], w["closed"])
    for t, (term, got) in enumerate(zip(terms(at_shelf(w["sold"], w["shelf"]), ident, w["report"], w["real"]), classes)):
        y, grid = f"y{t + 1}", ident[t]["weeks"]
        out.update({f"{y} {k}": term[k] - 1 for k in ("units", "banner_mix", "size_mix", "total")})
        out.update({f"{y} banner {b}": v for b, v in term["by_banner"].items()})
        out.update({f"{y} weeks {k}": got[k] / grid for k in ("scanned", "never_stocked", "went_dark")})
        out[f"{y} weeks calendar"] = 1 - got["authorized"] / grid
        out[f"{y} on promotion"] = share[t]
        paid, shelf = (sum(w["report"] * v if r[1] == "independents" else v for r, v in zip(w["sold"], each) if r[2] == t and r[1] != "Costco")
                       for each in ([float(r[5]) for r in w["sold"]], [r[4] for r in at_shelf(w["sold"], w["shelf"])]))
        out[f"{y} paid over everyday"] = paid / shelf - 1
    return out
