"""U11 slice 9: where January's missing promoted weeks come from, by arithmetic (owner queue 20261224-1100, condition 1). Nothing is drawn.

    python docs/sizing/promo_january.py          a minute or two, no database, no seed

`seed_promo_calendar`'s own rules, every layout counted instead of one drawn: `starts` and `lay_out` week by week (`Year`), the deal of tiers and the
chain's dated list (`shelf_plan.chain_shelf`: the pinned trial's launches and exits, A7.26's counts). A read of `seed_config` holds run seed 0's own shelf;
none of it is used. What the shelf draws is an expectation here:
- a size's place in a chain's order: A7.35's weights, each size's archetype at its share of what is left to deal;
- the mature size a launch displaces: any on the shelf alike. The seeder takes the slowest, so this is a stand-in for a rule;
- the order of a hand's features and TPRs: weighed by the layouts each order leaves, where the seeder deals it evenly first. It is the same at
  Kroger and Whole Foods for a size there to the year's end. For one that leaves or swaps inside the year, or at a chain with no cycle, it is not. Counted order by order (Kroger, Whole Foods, Sprouts; run once, not
  kept), January moves by at most 0.1 point and any month by at most 0.3.
A category's month is the ratio of expected promoted store-weeks to expected store-weeks; the run has the mean over seeds of each seed's own ratio."""
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import realism_bundle  # noqa: E402
import season  # noqa: E402
import seed_config as c  # noqa: E402
import seed_promo_calendar as cal  # noqa: E402
import seed_shared  # noqa: E402
import shelf_plan  # noqa: E402

B = realism_bundle.load()
YEARS = (2023, 2024, 2025)
CATEGORIES = ("sauces", "gifting", "condiments", "flat")
BANNERS = tuple(cal.EVENTS)
OPENS = {"Sprouts": date(2024, 1, 1)}                    # A7.04: its first doors
RUN = {"without the first year": {"sauces": -5.29, "gifting": -5.90, "condiments": -4.07, "flat": -9.96},   # seeds 2600 to 2719, run 51622603424
       "Jan": {"sauces": -8.22, "gifting": -4.72, "condiments": -11.11, "flat": -13.11},
       "Mar": {"sauces": 1.89, "gifting": 9.44, "condiments": 6.57, "flat": 5.58}}
ERRORS = {"without the first year": {"sauces": 2.2, "gifting": 1.2, "condiments": 1.5, "flat": 3.5},        # the means over these are its standard errors
          "Jan": {"sauces": 3.9, "gifting": 1.1, "condiments": 4.8, "flat": 5.3}, "Mar": {"sauces": 1.1, "gifting": 2.5, "condiments": 3.2, "flat": 2.5}}


# ---------------------------------------------------------------- one place's year
def feasible(banner: str, n: int, j: int) -> int:
    """How many sets of lengths `n` events, `j` of them features, can run."""
    kinds = ("rollback",) * n if banner == "Walmart" else ("feature",) * j + ("TPR",) * (n - j)
    return cal.ways(kinds, *cal.PROMOTED_WEEKS.get(banner, (0, 52)))


@lru_cache(maxsize=None)
def hands(banner: str, places: int) -> dict[tuple[int, int], float]:
    """{(events, features among them): chance} at one place of a chain-year of `places`: the counts drawn evenly, the tiers dealt until every
    hand can fill its weeks."""
    low, high = cal.EVENTS[banner]
    counts, out = range(low, high + 1), defaultdict(float)
    if banner == "Walmart":
        return {(n, 0): 1 / len(counts) for n in counts}
    others = Counter()

    def pick(left, k, chosen):                            # every multiset of the other places' counts
        if k == high:
            chosen = (*chosen, left)
            others[chosen] = math.factorial(places - 1) / math.prod(map(math.factorial, chosen)) / len(counts) ** (places - 1)
            return
        for m in range(left + 1):
            pick(left - m, k + 1, (*chosen, m))
    pick(places - 1, low, ())
    hand = {n: [math.comb(n, j) * (feasible(banner, n, j) > 0) for j in range(n + 1)] for n in counts}
    for chosen, chance in others.items():
        rest = [1]
        for n, m in zip(counts, chosen):
            for _ in range(m):
                rest = [sum(rest[a] * hand[n][k - a] for a in range(len(rest)) if 0 <= k - a <= n) for k in range(len(rest) + n)]
        for n in counts:
            total = len(rest) - 1 + n
            features = cal.split({k: v[0] for k, v in cal.DEPTHS.items()}, total).count("feature")
            ways = [hand[n][j] * rest[features - j] if 0 <= features - j < len(rest) else 0 for j in range(n + 1)]
            for j, w in enumerate(ways):
                if w:
                    out[n, j] += chance / len(counts) * w / sum(ways)
    return dict(out)


