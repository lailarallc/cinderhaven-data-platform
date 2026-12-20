"""What A7.32's no-sales share and A1.04's scan revenue come to on the shelves this catalogue has (ruling 20261220-2200, for
owner review). PYTEST_DONT_REWRITE

    python tests/shelf_expectation.py        # writes tests/fixtures/shelf_expectation.json; reads no database, builds no world

Both rows are derived with every size as likely as any other. The trial now decides which sizes are on a shelf, and how fast
nine of them sell. So the expected figure comes from the seeders' own shelf plan and paces on WORLDS run seeds, none of them a
close run's. A world is worked out, not drawn: the door and week terms and the dark days are taken over their distributions.

  - A chain's level is its A7.03 pace times its whole built grid, never-stocked pairs included, over what its stocked, lit
    shelves would sell. The row leaves that out.
  - A shelf's dark days count from its own first day: the seeder plants nothing on it before.

Left out: the went-dark pairs (A7.15), about 650 of them and only in the window's last half year.

The signed rows do not move. GAPS holds each one's distance from its expected figure until the owner signs a restatement."""
from __future__ import annotations

import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
PATH = ROOT / "tests" / "fixtures" / "shelf_expectation.json"
WORLDS = 200  # contract: not a registry value -- the ruling asks for at least 200
PLANT_WORLDS = 60  # contract: not a registry value -- worlds behind each planted failure, the first of the same seeds
FIRST_SEED = 1000  # contract: not a registry value -- a random seed; a close run's are 0 to 29
AT_ONCE = 6  # contract: not a registry value -- worlds worked out side by side on this PC
VOID_PLANT = 0.05  # contract: not a registry value -- the ruling's fault: never-stocked voids at 5%, not A7.14's 6%
PLANTS = ("voids at 5%", "every size drawn at A10.16's sigma", "no launches or exits")
FACTOR = "account factor at A11.21's solve"   # ruling 20261220-2345's sizing: a reading, not a planted failure
NO_SALES, REVENUE = "no_sales_share_on_built_shelves", "scan_revenue_on_built_shelves"
SIGNED = {NO_SALES: "a732_no_sales_quarter_share", REVENUE: "a104_scan_revenue"}
KEYS = [f"{name}[y{t}]" for name in (NO_SALES, REVENUE) for t in (1, 2, 3)]


def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def centres(found: dict | None = None) -> dict[str, tuple[float, float]]:
    """{gate: (expected figure, its own standard error)}."""
    out = {}
    for k in KEYS:
        seen = [w[k] for w in (found or load())["worlds"].values()]
        out[k] = statistics.fmean(seen), statistics.stdev(seen) / math.sqrt(len(seen))
    return out


def signed() -> dict[str, float]:
    """{gate: the signed row's figure}."""
    import door_math
    import realism_bundle
    import scan_draws
    rows = scan_draws.centres(realism_bundle.load())
    rows |= {f"{SIGNED[NO_SALES]}[y{t + 1}]": c for t, c in enumerate(door_math.a732_centre())}
    return {k: rows[SIGNED[k.split("[")[0]] + "[" + k.split("[")[1]] for k in KEYS}


def gaps() -> dict[str, str]:
    """{gate: the signed figure, the expected one and the gap, in words}."""
    out, rows = {}, signed()
    for k, (want, _se) in centres().items():
        if k.startswith(NO_SALES):
            out[k] = f"signed {rows[k]:.2%}, expected {want:.2%}, gap {100 * (want - rows[k]):+.2f} points"
        else:
            out[k] = f"signed ${rows[k]:.2f}M, expected ${want:.2f}M, gap {want - rows[k]:+.2f}"
    return out


def owed() -> tuple[str, ...]:
    """What U10 still owes: both rows restated and signed by the owner. A unit that is DONE may owe nothing."""
    return tuple(f"U10: {row}, {k.split('[')[1][:2]}: {words}; the owner restates and signs it" for k, words in gaps().items()
                 for row in ["A7.32" if k.startswith(NO_SALES) else "A1.04"])


