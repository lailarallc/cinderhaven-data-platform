"""U11, before slice 6a: what correcting the product file to A2.14 moves in costing (owner queue ruling 20261223-0040, part 3
condition 1). Offline, about a minute:

    python docs/sizing/product_file_costing.py

seed_costing.py reads case pack, case weight and case dimensions from raw.product_master, blanks included, to shape freight a unit.
This runs its own build_product_costs on made-up product files and reads fully loaded cost over gross by channel, A3.02's quantity.

The files are drawn here, from registry rates, on a stream no seeder has: means and ranges over many files, never the world's own
profile (an aggregate of truth is truth, DECISIONS 2026-11-09). Volumes are expectations: A5.38's dollars, shared over the sizes each
account's doors list, by their registered pace. Own site, Amazon and small accounts have no shelf log, so they take every size at its
national pace. No row says how wrong a wrong case pack is: twice and half are examples, not rates.
"""
import contextlib
import io
import random
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation")]
import realism_bundle
import seed_config as c
import seed_costing as sc
import seed_shared
import shelf_plan
from seed_ladder import MILLION, SHARE_ACCOUNT, account_dollars

B = realism_bundle.load()
g9 = lambda n: B.constant("group9_ledger", n)  # noqa: E731
FILES, STREAM = 1000, 20261223
YEARS = range(3)
CHANNEL = {"WF": "Whole Foods", "Kroger": "Kroger/Regional", "Regional": "Kroger/Regional"}
MADE = g9("COST_MANUFACTURED")
LAYERS = (sc.FREIGHT_IN_A_JAR / MADE, sc.OVERHEAD_A_JAR / MADE)
PATH = sc.cost_path(B)
SIZES = {p["sku"]: p for p in c.ALL_PRODUCTS}
FROM = {s: p["available_from"] for s, p in SIZES.items()}


def shelves() -> dict:
    """{(account id, year, size): door-days x pace}, off the seeders' own shelf log."""
    rows, kept = {}, seed_shared.copy_rows
    seed_shared.copy_rows = lambda _cur, table, _cols, data: rows.__setitem__(table, data)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
            seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    finally:
        seed_shared.copy_rows = kept
    cat, factor, _ = shelf_plan.velocity()
    door = {s["store_id"]: s for s in stores}
    out = defaultdict(float)
    for sku, store, since, gone in rows["raw.distribution_log"]:
        s = door[store]
        pace = cat.get(sku, 1.0) * factor.get((sku, s["banner"]), 1.0)
        for y in YEARS:
            a, z = date(c.WINDOW_START.year + y, 1, 1), date(c.WINDOW_START.year + y, 12, 31)
            days = (min(z, gone or z) - max(a, since)).days
            if days > 0:
                for seller in {s["retailer_id"] or s["distributor_id"]} | ({"DIST-UNFI"} if s["retailer_id"] == "RET-WHOLEFOODS" else set()):
                    out[seller, y, sku] += days * pace
    return out


def volumes() -> tuple[dict, dict]:
    """({(channel, year, size): units}, {(channel, year): gross dollars})."""
    units, gross, weight = defaultdict(float), defaultdict(float), shelves()
    cat = shelf_plan.velocity()[0]

    def sell(channel, y, dollars, mix, price):
        whole = sum(w * price(s) for s, w in mix.items())
        gross[channel, y] += dollars
        for s, w in mix.items():
            units[channel, y, s] += dollars * w / whole

    for y in YEARS:
        day = date(c.WINDOW_START.year + y, 7, 1)
        for account, name in SHARE_ACCOUNT.items():
            mix = {s: w for (a, t, s), w in weight.items() if (a, t) == (account, y)}
            dollars = account_dollars(name, y, B)
            if dollars and mix:
                sell(CHANNEL.get(name, name), y, dollars, mix, lambda s, a=account, d=day: c.wholesale_price(a, s, d))
        every = {s: w for s, w in cat.items() if FROM[s] <= day < c.DISCONTINUED.get(s, date.max) and SIZES[s]["pack_format"] != "club"}
        sell("own site and Amazon", y, g9("GROSS")[y] * g9("S_DTC") * MILLION, every, lambda s: float(SIZES[s]["msrp"]))
        small = next(k for k in g9("SHARE") if "mall" in k)
        sell("small accounts", y, account_dollars(small, y, B), every, lambda s, d=day: c.wholesale_price("RET-WHOLEFOODS", s, d))
    return units, gross


