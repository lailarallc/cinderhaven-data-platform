"""U11 slice 9: the trade the promo calendar adds up to, and what A7.17's response does to store sales and orders, at seed 0.

Expectations only: the seeders' own calendar, shelf plan, paces and season, with the registry's rates. No database, no built
world, no truth table, no drawn error. Nothing here is fitted to A4.14, A7.16 or A1.04. Prints only, about a minute:
    python docs/sizing/promo_response.py
    python docs/sizing/promo_response.py seeds     the headline figures on SEEDS run seeds, their mean and spread, about a minute
    python docs/sizing/promo_response.py bridge    the 14% as named lines, by account and year, mean of the same seeds; what is left is the shortfall
--goods, on one seed: the goods bought with the lift less without it, by the day of the order (promo_cash.py reads it).
--claims, on one seed: every billback event and MCB window with what it cost, and every order (all_claims.py reads it).
--net, on one seed: the same orders' goods and receipts, each on the day the ledger's terms pay it (promo_cash.py reads it).

Left out, as they move both sides alike: never-stocked and dark shelves, A7.08's ramp, and the door and week noise.
Readings no row settles, each printed or stated:
- a store that does not execute (A4.18, at the band's middle) sells at everyday price and shows no lift;
- the dip is 15% of the last promoted week's lift, over the next two weeks;
- the own-size share of the lift (20%) comes off the chain's other sizes, by what each sells;
- A7.03's yearly level is solved after the response, as the scan seeder solves it, so a chain-year's units do not move.
"""
import contextlib
import io
import json
import os
import statistics
import subprocess
import sys
from bisect import bisect_left
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
import promo_calendar as pc
import realism_bundle
import seed_config as c
import seed_orders
import seed_scan_data as scan
import seed_shared
import seed_trade_claims
import shelf_plan
from seed_ladder import SHARE_ACCOUNT, account_dollars
from seed_season import week_index

if os.environ.get("PROMO_TIMING"):                                   # promo_timing.py's options, in this process alone
    import promo_timing
    promo_timing.place(os.environ["PROMO_TIMING"])

SEEDS, AT_ONCE = 12, 6                                               # run seeds the headline is averaged on, and side by side
if sys.argv[1:] == ["seeds"]:
    def one(seed):
        r = subprocess.run([sys.executable, __file__, "--headline"], capture_output=True, text=True, check=True,
                           env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        return json.loads(r.stdout.splitlines()[-1])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(one, range(SEEDS)))
    for k in found[0]:
        by_year = list(zip(*(f[k] for f in found)))
        print(f"{k:58}" + "".join(f"{statistics.fmean(v):8.2f} ({min(v):.2f}-{max(v):.2f})" for v in by_year))
    sys.exit()

if sys.argv[1:] == ["bridge"]:
    def one_bridge(seed):
        r = subprocess.run([sys.executable, __file__, "--bridge"], capture_output=True, text=True, check=True,
                           env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        return json.loads(r.stdout.splitlines()[-1])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(one_bridge, range(SEEDS)))
    for name, lines in found[0].items():
        print(name)
        for k in lines:
            v = [statistics.fmean(f[name][k][t] for f in found) for t in range(3)]
            dollars = [statistics.fmean(f[name]["its wholesale"][t] for f in found) for t in range(3)]
            print(f"   {k:52}" + "".join(f"{x:12,.0f}" for x in v) + "   " + "".join(f"{100 * x / d if d else 0:7.2f}%" for x, d in zip(v, dollars)))
    sys.exit()

MID = lambda band: sum(band) / len(band)  # noqa: E731
ELASTICITY = -2.62                                                   # A7.17
MULTIPLIER = .60 + .15 * 1.5 + .10 * 1.8 + .05 * 2.5 + .10           # A7.16's incidence x A7.17's multipliers
EXECUTION = MID((.60, .95))                                          # A4.18
DIP, OWN = .15, .20                                                  # A7.17
RATES = {"billback": (.10, .20), "off_invoice": (.08, .12), "scan_down": (.01, .03), "mcb": (.10, .15)}      # A4.13
EDLP, COOP = .03, (.01, .02)                                         # A4.13: of gross on the account; of gross
ON_PROMOTION = (25, None, 32)                                        # A7.16; it prints no y2
FLOW = .09                                                           # A4.31's billback + MCB, of gross
YEARS = (2023, 2024, 2025)
#: A1.04 as signed (2026-12-23), $M: the mean of the 200 worlds its row names. Its shelves carry the outages this sizing leaves out
SIGNED = [statistics.fmean(w[f"scan_revenue_on_built_shelves[y{t + 1}]"] for w in json.loads(
    (ROOT / "tests" / "fixtures" / "shelf_expectation.json").read_text(encoding="utf-8"))["worlds"].values()) for t in range(3)]

