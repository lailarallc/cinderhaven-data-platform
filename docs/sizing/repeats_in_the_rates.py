"""A6.17 as owner queues 20261223-2358 and 20261224-0150 read it: of the errors found and not fixed at source, 45% strike again within 90 days. Sized before
anything is planted, and nothing here is built.

    python docs/sizing/repeats_in_the_rates.py PATH_TO_SPEC_REPO           a few minutes; the spec's ledger gives the hold line, read only
    python docs/sizing/repeats_in_the_rates.py PATH_TO_SPEC_REPO --write   and writes tests/fixtures/repeat_expectation.json

Two kinds are planted: over-shipped lines and wrong price tiers. A small shop's over-shipped line counts as any other's, though a shop seldom takes a
size again inside 90 days: that holds the reading far under 45%, and it is shown, not cut out. A repeat is one of the errors the other rows give, so the first errors are drawn fewer.
It lands on one of the lines that partner takes of that size in the 90 days after the find, each as likely, by the ledger's last day; no such line, no
repeat. It is the same slip (a case too many stays a case too many), has the dollars of the line it lands on, and can be found and strike again.
One kind is read: a setup error strikes again when a later load is charged for it inside those 90 days, its file still wrong. Nothing is planted for it.

Made-up worlds on test_seed_ladder's made-up sales: no database, no built world, no error the platform draws. The expected figures are worked out, not drawn:
each line's chance, the chance its error is found on each later day (A6.10's lag), and where the repeat then lands. The paired worlds beside them take the
same first draws before and after. Hidden errors are A6.07's 30% flat, but a load that comes back is always found (seed_over_ship.found_on).
"""
from __future__ import annotations

import contextlib
import io
import json
import random
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import log
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repeats as r1  # noqa: E402  (it puts tests/ and generation/ on the path)
import data_defect_count as ddc  # noqa: E402
import numpy as np  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_item_setup as setup  # noqa: E402
import seed_over_ship as over  # noqa: E402
import seed_plant_stockouts  # noqa: E402
import seed_small_accounts  # noqa: E402
from a622_feasibility import YEARS, checked, placed  # noqa: E402
from assessment_close import HOLD  # noqa: E402
from over_ship_return import RETURN_CWT  # noqa: E402
from seed_ladder import MILLION, SHARE_ACCOUNT  # noqa: E402

SIGNED = date(2024, 11, 28)                      # the registry's first supplier hold (U10)
WORLDS, FRESH, SETUP_WORLDS, SETUP_FROM = 1000, 20_000, 2000, 2 * 10**6      # this script's own draws, and made-up run seeds no world uses
HOLDS = 30                                       # paired worlds whose own change is put through the spec's ledger
OVER, TIER = "over-shipped line", "wrong tier"
FIXTURE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "repeat_expectation.json"
DAYS = (inj.LEDGER_END - date(YEARS[0], 1, 1)).days + 1
RATE = c.DEFECT_RECURRENCE_RATE


class Place:
    """A line where one slip can fall: its kind and way, the group and year its rate is held in, and its chance, day, dollars, partner and size."""
    __slots__ = ("kind", "way", "group", "p", "day", "v", "lag", "who", "sku", "found")

    def __init__(self, *a):
        self.kind, self.way, self.group, self.p, self.day, self.v, self.lag, self.who, self.sku, self.found = a


def day_number(d: date) -> int:
    return (d - date(YEARS[0], 1, 1)).days


def places(b) -> list[Place]:
    """Every place, small shops' over-shipped lines included. An over-shipped line's dollars are its case at cost or its freight back, uncapped by the shelf."""
    big = placed()
    with contextlib.redirect_stdout(io.StringIO()):
        _, drafts, lives = seed_small_accounts.standing_pos(b)
    who, orders = {}, []
    for i, (account, o) in enumerate([(a, o) for a, _, o in big] + [("small", o) for _, _, o in lives]):
        who[i] = account if account != "small" else drafts[i - len(big)][2]
        orders.append((account, i, o))
    out = []
    for x in over.candidates(orders, b):
        if seed_plant_stockouts.out(x.sku, x.sold_on) or not 0 <= day_number(x.left) < DAYS:
            continue
        group = "small shops" if x.buyer == over.SHOP else "EDI" if x.edi else "keyed"
        for way, p in x.chance.items():
            back = way == over.OWN_PACK
            v = (over.pounds(x.sku, x.extra(way)) / over.CWT * RETURN_CWT[over._year(x.left)] if back
                 else x.extra(way) * over.unit_cost(x.sku, x.left, b))
            out.append(Place(OVER, way, group, p, day_number(x.left), v, "uom_keying", who[x.order], x.sku, day_number(over.found_on(x.left, x.door)) if back else None))
    out += [Place(TIER, "price", "partners", p, day_number(d), v, lag, a, sku, None) for k, p, d, v, lag, a, sku in r1.chances(b, checked()) if k == TIER]
    return sorted(out, key=lambda x: x.day)


