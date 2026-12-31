"""What the stores would have sold with no promotion, worked out from raw and the row's text (plan U11 slice 9). PYTEST_DONT_REWRITE

A7.19's index, lifts and bands describe everyday sales, before Cinderhaven's own promotions move them (owner, 2026-12-24; owner queue
20261224-0145-U11-season-and-promotions). The season as scanned is another figure, recorded under its own name and never judged.

**The route is the check's own. It calls no seeder function and none of its draws, so a wrong lift, a missing dip or another calendar is not
divided out by construction.**
- Which stores ran an event, and at what price: raw. A store-week's price is its dollars over its units. The everyday price is the most a chain
  charged for the size that year. raw.promotions says which weeks were an event's. An event no store cut a price for moved nothing.
- What it did to sales: A7.17's text. The lift on the price paid; the dip over the weeks that follow; what the size's own sisters lost, shared by
  what each sells at the chain.
- How it was shown is in no raw column. It is taken at A7.16's incidence times A7.17's multipliers, as an expectation, and its spread goes into the
  month's standard error, from the counts and the rates, never from the residuals. So this does not test how an event was shown:
  tests/test_promo_response.py does.

A size's week at a chain is divided by what the events did to it, as the story trends are: the mean over its stores, each by what it sells off the
events. A store is never divided on its own: a small size beside a big one on promotion can be left near nothing, and a division by that is noise. With
no price under the everyday price, nothing is divided and every figure is the one read before. `response` reads the lift and the dip themselves, which the season check cannot see once they are out.
"""
from __future__ import annotations

import math
import re
from array import array
from bisect import bisect_left
from collections import defaultdict
from datetime import date
from functools import lru_cache
from itertools import product

import yaml

import season

ROWS_SQL = """SELECT d.sku, d.store_id, d.week_ending, d.units_sold, round(d.dollars_sold * 100)::bigint FROM raw.scan_data d
    JOIN raw.stores s USING (store_id) WHERE s.retailer_id IN (SELECT retailer_id FROM raw.promotions) AND d.week_ending < %s"""
EVENTS_SQL = "SELECT sku, retailer_id, start_week, end_week FROM raw.promotions ORDER BY promo_id"
JUDGED_SQL = """SELECT sku, store_id FROM raw.distribution_log WHERE sku <> ALL (%s)
    GROUP BY 1, 2 HAVING min(authorized_date) <= %s AND bool_and(deauthorized_date IS NULL)"""             # season.SCAN_SQL's own door-SKUs
#: Is any size sold at two prices at a chain in one year? If not, no event cut a price and the rows are not read.
CUT_SQL = """SELECT 1 FROM raw.scan_data d JOIN raw.stores s USING (store_id)
    WHERE d.units_sold > 0 AND s.retailer_id IN (SELECT retailer_id FROM raw.promotions) AND d.week_ending < %s
    GROUP BY d.sku, s.retailer_id, extract(year FROM d.week_ending)
    HAVING min(round(d.dollars_sold / d.units_sold, 2)) < max(round(d.dollars_sold / d.units_sold, 2)) LIMIT 1"""
NO_ROW = -1


def rates() -> dict:
    """A7.17's response and A7.16's ways of showing an event, off the rows' own words."""
    text = {r["anchor_id"]: r["value"] for r in yaml.safe_load(season.ANCHORS.read_text(encoding="utf-8")) if r["anchor_id"] in ("A7.16", "A7.17")}
    num = lambda pattern, row="A7.17": [float(x) for x in re.search(pattern, text[row]).groups()]  # noqa: E731
    shown = num(r"TPR only (\d+), feature (\d+), display (\d+), feature\+display (\d+), price-only-unadvertised (\d+)", "A7.16")
    feature, display, both = num(r"feature x([\d.]+), display x([\d.]+), feature\+display x(\d+\.\d+)")
    times = (1.0, feature, display, both, 1.0)
    mean = sum(p * x for p, x in zip(shown, times)) / sum(shown)
    dip, weeks = num(r"dip = (\d+)% of the promotion-week lift, spread over the following (\d+) weeks")
    return {"elasticity": num(r"price elasticity (-[\d.]+)")[0], "shown": mean, "shown var": sum(p * x * x for p, x in zip(shown, times)) / sum(shown) - mean ** 2,
            "ways": tuple((x, sum(p for p, t in zip(shown, times) if t == x) / sum(shown)) for x in sorted(set(times))),
            "dip": dip / 100, "dip weeks": int(weeks), "own": num(r"own-SKU (\d+)% of the lift")[0] / 100}