class Year:
    """Every layout of one place's year that `lay_out` accepts, with its chance. `spells`: [(first day, last day)] of the sizes that hold it.
    `cover[t]`: the chance each week is on promotion by this year's own events, when last year's tail holds its first `t` weeks; `after[t]`: the
    chance of each tail into the next year."""

    def __init__(self, banner: str, year: int, places: int, spells: tuple, tails=(0,)):
        weeks = cal.year_weeks(year)
        n_weeks = len(weeks)
        circle = banner not in cal.AD_CYCLE and banner != "WF"
        if circle:
            opens = range(n_weeks)
        elif banner == "WF":
            month = [(w + timedelta(days=6)).month for w in weeks]
            opens = [i for i, m in enumerate(month) if i == 0 or m != month[i - 1]]
        else:
            opens = range(0, n_weeks, cal.AD_CYCLE[banner])
        kinds = [(w, 0) for w in range(*(lambda a, b: (a, b + 1))(*cal.WEEKS["rollback" if banner == "Walmart" else "TPR"]))]
        kinds += [] if banner == "Walmart" else [(1, 1)]
        moves = {f: [(w, k) for w, k in kinds if any(since <= weeks[f] and weeks[f] + timedelta(weeks=w, days=-1) <= last for since, last in spells)]
                 for f in opens}
        deal = hands(banner, places)
        top = max(n for n, _ in deal)
        features = max(j for _, j in deal)
        longest = min(cal.PROMOTED_WEEKS.get(banner, (0, n_weeks))[1], top * max(w for w, _ in kinds))
        firsts = list(opens)
        shape = (len(firsts), top + 1, features + 1, longest + 1)
        horizon = n_weeks + max(w for w, _ in kinds)
        ends = [min(n_weeks + f, horizon) if circle else n_weeks for f in firsts]      # the year's last event stops where its first one opens, a year on
        low = cal.PROMOTED_WEEKS.get(banner, (0, n_weeks))[0]
        weight = np.zeros(shape[1:])
        for n, j in deal:
            for total in range(low, longest + 1):
                spare = n_weeks - total
                layout = (spare + n) / math.comb(spare + n, n) / n_weeks if circle else 1 / math.comb(len(firsts), n)
                weight[n, j, total] = layout / math.comb(n, j) / feasible(banner, n, j)

        def step(a, w, k):                                # one more event of `w` weeks
            out = np.zeros(shape)
            out[:, 1:, k:, w:] = a[:, :-1, :features + 1 - k, :longest + 1 - w]
            return out

        def back(a, w, k):
            out = np.zeros(shape)
            out[:, :-1, :features + 1 - k, :longest + 1 - w] = a[:, 1:, k:, w:]
            return out
        ahead = [np.zeros(shape) for _ in range(horizon + 1)]
        start = np.zeros(shape)
        for q, f in enumerate(firsts):
            start[q, 0, 0, 0] = 1
        for at in range(horizon):
            here = ahead[at].copy()
            opening = np.zeros(shape)
            if at in moves:
                opening[firsts.index(at)] = start[firsts.index(at)]
            ahead[at + 1] += here
            for w, k in moves.get(at, ()):
                ahead[at + w] += step(here * (np.array(firsts) < at)[:, None, None, None] + opening, w, k)
        done = np.stack([ahead[e][q] for q, e in enumerate(ends)])
        self.cover, self.after, self.accepted = {}, {}, {}
        for t in tails:
            ok = (np.array(firsts) >= t)[:, None, None, None]
            taken = (done * weight * ok).sum(axis=(0, 3))                             # by (events, features): the hand is dealt before the layout is tried
            final = np.zeros(shape[1:])
            for (n, j), chance in deal.items():
                if not taken[n, j]:
                    raise RuntimeError(f"{banner} {year}: no layout of {n} events, {j} features fits {spells}")
                final[n, j] = weight[n, j] * chance / taken[n, j]
            self.accepted[t] = sum(chance * taken[key] for key, chance in deal.items())
            behind = [np.zeros(shape) for _ in range(horizon + 1)]
            cover, after = np.zeros(n_weeks), np.zeros(horizon - n_weeks + 1)
            for at in range(horizon, -1, -1):
                b = behind[at]
                for q, e in enumerate(ends):
                    if e == at:
                        b[q] += final * (firsts[q] >= t)
                if at < horizon:
                    b += behind[at + 1]
                for w, k in moves.get(at, ()):
                    later = back(behind[at + w], w, k)
                    live = ahead[at] * (np.array(firsts) < at)[:, None, None, None]
                    live[firsts.index(at)] = start[firsts.index(at)]
                    p = float((live * later).sum())
                    cover[at:min(at + w, n_weeks)] += p
                    after[max(0, at + w - n_weeks)] += p if at + w > n_weeks else 0.0
                    b += later * (np.array(firsts) < at)[:, None, None, None]
            after[0] = 1 - after[1:].sum()
            self.cover[t], self.after[t] = cover, after