def found_by(x: Place) -> np.ndarray:
    """The chance its error is found on each day of the ledger."""
    q = np.zeros(DAYS)
    if x.found is not None:
        if x.found < DAYS:
            q[x.found] = 1
        return q
    n = np.arange(DAYS - x.day)
    cdf = np.array([NormalDist().cdf(log((k + inj.HALF) / c.A610_LAG_DAYS[x.lag]) / inj.lag_spread()) for k in n])
    q[x.day:] = np.diff(cdf, prepend=0) * (1 - r1.HIDDEN)
    return q


class Expected:
    """What the registry's rates expect once first errors are thinned to `keep` {(kind, way, group, year): share}: solved so each cell's errors stay."""

    def __init__(self, at: list[Place]):
        self.at, self.cell = at, [(x.kind, x.way, x.group, YEARS[0] + sum(x.day >= day_number(date(y, 1, 1)) for y in YEARS[1:])) for x in at]
        alike = defaultdict(list)
        for i, x in enumerate(at):
            alike[x.kind, x.way, x.who, x.sku].append(i)
        self.cells, n = sorted(set(self.cell)), len(at)
        where = {cell: k for k, cell in enumerate(self.cells)}
        self.found, self.room, self.last = np.zeros(n), np.zeros(n), np.zeros(n)
        kept = {}                                # lags repeat: a day's curve is the same for one lag and one start
        total, self.after = np.zeros((len(self.cells), len(self.cells))), np.zeros((n, len(self.cells)))
        within = r1.WITHIN.days
        for rows in alike.values():
            day = np.array([at[i].day for i in rows])
            q = np.array([kept.setdefault((at[i].lag, at[i].day, at[i].found), found_by(at[i])) for i in rows])
            d = np.arange(DAYS)[:, None]
            lands = ((day > d) & (day <= d + within)).astype(float)
            open_ = lands.sum(1)
            lands /= np.maximum(open_, 1)[:, None]
            step = RATE * q @ lands                                   # row: the first error's line; column: where its repeat lands
            self.found[rows], self.room[rows] = q.sum(1), q @ (open_ > 0)
            self.last[rows] = (q * ((open_ == 0) & (np.arange(DAYS) + within >= DAYS))).sum(1)
            grow = np.linalg.inv(np.eye(len(rows)) - step)            # a repeat may repeat
            for j, i in enumerate(rows):                              # a first error at i makes grow[j] errors, itself included
                self.after[rows, where[self.cell[i]]] += at[i].p * grow[j]
        for i in range(n):
            total[where[self.cell[i]]] += self.after[i]
        p = np.array([x.p for x in at])
        want = np.array([p[[c == cell for c in self.cell]].sum() for cell in self.cells])
        self.keep = np.linalg.solve(total, want)
        self.before, self.errors = p, self.after @ self.keep
        self.firsts = p * self.keep[[where[x] for x in self.cell]]

    def of(self, weigh, pick, now: bool) -> float:
        e = self.before if now else self.errors
        return sum(e[i] * weigh(i, x) for i, x in enumerate(self.at) if pick(x))


