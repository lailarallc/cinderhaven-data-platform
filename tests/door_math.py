"""Door Math's measures (a) and (b) on the scan grid: A7.32's no-sales quarter share, A7.33's gap-free quarters.

Shared by the database tier (tests/test_door_math.py, run seed 0) and the 30-seed run (tests/seed_runs.py, A7.32 as a
17(a) mean gate per year, A7.33 a hard gate at every seed).

(a) A7.32, by window year: of the door-SKUs authorized by a calendar quarter's first day, the share that sold nothing
    in the quarter. A never-stocked void has no rows, so it reads as no sales. A pair that has rows before the
    quarter and none in it went dark before the quarter; A7.32 leaves those out, named, so the measure does too. Its
    centre is the row's own derivation, from the bundle and the void seeder's keyed rate: the void rate, plus the
    stocked pairs that sell nothing in the quarter. A stocked pair sells nothing when it is dark all quarter, or when
    it sells nothing by chance in the weeks it is not dark (owner, 2026-12-10; the partial-quarter weeks, 2026-12-11):
    units are Poisson on the pair's own rate, its chain's A7.03 pace times its size's real units a sauce unit (owner,
    2026-12-19), every size as likely as another in a chain's set, times a mean-one log-normal door-SKU term M (A10.16's catalogue
    spread, A11.21's account factor and A11.27's door term, variances added) and, week by week, A11.28's mean-one
    week term W, so a pair with w selling weeks sells nothing with chance E_M[(E_W[exp(-v M W)])^w]. Its dark days
    come from A7.14's durations at A7.15's counts, exactly as the scan seeder plants them, by a chain on the days of
    darkness still to run; each quarter at its own weeks. Integrated numerically -- read from the rows, never from a
    seed.

(b) A7.33: the longest run of quarters with no planted supplier-caused episode (truth.outage_episodes). The row
    registers 0: every quarter has gaps.
"""
from __future__ import annotations

import functools
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_GEN = str(ROOT / "generation")
if _GEN not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
    sys.path.append(_GEN)

#: A7.32: the quarter a stocked pair must be dark through, in days
A732_QUARTER_DAYS = 91


#: A7.32's quarter in weeks (the chance term's)
A732_QUARTER_WEEKS = 13
#: the numerical integral's grid over a standard normal, in standard deviations and points
_GRID_SD, _GRID_POINTS = 8.0, 161


def _normal_grid() -> list[tuple[float, float]]:
    """(z, weight) on a trapezoid over N(0, 1), weights summing to one."""
    h = 2 * _GRID_SD / (_GRID_POINTS - 1)
    pts = [(-_GRID_SD + i * h, math.exp(-0.5 * (-_GRID_SD + i * h) ** 2)) for i in range(_GRID_POINTS)]
    total = sum(w for _z, w in pts)
    return [(z, w / total) for z, w in pts]


def _rates(bundle) -> list[dict[float, float]]:
    """By window year, {a stocked pair's real units a week: its share of the live pairs}: each chain's sauce units
    (scan_revenue.identity, a grocer's measured units over its measured grid; Costco's A10.05 packs over its own) times a
    size's real units, the catalogue's 39 equally likely."""
    import scan_revenue
    import seed_scan_data
    from seed_config import ALL_SKUS
    F = lambda name: bundle.constant("group10_floors", name)  # noqa: E731
    real, report, out = seed_scan_data.real_per_sauce_unit(bundle), F("A728_DISTRIBUTOR_REPORTING"), []
    sizes = [real[p["sku"]] for p in ALL_SKUS]
    for t, year in enumerate(scan_revenue.identity(bundle)):
        live = {b: float(F("live_door_sku_weeks")(b, t)) for b in F("A704_DOORS") if F("A704_DOORS")[b][t]}
        total, rates = sum(live.values()), {}
        for b, weeks in live.items():
            if b == "Costco":
                each = {float(F("costco_annual_units")()[0]) / weeks: 1.0}
            else:
                pace = year["units"][b] * 1e6 / (weeks * (report if b == "independents" else 1.0))
                each = {pace * s: sizes.count(s) / len(sizes) for s in set(sizes)}
            for v, share in each.items():
                rates[v] = rates.get(v, 0.0) + share * weeks / total
        out.append(rates)
    return out


@functools.lru_cache(maxsize=None)
def _a732_integrands():
    """The chance term's pieces from the registered rows, by window year: for each rate v a pair can have, its share of
    the live pairs and E_W[exp(-v M W)] on the M grid, g(M) below."""
    import realism_bundle
    bundle = realism_bundle.load()
    F = lambda name: bundle.constant("group10_floors", name)  # noqa: E731
    s_m = math.sqrt(F("SIGMA_VELOCITY") ** 2 + F("SIGMA_ACCOUNT") ** 2 + F("SIGMA_DOOR") ** 2)
    s_w = F("SIGMA_WEEK")
    grid = _normal_grid()
    week = [(math.exp(-s_w * s_w / 2 + s_w * z), w) for z, w in grid]
    m = [(math.exp(-s_m * s_m / 2 + s_m * z), w) for z, w in grid]
    return [[(sum(ww * math.exp(-v * mm * x) for x, ww in week), share * w) for v, share in rates.items() for mm, w in m]
            for rates in _rates(bundle)]