@lru_cache(maxsize=None)
def year_of(banner: str, year: int, places: int, spells: tuple) -> Year:
    return Year(banner, year, places, spells, range(max(w for w, _ in [cal.WEEKS["rollback" if banner == "Walmart" else "TPR"][::-1]])) if banner in
                ("Walmart", "Sprouts", "Regional") else (0,))


@lru_cache(maxsize=None)
def place_share(banner: str, timeline: tuple, counts: tuple) -> dict[int, np.ndarray]:
    """{year: the chance each week that a place with this `timeline`, ((first day, first day off or None), ..), is on promotion}."""
    out, tail = {}, np.array([1.0])
    for t, y in enumerate(YEARS):
        if not counts[t]:
            continue
        opens, closes = date(y, 1, 1), date(y, 12, 31)
        held = tuple((max(a, OPENS.get(banner, a)), date.max if z is None else z - timedelta(days=1)) for a, z in timeline)
        held = tuple((a, z) for a, z in held if a <= closes and z >= opens)
        if not held:
            tail = np.array([1.0])
            continue
        one = year_of(banner, y, counts[t], held)
        out[y] = sum(p * (one.cover[k] + np.array([w < k for w in range(len(one.cover[k]))])) for k, p in enumerate(tail) if p)
        tail = sum(p * one.after[k] for k, p in enumerate(tail) if p)
    return out