b = realism_bundle.load()
F = lambda n: b.constant("group10_floors", n)  # noqa: E731
G9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
GROSS, REPORTING, LEG = [v * 1e6 for v in G9("GROSS")], F("A728_DISTRIBUTOR_REPORTING"), [float(x) for x in F("wf_leg_share")()]


def shelves():
    """(chains, sizes, {chain: [size, week] sales with no promotion}) and the calendar."""
    got, kept = {}, seed_shared.copy_rows
    seed_shared.copy_rows = lambda cur, table, cols, data: got.__setitem__(table, data)
    stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
    listings = seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    seed_shared.seed_promo_tables(None, stores, listings)
    seed_shared.copy_rows = kept
    chain = {s["store_id"]: s["banner"] for s in stores}
    n, sku_ids = len(WEEKS), [p["sku"] for p in c.ALL_PRODUCTS]
    day = lambda x: x if x is None or isinstance(x, date) else date.fromisoformat(x)  # noqa: E731
    doors, first = defaultdict(lambda: np.zeros((len(sku_ids), n))), {}
    seller, by_seller = {s["store_id"]: s.get("distributor_id") for s in stores}, defaultdict(lambda: np.zeros((len(sku_ids), n)))
    for sku, store, since, gone in listings:
        since, gone, bn = day(since), day(gone), chain[store]
        i, j = bisect_left(WEEKS, since), n if gone is None else bisect_left(WEEKS, gone)
        doors[bn][sku_ids.index(sku), i:j] += 1
        first[bn, sku] = min(since, first.get((bn, sku), since))
        if bn == "independents":
            by_seller[seller[store]][sku_ids.index(sku), i:j] += 1
            first[seller[store], sku] = min(since, first.get((seller[store], sku), since))
    cat, factor, _ = shelf_plan.velocity()
    real, pace, base = scan.real_per_sauce_unit(b), F("banner_velocity")(), {}
    retailer = {bn: r for r, bn in c.RETAILER_BANNER.items()}
    for bn, count in doors.items():
        rate = np.array([[cat[s] * factor.get((s, bn), 1.0) * week_index(s, w) * scan.story_trend(s, retailer.get(bn), k / n)
                          for k, w in enumerate(WEEKS)] for s in sku_ids]) * count
        for t in range(3):
            on = YEAR == t
            if rate[:, on].sum():
                rate[:, on] *= pace[t].get(bn, 0.0) * count[:, on].sum() / rate[:, on].sum()
        base[bn] = rate * np.array([real[s] for s in sku_ids])[:, None]
    part = {a: np.divide(v, doors["independents"], out=np.zeros_like(v), where=doors["independents"] > 0) for a, v in by_seller.items()}
    return sku_ids, base, first, got["raw.promotions"], got["raw.distributor_mcb_windows"], real, part


def respond(sold, events, lift=True, execution=EXECUTION):
    """(every unit, units at a promoted price, dollars given up on the shelf) after A7.17, each chain-year's units held."""
    total, promoted, given = {k: v.copy() for k, v in sold.items()}, {k: np.zeros_like(v) for k, v in sold.items()}, {}
    given = {k: np.zeros_like(v) for k, v in sold.items()}
    for e in events:
        bn, s = e["chain"], e["i"]
        for w in e["weeks"]:
            t = YEAR[w]
            cut = min(e["depth"], 1 - e["floor"][t])
            here = sold[bn][s, w] * execution
            more = here * ((1 - cut) ** ELASTICITY - 1) * MULTIPLIER if lift else 0.0
            total[bn][s, w] += more
            promoted[bn][s, w] += here + more
            given[bn][s, w] += (here + more) * cut * SHELF[bn][s, t]
            others = sold[bn][:, w].sum() - sold[bn][s, w]
            if others:
                part = sold[bn][:, w] / others * more * OWN
                part[s] = 0
                total[bn][:, w] -= part
            if w == e["weeks"][-1]:
                for k in (w + 1, w + 2):
                    if k < len(WEEKS):
                        total[bn][s, k] -= more * DIP / 2
    for bn in sold:
        for t in range(3):
            on = YEAR == t
            if sold[bn][:, on].sum():
                k = (sold[bn][:, on] / REAL).sum() / (total[bn][:, on] / REAL).sum()
                for x in (total, promoted, given):
                    x[bn][:, on] *= k
    return total, promoted, given