@lru_cache(maxsize=1 << 18)
def left(effects: tuple[float, ...], ways: tuple[tuple[float, float], ...]) -> tuple[float, float]:
    """What a store sells of its everyday week, and its variance, over the ways each event could have been shown. `effects`: what each event's price
    alone adds or takes, to be multiplied by how it was shown. None sells less than nothing, so near nothing the mean is over the ways one by one:
    the floor of the mean is less than the mean of the floor."""
    most = ways[-1][0]
    if 1 + sum(g * most if g < 0 else g for g in effects) >= 0:
        mean = sum(x * p for x, p in ways)
        var = sum(x * x * p for x, p in ways) - mean ** 2
        return 1 + mean * sum(effects), var * sum(g * g for g in effects)
    seen = [(math.prod(p for _, p in how), max(0.0, 1 + sum(g * x for g, (x, _) in zip(effects, how)))) for how in product(ways, repeat=len(effects))]
    mean = sum(p * f for p, f in seen)
    return mean, sum(p * f * f for p, f in seen) - mean ** 2


class Sales:
    """The promoted chains' scan rows, a door-SKU a pair of arrays by week: units, and the price in cents (0 where nothing sold)."""

    def __init__(self, weeks: list[date], account: dict[str, str]):
        self.weeks, self.account = weeks, account
        self.at = {w: i for i, w in enumerate(weeks)}
        self.units: dict[tuple[str, str], array] = {}
        self.price: dict[tuple[str, str], array] = {}

    def add(self, sku: str, store: str, week: date, units: int, cents: int) -> None:
        key = sku, store
        if key not in self.units:
            self.units[key], self.price[key] = array("i", [NO_ROW]) * len(self.weeks), array("i", [0]) * len(self.weeks)
        i = self.at[week]
        self.units[key][i] = units
        if units:
            self.price[key][i] = round(cents / units)


