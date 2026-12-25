"""A7.19's month index across worlds, offline (ruling 20261221-0400, for owner review). PYTEST_DONT_REWRITE

    python tests/season_expectation.py            # the fixture: 200 worlds on fresh seeds, then the planted failures
    python tests/season_expectation.py --keep-worlds   # the same, on the fixture's own 200 worlds: the centres stay
    python tests/season_expectation.py --confirm  # the one confirmation run of the registered red gates (DECISIONS)
    python tests/season_expectation.py --went-dark     # what A7.15's went-dark pairs move, printed, not kept
    python tests/season_expectation.py 8          # one world's readings and its thin-category width, printed, not kept

The seasonality check judges each category's three-year month index over A7.19's (tests/season.py). At one seed it is
judged at max(3%, 4 se). Across seeds it is 48 mean gates, one a category and month, centred here: not on the bare
index, because A7.14's outages tilt every category (the episode rate steps each 1 January and takes months to fill in),
which puts January about half a percent over A7.19's in every world (rulings 20261221-0400, -0530 and -1055).

Each world is `seed_scan_data.main()` replayed offline on the seeders' own plan: a stand-in connection serves the stores
and the distribution log and catches the scan rows, so voids, went-dark pairs and outages are all the generator's. No
database, no built world. The outage episodes stay in the child process; only the 48 ratios and the widths leave it.

The planted failures go in through the generator's season (`seed_scan_data.week_index`), each judged as the close run
judges a mean gate, at a family wider than the run's: each must fail. Honest worlds on other seeds, judged at a family
narrower than the run's, must pass. A centre with no outage tilt (the bare A7.19) must fail January on honest worlds.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
PATH = ROOT / "tests" / "fixtures" / "season_expectation.json"
WORLDS = 200  # contract: not a registry value -- ruling 20261221-0400, condition 4: at least 200
FIRST_SEED = 2200  # contract: not a registry value -- fresh seeds for the warm start (ruling 20261221-1055); a close run's are 0 to 29
HONEST = range(1660, 1690)  # contract: not a registry value -- 30 more fresh seeds, a close run's size, for the plants' run
AT_ONCE = 3  # contract: not a registry value -- worlds replayed side by side on this PC (each holds a world's rows)
K_PLANT = 120  # contract: not a registry value -- a family wider than the close run's: a plant must fail even there
REGISTERED = ()  # what is red on HONEST; its one confirmation is registered in DECISIONS first
CONFIRM = range(1690, 1720)  # contract: not a registry value -- the standing rule's ledger, registered before they are drawn
K_HONEST = 48  # contract: not a registry value -- narrower than the run's (the 48 alone): an honest run must pass even there
PLANTS = ("sauces Mar lifted 2%", "gifting without its lift", "the retired December", "no outage tilt in the centre")
THIN = "gifting Feb lifted 10%"  # one seed's check on the thinnest layout found (seed 8: gifting at the independents alone)
NO_DARK = "no went-dark pairs"  # a sizing, not a planted failure: every other draw stands
THIN_SEED = 8  # contract: not a registry value -- ruling 20261221-0400, condition 2
GATE = "a719_month_index"


def _replay(fault: str = "", truth=lambda *a, **k: None) -> dict:
    """One world's readings at CINDERHAVEN_RUN_SEED, in this process. `truth` takes what the seeder writes to truth."""
    from datetime import date as _date

    import realism_bundle
    import season
    import seed_config as c
    import seed_scan_data as g
    import seed_season
    import seed_shared
    rows = {}
    seed_shared.copy_rows = lambda cur, table, cols, data: rows.__setitem__(table, data)
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    day = lambda x: x if x is None or isinstance(x, _date) else _date.fromisoformat(x)  # noqa: E731
    srows = [(s["store_id"], s["retailer_id"], float(f"{s['acv']:.2f}"), s["region"], s["state"], s.get("distributor_id"))
             for s in stores]
    first, gone = {}, {}
    for sku, store, a, d in rows["raw.distribution_log"]:
        k, a, d = (sku, store), day(a), day(d)
        first[k] = min(first.get(k, a), a)
        if d:
            gone[k] = max(gone.get(k, d), d)
    dl = sorted(((s, st, first[s, st], gone.get((s, st))) for s, st in first), key=lambda r: (r[1], r[0]))
    category = {p["sku"]: season.category(p) for p in c.ALL_PRODUCTS}
    launch = {p["sku"] for p in c.LAUNCH_SKUS}
    rid = {s[0]: s[1] for s in srows}
    judged = {(s, st) for s, st, a, d in dl if a <= c.WINDOW_START and d is None and s not in launch
              and rid[st] != "RET-COSTCO"}
    weeks = g.get_week_endings(c.WINDOW_START, c.WINDOW_END)
    end = c.WINDOW_START.replace(year=c.WINDOW_START.year + 3)
    cells: dict = {}

    class Cur:
        def execute(self, sql, *a):
            self.res = srows if "raw.stores" in sql else dl if "distribution_log" in sql else None

        def fetchall(self):
            return self.res

        def copy_expert(self, sql, f):
            for line in f.getvalue().splitlines():
                sku, store, w, u, _d = line.split("\t")
                if (sku, store) in judged:
                    wk = _date.fromisoformat(w)
                    if wk < end:
                        n = int(u)
                        x = cells.setdefault((sku, rid[store], wk), [0, 0.0])
                        x[0] += n
                        x[1] += float(n) * n

        def close(self):
            pass

    class Conn:
        autocommit = False

        def cursor(self):
            return Cur()

        def commit(self):
            pass

        def close(self):
            pass

    g.psycopg2.connect = lambda *a, **k: Conn()
    if fault == NO_DARK:
        g.went_dark_cutoffs = lambda *a, **k: {}
        g.check_deletion_guard = lambda *a, **k: None
    g.truth_writer.populate_truth = truth          # the episodes never leave this process
    honest = g.week_index
    if fault == PLANTS[0]:
        g.week_index = lambda sku, w: honest(sku, w) * (1.02 if category[sku] == "sauces" and w.month == 3 else 1.0)
    elif fault == PLANTS[1]:
        g.week_index = lambda sku, w: (honest(sku, w) if category[sku] != "gifting"
                                       else statistics.fmean(seed_season.baseline(w - __import__("datetime").timedelta(days=i))
                                                             for i in range(7)))
    elif fault == THIN:
        g.week_index = lambda sku, w: honest(sku, w) * (1.10 if category[sku] == "gifting" and w.month == 2 else 1.0)
    elif fault == PLANTS[2]:
        g.week_index = lambda sku, w: honest(sku, w) * (1.45 if category[sku] == "flat" and w.month == 12 else 1.0)
    g.main()

    def trend(sku, r, week):
        return g.story_trend(sku, r, (week - weeks[0]).days // 7 / len(weeks))
    reg = season.registry()
    units, var = season.scan_cells(((s, r, w, n, n2) for (s, r, w), (n, n2) in cells.items()), category, trend,
                                   realism_bundle.load().constant("group10_floors", "SIGMA_WEEK"))
    se = season.month_se(units, var)
    want = {cat: season.by_month({w: season.week_rate(reg, cat, w) for w in units[cat]}) for cat in units}
    return {"ratios": {k: round(v, 6) for k, v in season.ratios(reg, units).items()},
            "width": {cat: round(max(max(season.SCAN_TOLERANCE, season.SIGMAS * se[cat][m] / want[cat][m])
                                     for m in se[cat]), 6) for cat in se},
            "se": {cat: round(max(se[cat][m] / want[cat][m] for m in se[cat]), 6) for cat in se},
            "problems": season.scan_problems(reg, units, se),            # around bare A7.19, as the worlds were first read
            "centred": season.scan_problems(reg, units, se, tilt()) if PATH.exists() else None}


def _world(job) -> dict:
    seed, fault = job
    r = subprocess.run([sys.executable, __file__, "--world", str(seed), fault], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise RuntimeError(f"seed {seed} {fault!r}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def readings(seeds, fault: str = "") -> dict[int, dict]:
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return dict(zip(seeds, pool.map(_world, [(s, fault) for s in seeds])))


def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def centres(found: dict | None = None) -> dict[str, tuple[float, float]]:
    """{gate name: (centre, its se)}: each category-month's mean ratio over the fixture's worlds."""
    worlds = (found or load())["worlds"]
    keys = sorted(next(iter(worlds.values()))["ratios"])
    out = {}
    for k in keys:
        xs = [w["ratios"][k] for w in worlds.values()]
        out[f"{GATE}[{k}]"] = (statistics.fmean(xs), statistics.stdev(xs) / math.sqrt(len(xs)))
    return out


def tilt() -> dict[str, float]:
    """{"category Mon": what an honest world's month reads over A7.19's}: the per-seed check's centre."""
    return {k[len(GATE) + 1:-1]: c for k, (c, _se) in centres().items()}


def reading(runs: dict[int, dict], name: str, k: int) -> dict:
    """One gate's verdict on these worlds, with its mean, band, k and z, as the standing confirmation rule asks."""
    import seed_runs
    c, se = centres()[name]
    gate = seed_runs.Gate(name, "mean", lambda s: None, centre=c, centre_se=se, apart=True)
    return seed_runs.judge_mean(gate, [r["ratios"][name[len(GATE) + 1:-1]] for r in runs.values()], k)


def confirm() -> None:
    """The standing rule's one run (DECISIONS 2026-12-21): only the registered gates, on the registered seeds, once."""
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    found = load()
    if "confirmation" in found:
        raise SystemExit("the registered gates have had their one confirmation run; there is never a second")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("commit first: the confirmation runs at the registered commit")
    runs = readings(CONFIRM)
    found["confirmation"] = {"commit": git("rev-parse", "HEAD"), "ratios": {str(s): r["ratios"] for s, r in runs.items()},
                             "gates": {n: reading(runs, n, K_HONEST) for n in REGISTERED}}
    _write(found)
    print(json.dumps(found["confirmation"]["gates"], indent=1))


def went_dark() -> None:
    """Thirty of the fixture's worlds with and without A7.15's went-dark pairs, the same draws otherwise."""
    seeds = range(FIRST_SEED, FIRST_SEED + len(HONEST))
    worlds, without = load()["worlds"], readings(seeds, NO_DARK)
    for k in next(iter(worlds.values()))["ratios"]:
        if k[-3:] in ("Jan", "Oct", "Nov", "Dec"):
            d = [worlds[str(s)]["ratios"][k] - without[s]["ratios"][k] for s in seeds]
            print(f"{k}: {statistics.fmean(d):+.5f} (se {statistics.stdev(d) / math.sqrt(len(d)):.5f})")


def _write(found: dict) -> None:
    PATH.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("sha256", hashlib.sha256(PATH.read_bytes()).hexdigest())


def judge(runs: dict[int, dict], centre: dict[str, tuple[float, float]], k: int) -> dict[str, bool]:
    """{gate: passed}, each judged as seed_runs.judge_mean judges a 17(a) gate with a centre se."""
    import seed_runs
    out = {}
    for name, (c, se) in centre.items():
        key = name[len(GATE) + 1:-1]
        gate = seed_runs.Gate(name, "mean", lambda s: None, centre=c, centre_se=se, apart=True)
        out[name] = seed_runs.judge_mean(gate, [r["ratios"][key] for r in runs.values()], k)["passed"]
    return out


def measure(cur) -> dict[str, float]:
    """One built world's 48 ratios, from the public scan tables (season.SCAN_SQL), for the close run's mean gates."""
    import realism_bundle
    import season
    import seed_config as c
    import seed_scan_data as g
    weeks = g.get_week_endings(c.WINDOW_START, c.WINDOW_END)
    cur.execute(season.SCAN_SQL, ([p["sku"] for p in c.LAUNCH_SKUS], c.WINDOW_START,
                                  c.WINDOW_START.replace(year=c.WINDOW_START.year + 3)))
    units, _ = season.scan_cells(cur.fetchall(), {p["sku"]: season.category(p) for p in c.ALL_PRODUCTS},
                                 lambda sku, r, w: g.story_trend(sku, r, (w - weeks[0]).days // 7 / len(weeks)),
                                 realism_bundle.load().constant("group10_floors", "SIGMA_WEEK"))
    return {f"{GATE}[{k}]": v for k, v in season.ratios(season.registry(), units).items()}


def main() -> None:
    if sys.argv[1:2] == ["--world"]:
        print(json.dumps(_replay(sys.argv[3] if len(sys.argv) > 3 else "")))
        return
    if sys.argv[1:] == ["--confirm"]:
        return confirm()
    if sys.argv[1:] == ["--went-dark"]:
        return went_dark()
    if sys.argv[1:] and sys.argv[1:] != ["--keep-worlds"]:                                 # some seeds, printed and not kept
        for s, r in readings([int(x) for x in sys.argv[1:]]).items():
            print(s, "widths", r["width"], "se", r["se"], "problems", r["centred"])
        return
    if sys.argv[1:]:
        found = {"worlds": load()["worlds"]}
    else:
        worlds = readings(range(FIRST_SEED, FIRST_SEED + WORLDS))
        found = {"worlds": {str(s): {k: v for k, v in r.items() if k != "centred"} for s, r in worlds.items()}}
        _write(found)                                # the per-seed centre the rest is read around
    centre = centres(found)
    honest = readings(HONEST)
    found["honest"] = {str(s): r["ratios"] for s, r in honest.items()}
    found["first_red"] = {n: reading(honest, n, K_HONEST) for n, ok in judge(honest, centre, K_HONEST).items() if not ok}
    verdicts = {"honest": judge(honest, centre, K_HONEST)}
    for fault in PLANTS[:3]:
        verdicts[fault] = judge(readings(HONEST, fault), centre, K_PLANT)
    bare = {n: (1.0, 0.0) for n in centre}
    verdicts[PLANTS[3]] = judge(honest, bare, K_PLANT)
    found["plants"] = {f: sorted(n for n, ok in v.items() if not ok) for f, v in verdicts.items()}
    thin = readings([THIN_SEED], THIN)[THIN_SEED]
    found["thin"] = {"seed": THIN_SEED, "width": thin["width"]["gifting"], "problems": thin["centred"]}
    _write(found)
    print("first red:", json.dumps(found["first_red"]))
    for n, (c, se) in centre.items():
        if n.endswith("Jan]") or n.endswith("Feb]") or n.endswith("Dec]"):
            print(f"{n}: centre {c:.4f} (se {se:.4f})")
    print("thin:", found["thin"])
    for f, failed in found["plants"].items():
        print(f"{f}: {len(failed)} gates red", failed[:6])


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a fixture over 200 worlds")
    main()