def paired(x: Expected) -> list[tuple[list, list]]:
    """WORLDS made-up worlds, each before and after on the same first draws and the same finds: [(day, place, the day it was found or None)]."""
    at, alike, out = x.at, defaultdict(list), []
    for i, a in enumerate(at):
        alike[a.kind, a.way, a.who, a.sku].append(i)
    for seed in range(FRESH, FRESH + WORLDS):
        rng, own = np.random.default_rng(seed), random.Random(f"{seed}:repeats")
        u, hide, lag = rng.random((3, len(at)))

        def find(i, hide=hide, lag=lag):
            a = at[i]
            seen = a.found if a.found is not None else None if hide[i] < r1.HIDDEN else a.day + inj.lag_days(a.lag, lag[i])
            return seen if seen is not None and seen < DAYS else None
        now = [(at[i].day, i, find(i)) for i in np.flatnonzero(u < x.before)]
        hit = {int(i) for i in np.flatnonzero(u < x.firsts)}
        todo, then = sorted(hit), []
        while todo:
            i = todo.pop(0)
            seen = find(i)
            then.append((at[i].day, i, seen))
            a = at[i]
            may = [] if seen is None else [j for j in alike[a.kind, a.way, a.who, a.sku] if seen < at[j].day <= seen + r1.WITHIN.days and j not in hit]
            if may and own.random() < RATE:
                hit.add(j := own.choice(may))
                todo.append(j)
        out.append((now, then))
    return out


def followed(errors: list, at, key) -> dict:
    """{kind: [errors found that another of the same `key` follows within 90 days of the day they were found, errors found]}."""
    days, out = defaultdict(list), defaultdict(lambda: [0, 0])
    for d, i, _ in errors:
        days[key(at[i])].append(d)
    for _, i, seen in errors:
        if seen is not None:
            out[at[i].kind][0] += any(seen < d <= seen + r1.WITHIN.days for d in days[key(at[i])])
            out[at[i].kind][1] += 1
    return out


def charged_again() -> dict[str, float]:
    """Setup errors, read and not planted, over made-up worlds on seed 0's shelf log: an account's lines are spread evenly over the sizes it carries, and a line
    is charged at A6.22's chance until A6.01 says the file is right. Only a charged error is in the ledger. `dear`: the same if A6.07's hidden 30% are the
    cheapest, as its solve leans."""
    kept = c.RUN_SEED
    log_ = ddc.shelf_log()
    made, _, lines = ddc.lines_in_error(log_)
    a_day, gone = {}, defaultdict(lambda: date.min)
    for a, s, _, until in log_:
        gone[a, s] = max(gone[a, s], until)
    for y in YEARS:
        for a in {a for a, *_ in made}:
            on = len({s for x, s, since, until in log_ if x == a and since <= date(y, 7, 1) < until})
            a_day[a, y] = lines[SHARE_ACCOUNT[a], y] / on / 365 if on else 0.0
    rows, errors = [], 0                         # (charges, struck again, the file was right by the find)
    for seed in range(SETUP_FROM, SETUP_FROM + SETUP_WORLDS):
        c.RUN_SEED = seed
        rng = c.keyed_rng(0, "sizing")
        for e in inj.setup_errors(made):
            errors += 1
            day, end = max(e.live, c.WINDOW_START), min(e.corrected, gone[e.account, e.sku], inj.LEDGER_END + timedelta(days=1))
            charges, at = [], day
            while at < end:
                a_line = a_day[e.account, at.year] * setup.chance(e.account)
                if not a_line:
                    at = date(at.year + 1, 1, 1)
                    continue
                at += timedelta(days=int(rng.expovariate(a_line)) + 1)
                if at < end:
                    charges.append(at)
            seen = e.live + timedelta(days=inj.lag_days("item_setup", rng.random()))
            if charges and seen <= inj.LEDGER_END:
                rows.append((len(charges), any(seen < d <= seen + r1.WITHIN for d in charges), e.corrected <= seen, rng.random() < r1.HIDDEN))
    c.RUN_SEED = kept
    found = [r for r in rows if not r[3]]
    dear = sorted(rows, key=lambda r: -r[0])[:round(len(rows) * (1 - r1.HIDDEN))]
    share = lambda rs, k: statistics.fmean(r[k] for r in rs)  # noqa: E731
    return {"errors": errors / SETUP_WORLDS, "found": len(found) / SETUP_WORLDS, "share": share(found, 1), "dear": share(dear, 1), "right": share(found, 2),
            "still": statistics.fmean(r[1] for r in found if not r[2])}