class Everyday:
    """`events`: [(size, account, first week, last day)]. `judged`: the door-SKUs a month index is read on. `category`: {size: A7.19's}."""

    def __init__(self, sales: Sales, events, judged: set, category: dict, week_sigma: float):
        self.s, self.judged, self.category, self.r = sales, judged, category, rates()
        self.k = math.expm1(week_sigma ** 2)
        self.year = [w.year for w in sales.weeks]
        reg = season.registry()
        self.rate = {c: [season.week_rate(reg, c, w) for w in sales.weeks] for c in reg["lift"]}
        self.stores = defaultdict(list)                       # {(size, account): stores}
        self.shelf = defaultdict(list)                        # {store: sizes}
        for sku, store in sorted(sales.units):
            self.stores[sku, sales.account[store]].append(store)
            self.shelf[store].append(sku)
        self.events = self._events(events)
        self.off = defaultdict(set)                           # {(size, account): the week indices its events or their dips touch}
        for sku, account, weeks, _, _ in self.events:
            self.off[sku, account].update(weeks, self.after(weeks))
        self.move = defaultdict(dict)                         # {(size, store): {week index: what each event's price alone adds to 1}}
        if self.events:
            self._respond()

    def _events(self, events) -> list[tuple]:
        """[(size, account, week indices, {week index: the lift of its price alone}, the stores that ran it)]: those a store cut a price for."""
        top, out = defaultdict(int), []
        for (sku, store), prices in self.s.price.items():
            a = self.s.account[store]
            for y, p in zip(self.year, prices):
                if p > top[sku, a, y]:
                    top[sku, a, y] = p
        for sku, account, first, last in events:
            weeks = range(bisect_left(self.s.weeks, first), bisect_left(self.s.weeks, last) + 1)
            weeks = range(weeks.start, min(weeks.stop, len(self.s.weeks)))
            low, ran = {}, []
            for store in self.stores[sku, account]:
                prices = self.s.price[sku, store]
                cut = [i for i in weeks if 0 < prices[i] < top[sku, account, self.year[i]]]
                for i in cut:
                    low[i] = min(prices[i], low.get(i, prices[i]))
                if cut:
                    ran.append(store)
            if ran:
                out.append((sku, account, weeks, {i: (p / top[sku, account, self.year[i]]) ** self.r["elasticity"] - 1 for i, p in low.items()}, ran))
        return out

    def after(self, weeks: range) -> range:
        return range(weeks.stop, min(weeks.stop + self.r["dip weeks"], len(self.s.weeks)))

    def _pace(self) -> dict:
        """{(size, account, year): units a store-week, off its events}."""
        n, u = defaultdict(int), defaultdict(int)
        for (sku, store), units in self.s.units.items():
            a = self.s.account[store]
            skip = self.off.get((sku, a), ())
            for i, x in enumerate(units):
                if x != NO_ROW and i not in skip:
                    n[sku, a, self.year[i]] += 1
                    u[sku, a, self.year[i]] += x
        return {key: u[key] / n[key] for key in n}

    def _respond(self) -> None:
        pace, r = self._pace(), self.r

        def add(sku, store, i, x):
            self.move[sku, store][i] = (*self.move[sku, store].get(i, ()), x)
        for sku, account, weeks, gain, ran in self.events:
            season_of = self.rate[self.category[sku]]
            for store in ran:
                here, last, when = self.s.units[sku, store], 0.0, None
                for i in weeks:
                    if here[i] == NO_ROW or i not in gain:
                        continue
                    more, y = gain[i], self.year[i]
                    last, when = more, i
                    add(sku, store, i, more)
                    others = [s for s in self.shelf[store] if s != sku and self.s.units[s, store][i] != NO_ROW]
                    whole = sum(pace.get((s, account, y), 0.0) for s in others)
                    if whole:
                        less = more * r["own"] * pace.get((sku, account, y), 0.0) / whole
                        for s in others:
                            add(s, store, i, -less)
                for i in self.after(weeks):
                    if last and here[i] != NO_ROW:
                        add(sku, store, i, -last * r["dip"] / r["dip weeks"] * season_of[when] / season_of[i])

    def cells(self, rows: list[tuple]) -> list[tuple]:
        """season.SCAN_SQL's rows with the units each door-SKU would have sold, and a sixth column: what that adds to their variance."""
        if not self.events:
            return rows
        moved = defaultdict(set)
        for (sku, store), by_week in self.move.items():
            if (sku, store) in self.judged:
                moved[sku, self.s.account[store]].update(by_week)
        fresh = {}
        for (sku, account), at in moved.items():
            for i, (n, n2, f, v, _) in self.week(sku, account, sorted(at)).items():
                if f > 0:
                    fresh[sku, account, self.s.weeks[i]] = n / f, n2 / f ** 2, n / f ** 2 - n / f + (n / f) ** 2 * v / f ** 2
        return [(sku, a, w, *fresh.get((sku, a, w), (n, n2, 0.0))) for sku, a, w, n, n2 in rows]

    def week(self, sku: str, account: str, at: list[int]) -> dict[int, tuple]:
        """{week index: (units, their squares, what the events make of 1, its variance by how they were shown, doors)}, the judged stores. A store
        weighs what it sells in a week off the events."""
        skip, sums = self.off.get((sku, account), ()), {i: [0, 0.0, 0.0, 0.0, 0.0, 0] for i in at}
        for store in self.stores[sku, account]:
            if (sku, store) not in self.judged:
                continue
            units = self.s.units[sku, store]
            calm = [u for i, u in enumerate(units) if u != NO_ROW and i not in skip]
            pace = sum(calm) / len(calm) if calm else 0.0
            move = self.move.get((sku, store), {})
            for i, x in sums.items():
                if (u := units[i]) != NO_ROW:
                    x[0] += u
                    x[1] += float(u) * u
                    f, v = left(move[i], self.r["ways"]) if i in move else (1.0, 0.0)
                    x[2] += pace * f
                    x[3] += pace ** 2 * v
                    x[4] += pace
                    x[5] += 1
        return {i: (n, n2, f / whole if whole else 1.0, v / whole ** 2 if whole else 0.0, doors) for i, (n, n2, f, v, whole, doors) in sums.items()}

    def response(self, trend) -> dict[str, tuple[float, float]]:
        """{"lift": (the event weeks' everyday units over what the size sells off its events, its standard error), "dip": the same in the weeks
        after}. One each in a world on the row. `trend(size, account, week)`: the story trend. On the judged door-SKUs, a size's own season."""
        seen = {k: [0.0, 0.0, 0.0] for k in ("lift", "dip")}                      # units, expected, variance
        by_size = defaultdict(list)
        for sku, account, weeks, _, _ in self.events:
            by_size[sku, account].append(weeks)
        for (sku, account), spans in by_size.items():
            during, after = {i for w in spans for i in w}, {i for w in spans for i in self.after(w)}
            level = {w: self.rate[self.category[sku]][i] * trend(sku, account, w) for i, w in enumerate(self.s.weeks)}
            got = {i: (n / f, (n + self.k * n2 + n ** 2 * v / f ** 2) / f ** 2, doors)      # {week index: (units with the events out, variance, doors)}
                   for i, (n, n2, f, v, doors) in self.week(sku, account, range(len(self.s.weeks))).items() if f > 0}
            for y in sorted(set(self.year)):
                mine = [i for i in got if self.year[i] == y]
                off = [i for i in mine if i not in during and i not in after]
                base = sum(got[i][2] * level[self.s.weeks[i]] for i in off)
                sold = sum(got[i][0] for i in off)
                if not base or not sold:
                    continue
                for name, at in (("lift", during), ("dip", after - during)):
                    want = sum(got[i][2] * level[self.s.weeks[i]] for i in mine if i in at) * sold / base
                    x = seen[name]
                    x[0] += sum(got[i][0] for i in mine if i in at)
                    x[1] += want
                    x[2] += sum(got[i][1] for i in mine if i in at) + (want / sold) ** 2 * sum(got[i][1] for i in off)
        return {k: (n / want, math.sqrt(v) / want) for k, (n, want, v) in seen.items() if want}