# ---------------------------------------------------------------- the chains' lists, in expectation
def order_of(banner: str) -> list[dict[str, float]]:
    """For each place in the chain's drawn order, {size: chance}: A7.35's weights, exactly for independent archetypes (each size's exponential clock)."""
    counts = Counter(B.largest_remainder(B.constant("group11_compliance", "A209"), len(c.ALL_SKUS)))
    trial = B.trial()
    name = {i: c.ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    fixed = {name[i]: kind for i, kind in trial["decliners"]}
    for s in sorted(c.PRUNED_SIZES - set(fixed)):
        fixed[s] = "question"
    left = Counter({c._ARCHETYPE_NAME[k]: v for k, v in counts.items()})
    left -= Counter(c._ARCHETYPE_NAME[k] for k in fixed.values())
    launch_account = banner in B.constant("group10_floors", "LAUNCH_ACCOUNTS")
    pool = [p["sku"] for p in c.ALL_SKUS if p["sku"] not in c.LAUNCHED_2022 and not (launch_account and p["sku"] in c.PRUNED_SIZES)]
    mix = {s: {c.ARCHETYPE_DISTRIBUTION[c._ARCHETYPE_NAME[fixed[s]]]: 1.0} if s in fixed else
           {c.ARCHETYPE_DISTRIBUTION[k]: v / sum(left.values()) for k, v in left.items()} for s in pool}
    out = [defaultdict(float) for _ in pool]
    grid = np.linspace(0, 1, 4001)[1:-1]                  # u = e^{-t/3}: a weight w has survived with chance u^{3w}
    gone = {s: sum(p * (1 - grid ** (3 * w)) for w, p in m.items()) for s, m in mix.items()}
    pdf = {s: sum(p * 3 * w * grid ** (3 * w - 1) for w, p in m.items()) / len(grid) for s, m in mix.items()}
    kept = {}
    for s in pool:
        if (key := tuple(sorted(mix[s].items()))) not in kept:
            before = np.zeros((len(pool), len(grid)))
            before[0] = 1
            for other in pool:
                if other != s:
                    before[1:] = before[1:] * (1 - gone[other]) + before[:-1] * gone[other]
                    before[0] *= 1 - gone[other]
            kept[key] = (before * pdf[s]).sum(axis=1)
        for r, p in enumerate(kept[key]):
            out[r][s] += float(p)
    return [{s: p / sum(row.values()) for s, p in row.items()} for row in out]


def lists(banner: str) -> dict[tuple, float]:
    """{((what, first day, first day off or None), ..): expected number of the chain's places with that history}. `what` is a named size, "launch", or the
    order's place a mature size was drawn at. `chain_shelf`'s own steps, with the displaced size any of the mature alike."""
    counts = c.ASSORTMENT_COUNTS[banner]
    launches = {s: d for (b, s), d in shelf_plan.launch_listings(B).items() if b == banner}
    drops = {s: d for (b, s), d in shelf_plan.cohort_delists(B).items() if b == banner}
    named = sorted(s for s, at in c.LAUNCHED_2022.items() if banner in at)
    out = defaultdict(float)

    def go(q, places, nth, chance):
        if q == len(shelf_plan.QUARTERS):
            for p in places:
                out[tuple(p)] += chance
            return
        day, size = c.quarter_start(q), counts[q // 4]
        places = [list(p) for p in places]
        for p in places:
            what, since, off = p[-1]
            ends = [d for d in (launches.get(what, (None, None))[1], drops.get(what), c.DISCONTINUED.get(what)) if d]
            if off is None and ends and min(ends) <= day:
                p[-1] = (what, since, day)
        cases = [(places, chance)]
        live = lambda ps: sum(p[-1][2] is None for p in ps)  # noqa: E731

        def add(ps, what):
            free = next((p for p in ps if p[-1][2] is not None and p[-1][2] <= day), None)
            free.append((what, day, None)) if free else ps.append([(what, day, None)])
        for s in sorted(s for s, (first, _) in launches.items() if first == day):
            after = []
            for ps, ch in cases:
                if live(ps) < size:
                    add(ps, s)
                    after.append((ps, ch))
                    continue
                mature = [i for i, p in enumerate(ps) if p[-1][2] is None and isinstance(p[-1][0], int)]
                for i in mature:
                    new = [list(p) for p in ps]
                    new[i][-1] = (*new[i][-1][:2], day)
                    new[i].append((s, day, None))
                    after.append((new, ch / len(mature)))
            cases = after
        for ps, ch in cases:
            k = nth
            while live(ps) < size:
                if k < len(named):
                    add(ps, named[k])
                else:
                    add(ps, k - len(named))
                k += 1
            merged[q + 1][tuple(sorted((tuple(p) for p in ps), key=str)), k] += ch
    merged = defaultdict(lambda: defaultdict(float))
    merged[0][(), 0] = 1.0
    for q in range(len(shelf_plan.QUARTERS) + 1):
        for (places, nth), chance in merged[q].items():
            go(q, places, nth, chance)
    return dict(out)


def with_exits(banner: str, history: tuple, order: list[dict]) -> list[tuple[tuple, float]]:
    """A history split by whether a mature size drawn there leaves the catalogue inside its stay: the pruned sizes, at the chains that list them."""
    cases = [((), 1.0)]
    for what, since, off in history:
        after = []
        for done, ch in cases:
            left = ch
            if isinstance(what, int):
                sold = {s: p for s, p in order[what].items() if since < c.DISCONTINUED.get(s, date.max)}
                for gone in sorted({c.DISCONTINUED[s] for s in sold if s in c.DISCONTINUED}):
                    p = sum(p for s, p in sold.items() if c.DISCONTINUED.get(s) == gone) / sum(sold.values())
                    if off is None or gone < off:
                        after.append(((*done, ("pruned", since, gone), (what, gone, off)), ch * p))
                        left -= ch * p
            after.append(((*done, (what, since, off)), left))
        cases = after
    return cases


def doors(banner: str) -> dict[date, int]:
    """{week's last day: the chain's doors open by then}: A7.04's, a new one at A7.08's ramp (`seed_distribution_log`)."""
    entries, ramp = Counter(s["entry"] for s in seed_shared.store_plan(B) if s["banner"] == banner), B.constant("group10_floors", "A708_RAMP")
    opened = []
    for t, n in entries.items():
        span = 2 * (1 - ramp.get(banner, [1.0] * 3)[t]) * 364
        opened += [seed_shared.YEAR_STARTS[t] + timedelta(days=int(span * (j + 0.5) / n)) for j in range(n)]
    return {w: sum(d <= w for d in opened) for y in YEARS for w in saturdays(y)}


def saturdays(y: int) -> list[date]:
    return [w + timedelta(days=6) for w in cal.year_weeks(y)]


# ---------------------------------------------------------------- the readings
ANY_WEEK = ("Walmart", "Regional", "Sprouts")
SIZE = {p["sku"]: season.category(p) for p in c.ALL_SKUS if p["sku"] not in c.DISCONTINUED}
STEPS = ("doors opening", "+ the ad cycles", "+ the join of the years", "+ sizes coming and going")


def spread(what, order) -> dict[str, float]:
    """{category: chance} of the size in a stay; a launch and a size that leaves the catalogue are in no category, as in promo_months.py."""
    out = defaultdict(float)
    for s, p in ({what: 1.0} if isinstance(what, str) else {s: p for s, p in order[what].items() if s not in c.DISCONTINUED}).items():
        if s in SIZE:
            out[SIZE[s]] += p
    return out if isinstance(what, str) else {k: v / sum(out.values()) for k, v in out.items()}


def expected():
    """(on, shelf, share): on[step][category][account][week], shelf[category][account][week], and share[account][year], the places' own."""
    on = {s: {k: defaultdict(lambda: defaultdict(float)) for k in CATEGORIES} for s in STEPS}
    shelf = {k: defaultdict(lambda: defaultdict(float)) for k in CATEGORIES}
    share, held = {}, {}
    for bn in BANNERS:
        counts = tuple(n if y >= OPENS.get(bn, date(YEARS[0], 1, 1)).year else 0 for n, y in zip(c.ASSORTMENT_COUNTS[bn], YEARS))
        order, open_doors = order_of(bn), doors(bn)
        steady = place_share(bn, ((date(YEARS[0], 1, 1), None),), counts)
        middle = {y: year_of(bn, y, counts[YEARS.index(y)], ((date.min, date.max),)) for y in steady}
        level = {y: float(m.cover[0].sum() + sum(k * p for k, p in enumerate(m.after[0]))) / len(m.cover[0]) for y, m in middle.items()}
        total = {y: np.zeros(len(v)) for y, v in steady.items()}
        for history, places in lists(bn).items():
            for stays, chance in with_exits(bn, history, order):
                got = place_share(bn, tuple(x[1:] for x in stays), counts)
                for y, v in got.items():
                    total[y] += places * chance * v
                    for i, w in enumerate(saturdays(y)):
                        what = next((x[0] for x in stays if max(x[1], OPENS.get(bn, x[1])) <= w and (x[2] is None or w < x[2])), None)
                        if what is None or what == "pruned":
                            continue
                        for k, p in spread(what, order).items():
                            n = places * chance * p * open_doors[w]
                            shelf[k][bn][w] += n
                            on[STEPS[0]][k][bn][w] += n * level[y]
                            on[STEPS[1]][k][bn][w] += n * (level[y] if bn in ANY_WEEK else steady[y][i])
                            on[STEPS[2]][k][bn][w] += n * steady[y][i]
                            on[STEPS[3]][k][bn][w] += n * v[i]
        share[bn] = {y: v / counts[YEARS.index(y)] for y, v in total.items()}
        held[bn] = {y: (steady[y], level[y], middle[y]) for y in steady}
    return on, shelf, share, held


def index(on, shelf, years, accounts=BANNERS) -> dict[int, float]:
    """The month index of the promoted share, less one, %, as promo_months.py reads it."""
    rates = {w: sum(on[a].get(w, 0) for a in accounts) / sum(shelf[a].get(w, 0) for a in accounts) for y in years for w in saturdays(y)}
    return {m: 100 * (v - 1) for m, v in season.by_month(rates).items()}


def main() -> None:
    on, shelf, share, held = expected()
    print("NOTHING DRAWN. A PLACE HELD BY ONE SIZE: % of places on promotion by week of the year")
    print(f"{'':10}{'':26}" + "".join(f"{f'wk {i}':>7}" for i in range(1, 9)) + f"{'middle':>8}" + "".join(f"{f'wk {i}':>7}" for i in range(49, 53)))
    for bn in BANNERS:
        for name, y in (("no year behind it", min(held[bn])), ("a year behind it", YEARS[-1])):
            if bn not in ANY_WEEK and y != YEARS[-1]:
                continue
            v = 100 * held[bn][y][0]
            print(f"{bn:10}{name if bn in ANY_WEEK else 'by its cycle, any year':26}" + "".join(f"{x:7.1f}" for x in v[:8]) + f"{v[8:48].mean():8.1f}" + "".join(f"{x:7.1f}" for x in v[48:]))
    print("\nWITH SIZES COMING AND GOING, the same, every place (promo_year_edge.py's mean of 30 seeds has the three years together)")
    for bn in BANNERS:
        for y, v in share[bn].items():
            print(f"{bn:10}{y:<26}" + "".join(f"{100 * x:7.1f}" for x in v[:8]) + f"{100 * v[8:48].mean():8.1f}" + "".join(f"{100 * x:7.1f}" for x in v[48:]))
        n = c.ASSORTMENT_COUNTS[bn]
        v = sum(n[YEARS.index(y)] * x for y, x in share[bn].items()) / sum(n[YEARS.index(y)] for y in share[bn])
        print(f"{bn:10}{'all its years':26}" + "".join(f"{100 * x:7.1f}" for x in v[:8]) + f"{100 * v[8:48].mean():8.1f}" + "".join(f"{100 * x:7.1f}" for x in v[48:]))
    for title, years, m, run in (("JANUARY WITHOUT THE WINDOW'S FIRST YEAR", YEARS[1:], 1, "without the first year"), ("JANUARY, ALL THREE YEARS", YEARS, 1, "Jan"),
                                 ("MARCH, ALL THREE YEARS", YEARS, 3, "Mar")):
        print(f"\n{title}: the month's promoted share over its year's, less one, %. Causes added one at a time")
        print(f"{'':12}" + "".join(f"{s:>27}" for s in STEPS) + f"{'the run':>10}{'(se)':>7}{'run less this, in se':>22}")
        for k in CATEGORIES:
            got = [index(on[s][k], shelf[k], years)[m] for s in STEPS]
            r = RUN[run][k]
            se = abs(r) / ERRORS[run][k]
            print(f"{k:12}" + "".join(f"{x:27.2f}" for x in got) + f"{r:10.2f}{se:7.1f}{(r - got[-1]) / se:22.1f}")
    print("\nWHO CARRIES EACH CATEGORY, % of its store-weeks on these chains' shelves, 2024 and 2025; and each account's own January there, %")
    print(f"{'':12}" + "".join(f"{bn:>18}" for bn in BANNERS))
    for k in CATEGORIES:
        whole = {a: sum(shelf[k][a].get(w, 0) for y in YEARS[1:] for w in saturdays(y)) for a in BANNERS}
        print(f"{k:12}" + "".join(f"{100 * whole[a] / sum(whole.values()):9.1f}{index(on[STEPS[-1]][k], shelf[k], YEARS[1:], (a,))[1]:9.1f}" for a in BANNERS))
    print("\nTHE 48 MONTHS, all three years, %")
    print(f"{'':12}" + "".join(f"{season.calendar.month_abbr[m]:>7}" for m in season.MONTHS))
    for k in CATEGORIES:
        got = index(on[STEPS[-1]][k], shelf[k], YEARS)
        print(f"{k:12}" + "".join(f"{got[m]:7.1f}" for m in season.MONTHS))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
