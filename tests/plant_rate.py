"""The rate the plant's stockouts are drawn at, solved once against A5.11 (owner, 2026-12-22). PYTEST_DONT_REWRITE

    gh workflow run seed-runs.yml --ref <branch> -f tier=plant -f spec_commit=<sha>      (tests/ci_seeds.py plant)

A5.21 and A5.11 cannot both hold: a size out at the plant ships none of its lines, so a point of stockouts costs about a
point of fill. A5.11 is first-order and stands. This solves, for each window year, the rate a size-week is drawn out at so
that the mean internal fill over thirty calibration worlds is A5.11's (A511_INTERNAL, from the vendored bundle).

The worlds are run seeds 3000 to 3029, named in DECISIONS before any run and used by nothing else; any other seed is
refused. Of each world only what the plant's calendar reads is built: the doors, the scans and the online orders. Its
wholesale orders are placed in memory by the seeders' own functions. Every world's stockouts are redrawn REDRAWS times on
a stream of this module's own, never the world's, and each redraw goes through seed_plant_calendar.resolve itself, so a
week whose shelf cannot empty is refused and never made up.

The solve. A redraw gives each size-week one uniform number, the same at every rate tried, so a trial differs from the last
only in the size-weeks between the two rates, and the answer does not depend on luck between trials. From the target miss
as the first rate, each year's rate moves by what its mean miss is still off, until every year is within CLOSE_ENOUGH.
The three years move together, because a week kept or refused changes the next stretch. MAX_TRIALS trials without an answer
stop it. The answer is rounded to STEP and read once more at the rounded rates: that reading is what is reported.

The orders are placed over A5.11's own fill, so a solve on a bundle whose A5.11 has since moved is wrong. The caller names
the spec commit it means to solve on; another one vendored is refused, and the result carries both that commit and a hash
of the manifest. Nothing here reads truth: the database is read as cinderhaven_reader, which cannot.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import sys
from datetime import date
from pathlib import Path

_GEN = str(Path(__file__).resolve().parents[1] / "generation")
if _GEN not in sys.path:
    sys.path.append(_GEN)

CALIBRATION_SEEDS = range(3000, 3030)
REDRAW_SEED = 20261222      # this module's own stream, never seed_plant_stockouts.PLANT_STOCKOUT_SEED
REDRAWS = 50                # a world
YEARS = 3                   # the window's
LAST_DAY = date(2025, 12, 31)   # the last day an order may ask to ship on and count (tests/plant_terms.py's SQL_FILL)
STEP = 0.01                 # a rate is registered to a hundredth of a point
CLOSE_ENOUGH = 0.005        # points of fill, at which the search stops
REACHED = 0.02              # points of fill the rounded rates may be off
MAX_TRIALS = 10
REGISTERED = Path(__file__).parent / "fixtures" / "plant_rate_calibration.json"   # the record behind STOCKOUT_RATE
HIGHEST = 25.0              # points: a rate past this is a fault, not an answer
NUDGE = 0.25                # points every rate is raised by to read what a point of rate costs in fill


class CalibrationError(RuntimeError):
    """The solve stopped. Its message holds public figures only."""


# ── one world ───────────────────────────────────────────────────────

def refuse_seed(seed: int) -> None:
    if seed not in CALIBRATION_SEEDS:
        raise CalibrationError(f"seed {seed} is no calibration seed: {CALIBRATION_SEEDS[0]} to {CALIBRATION_SEEDS[-1]}")


def design(conn) -> dict:
    """What a redraw needs of the world `conn` holds: each size's sales by week, and the units its fill is read on."""
    import seed_config as sc
    import seed_costing
    import seed_plant_calendar as cal
    orders = cal.wholesale(conn)
    sales, scan_weeks, slug = cal.read(conn, orders)
    weeks = seed_costing.week_ends(scan_weeks, max(x["sold_on"] for v in sales.values() for x in v))
    made = {p["sku"]: p for p in sc.ALL_PRODUCTS}
    return {"weeks": [str(w) for w in weeks], "slug": list(slug),
            "sizes": {s: {"line": made[s]["product_line"], "least": sc.A529_MIN_RUN_UNITS[made[s]["mode"]],
                          "sales": [[str(day), wholesale, n] for (_w, wholesale), (day, n) in sorted(cal.weekly(v).items())]}
                      for s, v in sales.items()},
            "units": standing_units(o for channel in orders for o in channel)}


def standing_units(orders) -> list:
    """[size, week, PO's window year, units]: A5.11's denominator as tests/plant_terms.py reads it, every unit that stands
    on a line whose order asked to ship by LAST_DAY. The week is "" where the order leaves too late for the world to hold
    its shipment: a miss whatever the plant does."""
    import seed_plant_stockouts as plant
    from seed_config import WINDOW_END, WINDOW_START
    out: dict = {}
    for o in orders:
        if o.requested <= LAST_DAY:
            for ln in o.lines:
                if ln.current > 0:
                    k = ln.sku, str(plant.week_ending(o.day)) if o.ship <= WINDOW_END else "", o.day.year - WINDOW_START.year
                    out[k] = out.get(k, 0) + ln.current
    return [[*k, n] for k, n in sorted(out.items())]


