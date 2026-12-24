"""Ruling 20261221-0400, routed: what a warm start of A7.14's outages moves. Offline, paired worlds: the generator as it is
(cold) and with the episodes already under way on the window's first day (warm), the same in-window draws. From the worktree:
    python output/warm/warm_size.py            the analytic shortfall, then the paired worlds
Prints scan-side figures and figures worked out from registered values only; no episode leaves the process."""
import inspect, json, math, os, statistics, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = ["generation", "tests"]
import pc_guard; pc_guard.require("a sizing")
SEEDS = range(2100, 2112)
PRE = 104   # weeks of history drawn; the tail past it is printed below

def warm_source(src):
    a = """                    i += 1
        # A7.08's ramp"""
    assert src.count(a) == 1
    return src.replace(a, """                    i += 1
        if auth <= WINDOW_START and sku not in launched:
            t0 = weeks[0] - timedelta(days=6)
            for _ in range(poisson(erng, episodes_by_year[0]["per_door_sku"] * PRE / 52.0)):
                start = t0 - timedelta(days=erng.randint(1, 7 * PRE))
                days = max(1, int(round(erng.lognormvariate(math.log(A714_MEDIAN_DAYS), ep_sigma))))
                end = min(start + timedelta(days=days - 1), until)
                i = 0
                while i < last and weeks[i] - timedelta(days=6) <= end:
                    hi = min(end, weeks[i])
                    out[i] = min(1.0, out.get(i, 0.0) + ((hi - (weeks[i] - timedelta(days=6))).days + 1) / 7.0)
                    i += 1
        # A7.08's ramp""")

if sys.argv[1:2] == ["--world"]:
    import seed_scan_data as g, season_expectation as e, season
    if sys.argv[2] == "warm":
        g.PRE = PRE
        exec(compile(warm_source(inspect.getsource(g.main)), "warm", "exec"), g.__dict__)
    extra = {}
    keep = season.scan_cells
    def cells(rows, *a):
        rows = list(rows)
        y = {}
        m = {}
        for sku, rid, wk, n, n2 in rows:
            y[wk.year] = y.get(wk.year, 0) + n
            if wk.year == 2023: m[wk.month] = m.get(wk.month, 0) + n
        extra.update(units={str(k): v for k, v in y.items()}, m23={str(k): v for k, v in m.items()})
        return keep(rows, *a)
    season.scan_cells = cells
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        r = e._replay()
    print(json.dumps({"ratios": r["ratios"], **extra}))
    raise SystemExit
# analytic, registered values only
import realism_bundle, seed_scan_data as g
by = realism_bundle.load().constant("group10_floors", "void_episodes")()
s, med = by[0]["sigma"], g.A714_MEDIAN_DAYS
surv = lambda x: 0.5 * math.erfc(math.log(max(x, .5) / med) / (s * math.sqrt(2)))
D = [surv(k + .5) for k in range(0, 4000)]        # P(an outage of rounded length > k days)
mean = sum(D)
for t in range(3): print(f"y{t+1}: {by[t]['per_door_sku']:.3f} episodes a door-SKU, steady dark share {by[t]['per_door_sku'] * mean / 364:.4f}")
lam = by[0]["per_door_sku"] / 364
short = [lam * sum(D[d + 1:]) for d in range(1092)]
print("cold y1 dark-share shortfall by month 1..12:", [round(statistics.fmean(short[int(30.33 * m):int(30.33 * (m + 1))]), 4) for m in range(12)])
print("shortfall over y1/y2/y3:", [round(statistics.fmean(short[364 * y:364 * (y + 1)]), 5) for y in range(3)], "; left out by PRE:", round(lam * sum(D[7 * PRE:]), 5))
def one(j):
    seed, how = j
    r = subprocess.run([sys.executable, __file__, "--world", how], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode: raise RuntimeError(r.stderr[-900:])
    return json.loads(r.stdout.splitlines()[-1])
if "--analytic" in sys.argv: raise SystemExit
with ThreadPoolExecutor(3) as p:
    jobs = [(s_, h) for s_ in SEEDS for h in ("cold", "warm")]
    got = dict(zip(jobs, p.map(one, jobs)))
json.dump({f"{k[0]}-{k[1]}": v for k, v in got.items()}, open("output/warm/warm_size.json", "w"))
ms = lambda v: f"{statistics.fmean(v):+.4f} (se {statistics.stdev(v)/math.sqrt(len(v)):.4f})"
for how in ("cold", "warm"):
    print(how, {k: round(statistics.fmean(got[s_, how]["ratios"][k] for s_ in SEEDS), 4) for k in got[SEEDS[0], how]["ratios"] if k[-3:] in ("Jan", "Feb", "Mar", "Nov", "Dec")})
for y in ("2023", "2024", "2025"): print("scan units", y, "warm/cold - 1:", ms([got[s_, "warm"]["units"][y] / got[s_, "cold"]["units"][y] - 1 for s_ in SEEDS]))
for m in range(1, 13): print(f"2023-{m:02d} units warm/cold - 1:", ms([got[s_, "warm"]["m23"][str(m)] / got[s_, "cold"]["m23"][str(m)] - 1 for s_ in SEEDS]))