def pct(x):
    return f"{100 * x:6.2f}%"


WEEKS = [w for w in scan.get_week_endings(c.WINDOW_START, c.WINDOW_END) if w.year in YEARS]
YEAR = np.array([w.year - YEARS[0] for w in WEEKS])
with contextlib.redirect_stdout(io.StringIO()):
    SKUS, BASE, FIRST, promos, windows, real_of, SERVED = shelves()
REAL = np.array([real_of[s] for s in SKUS])[:, None]
SHELF = {}
for bn in BASE:
    SHELF[bn] = np.zeros((len(SKUS), 3))
    for i, s in enumerate(SKUS):
        for t in range(3):
            if BASE[bn][i, YEAR == t].sum():
                SHELF[bn][i, t] = c.shelf_price(bn, s, t)
ACCOUNT = {name: a for a, name in SHARE_ACCOUNT.items()}


def wholesale(name, i, t):
    try:
        return float(c.wholesale_price(ACCOUNT[name], SKUS[i], date(YEARS[t], 7, 1)))
    except (KeyError, ValueError):
        return 0.0


events = []
for e in (dict(zip(pc.EVENT, x)) for x in promos):
    bn, i = pc.BANNERS[e["account"]], SKUS.index(e["sku"])
    first, last = (x if isinstance(x, date) else date.fromisoformat(x) for x in (e["first"], e["last"]))
    floor = [wholesale(bn, i, t) / SHELF[bn][i, t] if SHELF[bn][i, t] else 0.0 for t in range(3)]
    events.append(dict(chain=bn, i=i, depth=float(e["depth"]), floor=floor, funding=e["funding"], year=(first + timedelta(6)).year,
                       weeks=[k for k, w in enumerate(WEEKS) if first <= w <= last]))
DIRECT = [bn for bn in BASE if bn not in ("independents", "Costco")]
cases = {"nobody buys more, every store executes": respond(BASE, events, False, 1.0),
         "A7.17's lift, A4.18's execution": respond(BASE, events), "A7.17's lift, every store executes": respond(BASE, events, True, 1.0)}


def account_part(units, name):
    """[size, week]: the units at the account's own wholesale price."""
    return np.array([[wholesale(name, i, t) for t in range(3)] for i in range(len(SKUS))])[:, YEAR] * units


MAIN = "A7.17's lift, A4.18's execution"
KEHE_ON_DEAL = [0.0] * 3
MCB_BY = defaultdict(lambda: [0.0] * 3)
ID = {name: rid for rid, name in SHARE_ACCOUNT.items()}


def trade(case):
    """{line: [year] promoted wholesale dollars}, before any rate, and by month."""
    total, promoted, _ = cases[case]
    out, months = defaultdict(lambda: [0.0] * 3), defaultdict(float)
    for bn in DIRECT:
        part = defaultdict(lambda: np.zeros_like(promoted[bn]))
        seen = np.zeros_like(promoted[bn], dtype=bool)
        for e in events:
            if e["chain"] == bn:
                for w in e["weeks"]:
                    part[e["funding"]][e["i"], w] = promoted[bn][e["i"], w]
                    seen[e["i"], w] = True
        assert np.isclose(promoted[bn][~seen].sum(), 0)
        whole = account_part(total[bn], bn)
        for route, units in part.items():
            v = account_part(units, bn)
            for t in range(3):
                on = YEAR == t
                if whole[:, on].sum():
                    k = account_dollars(bn, t, b) / whole[:, on].sum()
                    out[route][t] += v[:, on].sum() * k
                    for w in np.flatnonzero(on):
                        months[route, WEEKS[w].year, WEEKS[w].month] += v[:, w].sum() * k
    for a, name in pc.DISTRIBUTORS.items():
        for t in range(3):
            dollars = account_dollars(name, t, b)
            if not dollars:
                continue
            on = YEAR == t
            legs = [("WF", LEG[t]), ("independents", 1 - LEG[t])] if name == "UNFI" else [("independents", 1.0)]
            for bn, leg in legs:
                v = account_part(total[bn], name)
                k = dollars * leg / v[:, on].sum()
                for x in windows:
                    x = dict(zip(pc.WINDOW, x))
                    first = x["first"] if isinstance(x["first"], date) else date.fromisoformat(x["first"])
                    if x["account"] == a and first.year == YEARS[t]:
                        m = [w for w in np.flatnonzero(on) if WEEKS[w].month == first.month]
                        amount = v[SKUS.index(x["sku"]), m].sum() * k
                        out["mcb"][t] += amount
                        MCB_BY[name][t] += amount * (case == MAIN)
                        KEHE_ON_DEAL[t] += amount * (name == "KeHE") * (case == MAIN)
                        months["mcb", first.year, first.month] += amount
    return out, months