#: read in a process of its own: here `group9_ledger` is the vendored copy, older than U10's signed rows
ASK = """
import json, sys
from datetime import date
sys.path.insert(0, sys.argv[2])
import promo_cash
G, F = promo_cash.setup()
print(json.dumps([str(F.holds(G.daily_ledger(call=promo_cash.Paid({date.fromisoformat(d): v for d, v in days.items()})))[0]) for days in json.load(sys.stdin)]))
"""


def first_holds(cases: list[dict]) -> list[str]:
    """The spec's first supplier hold with each {day: $ paid} on top."""
    r = subprocess.run([sys.executable, "-B", "-c", ASK, sys.argv[1], str(Path(__file__).parent)], check=True, capture_output=True, text=True,
                       input=json.dumps([{str(d): v / MILLION for d, v in days.items()} for days in cases]))
    return json.loads(r.stdout.splitlines()[-1])


def main() -> None:
    b = realism_bundle.load()
    gross = [v * MILLION for v in b.constant("group10_floors", "GROSS")]
    x = Expected(places(b))
    at, worlds = x.at, paired(x)
    root, avg = WORLDS ** 0.5, statistics.fmean

    def diff(pick, weigh) -> tuple[float, float]:
        """After less before in the paired worlds, and its standard error."""
        of = lambda errors: sum(weigh(at[i]) for _, i, _ in errors if pick(at[i]))  # noqa: E731
        v = [of(then) - of(now) for now, then in worlds]
        return avg(v), statistics.stdev(v) / root
    first, end = [day_number(date(y, 1, 1)) for y in YEARS], day_number(HOLD)
    year = lambda a, t: first[t] <= a.day < (first[t + 1] if t < 2 else DAYS)  # noqa: E731
    print("THE SHARE OF ITS CHANCE A FIRST ERROR KEEPS\n" + f"{'':<46}" + "".join(f"{y:>8}" for y in YEARS))
    for kind, way, group in dict.fromkeys(cell[:3] for cell in x.cells):
        print(f"  {kind + ', ' + way + ', ' + group:<44}" + "".join(f"{x.keep[x.cells.index((kind, way, group, y))]:>8.2f}" for y in YEARS))
    print(f"\nERRORS A YEAR, expected, before and after; and after less before in {WORLDS} paired worlds (standard error)")
    for kind in (OVER, TIER):
        for t, y in enumerate(YEARS):
            pick = lambda a, t=t, kind=kind: a.kind == kind and year(a, t)  # noqa: E731
            m, se = diff(pick, lambda a: 1)
            print(f"  {kind:<20}{y}   {x.of(lambda *_: 1, pick, True):>7.2f}  {x.of(lambda *_: 1, pick, False):>7.2f}   {m:+.2f} ({se:.2f})")
    print("\nDOLLARS, expected, before and after, and the paired difference (standard error)")
    for kind, name in ((TIER, "wrong tiers, inside A4.01"), (OVER, "over-shipped lines, goods and freight outside it")):
        for t, y in enumerate(YEARS):
            pick = lambda a, t=t, kind=kind: a.kind == kind and year(a, t)  # noqa: E731
            (m, se), (now, then) = diff(pick, lambda a: a.v), (x.of(lambda _, a: a.v, pick, n) for n in (True, False))
            print(f"  {name:<50}{y}   {now:>9,.0f}  {then:>9,.0f}  {then - now:+7,.0f}   {m:+,.0f} ({se:,.0f})"
                  + (f"   {100 * (then - now) / gross[t]:+.5f} points of gross" if kind == TIER else ""))
    pick = lambda a: a.day <= end  # noqa: E731
    (m, se), (now, then) = diff(pick, lambda a: a.v), (x.of(lambda _, a: a.v, pick, n) for n in (True, False))
    print(f"  {'both, by ' + str(HOLD):<54}   {now:>9,.0f}  {then:>9,.0f}  {then - now:+7,.0f}   {m:+,.0f} ({se:,.0f})")

    print("\nITS OWN HOLD LINE: what is paid with repeats less what is paid today, each on its error's day (a timing item: never set against a cost)")
    shift = defaultdict(float)
    for i, a in enumerate(at):
        shift[date(YEARS[0], 1, 1) + timedelta(days=a.day)] += (x.errors[i] - x.before[i]) * a.v
    tops = sorted(top(Counter({d: sum(s * at[i].v for s, e in ((-1, n), (1, a)) for dd, i, _ in e if dd == d) for d in {d for e in (n, a) for d, *_ in e}}))[0]
                  for n, a in worlds)
    out, when = top(shift)
    one = [Counter() for _ in range(HOLDS)]
    for days, (now, then) in zip(one, worlds):
        for sign, errors in ((-1, now), (1, then)):
            for d, i, _ in errors:
                days[date(YEARS[0], 1, 1) + timedelta(days=d)] += sign * at[i].v
    none, mean, *each = first_holds([{}, shift, *one])
    if none != str(SIGNED):
        raise SystemExit(f"the ledger read is not the registry's: first hold {none}, signed {SIGNED}")
    print(f"  expected: the most ever out ${out:,.0f}, on {when}")
    print(f"  one world, paired: the most ever out is under ${tops[WORLDS // 2]:,.0f} in half, under ${tops[WORLDS * 9 // 10]:,.0f} in nine of ten")
    print(f"  first hold: {none} with nothing changed, {mean} with the expected change")
    print(f"  one world's own change on its own days, {HOLDS} worlds: " + ", ".join(f"{d} in {n}" for d, n in sorted(Counter(each).items())))

    print("\nFOLLOWED WITHIN 90 DAYS OF BEING FOUND BY ANOTHER, % of the errors found, made-up worlds\n"
          + f"{'':<22}{'same partner':>22}{'and same size':>22}\n{'':<22}" + "".join(f"{w:>11}" for w in ("before", "after") * 2))
    same = defaultdict(lambda: [0, 0])
    for w in worlds:
        for name, errors in zip(("before", "after"), w):
            for grain, key in (("partner", lambda a: (a.kind, a.who)), ("size", lambda a: (a.kind, a.who, a.sku))):
                for k, (h, n) in followed(errors, at, key).items():
                    same[k, grain, name][0] += h
                    same[k, grain, name][1] += n
    for k in (OVER, TIER):
        print(f"  {k:<20}" + "".join(f"{100 * same[k, g, n][0] / same[k, g, n][1]:>11.0f}" for g in ("partner", "size") for n in ("before", "after")))

    print("\nWHAT THE RULER SHOULD READ, % of the errors found (expected)\n" + f"{'':<22}{'found':>8}{'share':>8}{'no line left':>14}{'cut by the end':>16}")
    reads = {}
    shop = lambda a: a.group == "small shops"  # noqa: E731
    for name, pick in (("over_ship", lambda a: a.kind == OVER), ("  at partners", lambda a: a.kind == OVER and not shop(a)), ("  at small shops", shop),
                       ("price_tier", lambda a: a.kind == TIER), ("both planted", lambda a: True)):
        mine = [i for i, a in enumerate(at) if pick(a)]
        found, room, last = (sum(x.errors[i] * v[i] for i in mine) for v in (x.found, x.room, x.last))
        reads[name.strip()] = {"found": round(found, 1), "share": round(RATE * room / found, 4)}
        print(f"  {name:<20}{found:>8.1f}{100 * RATE * room / found:>8.1f}{100 * (1 - room / found):>14.1f}{100 * last / found:>16.1f}")
    s = charged_again()
    reads["item_setup"] = {"found": round(s["found"], 1), "share": round(s["share"], 4)}
    print(f"  setup error, read   {s['found']:>8.1f}{100 * s['share']:>8.1f}   beside A6.17's 45%. If the hidden 30% are the cheapest: {100 * s['dear']:.1f}")
    print(f"    {100 * s['right']:.0f}% of them have their file right by the day they are found, so nothing can strike. Of the rest {100 * s['still']:.0f}% are charged again")
    print(f"    errors a world {s['errors']:.1f}: A6.01's 25% of the setups, untouched")
    if "--write" in sys.argv:
        FIXTURE.write_text(json.dumps(reads, indent=1) + "\n", encoding="utf-8", newline="\n")


def top(days: dict) -> tuple[float, date | None]:
    """The highest running total, and its day."""
    total, best = 0.0, (0.0, None)
    for d in sorted(days):
        total += days[d]
        best = max(best, (total, d), key=lambda x: x[0])
    return best


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