def response_problems(found: dict[str, tuple[float, float]]) -> list[str]:
    """A7.17's lift and dip, each inside season.SCAN_TOLERANCE or SIGMAS standard errors, whichever is wider: the month check's own width."""
    return [f"{k}: {x:.3f} of what A7.17 gives (se {se:.3f})" for k, (x, se) in found.items() if abs(x - 1) > max(season.SCAN_TOLERANCE, season.SIGMAS * se)]


def read(cur, weeks: list[date], launches: list[str], opened: date, category: dict, week_sigma: float) -> Everyday:
    """Off a built world: raw alone. `weeks`: the scan weeks of the window's whole years. `opened`: its first day."""
    end = date(weeks[-1].year + 1, 1, 1)
    cur.execute(CUT_SQL, (end,))
    if not cur.fetchall():
        return Everyday(Sales(weeks, {}), [], set(), category, week_sigma)
    cur.execute(JUDGED_SQL, (launches, opened))
    judged = set(cur.fetchall())
    cur.execute("SELECT store_id, retailer_id FROM raw.stores WHERE retailer_id IS NOT NULL")
    sales = Sales(weeks, dict(cur.fetchall()))
    cur.execute(EVENTS_SQL)
    events = cur.fetchall()
    cur.execute(ROWS_SQL, (end,))
    while rows := cur.fetchmany(100_000):
        for row in rows:
            sales.add(*row)
    return Everyday(sales, events, judged, category, week_sigma)