def share(case, t):
    """% of measured units sold at a promoted price in year t."""
    part = lambda x: sum(x[bn][:, YEAR == t].sum() * (REPORTING if bn == "independents" else 1) for bn in x if bn != "Costco")  # noqa: E731
    return 100 * part(cases[case][1]) / part(cases[case][0])


def shelf_dollars(case, t):
    """(every measured unit at everyday shelf, what promoted prices take off it), $M a 52-week year."""
    total, _p, given = cases[case]
    on, w = YEAR == t, lambda bn: REPORTING if bn == "independents" else 1.0
    scale = 52 / on.sum() / 1e6
    return tuple(sum(x[bn][:, on].sum() * w(bn) for bn in total if bn != "Costco") * scale
                 for x in ({bn: total[bn] * SHELF[bn][:, YEAR] for bn in total}, given))


def by_account():
    """{account: {line: [year] $}}, A4.13's and A4.30's middle rates. Coop is a share of gross, so each account has it on its own dollars.
    An allowance no account's row names is not here: what is left of the card is the shortfall."""
    total, promoted, _ = cases[MAIN]
    small = lambda t: GROSS[t] * (1 - G9("S_DTC")) * G9("SHARE")["small"][t] / 100  # noqa: E731
    out = {}
    for name in (*DIRECT, "Costco", *pc.DISTRIBUTORS.values(), "small"):
        buys = [small(t) if name == "small" else account_dollars(name, t, b) for t in range(3)]
        spent = [defaultdict(float) for _ in range(3)]
        if name in DIRECT:
            whole = account_part(total[name], name)
            for route in ("billback", "off_invoice"):
                units = np.zeros_like(whole)
                for e in events:
                    if e["chain"] == name and e["funding"] == route:
                        units[e["i"], e["weeks"]] = promoted[name][e["i"], e["weeks"]]
                v = account_part(units, name)
                for t in range(3):
                    if whole[:, YEAR == t].sum():
                        x = v[:, YEAR == t].sum() / whole[:, YEAR == t].sum() * buys[t]
                        spent[t][route] += x * MID(RATES[route])
                        spent[t]["scan_down"] += x * MID(RATES["scan_down"])
        for t in range(3):
            spent[t]["mcb"] = MCB_BY[name][t] * MID(RATES["mcb"]) if name in MCB_BY else 0.0
        card = [float(c._trade_card(t).get(name, c._trade_card(t)["Walmart"])) * buys[t] for t in range(3)]
        by_year = [seed_trade_claims.bridge(ID.get(name, "small"), buys[t], spent[t], card[t]) for t in range(3)]
        lines = {k: [y[k] for y in by_year] for k in by_year[0]}
        out[name] = lines | {"the card (A11.29)": card, "its wholesale": buys}
    # coop is of ALL gross; the online tenth's part belongs to no account
    out["ALL WHOLESALE"] = {k: [sum(v[k][t] for v in out.values()) for t in range(3)] for k in out["Walmart"]}
    return out