class World:
    """A design ready to redraw. `known` keeps what each size gave for each set of weeks drawn, so a trial walks only the
    sizes whose set the new rates changed; it may be saved and handed to the next trial's process."""

    def __init__(self, d: dict, known: dict | None = None):
        import seed_plant_stockouts as plant
        self.weeks = [date.fromisoformat(w) for w in d["weeks"]]
        self.slug, self.known = d["slug"], {} if known is None else known
        self.sizes = {s: (x["line"], x["least"],
                          [dict(sold_on=date.fromisoformat(day), channel=plant.WHOLESALE[0] if wholesale else "dtc", units=n)
                           for day, wholesale, n in x["sales"]]) for s, x in sorted(d["sizes"].items())}
        self.units: dict = {}
        self.asked, self.unshipped = [0] * YEARS, [0] * YEARS
        for sku, week, year, n in d["units"]:
            self.asked[year] += n
            if week:
                self.units.setdefault((sku, week), []).append((year, n))
            else:
                self.unshipped[year] += n
        self.may = {s: [w for w in self.weeks if plant.can_be_out(s, w)] for s in self.sizes}
        self.first = self.weeks[0].year

    def outcome(self, sku: str, drawn: list) -> dict:
        """What one size gives with `drawn` weeks drawn out: the weeks kept, why each other was refused, the weeks its shelf
        ends empty and the size-weeks it is made in, by year (tests/plant_terms.py's A5.21, weeks inside the window)."""
        import seed_plant_calendar as cal
        k = sku + "|" + ",".join(str(w) for w in drawn)
        if k not in self.known:
            line, least, sales = self.sizes[sku]
            on = set(drawn)
            said = cal.resolve({sku: sales}, self.weeks, self.slug, {sku: line}, {sku: least},
                               drawn=lambda _s, w: w in on).get(sku, {})
            kept = {w for w, why in said.items() if why is None}
            _runs, on_hand = cal.shelf(sku, line, cal.weekly(sales), kept, self.weeks, self.slug, least)
            empty, made = [0] * YEARS, [0] * YEARS
            for w, n in on_hand.items():
                if w.year - self.first < YEARS:
                    made[w.year - self.first] += 1
                    empty[w.year - self.first] += not n
            self.known[k] = {"kept": sorted(str(w) for w in kept), "empty": empty, "made": made,
                             "refused": [[why, w.year - self.first] for w, why in said.items() if why is not None]}
        return self.known[k]

    def reading(self, rates: list[float], draw) -> dict:
        """One redraw at `rates` (points, by year): {"miss", "out", "drawn": points by year, "refused": {why: [by year]}}.
        `draw(size, week)` is the redraw's uniform number."""
        short = list(self.unshipped)
        empty, made, asked = ([0] * YEARS for _ in range(3))
        refused: dict = {}
        for sku in self.sizes:
            out = [w for w in self.may[sku] if 100 * draw(sku, w) < rates[min(w.year - self.first, YEARS - 1)]]
            got = self.outcome(sku, out)
            for w in out:
                if w.year - self.first < YEARS:
                    asked[w.year - self.first] += 1
            for w in got["kept"]:
                for year, n in self.units.get((sku, w), ()):
                    short[year] += n
            for why, year in got["refused"]:
                if year < YEARS:
                    refused.setdefault(why, [0] * YEARS)[year] += 1
            for y in range(YEARS):
                empty[y] += got["empty"][y]
                made[y] += got["made"][y]
        per = lambda a, b: [100 * x / n for x, n in zip(a, b)]  # noqa: E731
        return {"miss": per(short, self.asked), "out": per(empty, made), "drawn": per(asked, made), "refused": refused}


def uniform(seed: int, redraw: int):
    """The redraw's numbers: one a size and week, whatever rate is tried."""
    return lambda sku, week: random.Random(f"{REDRAW_SEED}:{seed}:{redraw}:{sku}:{week}").random()


def world_mean(world: World, rates: list[float], seed: int, redraws: int = REDRAWS) -> dict:
    """One world's reading, the mean over its redraws: the independent unit of the calibration."""
    import seed_plant_calendar as cal
    got = [world.reading(rates, uniform(seed, i)) for i in range(redraws)]
    mean = lambda f: [statistics.fmean(f(r)[y] for r in got) for y in range(YEARS)]  # noqa: E731
    return {**{k: mean(lambda r, k=k: r[k]) for k in ("miss", "out", "drawn")},
            "refused": {why: mean(lambda r, why=why: r["refused"].get(why, [0] * YEARS)) for why in cal.REFUSALS}}


# ── the solve ───────────────────────────────────────────────────────

def _means(worlds: list[dict], what: str) -> list[float]:
    return [statistics.fmean(w[what][y] for w in worlds) for y in range(YEARS)]


