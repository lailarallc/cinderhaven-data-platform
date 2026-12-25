"""What A7.32's no-sales share and A1.04's scan revenue come to on the shelves this catalogue has (ruling 20261220-2200, for
owner review). PYTEST_DONT_REWRITE

    python tests/shelf_expectation.py        # writes tests/fixtures/shelf_expectation.json; reads no database, builds no world

The trial decides which sizes are on a shelf, and how fast nine of them sell, so no closed form states either figure. From
2026-12-22 both rows carry the means this file works out (owner; the spec's fixtures/built_shelves.json is a copy of them);
until then they were derived with every size as likely as any other. The expected figure comes from the seeders' own shelf plan and paces on WORLDS run seeds, none of them a
close run's. A world is worked out, not drawn: the door and week terms and the dark days are taken over their distributions.

  - A chain's level is its A7.03 pace times its whole built grid, never-stocked pairs included, over what its stocked, lit
    shelves would sell. The row leaves that out.
  - A shelf's dark days count from its own first day: the seeder plants nothing on it before. A shelf stocked before the
    window opens with its outages already under way (ruling 20261221-1055), which A7.32's signed centre leaves out.

Left out: the went-dark pairs (A7.15), about 650 of them and only in the window's last half year.

account_spread() is A11.21's own measure on the same worlds: how far apart the sizes on one chain's shelf sell, at the account
(owner, 2026-12-23; the row had printed the trial draw's 0.70).

gaps() holds each row's distance from its expected figure. A gap wider than the copy's rounding is owed: these worlds moved and
the rows did not."""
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
FIRST_SEED = 2400  # contract: not a registry value -- fresh seeds for the warm start (ruling 20261221-1055); a close run's are 0 to 29
AT_ONCE = 6  # contract: not a registry value -- worlds worked out side by side on this PC
VOID_PLANT = 0.05  # contract: not a registry value -- the ruling's fault: never-stocked voids at 5%, not A7.14's 6%
PLANTS = ("voids at 5%", "the 30 unpaced sizes drawn at A10.16's sigma", "no launches or exits")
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


COPY_ROOM = 1e-5  # contract: not a registry value -- the spec keeps the means to six decimals


def owed() -> tuple[str, ...]:
    """What U10 still owes: a row that no longer carries these worlds' mean. A unit that is DONE may owe nothing."""
    rows, want = signed(), centres()
    return tuple(f"U10: {row}, {k.split('[')[1][:2]}: {words}; the owner restates and signs it" for k, words in gaps().items()
                 if abs(rows[k] - want[k][0]) > COPY_ROOM for row in ["A7.32" if k.startswith(NO_SALES) else "A1.04"])


def __getattr__(name: str):
    if name == "OWED":                          # tests/acceptance/test_expected_red.py reads every suite's list by name
        return owed()
    raise AttributeError(name)