def headline():
    """{line: [year]}, what `seeds` averages."""
    got, _ = trade(MAIN)
    flow = [got["billback"][t] * MID(RATES["billback"]) + got["mcb"][t] * MID(RATES["mcb"]) for t in range(3)]
    whole = [flow[t] + got["off_invoice"][t] * MID(RATES["off_invoice"]) + (got["billback"][t] + got["off_invoice"][t]) * MID(RATES["scan_down"])
             + EDLP * account_dollars("Walmart", t, b) + MID(COOP) * GROSS[t] for t in range(3)]
    shelf = [shelf_dollars(MAIN, t) for t in range(3)]
    return {"measured units at a promoted price, %": [share(MAIN, t) for t in range(3)],
                      "the same, no lift and every store executing, %": [share(next(iter(cases)), t) for t in range(3)],
                      "all six allowances at the middle rates, % of gross": [100 * x / g for x, g in zip(whole, GROSS)],
                      "billback and MCB, % of gross": [100 * x / g for x, g in zip(flow, GROSS)],
                      "billback and MCB, $000": [x / 1e3 for x in flow],
                      "of it MCB, $000": [got["mcb"][t] * MID(RATES["mcb"]) / 1e3 for t in range(3)],
                      "billback events": [sum(e["funding"] == "billback" and e["year"] == y for e in events) for y in YEARS],
                      "MCB windows": [sum(str(x[3])[:4] == str(y) for x in windows) for y in YEARS],
                      "of them KeHE's": [sum(str(x[3])[:4] == str(y) and x[2] == "DIST-KEHE" for x in windows) for y in YEARS],
                      "KeHE's dollars on deal, $000": [KEHE_ON_DEAL[t] / 1e3 for t in range(3)],
                      "promoted prices take off A1.04, $M": [x[1] for x in shelf],
                      "the same, % of A1.04": [100 * x[1] / x[0] for x in shelf],
                      "this sizing's own everyday sales, $M": [x[0] for x in shelf],
                      "A1.04 as signed, $M": SIGNED,
                      "on it, the price cuts, $M": [v * x[1] / x[0] for v, x in zip(SIGNED, shelf)],
                      "on it, store sales at the prices paid, $M": [v * (1 - x[1] / x[0]) for v, x in zip(SIGNED, shelf)]}


if sys.argv[1:] == ["--headline"]:
    print(json.dumps(headline()))
    sys.exit()
if sys.argv[1:] == ["--bridge"]:
    trade(MAIN)
    print(json.dumps(by_account()))
    sys.exit()
print("1. SHARE OF MEASURED UNITS SOLD AT A PROMOTED PRICE, %; A7.16: 25 in y1, 32 in y3. The multiplier on the lift is "
      f"{MULTIPLIER:.3f}, execution {EXECUTION:.1%}")
for name in cases:
    print(f"   {name:42}" + "".join(f"{share(name, t):8.1f}" for t in range(3)))
print("   by chain, " + MAIN)
for bn in DIRECT:
    print(f"     {bn:12}" + "".join(f"{100 * cases[MAIN][1][bn][:, YEAR == t].sum() / max(1, cases[MAIN][0][bn][:, YEAR == t].sum()):8.1f}" for t in range(3)))

print("\n2. THE TRADE A4.13's RATES MAKE ON THE CALENDAR, $ and % of gross; A4.14 is 14%, A4.31's flow 9%")
for name in cases:
    got, _ = trade(name)
    print(f"  {name}")
    print(f"   {'promoted wholesale dollars, retailers':44}" + "".join(f"{got['billback'][t] + got['off_invoice'][t]:12,.0f}" for t in range(3)))
    print(f"   {'dollars on deal, distributors':44}" + "".join(f"{got['mcb'][t]:12,.0f}" for t in range(3)))
    for label, pick in (("low", min), ("middle", MID), ("high", max)):
        lines = {k: [v * pick(RATES[k]) for v in got[k]] for k in ("billback", "off_invoice", "mcb")}
        lines["scan_down"] = [(got["billback"][t] + got["off_invoice"][t]) * pick(RATES["scan_down"]) for t in range(3)]
        lines["edlp"] = [EDLP * account_dollars("Walmart", t, b) for t in range(3)]
        lines["coop"] = [pick(COOP) * GROSS[t] for t in range(3)]
        for k, v in lines.items() if label == "middle" else ():
            print(f"      {k:41}" + "".join(f"{x:12,.0f}" for x in v) + "   " + "".join(pct(x / g) for x, g in zip(v, GROSS)))
        whole = [sum(v[t] for v in lines.values()) for t in range(3)]
        flow = [lines["billback"][t] + lines["mcb"][t] for t in range(3)]
        print(f"   {'ALL SIX, rates at the ' + label:44}" + "".join(f"{x:12,.0f}" for x in whole) + "   " + "".join(pct(x / g) for x, g in zip(whole, GROSS)))
        print(f"   {'  billback + MCB':44}" + "".join(f"{x:12,.0f}" for x in flow) + "   " + "".join(pct(x / g) for x, g in zip(flow, GROSS)))
