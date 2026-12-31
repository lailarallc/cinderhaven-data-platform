"""A7.19's month index across worlds, offline (ruling 20261221-0400, for owner review). PYTEST_DONT_REWRITE

    python tests/season_expectation.py            # the fixture: 200 worlds on fresh seeds, then the planted failures
    python tests/season_expectation.py --keep-worlds   # the same, on the fixture's own 200 worlds: the centres stay
    python tests/season_expectation.py --confirm  # the one confirmation run of the registered red gates (DECISIONS)
    python tests/season_expectation.py --went-dark     # what A7.15's went-dark pairs move, printed, not kept
    python tests/season_expectation.py --everyday  # the same with the promotions' response on, read as everyday sales: spent seeds, 74 worlds
    python tests/season_expectation.py --promoted  # one such world, the environment's run seed; a planted fault may follow
    python tests/season_expectation.py 2317       # one world's readings and its thin-category width, printed, not kept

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

import contextlib
import hashlib
import io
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
EARLY = "sauces Mar lifted 5%"  # one seed's check: a 2% month is inside its 3% width, and is the cross-seed gate's to find
PROMO_PLANTS = ("A7.17's lift at 1.2 times", "no dip", "the calendar of run seed")  # with the response on
THIN = "gifting Feb lifted 10%"  # one seed's check on the thinnest layout found (THIN_SEED's)
NO_DARK = "no went-dark pairs"  # a sizing, not a planted failure: every other draw stands
THIN_SEED = 2317  # contract: not a registry value -- ruling 20261221-0400, condition 2: the widest gifting of the fixture's own 200 worlds. It was seed 8, a built world
GATE = "a719_month_index"
EVERYDAY = range(1000, 1030)  # contract: not a registry value -- spent seeds, not one of those the reading was built on (0, 1, 8, 1720 to 1749)
EVERYDAY_PATH = ROOT / "tests" / "fixtures" / "season_everyday.json"
#: the worlds each fault is planted in alone: an ordinary one and the thinnest. Never 0 to 29: those are built, and a job that draws their marks prints nothing
PLANT_SEEDS = (EVERYDAY[0], THIN_SEED)
ONE_SEED = ("", PLANTS[0], EARLY, PLANTS[1], *PROMO_PLANTS[:2], f"{PROMO_PLANTS[2]} {EVERYDAY[1]}")
SCANNED = "season_as_scanned"  # recorded, never judged


def _calendar(seed: int) -> list[tuple]:
    """Another run seed's raw.promotions, in a process of its own."""
    r = subprocess.run([sys.executable, __file__, "--calendar"], capture_output=True, text=True, check=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    return [(*e[:3], date.fromisoformat(e[3]), date.fromisoformat(e[4])) for e in json.loads(r.stdout.splitlines()[-1])]


def _replay(fault: str = "", truth=lambda *a, **k: None, promoted: bool = False) -> dict:
    """One world's readings at CINDERHAVEN_RUN_SEED, in this process. `truth` takes what the seeder writes to truth. `promoted`: with the
    calendar's response on (seed_promo_response), read as everyday sales (tests/everyday_sales.py), and as scanned beside it."""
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
    dl_rows = seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    if promoted:
        import everyday_sales
        import seed_promo_calendar
        import seed_promo_response as response
        with contextlib.redirect_stdout(io.StringIO()):
            seed_shared.seed_promo_tables(None, stores, dl_rows)
        seed_promo_calendar.MARKS_ON = response.RESPONSE_ON = True
        if fault == PROMO_PLANTS[0]:
            honest_lift = response.price_lift
            response.price_lift = lambda everyday, paid: 1.2 * honest_lift(everyday, paid)
        elif fault == PROMO_PLANTS[1]:
            response.A717_DIP = 0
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
    if promoted:
        chains = {s: r for s, r in rid.items() if r and r != "RET-COSTCO"}
        sales = everyday_sales.Sales([w for w in weeks if w < end], chains)

    class Cur:
        def execute(self, sql, *a):
            self.res = (rows["raw.promotions"] if "raw.promotions" in sql else srows if "raw.stores" in sql
                        else dl if "distribution_log" in sql else None)

        def fetchall(self):
            return self.res

        def copy_expert(self, sql, f):
            for line in f.getvalue().splitlines():
                sku, store, w, u, d = line.split("\t")
                if promoted and store in chains and (wk := _date.fromisoformat(w)) < end:
                    sales.add(sku, store, wk, int(u), round(float(d) * 100))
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
    elif fault == EARLY:
        g.week_index = lambda sku, w: honest(sku, w) * (1.05 if category[sku] == "sauces" and w.month == 3 else 1.0)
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
    sigma = realism_bundle.load().constant("group10_floors", "SIGMA_WEEK")
    found, more = [(s, r, w, n, n2) for (s, r, w), (n, n2) in cells.items()], {}
    if promoted:
        whose = _calendar(int(fault.split()[-1])) if fault.startswith(PROMO_PLANTS[2]) else rows["raw.promotions"]
        fair = everyday_sales.Everyday(sales, [(e[1], e[2], e[3], e[4]) for e in whose], judged, category, sigma)
        scanned = season.scan_cells(found, category, trend, sigma)[0]
        found = fair.cells(found)
        said = fair.response(trend)
        more = {"scanned": {k: round(v, 6) for k, v in season.ratios(reg, scanned).items()},
                "scanned gifting Q4/Q1": season.q4_over_q1(season.by_month(scanned["gifting"])),
                "bare": season.scan_problems(reg, scanned, season.month_se(*season.scan_cells(cells_rows(cells), category, trend, sigma)), tilt()),
                "response": said, "response problems": everyday_sales.response_problems(said)}
    units, var = season.scan_cells(found, category, trend, sigma)
    se = season.month_se(units, var)
    want = {cat: season.by_month({w: season.week_rate(reg, cat, w) for w in units[cat]}) for cat in units}
    return {"ratios": {k: round(v, 6) for k, v in season.ratios(reg, units).items()},
            "width": {cat: round(max(max(season.SCAN_TOLERANCE, season.SIGMAS * se[cat][m] / want[cat][m])
                                     for m in se[cat]), 6) for cat in se},
            "se": {cat: round(max(se[cat][m] / want[cat][m] for m in se[cat]), 6) for cat in se},
            "problems": season.scan_problems(reg, units, se),            # around bare A7.19, as the worlds were first read
            "centred": season.scan_problems(reg, units, se, tilt()) if PATH.exists() else None, **more}


def cells_rows(cells: dict) -> list[tuple]:
    return [(s, r, w, n, n2) for (s, r, w), (n, n2) in cells.items()]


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


def _promoted(job) -> dict:
    seed, fault = job
    r = subprocess.run([sys.executable, __file__, "--promoted", fault], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise RuntimeError(f"seed {seed} {fault!r}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def keep_everyday(world) -> None:
    """The fixture of the check with the response on. `world(seed, fault)`: one replay's readings. EVERYDAY's seeds, honest and with a 2% month;
    PLANT_SEEDS with each fault at one seed."""
    sets = {fault: {str(s): world(s, fault)["ratios"] for s in EVERYDAY} for fault in ("", PLANTS[0])}
    one = {f"{s} {fault}": {k: world(s, fault)[k] for k in ("centred", "response problems", "response", "width")}
           for s in PLANT_SEEDS for fault in ONE_SEED}
    honest = [world(s, "") for s in EVERYDAY]
    EVERYDAY_PATH.write_text(json.dumps({"honest": sets[""], "planted": sets[PLANTS[0]], "one seed": one, "red": sum(bool(w["centred"]) for w in honest),
                                         "response red": sum(bool(w["response problems"]) for w in honest),
                                         "red as scanned": sum(bool(w["bare"]) for w in honest)}, indent=1) + "\n", encoding="utf-8")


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


def built(cur) -> dict:
    """One built world off the public scan tables: {"units", "var": season.scan_cells' two, of everyday sales (tests/everyday_sales.py), "scanned":
    the units as the tills rang them, "response": A7.17's lift and dip over the row's}. With no price cut, the units are the scanned ones."""
    import everyday_sales
    import realism_bundle
    import season
    import seed_config as c
    import seed_scan_data as g
    weeks = g.get_week_endings(c.WINDOW_START, c.WINDOW_END)
    launches, end = [p["sku"] for p in c.LAUNCH_SKUS], c.WINDOW_START.replace(year=c.WINDOW_START.year + 3)
    category, sigma = {p["sku"]: season.category(p) for p in c.ALL_PRODUCTS}, realism_bundle.load().constant("group10_floors", "SIGMA_WEEK")

    def trend(sku, r, w):
        return g.story_trend(sku, r, (w - weeks[0]).days // 7 / len(weeks))
    cur.execute(season.SCAN_SQL, (launches, c.WINDOW_START, end))
    rows = cur.fetchall()
    fair = everyday_sales.read(cur, [w for w in weeks if w < end], launches, c.WINDOW_START, category, sigma)
    units, var = season.scan_cells(fair.cells(rows), category, trend, sigma)
    return {"units": units, "var": var, "scanned": season.scan_cells(rows, category, trend, sigma)[0], "response": fair.response(trend)}


def measure(cur) -> dict[str, float]:
    """One built world's 48 ratios on everyday sales, for the close run's mean gates; and what the seed run records beside them with no pass mark:
    the same months as scanned, and gifting's Q4 over Q1 (owner queue 20261224-0145-U11-season-and-promotions, condition 6)."""
    import season
    found, reg = built(cur), season.registry()
    return {f"{GATE}[{k}]": v for k, v in season.ratios(reg, found["units"]).items()} | {
        f"{SCANNED}[{k}]": v for k, v in season.ratios(reg, found["scanned"]).items()} | {
        f"{SCANNED}[gifting Q4/Q1]": season.q4_over_q1(season.by_month(found["scanned"]["gifting"]))}


def main() -> None:
    if sys.argv[1:2] == ["--world"]:
        print(json.dumps(_replay(sys.argv[3] if len(sys.argv) > 3 else "")))
        return
    if sys.argv[1:2] == ["--promoted"]:
        print(json.dumps(_replay(sys.argv[2] if len(sys.argv) > 2 else "", promoted=True)))
        return
    if sys.argv[1:] == ["--everyday"]:
        jobs = [(s, f) for s in EVERYDAY for f in ("", PLANTS[0])] + [(s, f) for s in PLANT_SEEDS for f in ONE_SEED]
        with ThreadPoolExecutor(AT_ONCE) as pool:
            got = dict(zip(jobs, pool.map(_promoted, jobs)))
        return keep_everyday(lambda s, fault: got[s, fault])
    if sys.argv[1:] == ["--calendar"]:
        import seed_promo_calendar
        print(json.dumps([[str(x) for x in e[:5]] for e in seed_promo_calendar.promotions()]))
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