def _chance(g, weeks: float) -> float:
    """E_M[g(M) ** weeks]: a stocked pair with `weeks` selling weeks sells nothing in them."""
    return sum(w * gg ** weeks for gg, w in g)


def a732_chance() -> list[float]:
    """By window year, the chance a stocked door-SKU not dark sells nothing in a 13-week quarter:
    E_M[(E_W[exp(-v M W)])^13], M and W mean-one log-normals at the registered sigmas."""
    return [_chance(g, A732_QUARTER_WEEKS) for g in _a732_integrands()]


def _a732_quarters():
    """The measure's quarters: (window year, first day index, days), a quarter being the weeks whose week ending falls
    in its calendar quarter, days counted from the first week's first day."""
    import seed_config as c
    from datetime import timedelta
    first = c.WINDOW_START + timedelta(days=(5 - c.WINDOW_START.weekday()) % 7)
    ends = []
    while first <= c.WINDOW_END:
        ends.append(first)
        first += timedelta(weeks=1)
    out = []
    for i, e in enumerate(ends):
        key = (e.year, (e.month - 1) // 3)
        if out and out[-1][0] == key:
            out[-1][2] += 7
        else:
            out.append([key, 7 * i, 7])
    return [(key[0] - ends[0].year, start, days) for key, start, days in out], [e.year - ends[0].year for e in ends]


@functools.lru_cache(maxsize=None)
def carried_in_running(days: int) -> list[float]:
    """Expected episodes a door-SKU that started before the window at y1's rate and are dark on more than r of its days,
    r = 0..days: rate / 364 a day times the sum over ages j >= 1 of P(K > j + r). Summed to a tail under 1e-9."""
    import realism_bundle
    F = lambda name: realism_bundle.load().constant("group10_floors", name)  # noqa: E731
    y1, median = F("void_episodes")()[0], F("A714_EPISODE_DAYS")[0]
    nd, lasts, k = statistics.NormalDist(), [], 1
    while not lasts or lasts[-1] > 1e-12 or k <= days + 1:
        lasts.append(nd.cdf(-(math.log(k + 0.5) - math.log(median)) / y1["sigma"]))      # P(K > k)
        k += 1
    tail, run = [], 0.0
    for x in reversed(lasts):
        run += x
        tail.append(run)
    return [y1["per_door_sku"] / 364 * t for t in tail[::-1][:days + 1]]


@functools.lru_cache(maxsize=None)
def _a732_dark_days(first: int | None = None) -> list[tuple[int, int, list[float]]]:
    """By quarter: (window year, weeks, P(the quarter holds d dark days) for d = 0..days), a stocked pair's dark days
    from A7.15's supplier-caused episodes as the scan seeder plants them: starts at A7.15's rate a door-SKU a year,
    uniform over the days of the year's weeks (rate / 364 a day), durations A7.14's log-normal rounded to whole days,
    at least one; a day is dark when any episode covers it. Exact on that process, a chain on the days of darkness
    still to run: from the window's first day with A7.15's outages already under way (a window-start pair; A7.32's own
    definition since 2026-12-21, provisional until signed), or from day `first` with none, for a shelf that opens then: the
    quarters that start on it or later.
    Not drawn: no seed."""
    import realism_bundle
    F = lambda name: realism_bundle.load().constant("group10_floors", name)  # noqa: E731
    eps = F("void_episodes")()
    median, sigma = F("A714_EPISODE_DAYS")[0], eps[0]["sigma"]
    quarters, week_year = _a732_quarters()
    total = 7 * len(week_year)
    nd = statistics.NormalDist()
    # F_K(x) = P(K <= x), K = max(1, round(D)): 0 below one day, P(D < x + 1/2) from there; 1 at the cap
    cdf = [0.0] + [nd.cdf((math.log(x + 0.5) - math.log(median)) / sigma) for x in range(1, total + 1)]

    def arrive(p, mu, cap):
        """The day's arrivals on p (P(r) over r = 0..cap, days still dark): P(max(r, K's) = x), x = 0..cap."""
        out, run, prev = [], 0.0, 0.0
        for x in range(cap + 1):
            run += p[x]
            q = run * (math.exp(-mu * (1.0 - cdf[x])) if x < cap else 1.0)
            out.append(q - prev)
            prev = q
        return out

    p = [1.0] + [0.0] * total          # days of darkness still to run, at the start of day 0
    if first is None:
        first = 0
        upto = [math.exp(-r) for r in carried_in_running(total)]          # P(none runs more than r days into the window)
        p = [upto[0]] + [b - a for a, b in zip(upto, upto[1:-1])] + [1.0 - upto[-2]]
    res, qi = [], next(i for i, q in enumerate(quarters) if q[1] >= first)
    for day in range(first, total):
        if qi < len(quarters) and day == quarters[qi][1]:
            t, start, days = quarters[qi]
            # the quarter: (dark days so far, days still dark capped at the days left)
            state = {0: [0.0] * (days + 1)}
            for r_, pr in enumerate(p):
                state[0][min(r_, days)] += pr
            for k in range(days):
                mu, cap, nxt = eps[week_year[(start + k) // 7]]["per_door_sku"] / 364.0, days - k, {}
                for d, vec in state.items():
                    q = arrive(vec[:cap + 1], mu, cap)
                    lit = nxt.setdefault(d, [0.0] * (cap + 1))
                    lit[0] += q[0]
                    dark = nxt.setdefault(d + 1, [0.0] * (cap + 1))
                    for x in range(1, cap + 1):
                        dark[x - 1] += q[x]
                state = {d: vec[:max(cap, 1)] for d, vec in nxt.items()}
            dist = [0.0] * (days + 1)
            for d, vec in state.items():
                dist[d] += sum(vec)
            res.append((t, days // 7, dist))
            qi += 1
        q = arrive(p, eps[week_year[day // 7]]["per_door_sku"] / 364.0, total)
        p = [q[0] + q[1]] + q[2:] + [0.0]
    return res


def a732_derivation() -> list[tuple[float, float, float]]:
    """By window year: (A7.14's void rate, the stocked pairs' no-sales share, A7.32's centre). A stocked pair sells
    nothing in a quarter when it is dark the whole quarter, or sells nothing by chance in its remaining selling weeks:
    E_d[E_M[g(M) ** (weeks - d / 7)]], d its dark days (owner, 2026-12-11: the partial-quarter term), each quarter at
    its own weeks, 2023's 12- and 14-week quarters included. The year's share is the mean of its quarters'."""
    import seed_void_patterns
    v = seed_void_patterns.A714_VOID_RATE
    g = _a732_integrands()
    by_year = [[] for _ in range(3)]
    for t, weeks, dist in _a732_dark_days():
        by_year[t].append(sum(pd * _chance(g[t], weeks - d / 7.0) for d, pd in enumerate(dist) if pd))
    out = []
    for qs in by_year:
        c = sum(qs) / len(qs)
        out.append((v, c, v + (1 - v) * c))
    return out


def a732_centre() -> list[float]:
    """A7.32's no-sales quarter share by window year as the row prints it: on the shelves the platform builds, from
    tests/shelf_expectation.py's worlds (owner, 2026-12-22). a732_derivation() is the row's earlier definition, every size as
    likely as any other."""
    import realism_bundle
    printed = realism_bundle.load().printed("group10_floors", "A7.32", "A7.32 the no-sales quarter share by year, %")
    return [float(x) / 100 for x in printed]


NO_SALES_SQL = """
    with q as (select q0::date, (q0 + interval '3 months' - interval '1 day')::date as q1
               from generate_series(%(start)s::date, %(last)s::date, interval '3 months') q0),
    pairs as (select sku, store_id, min(authorized_date) as auth, max(deauthorized_date) as gone
              from raw.distribution_log group by 1, 2),
    sold as (select sd.sku, sd.store_id, q.q0, sum(sd.units_sold) as units
             from raw.scan_data sd join q on sd.week_ending between q.q0 and q.q1 group by 1, 2, 3),
    first_row as (select sku, store_id, min(week_ending) as f from raw.scan_data group by 1, 2)
    select extract(year from q.q0)::int as year,
           count(*) filter (where coalesce(s.units, 0) = 0) as no_sales, count(*) as pairs
    from q join pairs p on p.auth <= q.q0 and (p.gone is null or p.gone > q.q1)
    left join sold s on s.sku = p.sku and s.store_id = p.store_id and s.q0 = q.q0
    left join first_row f on f.sku = p.sku and f.store_id = p.store_id
    where not (s.sku is null and coalesce(f.f < q.q0, false))
    group by 1 order by 1"""

EPISODE_QUARTERS_SQL = """
    with q as (select q0::date, (q0 + interval '3 months' - interval '1 day')::date as q1
               from generate_series(%(start)s::date, %(last)s::date, interval '3 months') q0)
    select q.q0, count(e.*) from q
    left join truth.outage_episodes e on e.start_date <= q.q1 and e.end_date >= q.q0 and not e.scripted
    group by 1 order by 1"""


def _window():
    import seed_config as c
    return {"start": c.WINDOW_START, "last": c.WINDOW_START.replace(year=c.WINDOW_START.year + 2, month=10)}


def no_sales_share(cur) -> list[float]:
    """A7.32's measure on the instance `cur` reads, by window year."""
    cur.execute(NO_SALES_SQL, _window())
    return [no_sales / pairs for _year, no_sales, pairs in cur.fetchall()]


def longest_gap_free_run(cur) -> int:
    """A7.33's measure: the longest run of consecutive quarters with no planted episode. Reads truth."""
    cur.execute(EPISODE_QUARTERS_SQL, _window())
    run = longest = 0
    for _q0, n in cur.fetchall():
        run = run + 1 if n == 0 else 0
        longest = max(longest, run)
    return longest