print(f"   {'A4.14':44}" + "".join(f"{.14 * g:12,.0f}" for g in GROSS))
print(f"   {'A4.31s 9% flow':44}" + "".join(f"{FLOW * g:12,.0f}" for g in GROSS))
print(f"   {'its 7.90% that is invalid':44}" + "".join(f"{F('INVALID_TRADE') * g:12,.0f}" for g in GROSS))
print("   if every retail dollar were promoted (all retail and distributor dollars at the middle billback and MCB rates): "
      + "".join(pct((sum(account_dollars(n, t, b) for n in DIRECT) * .15 + sum(account_dollars(n, t, b) for n in pc.DISTRIBUTORS.values()) * .125) / GROSS[t]) for t in range(3)))

print("\n3. THE SHELF: A1.04 PRICES EVERY MEASURED UNIT AT EVERYDAY SHELF. $M a year, 52 weeks")
for name in cases:
    print(f"   {name:42}" + "   ".join(f"{x:8.2f} -{off:5.2f} = {x - off:6.2f} ({-off / x:+.1%})" for x, off in (shelf_dollars(name, t) for t in range(3))))
print("   no promotion                              " + "   ".join(f"{sum((BASE[bn][:, YEAR == t] * SHELF[bn][:, [t]]).sum() * (REPORTING if bn == 'independents' else 1) for bn in BASE if bn != 'Costco') * 52 / (YEAR == t).sum() / 1e6:8.2f}" for t in range(3)))
clamped = [int(sum(e["depth"] > 1 - e["floor"][t] and e["year"] == YEARS[t] for e in events)) for t in range(3)]
counts = [sum(e["year"] == y for e in events) for y in YEARS]
print(f"   events cut at the wholesale floor: {clamped} of {counts}: {[round(100 * x / n, 1) for x, n in zip(clamped, counts)]}% (A3.11 expects 2.9 / 2.8 / 2.6, ceiling 8)")

print("\n4. THE MIDDLE-RATE EVENT TRADE BY MONTH, $ (billback, off-invoice, MCB; the claims at 7.90% of A4.31's flow, by month of gross)")
_, months = trade(MAIN)
index = G9("A719_INDEX")
run = [0.0] * 4
for y in (2023, 2024):
    for m in range(1, 13 if y == 2023 else 12):
        v = [months[k, y, m] * MID(RATES[k]) for k in ("billback", "off_invoice", "mcb")]
        v.append(F("INVALID_TRADE") * GROSS[y - 2023] * index[m - 1] / sum(index))
        run = [p + q for p, q in zip(run, v)]
        print(f"   {y}-{m:02d}" + "".join(f"{x:12,.0f}" for x in v))
print("   to 2024-11-30" + "".join(f"{x:12,.0f}" for x in run))

print("\n5. ORDERS: the same accounts, POs and dollars, planned on sales without and with the response")
total = cases[MAIN][0]


VIA_UNFI = np.array(seed_orders.leg_units(b))[YEAR]                  # A7.30: the part of Whole Foods' units UNFI delivers


def orders(units, extra=()):
    """The accounts whose sales the lift moves: the direct chains, and UNFI for its leg of Whole Foods. `extra`: others, whose sales it does not."""
    out = []
    for name in (*DIRECT, "UNFI", *extra):
        a = ACCOUNT[name]
        mine = units[name] if name in units else units["independents"] * SERVED["DIST-KEHE" if name == "DPI" else a]
        if name in ("WF", "UNFI"):
            mine = units["WF"] * VIA_UNFI + mine if name == "UNFI" else units["WF"] * (1 - VIA_UNFI)
        have = {i: s for i, s in enumerate(SKUS) if mine[i].sum() > 0}
        opens = lambda s, a=a, name=name: min(FIRST[k, s] for k in {"WF": ("WF",), "UNFI": ("WF", a), "DPI": ("DIST-KEHE",)}.get(name, (name, a)) if (k, s) in FIRST)  # noqa: E731
        sales = seed_orders.Sales(a, {s: {w: float(mine[i, k]) for k, w in enumerate(WEEKS) if mine[i, k] > 0}
                                      for i, s in have.items()}, {s: opens(s) for s in have.values()},
                                  {s: c.DISCONTINUED[s] for s in have.values() if s in c.DISCONTINUED})
        with contextlib.redirect_stdout(io.StringIO()):
            out += [(name, p) for p in seed_orders.plan_account(c.init_rng(seed_orders.STREAMS[a]), a, sales,
                                                                lambda s, d, a=a: c.wholesale_price(a, s, d), b)]
    return out