def clean() -> dict:
    return {s: dict(case_pack_qty=p["case_pack_qty"], case_weight_lbs=p["case_weight_lbs"], case_length_in=p["case_dims"][0],
                    case_width_in=p["case_dims"][1], case_height_in=p["case_dims"][2], cogs_per_unit=p["cogs_per_unit"])
            for s, p in SIZES.items()}


DIMS = ("case_length_in", "case_width_in", "case_height_in")


def blank_dims(p, _r):
    p.update(dict.fromkeys(DIMS))


def pack(times):
    def hit(p, _r):
        p["case_pack_qty"] = max(1, round(p["case_pack_qty"] * times))
    return hit


def off_dims(p, r):
    """A2.13's "dims +/-5-15%", each side apart."""
    for k in DIMS:
        p[k] *= 1 + r.choice((-1, 1)) * r.uniform(0.05, 0.15)


#: the product file before slice 6a: each field blank on its own, and a wrong check digit on 2% of sizes
OLD_MISSING = {"case_length_in": 0.12, "case_width_in": 0.12, "case_height_in": 0.12, "unit_weight_lbs": 0.08, "case_weight_lbs": 0.08,
               "brand_owner": 0.02, "country_of_origin": 0.03, "subcategory": 0.10}


def main_profile(p, r):
    """What main planted before slice 6a."""
    for k, rate in OLD_MISSING.items():
        if r.random() < rate and k in p:
            p[k] = None


MIX = {k: v / 100 for k, v in c.A214_MIX.items()}
CLASSES = {
    "main's file today": (1.0, main_profile),
    "A2.14 dimensions, all blank": (MIX["dimensions"], blank_dims),
    "A2.14 dimensions, all wrong": (MIX["dimensions"], off_dims),
    "A2.14 wrong case pack, twice": (MIX["case_pack"], pack(2)),
    "A2.14 wrong case pack, half": (MIX["case_pack"], pack(.5)),
    "A2.14 wrong net content": (MIX["net_content"], lambda _p, _r: None),
}


def freight(products, shipped) -> dict:
    """seed_costing's own freight-in a unit at standard."""
    return sc.build_product_costs(products, shipped, None, PATH, LAYERS, {})[3]