# ---------------------------------------------------------------- darkness, by the week a shelf opens
def darkness() -> list[tuple[list, list]]:
    """By a shelf's first week: ([P(d dark days) by quarter, None before it opens], [share of each week's days lit]). One more
    at the end, for a shelf stocked before the window: some of its outages are under way as it opens (ruling 20261221-1055)."""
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
    running = door_math.carried_in_running(days)
    lit = [0.0] * len(week_year)
    for d in range(days):
        lit[d // 7] += math.exp(-running[d] - sum(starts[s] * lasts[d - s] for s in range(d + 1))) / 7
    return out + [([d for _t, _w, d in door_math._a732_dark_days()], lit)]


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
    elif fault == PLANTS[2]:
        shelf_plan.launch_listings = shelf_plan.cohort_delists = lambda b=None: {}
        shelf_plan.DISCONTINUED = seed_shared.DISCONTINUED = seed_config.DISCONTINUED = {}
        shelf_plan.taking_doors = lambda t, b=None: 0
    elif fault and not fault.startswith("wait "):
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
    opened = lambda sku, first: -1 if first <= c.WINDOW_START and sku not in launched else bisect_left(weeks, first)  # noqa: E731
    # SIZING ONLY (ruling 20261225-1700, condition 1): a co-packed launch that opens inside its co-packer's hold sells nothing for some weeks
    import seed_costing
    held = seed_costing.slip_windows(b, {p["sku"]: p for p in c.ALL_PRODUCTS})
    waits = {p["sku"]: int(fault.split()[1]) for p in c.LAUNCH_SKUS if fault.startswith("wait ") and p["sku"] in held
             and held[p["sku"]][0] <= p["available_from"] <= held[p["sku"]][1]}
    print("waits", waits, file=sys.stderr)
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
        i += waits.get(sku, 0)
        if i >= j:
            rates[bn, sku, first, gone] = np.zeros(n)
            continue
        v = np.zeros(n)
        v[i:j] = cat[sku] * factor[sku, bn]
        if first > c.WINDOW_START or sku in launched:
            v[i:j] *= ramp[:j - i]
        v *= season[sku] * np.array([scan.story_trend(sku, retailer.get(bn), k / n) for k in range(n)])
        rates[bn, sku, first, gone] = v
        lit = v * np.array(dark[opened(sku, first)][1])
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
        with np.errstate(divide="ignore"):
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
                dist = np.array(dark[opened(sku, first)][0][q])
                left = 1 - np.arange(len(dist)) / (len(dist) - 1)
                none[t] += count * (weight * (np.exp(quiet[:, None] * left[None, :]) * dist).sum(1)).sum()
    share = np.array([F("A728_DISTRIBUTOR_REPORTING") if bn == "independents" else 1.0 for bn in chains])
    out = {f"{NO_SALES}[y{t + 1}]": none[t] / total[t] for t in range(3)}
    out |= {f"{REVENUE}[y{t + 1}]": (level[t] * dollars[t] * share).sum() / (calendar == t).sum() * 52 / 1e6 for t in range(3)}  # mirror-exempt: WEEKS
    return {k: round(float(v), 6) for k, v in out.items()}


# ---------------------------------------------------------------- the spread at the account
REVIEWERS = ("Walmart", "Kroger", "WF", "Sprouts")   # A11.21's four formal-review accounts


def spread_sums() -> list[list[float]]:
    """This process's world: for each year's last quarter, the door-weighted (weight, sum, sum of squares) of log velocity
    about its own chain's mean. A11.21's estimator, on the sizes the shelf plan has on each chain's list."""
    import realism_bundle
    import seed_config as c
    import shelf_plan
    doors, speed, out = realism_bundle.load().constant("group10_floors", "RETAIL_DOORS"), shelf_plan.velocity()[-1], []
    for t in range(3):
        q, w, x1, x2 = 4 * t + 3, 0.0, 0.0, 0.0
        day = c.quarter_start(q)
        for chain in REVIEWERS:
            sold = [speed(s, q, chain) for s, on, off, _w in shelf_plan.chain_shelf(chain) if on <= day and (off is None or off > day)]
            for v in sold:
                x, k = math.log(v * len(sold) / sum(sold)), doors[chain][t]
                w, x1, x2 = w + k, x1 + k * x, x2 + k * x * x
        out.append([w, x1, x2])
    return out


def account_spread(worlds: dict | None = None) -> list[float]:
    """The pooled log-sd by year."""
    out = []
    for t in range(3):
        w, x1, x2 = (sum(r[t][i] for r in (worlds or load()["spread"]).values()) for i in range(3))
        out.append(math.sqrt(x2 / w - (x1 / w) ** 2))
    return out


def spread_readings(seeds) -> dict[str, list]:
    def one(seed):
        r = subprocess.run([sys.executable, __file__, "--spread-world"], capture_output=True, text=True,
                           env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
        if r.returncode:
            raise RuntimeError(f"seed {seed}: {r.stderr[-800:]}")
        return [[round(v, 6) for v in y] for y in json.loads(r.stdout.splitlines()[-1])]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return {str(s): v for s, v in zip(seeds, pool.map(one, seeds))}


# ---------------------------------------------------------------- the run
def _in_its_own_process(job) -> dict[str, float]:
    seed, fault, dark = job
    r = subprocess.run([sys.executable, __file__, "--world", str(seed), fault, dark], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    if r.returncode:
        raise RuntimeError(f"seed {seed} {fault}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def readings(seeds, fault: str = "") -> dict[str, dict[str, float]]:
    with tempfile.TemporaryDirectory() as folder:
        dark = Path(folder) / "dark.json"
        dark.write_text(json.dumps(darkness()), encoding="utf-8")
        with ThreadPoolExecutor(AT_ONCE) as pool:
            got = pool.map(_in_its_own_process, [(s, fault, str(dark)) for s in seeds])
            return {str(s): r for s, r in zip(seeds, got)}


def main() -> None:
    if sys.argv[1:2] == ["--world"]:
        seed, fault, dark = int(sys.argv[2]), sys.argv[3], json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
        print(json.dumps(world(seed, fault, dark)))
        return
    if sys.argv[1:2] == ["--spread-world"]:
        print(json.dumps(spread_sums()))
        return
    if sys.argv[1:2] == ["--spread"]:           # the spread alone, beside the committed worlds
        found = load() | {"spread": spread_readings(range(FIRST_SEED, FIRST_SEED + WORLDS))}
        PATH.write_text(json.dumps(found, indent=0) + "\n", encoding="utf-8", newline="\n")
        print("account spread by year:", " / ".join(f"{v:.6f}" for v in account_spread()))
        return
    if sys.argv[1:2] == ["--wait"]:
        found = {"worlds": readings(range(FIRST_SEED, FIRST_SEED + WORLDS), f"wait {int(sys.argv[2])}")}
        print("SIZED wait", sys.argv[2], "weeks:", {k: (round(v, 6), round(se, 6)) for k, (v, se) in centres(found).items()})
        return
    if sys.argv[1:]:                            # some seeds, printed and not kept
        for seed, r in readings([int(a) for a in sys.argv[1:]]).items():
            print(seed, " ".join(f"{v:.4f}" for v in r.values()))
        return
    found = {"worlds": readings(range(FIRST_SEED, FIRST_SEED + WORLDS))}
    found["plants"] = {f: readings(range(FIRST_SEED, FIRST_SEED + PLANT_WORLDS), f) for f in PLANTS}
    found["spread"] = spread_readings(range(FIRST_SEED, FIRST_SEED + WORLDS))
    PATH.write_text(json.dumps(found, indent=0) + "\n", encoding="utf-8", newline="\n")
    for k, words in gaps().items():
        print(f"{k}: {words}, se {centres()[k][1]:.5f}")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    if not {"--world", "--spread-world"} & set(sys.argv):  # one offline world: the fast tier's own test works one out
        pc_guard.require("a fixture over 200 worlds")
    main()