if sys.argv[1:] == ["--claims"]:
    rated = []                                                       # [event id, account, size, first, last, allowance, its cost]
    for e, x in zip(events, promos):
        x, bn = dict(zip(pc.EVENT, x)), e["chain"]
        if e["funding"] == "billback":
            whole, per = account_part(total[bn], bn), cases[MAIN][1][bn]
            worth = sum(wholesale(bn, e["i"], YEAR[w]) * per[e["i"], w] * account_dollars(bn, YEAR[w], b) / whole[:, YEAR == YEAR[w]].sum() for w in e["weeks"])
            rated.append([str(x[pc.EVENT[0]]), ACCOUNT[bn], x["sku"], str(x["first"]), str(x["last"]), "billback", worth * MID(RATES["billback"])])
    for x in windows:
        x = dict(zip(pc.WINDOW, x))
        first, last = (d if isinstance(d, date) else date.fromisoformat(d) for d in (x["first"], x["last"]))
        name, worth, t = pc.DISTRIBUTORS[x["account"]], 0.0, first.year - YEARS[0]
        if not account_dollars(name, t, b):
            continue
        for bn, leg in ([("WF", LEG[t]), ("independents", 1 - LEG[t])] if name == "UNFI" else [("independents", 1.0)]):
            v = account_part(total[bn], name)
            worth += v[SKUS.index(x["sku"]), [k for k, w in enumerate(WEEKS) if first <= w <= last]].sum() * account_dollars(name, t, b) * leg / v[:, YEAR == t].sum()
        rated.append([str(x[pc.WINDOW[0]]), x["account"], x["sku"], str(first), str(last), "mcb", worth * float(x["rate"])])
    placed = [[ACCOUNT[name], str(p.day), sum(u * float(c.wholesale_price(ACCOUNT[name], s, p.day)) for s, u in p.lines)]
              for name, p in orders(total, ("Costco", "KeHE", "DPI"))]
    print(json.dumps({"claims": rated, "orders": placed}))
    sys.exit()
plans = {"without": orders(BASE), "with": orders(total)}
if sys.argv[1:] == ["--goods"]:
    cost, days = {p["sku"]: float(p["cogs_per_unit"]) for p in c.ALL_PRODUCTS}, defaultdict(float)
    for k, plan in plans.items():
        for _n, p in plan:
            days[str(p.day)] += (1 if k == "with" else -1) * sum(u * cost[s] for s, u in p.lines)
    print(json.dumps(days))
    sys.exit()
if sys.argv[1:] == ["--net"]:
    #: the ledger's cost of a size: A3.30's cost at 2025 prices (A3.01), at A9.16's index and A9.17's tariff, as pnl() costs a unit
    rows, clubs = {(r["kind"], r["j"]): float(r["cost"]) for r in F("price_list")()}, {x["kind"]: float(x["cost"]) for x in F("club_list")()}
    base = {p["sku"]: clubs[p["kind"]] if p["pack_format"] == "club" else rows[p["kind"], p["size_index"]] for p in c.ALL_PRODUCTS}
    terms = {"index": G9("_cost_index")(), "tariff": G9("TARIFF"), "days held": G9("DIO"), "supplier days": G9("DPO"), "days to pay": G9("DAYS_TO_PAY"),
             "A4.01": G9("OPDED"), "card": [{k: float(v) for k, v in G9("trade_rate_card")(t).items()} for t in range(3)]}
    out, cash = defaultdict(float), defaultdict(float)
    for k, plan in plans.items():
        for name, p in plan:
            t, sign = min(max(p.day.year - YEARS[0], 0), 2), 1 if k == "with" else -1
            level = terms["index"][t] * (1 + terms["tariff"][t])
            pays = p.day + timedelta(terms["supplier days"] - terms["days held"][t])
            out[str(pays)] += sign * sum(u * base[s] for s, u in p.lines) * level
            worth = sum(u * float(c.wholesale_price(ACCOUNT[name], s, p.day)) for s, u in p.lines)
            cash[str(p.day + timedelta(terms["days to pay"][name]))] += sign * worth * (1 - terms["card"][t][name] - terms["A4.01"][t])
    print(json.dumps({"goods": out, "cash": cash, "terms": terms}))
    sys.exit()