def main() -> None:
    units, gross = volumes()
    shipped = defaultdict(float)
    for (_, _, s), n in units.items():
        shipped[s] += n
    channels = sorted({ch for ch, _ in gross})
    std = {s: float(p["cogs_per_unit"]) for s, p in SIZES.items()}

    def read(f) -> dict:
        """{(channel, year): loaded cost, % of gross}, and the year's freight-in dollars."""
        out = {}
        for y in YEARS:
            for ch in channels:
                if gross[ch, y]:
                    out[ch, y] = 100 * PATH[y] * sum(n * (std[s] * (1 + LAYERS[1]) + f[s]["per_unit"]) for (k, t, s), n in units.items()
                                                    if (k, t) == (ch, y)) / gross[ch, y]
            out["$", y] = PATH[y] * sum(n * f[s]["per_unit"] for (_, t, s), n in units.items() if t == y)
            out["%", y] = 100 * PATH[y] * sum(n * (std[s] * (1 + LAYERS[1]) + f[s]["per_unit"]) for (_, t, s), n in units.items()
                                              if t == y) / sum(v for (_, t), v in gross.items() if t == y)
        out["penalty"] = sum(shipped[s] * f[s]["penalty"] for s in f)
        out["window"] = sum(shipped[s] * f[s]["per_unit"] for s in f)
        return out

    base_f = freight(clean(), shipped)
    base = read(base_f)
    print("LOADED COST OVER GROSS BY CHANNEL, 2025, a file with nothing wrong (offline volumes), %")
    print("  " + ", ".join(f"{ch} {base[ch, 2]:.2f}" for ch in channels if (ch, 2) in base) + f"; all {base['%', 2]:.2f}")
    print(f"  freight-in at standard, window ${base['window']:,.0f}; by year at actual " + " / ".join(f"${base['$', y]:,.0f}" for y in YEARS))
    for name, (rate, hit) in CLASSES.items():
        r, got = random.Random(STREAM), defaultdict(list)
        for _ in range(FILES):
            file = clean()
            for p in file.values():
                if r.random() < rate:
                    hit(p, r)
            for k, v in read(freight(file, shipped)).items():
                got[k].append(v - base[k])
        band = lambda k: (statistics.mean(got[k]), statistics.quantiles(got[k], n=20)[0], statistics.quantiles(got[k], n=20)[-1])  # noqa: E731,B023
        print(f"\n{name.upper()} ({100 * rate:.0f}% of sizes): change from that file, mean and the middle 90% of {FILES} files")
        for ch in channels:
            if (ch, 2) in base:
                m, lo, hi = band((ch, 2))
                print(f"  {ch:<22}{m:>+8.3f} pt   {lo:+.3f} to {hi:+.3f}")
        m, lo, hi = band(("%", 2))
        print(f"  {'every channel':<22}{m:>+8.3f} pt   {lo:+.3f} to {hi:+.3f}")
        for y in YEARS:
            m, lo, hi = band(("$", y))
            print(f"  freight-in {c.WINDOW_START.year + y} at actual{m:>+10,.0f} $   {lo:+,.0f} to {hi:+,.0f}")
        print(f"  whole window at standard {statistics.mean(got['window']):+,.0f} $; bad-data penalty {statistics.mean(got['penalty']):,.0f} $")

    print("\nONE SIZE HIT ALONE, the rest right: freight-in a unit against its right value, and landed cost against its lowest list price")
    low = {s: min((c.wholesale_price(a, s, date(c.WINDOW_START.year + y, 7, 1)), PATH[y]) for a in SHARE_ACCOUNT for y in YEARS
                  if c.takes(a, SIZES[s]) and FROM[s] <= date(c.WINDOW_START.year + y, 7, 1) and (SHARE_ACCOUNT[a], y) not in {("DPI", 1), ("DPI", 2)})
           for s in SIZES if FROM[s] <= date(c.WINDOW_END.year, 1, 1) - timedelta(days=184)}
    landed = lambda s, f: low[s][1] * (std[s] * (1 + LAYERS[1]) + f[s]["per_unit"])  # noqa: E731
    near = min(low, key=lambda s: low[s][0] - landed(s, base_f))
    print(f"  the closest size, {near}, lands ${low[near][0] - landed(near, base_f):.2f} under it")
    print(f"  right file: {sum(landed(s, base_f) >= low[s][0] for s in low)} of {len(low)} sizes at or above their lowest price")
    alone = {"main's blank case weight": (0, lambda p, _r: p.update(case_weight_lbs=None))} | {k: v for k, v in CLASSES.items() if k != "main's file today"}
    for name, (_, hit) in alone.items():
        ratio, over = [], 0
        for s in low:
            file = clean()
            hit(file[s], random.Random(f"{STREAM} {s}"))
            f = freight(file, shipped)
            ratio.append(f[s]["per_unit"] / base_f[s]["per_unit"])
            over += landed(s, f) >= low[s][0]
        print(f"  {name:<34}x{min(ratio):.2f} to x{max(ratio):.2f}; landed at or above its lowest price at {over} of {len(low)} sizes")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