def solve(target_fill: list[float], read, say=lambda line: None) -> dict:
    """`read(rates)` gives every world's world_mean() at `rates`. Returns the registered rates, in points, and what they give."""
    want = [100 - f for f in target_fill]
    if len(want) != YEARS or not all(0 < w < HIGHEST for w in want):
        raise CalibrationError(f"the target fill is no fill by year: {target_fill}")
    rates = list(want)
    for trial in range(1, MAX_TRIALS + 1):
        off = [w - m for w, m in zip(want, _means(read(rates), "miss"))]
        say(f"trial {trial}: rates {[round(r, 4) for r in rates]}, fill off by {[round(o, 4) for o in off]}")
        if max(map(abs, off)) <= CLOSE_ENOUGH:
            break
        rates = [r + o for r, o in zip(rates, off)]
        if not all(0 < r < HIGHEST for r in rates):
            raise CalibrationError(f"a rate left 0 to {HIGHEST} points: {[round(r, 2) for r in rates]}")
    else:
        raise CalibrationError(f"no answer in {MAX_TRIALS} trials: still off by {[round(o, 4) for o in off]} points of fill")
    rates = [round(round(r / STEP) * STEP, 2) for r in rates]
    worlds = read(rates)
    miss = _means(worlds, "miss")
    if max(abs(w - m) for w, m in zip(want, miss)) > REACHED:
        raise CalibrationError(f"the rounded rates {rates} give a fill of {[round(100 - m, 4) for m in miss]}, "
                               f"not {[round(f, 4) for f in target_fill]}")
    more = _means(read([r + NUDGE for r in rates]), "miss")
    cost = [(b - a) / NUDGE for a, b in zip(miss, more)]
    if min(cost) <= 0:
        raise CalibrationError(f"a higher rate does not lower the fill: {[round(c, 3) for c in cost]} points a point")
    sd = [statistics.stdev(w["miss"][y] for w in worlds) for y in range(YEARS)]
    rnd = lambda xs, k=4: [round(x, k) for x in xs]  # noqa: E731
    return {"rate": rates, "se": rnd(s / math.sqrt(len(worlds)) / c for s, c in zip(sd, cost)),
            "target_fill": [float(f) for f in target_fill], "fill": rnd(100 - m for m in miss),
            "fill_per_point": rnd(-c for c in cost), "size_weeks_out": rnd(_means(worlds, "out")),
            "size_weeks_drawn": rnd(_means(worlds, "drawn")),
            "refused_a_world": {why: rnd((statistics.fmean(w["refused"][why][y] for w in worlds) for y in range(YEARS)), 2)
                                for why in worlds[0]["refused"]},
            "worlds": len(worlds), "redraws": REDRAWS, "trials": trial}


# ── what it was solved on, and what is registered ───────────────────

def bundle_id() -> dict:
    """The vendored bundle: its spec commit and a hash of its manifest, which holds every file's own. load() refuses a file
    that is not the manifest's."""
    import realism_bundle
    realism_bundle.load()
    m = json.loads((realism_bundle.VENDOR / realism_bundle.MANIFEST).read_text(encoding="utf-8"))
    return {"spec_commit": m["spec_commit"], "bundle": hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest()}


def target_fill() -> list[float]:
    import realism_bundle
    return [float(x) for x in realism_bundle.load().constant("group10_floors", "A511_INTERNAL")]


def refuse_start(spec_commit: str) -> dict:
    """The bundle's id, or a refusal: another spec commit vendored than the one meant, or a rate already registered."""
    import seed_plant_stockouts as plant
    if plant.STOCKOUT_RATE is not None:
        raise CalibrationError("a rate is registered: it is solved once and never adjusted (owner, 2026-12-22)")
    got = bundle_id()
    if not spec_commit or got["spec_commit"] != spec_commit:
        raise CalibrationError(f"stale bundle: spec {got['spec_commit']} is vendored, {spec_commit or 'none'} was asked for")
    return got


def digest(result: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in result.items() if k != "digest"}, sort_keys=True).encode()).hexdigest()


def registration(solved: dict, bundle: dict, commit: str) -> dict:
    """The printed result: STOCKOUT_RATE_FROM, kept whole in REGISTERED once the rate is registered."""
    out = {**solved, **bundle, "commit": commit, "seeds": [CALIBRATION_SEEDS[0], CALIBRATION_SEEDS[-1]]}
    return {**out, "digest": digest(out)}


def registration_problems(rate, source, target: list[float], close_seeds) -> list[str]:
    """What is wrong with the registered pair; [] when neither is set, or both are one calibration's own."""
    if rate is None and source is None:
        return []
    if rate is None or source is None:
        return ["the rate and its calibration are set together or not at all"]
    bad = []
    if source.get("digest") != digest(source):
        bad.append("the calibration was edited after it was printed")
    if [round(100 * r, 6) for r in rate] != source.get("rate"):
        bad.append("the rates are not the calibration's")
    if source.get("target_fill") != list(target):
        bad.append("A5.11's fill has moved since the calibration")
    lo, hi = source.get("seeds", [0, 0])
    if (lo, hi) != (CALIBRATION_SEEDS[0], CALIBRATION_SEEDS[-1]) or set(range(lo, hi + 1)) & set(close_seeds):
        bad.append("the calibration's seeds are not the ones named for it")
    if source.get("worlds") != len(CALIBRATION_SEEDS):
        bad.append("the calibration left out a world")
    return bad