quarter, weekly, month = {}, {}, {}
for k, plan in plans.items():
    q, m, by = defaultdict(float), defaultdict(float), defaultdict(lambda: defaultdict(float))
    for name, p in plan:
        worth = sum(u * float(c.wholesale_price(ACCOUNT[name], s, p.day)) for s, u in p.lines)
        q[p.day.year, (p.day.month + 2) // 3] += worth
        m[p.day.year, p.day.month] += worth
        for s, u in p.lines:
            by[s, p.day.year][p.day.isocalendar()[:2]] += u
    quarter[k], month[k] = q, m
    weekly[k] = {x: np.pad(list(v.values()), (0, max(0, 52 - len(v)))) for x, v in by.items()}
    print(f"   {k:8} {len(plan):,} POs, {sum(len(p.lines) for _, p in plan):,} lines; a size-week's units over its year's mean: "
          f"spread {statistics.median(v.std() / v.mean() for v in weekly[k].values()):.2f}, largest "
          f"{statistics.median(v.max() / v.mean() for v in weekly[k].values()):.2f} (median size-year)")
print("   dollars by year:", {y: [f"{sum(v for (a, _q), v in quarter[k].items() if a == y):,.0f}" for k in plans] for y in YEARS})
moved = {q: quarter["with"][q] / quarter["without"][q] - 1 for q in sorted(quarter["with"])}
print("   dollars by quarter, with over without:", {f"{y}Q{q}": f"{v:+.1%}" for (y, q), v in moved.items()})
run, worst = 0.0, (0.0, None)
for x in sorted(month["with"]):
    run += month["with"][x] - month["without"][x]
    if x <= (2024, 11):
        print(f"     {x[0]}-{x[1]:02d} ordered dollars, with less without {month['with'][x] - month['without'][x]:10,.0f}, to date {run:10,.0f}")
        worst = min(worst, (run, x), key=lambda g: g[0])         # a first month that moves nothing ties with the start
    if x == (2024, 11):
        print(f"   ordered dollars to 2024-11, with less without: {run:,.0f}; lowest running gap {worst[0]:,.0f} at {worst[1]}")
size = lambda x, t: np.array([sum(x[bn][i, YEAR == t].sum() for bn in x) for i in range(len(SKUS))])  # noqa: E731
print("   units a size sells in a year, with over without: median and largest move",
      [(f"{np.median(np.abs(r)):.1%}", f"{np.abs(r).max():.1%}") for r in
       ((size(total, t)[size(BASE, t) > 0] / size(BASE, t)[size(BASE, t) > 0] - 1) for t in range(3))])
print("   all chains' scan units, a week with over without: lowest and highest",
      [f"{x:+.1%}" for x in (lambda r: (r.min(), r.max()))(sum(total[k].sum(0) for k in total) / sum(BASE[k].sum(0) for k in BASE) - 1)])
ordered = {k: [sum(u for _n, p in plan if p.day.year == y for _s, u in p.lines) for y in YEARS] for k, plan in plans.items()}
print("   units ordered by year, with over without:", [f"{x / z - 1:+.2%}" for x, z in zip(ordered["with"], ordered["without"])])
worst = []
for y in range(3):
    for m in range(1, 13):
        on = np.array([w.year == YEARS[y] and w.month == m for w in WEEKS])
        worst.append((sum(total[k][:, on].sum() for k in total) / sum(BASE[k][:, on].sum() for k in BASE) - 1, YEARS[y], m))
pooled = [statistics.fmean(v for v, _y, m in worst if m == k) for k in range(1, 13)]
print(f"   a month's scan units, with over without: {min(worst)[0]:+.1%} in {min(worst)[1:]} to {max(worst)[0]:+.1%} in {max(worst)[1:]}; "
      f"the same month's mean over three years {min(pooled):+.1%} to {max(pooled):+.1%} (tests/season.py allows 3% before noise)")
unit_cost = {p["sku"]: float(p["cogs_per_unit"]) for p in c.ALL_PRODUCTS}      # the catalogue's cost, no inflation: a size-mix reading
goods = {k: [sum(u * unit_cost[s] for _n, p in plan if p.day.year == y and p.day <= date(2025, 12, 31) for s, u in p.lines) for y in YEARS] for k, plan in plans.items()}
to_hold = {k: sum(u * unit_cost[s] for _n, p in plan if p.day <= date(2024, 11, 30) for s, u in p.lines) for k, plan in plans.items()}
print("   goods in those orders at the catalogue's cost, with less without:", [f"{x - z:,.0f}" for x, z in zip(goods["with"], goods["without"])],
      f"to 2024-11-30: {to_hold['with'] - to_hold['without']:,.0f}")