def __getattr__(name: str):
    if name == "OWED":                          # tests/acceptance/test_expected_red.py reads every suite's list by name
        return owed()
    raise AttributeError(name)


# ---------------------------------------------------------------- darkness, by the week a shelf opens
def darkness() -> list[tuple[list, list]]:
    """By a shelf's first week: ([P(d dark days) by quarter, None before it opens], [share of each week's days lit])."""
    import door_math
    import realism_bundle
    F = lambda n: realism_bundle.load().constant("group10_floors", n)  # noqa: E731
    episodes, median = F("void_episodes")(), F("A714_EPISODE_DAYS")[0]
    quarters, week_year = door_math._a732_quarters()
    nd, days = statistics.NormalDist(), 7 * len(week_year)
    lasts = [1.0] + [1 - nd.cdf((math.log(k + 0.5) - math.log(median)) / episodes[0]["sigma"]) for k in range(1, days)]
    starts = [episodes[week_year[d // 7]]["per_door_sku"] / 364 for d in range(days)]    # mirror-exempt: 52 weeks of days
    out = []
    for first in range(len(week_year)):
        dist = [None] * len(quarters)
        if 7 * first <= quarters[-1][1]:
            found = door_math._a732_dark_days(7 * first)
            dist[len(quarters) - len(found):] = [d for _t, _w, d in found]
        lit = [0.0] * len(week_year)
        for d in range(7 * first, days):
            lit[d // 7] += math.exp(-sum(starts[s] * lasts[d - s] for s in range(7 * first, d + 1))) / 7
        out.append((dist, lit))
    return out


# ---------------------------------------------------------------- one world
def _plant(fault: str) -> None:
    """Breaks the seeders' inputs for one planted failure, in this process alone."""
    import seed_config
    import seed_scan_data
    import seed_shared
    import seed_void_patterns
    import shelf_plan
    if fault == PLANTS[0]:
        seed_void_patterns.A714_VOID_RATE = VOID_PLANT
    elif fault == PLANTS[1]:
        seed_scan_data.solve_others = lambda sigma, *_: sigma
    elif fault == FACTOR:                       # A11.21's solved factor, read by name, never typed
        b = shelf_plan._bundle()
        solved = b.printed("group11_compliance", "A11.21", "the factor on the window and the spread it leaves, row")[0]

        class Solved:
            def __getattr__(self, name):
                return getattr(b, name)

            def constant(self, group, name):
                return solved if name == "SIGMA_ACCOUNT" else b.constant(group, name)
        shelf_plan._bundle = lambda: Solved()
    elif fault == PLANTS[2]:
        shelf_plan.launch_listings = shelf_plan.cohort_delists = lambda b=None: {}
        shelf_plan.DISCONTINUED = seed_shared.DISCONTINUED = seed_config.DISCONTINUED = {}
        shelf_plan.taking_doors = lambda t, b=None: 0
    elif fault:
        raise ValueError(f"no such planted failure: {fault}")


def world(seed: int, fault: str, dark: list) -> dict[str, float]:
    """{gate: the figure} for one run seed, in a process of its own (CINDERHAVEN_RUN_SEED is read at import)."""
    from bisect import bisect_left
    from collections import Counter
    from datetime import date

    import door_math
    import numpy as np
    import realism_bundle
    import seed_config as c
    import seed_scan_data as scan
    import seed_shared
    import seed_void_patterns as voids
    import shelf_plan
    from seed_season import week_index
    assert c.RUN_SEED == seed
    _plant(fault)
    b = realism_bundle.load()
    F = lambda n: b.constant("group10_floors", n)  # noqa: E731
    rows = {}
    seed_shared.copy_rows = lambda cur, table, cols, data: rows.__setitem__(table, data)
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    day = lambda x: x if x is None or isinstance(x, date) else date.fromisoformat(x)  # noqa: E731
    pairs = [(r[0], r[1], day(r[2]), day(r[3])) for r in rows["raw.distribution_log"]]
    never = voids.never_stocked(pairs, {s["store_id"]: (s["retailer_id"], s["region"], s["state"]) for s in stores})
    chain = {s["store_id"]: s["banner"] for s in stores}
    shelves = Counter()                         # {(chain, size, first day, day gone, never stocked): door-SKUs}
    for sku, store, first, gone in pairs:
        if chain[store] != "Costco":
            shelves[chain[store], sku, first, gone, (sku, store) in never] += 1

    weeks = scan.get_week_endings(c.WINDOW_START, c.WINDOW_END)
    n = len(weeks)
    calendar = np.array([w.year - c.WINDOW_START.year for w in weeks])
    year = np.minimum(2, calendar)              # the seeder's: the window's last week belongs to y3
    quarter = [[i for i, w in enumerate(weeks) if (w.year - c.WINDOW_START.year, (w.month - 1) // 3) == divmod(q, 4)]
               for q in range(12)]
    opens = [c.quarter_start(q) for q in range(13)]
    cat, factor, _speed = shelf_plan.velocity()
    real, pace, launched = scan.real_per_sauce_unit(b), F("banner_velocity")(), {p["sku"] for p in c.LAUNCH_SKUS}
    retailer = {bn: r for r, bn in c.RETAILER_BANNER.items()}
    ramp = np.array([min(1.0, scan.A708_RAMP_FLOOR + (1 - scan.A708_RAMP_FLOOR) * k / scan.A708_RAMP_WEEKS) for k in range(n)])
    season = {s: np.array([week_index(s, w) for w in weeks]) for s in {k[1] for k in shelves}}
    chains = sorted({k[0] for k in shelves})
    grid, sells, dollars = (np.zeros((3, len(chains))) for _ in range(3))
    rates = {}
    for (bn, sku, first, gone, empty), count in shelves.items():
        i, j = bisect_left(weeks, first), n if gone is None else bisect_left(weeks, gone)
        if i >= j:
            continue
        b_, on = chains.index(bn), (np.arange(n) >= i) & (np.arange(n) < j)
        for t in range(3):
            grid[t, b_] += count * (on & (year == t)).sum()
        if empty:
            continue
        v = np.zeros(n)
        v[i:j] = cat[sku] * factor[sku, bn]
        if first > c.WINDOW_START or sku in launched:
            v[i:j] *= ramp[:j - i]
        v *= season[sku] * np.array([scan.story_trend(sku, retailer.get(bn), k / n) for k in range(n)])
        rates[bn, sku, first, gone] = v
        lit = v * np.array(dark[i][1])
        for t in range(3):
            sells[t, b_] += count * lit[year == t].sum()
            book = lit[calendar == t].sum()
            if book:
                dollars[t, b_] += count * book * real[sku] * c.shelf_price(bn, sku, t)
    level = np.array([[pace[t].get(bn, 0.0) * grid[t, k] / sells[t, k] if sells[t, k] else 0.0 for k, bn in enumerate(chains)]
                      for t in range(3)])

    # E[no unit] given a rate: the week term inside a table by log rate, the door term and the dark days outside it
    z = np.linspace(-8, 8, 41)
    weight = np.exp(-z * z / 2) / np.exp(-z * z / 2).sum()
    s_door, s_week = F("SIGMA_DOOR"), F("SIGMA_WEEK")
    door, week = np.exp(-s_door ** 2 / 2 + s_door * z), np.exp(-s_week ** 2 / 2 + s_week * z)
    x = np.linspace(-14, 8, 900)
    table = np.log((weight * np.exp(-np.exp(x)[:, None] * week)).sum(1))

    def log_none(v):
        lv = np.log(v)
        return np.where(lv < x[0], -v, np.interp(lv, x, table))
    none, total = np.zeros(3), np.zeros(3)
    for (bn, sku, first, gone, empty), count in shelves.items():
        for q in range(12):
            if first <= opens[q] and (gone is None or gone >= opens[q + 1]):
                t = q // 4
                total[t] += count
                if empty:
                    none[t] += count
                    continue
                rate = level[t, chains.index(bn)] * real[sku] * rates[bn, sku, first, gone][quarter[q]]
                quiet = log_none(door[:, None] * rate[None, :]).sum(1)
                dist = np.array(dark[bisect_left(weeks, first)][0][q])
                left = 1 - np.arange(len(dist)) / (len(dist) - 1)
                none[t] += count * (weight * (np.exp(quiet[:, None] * left[None, :]) * dist).sum(1)).sum()
    share = np.array([F("A728_DISTRIBUTOR_REPORTING") if bn == "independents" else 1.0 for bn in chains])
    out = {f"{NO_SALES}[y{t + 1}]": none[t] / total[t] for t in range(3)}
    if os.environ.get("SHELF_EXTRAS"):          # the sizing's readings (ruling 20261220-2345, condition 1)
        out |= _extras(chains, level, rates, cat, factor, weeks, year)
    out |= {f"{REVENUE}[y{t + 1}]": (level[t] * dollars[t] * share).sum() / (calendar == t).sum() * 52 / 1e6 for t in range(3)}  # mirror-exempt: WEEKS
    return {k: v if isinstance(v, list) else round(float(v), 6) for k, v in out.items()}


def _extras(chains, level, rates, cat, factor, weeks, year) -> dict:
    """Within a chain's list at the account (pooled within-list sd of log speed, the five chains, each quarter's list), the
    launch listings expected over A7.13's bar in their first 90 days, and the mature sizes a launch pushed off a list."""
    from datetime import timedelta

    import realism_bundle
    import seed_config as c
    import shelf_plan
    import numpy as np
    speed, out = shelf_plan.velocity()[-1], {}
    for t in range(3):
        dev = df = 0.0
        for bn in ("Walmart", "Kroger", "WF", "Sprouts", "Regional"):
            shelf = shelf_plan.chain_shelf(bn)
            for q in range(4 * t, 4 * t + 4):
                day = c.quarter_start(q)
                v = [math.log(speed(s, q, bn)) for s, first, gone, _w in shelf if first <= day and (gone is None or gone > day)]
                if len(v) > 2:
                    m = statistics.fmean(v)
                    dev, df = dev + sum((x - m) ** 2 for x in v), df + len(v) - 1
        out[f"within_list_spread[y{t + 1}]"] = math.sqrt(dev / df)
    bars = realism_bundle.load().constant("group10_floors", "A713_BARS")
    above = 0
    for (bn, sku), (first, _gone) in shelf_plan.launch_listings().items():
        span = [i for i, w in enumerate(weeks) if first <= w < first + timedelta(days=90)]  # mirror-exempt: A7.13's 90 days
        got = [(v[span].mean(), level[year[span[0]], chains.index(bn)]) for (b_, s, f, _g), v in rates.items()
               if b_ == bn and s == sku and f == first]
        above += bool(got) and statistics.fmean(m * lv for m, lv in got) >= bars[bn]
    out["launch_listings_over_a713_bar"] = above
    pushed = []
    for (bn, sku), (first, _gone) in shelf_plan.launch_listings().items():
        pushed += [f"{bn}:{s}" for s, f, gone, _w in shelf_plan.chain_shelf(bn)
                   if gone == first and s != sku and s not in c.LAUNCHED_2022 and gone < c.DISCONTINUED.get(s, date_max())]
    out["pushed_off"] = sorted(set(pushed))
    return out


def displaced(seed: int, fault: str) -> dict:
    """{chain: mature sizes a launch pushed off}, the independents counted door by door (ruling 20261221-0030, condition 2):
    a size that leaves on the day a launch arrives at that chain or door, still in the catalogue and not a launch itself.
    The trial's own exits are left out. Also the identities, so two sigmas can be compared."""
    import seed_config as c
    import seed_shared
    import shelf_plan
    assert c.RUN_SEED == seed
    _plant(fault)
    launch = {p["sku"] for p in c.LAUNCH_SKUS} | set(c.LAUNCHED_2022)
    seen = {}
    real_doors = shelf_plan.door_shelves
    shelf_plan.door_shelves = lambda doors: seen.setdefault("doors", real_doors(doors))
    seed_shared.copy_rows = lambda *a: None
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    gone_ok = lambda s, day: s not in launch and day < c.DISCONTINUED.get(s, date_max())  # noqa: E731
    out = {}
    for (bn, sku), (first, _g) in shelf_plan.launch_listings().items():
        out.setdefault(bn, []).extend(f"{bn}:{s}@{first}" for s, _f, gone, _w in shelf_plan.chain_shelf(bn)
                                      if gone == first and gone_ok(s, first))
    rows = seen["doors"]
    arrive = {(store, first) for _s, store, first, _g, why in rows if why == "launch"}
    out["independents"] = [f"{store}:{s}@{gone}" for s, store, _f, gone, _w in rows
                           if gone is not None and (store, gone) in arrive and gone_ok(s, gone)]
    return out


def date_max():
    from datetime import date
    return date.max


# ---------------------------------------------------------------- the run
def _in_its_own_process(job) -> dict[str, float]:
    seed, fault, dark = job
    r = subprocess.run([sys.executable, __file__, "--world", str(seed), fault, dark], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    if r.returncode:
        raise RuntimeError(f"seed {seed} {fault}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def readings(seeds, fault: str = "") -> dict[str, dict[str, float]]:
    """{seed: its figures}. With SHELF_EXTRAS set, the sizing's readings too."""
    with tempfile.TemporaryDirectory() as folder:
        dark = Path(folder) / "dark.json"
        dark.write_text(json.dumps(darkness()), encoding="utf-8")
        with ThreadPoolExecutor(AT_ONCE) as pool:
            got = pool.map(_in_its_own_process, [(s, fault, str(dark)) for s in seeds])
            return {str(s): r for s, r in zip(seeds, got)}


def main() -> None:
    if sys.argv[1:2] == ["--displaced"]:        # one seed's displacements, at the planted factor and at FACTOR
        print(json.dumps({f or "planted": displaced(int(sys.argv[2]), f) for f in ("",)} if sys.argv[3:] == ["planted"]
                         else {FACTOR: displaced(int(sys.argv[2]), FACTOR)}))
        return
    if sys.argv[1:2] == ["--world"]:
        seed, fault, dark = int(sys.argv[2]), sys.argv[3], json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
        print(json.dumps(world(seed, fault, dark)))
        return
    if sys.argv[1:2] == ["--size"]:             # ruling 20261220-2345's sizing: kept in output/, never in the fixture
        os.environ["SHELF_EXTRAS"] = "1"
        seeds = range(FIRST_SEED, FIRST_SEED + (int(sys.argv[2]) if sys.argv[2:] else WORLDS))
        got = {"planted": readings(seeds), FACTOR: readings(seeds, FACTOR)}
        (ROOT / "output").mkdir(exist_ok=True)
        (ROOT / "output" / "account_factor_sizing.json").write_text(json.dumps(got, indent=0), encoding="utf-8")
        for k in got["planted"][str(seeds[0])]:
            if k != "pushed_off":
                a, f = (statistics.fmean(w[k] for w in got[x].values()) for x in ("planted", FACTOR))
                print(f"{k:40s} {a:10.4f} {f:10.4f} {f - a:+.4f}")
        moved = [len(set(got["planted"][s]["pushed_off"]) ^ set(got[FACTOR][s]["pushed_off"])) for s in got["planted"]]
        print(f"sizes pushed off a list that differ between the two: mean {statistics.fmean(moved):.2f}, worlds with any "
              f"{sum(m > 0 for m in moved)} of {len(moved)}")
        return
    if sys.argv[1:]:                            # some seeds, printed and not kept
        for seed, r in readings([int(a) for a in sys.argv[1:]]).items():
            print(seed, " ".join(f"{v:.4f}" for v in r.values()))
        return
    found = {"worlds": readings(range(FIRST_SEED, FIRST_SEED + WORLDS))}
    found["plants"] = {f: readings(range(FIRST_SEED, FIRST_SEED + PLANT_WORLDS), f) for f in PLANTS}
    PATH.write_text(json.dumps(found, indent=0) + "\n", encoding="utf-8", newline="\n")
    for k, words in gaps().items():
        print(f"{k}: {words}, se {centres()[k][1]:.5f}")


if __name__ == "__main__":
    main()
