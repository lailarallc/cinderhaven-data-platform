"""Until 2026-12-24 bucket 3 drew the day again when it refused an order (owner queue 20261224-0155). What drawing the day once changes; sized before
seed_deductions.land was built, so both rules are written out here.

    python docs/sizing/spike_day.py          about ten minutes, four processes; prints only

Made-up worlds: the two wholesale seeders' own main() on tests/po_world.py's made-up sales, with the season on them, on run seeds that are already spent.
No database, no built world, nothing from truth. In each world bucket 3 is drawn again DRAWS times under each rule on the same amounts, so whatever
differs between the two is where and when a deduction lands. Bucket 1, the partners' own errors, is placed by the same code and is not sized apart.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import random
import statistics
import subprocess
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation")]
import seed_deductions as sd  # noqa: E402
from seed_config import WINDOW_END, WINDOW_START  # noqa: E402
from seed_ladder import CENTS, PERCENT, cents  # noqa: E402

SEEDS, DRAWS, AT_ONCE = range(3100, 3116), 40, 4       # spent on 2026-12-24 (owner queue 20261224-0155): fit for a sizing, never for a gate
RULES = ("day again", "day once")
CHANNELS = ("retailer", "distributor")
YEARS = range(WINDOW_START.year, WINDOW_START.year + 3)


def placed(rule: str, seed: str, orders, taken, used, base, b) -> tuple[list[tuple], Counter]:
    """(bucket 3's rows as seed_deductions.bucket_rows gives them, {(what, type, year): amounts}) under one rule. Amounts are on a stream of their own."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mix, share = g10("within_bucket_mix")()["mix"]["b3"], g10("bucket_split")()["operational"][2]
    orders = sorted(orders, key=lambda o: (o[2], o[0]))
    shipped, value = [o[2] for o in orders], [cents(o[3]) for o in orders]
    room, upto = [v - cents(used.get(o[0], 0)) for o, v in zip(orders, value)], [0, *accumulate(value)]
    sized, rng, out, seen = random.Random(f"{seed}:amounts"), random.Random(f"{seed}:places"), [], Counter()
    for y, rate in zip(YEARS, g10("OPDED")):
        days = [date(y, 1, 1) + timedelta(days=i) for i in range((min(date(y + 1, 1, 1), WINDOW_END + timedelta(days=1)) - date(y, 1, 1)).days)]
        for kind, part in mix.items():
            lo, hi = sd.LAG.get(kind, sd.SHORTAGE)
            span = [(bisect_left(shipped, d - timedelta(days=hi)), bisect_right(shipped, d - timedelta(days=lo))) for d in days]
            weight = [sd._day_weight(d, g10("A719_SPIKE")) if j > i else 0.0 for d, (i, j) in zip(days, span)]
            for _, amount in sd.amounts(sized, round(base[y] * CENTS * rate * share / PERCENT * part / PERCENT), g10("A1017_MEAN")[kind], g10("A1017_BAND")[kind],
                                     g10("P10_P90_Z")):
                fits = lambda k: room[k] >= amount and (orders[k][0], kind) not in taken  # noqa: E731, B023
                still, orders_tried, days_tried = list(weight), 0, 0
                while True:
                    n = rng.choices(range(len(days)), weights=still)[0]
                    i, j = span[n]
                    days_tried += 1
                    if rule == "day again":
                        k = bisect_right(upto, rng.uniform(upto[i], upto[j]), i, j) - 1
                        orders_tried += 1
                        if fits(k):
                            break
                    elif free := [k for k in range(i, j) if fits(k)]:
                        k = rng.choices(free, weights=[value[k] for k in free])[0]
                        orders_tried += 1 + (rng.random() < 1 - sum(value[k] for k in free) / (upto[j] - upto[i]))
                        break
                    else:
                        still[n] = 0.0
                seen["amounts", kind, y] += 1
                seen["second order", kind, y] += orders_tried > 1
                seen["second day", kind, y] += days_tried > 1
                room[k] -= amount
                out.append((orders[k][0], kind, amount / CENTS, days[n]))
    return out, seen


def multiples(rows) -> dict[str, float]:
    """{type or ALL, year, months}: the months' deductions a month over the average month's."""
    n, got = Counter((k, d.year) for _, k, _, d in rows), Counter((k, d.year, d.month) for _, k, _, d in rows)
    out = {}
    for y in YEARS:
        for name in ("every type", "short_ship"):
            kinds = {k for k, _ in n if name in (k, "every type")}
            total = sum(n[k, y] for k in kinds)
            for m in (1, 2):
                out[f"{name}|{y}|{m}"] = 12 * sum(got[k, y, m] for k in kinds) / total
    return out


def child() -> None:
    import po_world
    import pytest
    import realism_bundle
    import spike_expectation
    b, asked, drawn = realism_bundle.load(), [], sd.structural

    def kept(rng, orders, others, real, base, _b):
        used = defaultdict(float)
        for o, _, v in others:
            used[o] += v
        asked.append((list(orders), set(real), used, dict(base)))
        return drawn(rng, orders, others, real, base, _b)
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(io.StringIO()):
        mp.setattr(spike_expectation, "FIRST_SEED", SEEDS[0])      # the made-up sales these figures were read on
        mp.setattr(po_world, "_plan", spike_expectation.seasonal_plan)
        mp.setattr(sd, "structural", kept)
        world = po_world.build(mp)
    out = defaultdict(list)
    for ch, (orders, real, used, base) in zip(CHANNELS, asked, strict=True):
        account = {r["order_id"]: r[f"{ch}_id"] for r in world[f"raw.{ch}_orders"]}
        value = {o[0]: o[3] for o in orders}
        for rule in RULES:
            for stream in ("own", "shared"):          # a world's own draws, and the same draws in every world
                spikes, seen, per, acc, sizes = defaultdict(list), Counter(), defaultdict(list), Counter(), []
                carried = Counter()                        # dollars by type on the orders that lose over half
                for i in range(DRAWS if stream == "own" else 20):
                    rows, s = placed(rule, f"{os.environ['CINDERHAVEN_RUN_SEED'] if stream == 'own' else ''}{ch}{i}", orders, real, used, base, b)
                    for k, v in multiples(rows).items():
                        spikes[k].append(v)
                    if stream == "shared":
                        continue
                    seen += s
                    sizes.append(sorted((k, d.year, v) for _, k, v, d in rows))
                    for name in ("every type", "short_ship"):
                        on = Counter()
                        for o, k, v, _ in rows:
                            if name in (k, "every type"):
                                on[o] += v
                        shares = sorted(v / value[o] for o, v in on.items())
                        half = [o for o, v in on.items() if v > value[o] / 2]
                        per[f"{name}|orders over half"].append(len(half))
                        for _, k, v, _ in (r for r in rows if name == "every type" and r[0] in half):
                            carried[k] += v
                        if stream == "own" and name == "every type":     # over ALL orders, not only those that lose over half (owner queue 20261224-0540)
                            twice = {(o, k) for (o, k), n in Counter((o, k) for o, k, _, _ in rows).items() if n > 1}
                            per["all|deductions"].append(len(rows))
                            per["all|two or more"].append(sum(n > 1 for n in Counter(o for o, *_ in rows).values()))
                            per["all|a type twice"].append(len({o for o, _ in twice}))
                            for t in {k for _, k, _, _ in rows}:
                                per[f"twice|{t}"].append(sum(k == t for _, k in twice))
                        if half:
                            mine = {o: [(k, v) for x, k, v, _ in rows if x == o] for o in half}
                            stacks = [m for o, m in mine.items() if max(v for _, v in m) <= value[o] / 2]
                            per[f"{name}|stacks"].append(len(stacks))
                            per[f"{name}|in the stacks"].append(sum(map(len, stacks)))
                            per[f"{name}|with a type twice"].append(sum(len({k for k, _ in m}) < len(m) for m in stacks))
                            per[f"{name}|mostly one type"].append(sum(max(sum(v for k, v in m if k == t) for t, _ in m) > sum(v for _, v in m) / 2
                                                                      for m in stacks))
                            per[f"{name}|their value"].append(statistics.median(value[o] for o in half))
                            per[f"{name}|on one deduction"].append(statistics.fmean(max(v for x, _, v, _ in rows if x == o) > value[o] / 2 for o in half))
                        for what, x in (("middle", shares[len(shares) // 2]), ("99th", shares[len(shares) * 99 // 100]), ("largest", shares[-1]),
                                        ("orders with any", len(shares) / len(value))):
                            per[f"{name}|{what}"].append(x)
                    for o, k, v, _ in rows:
                        acc[k, account[o]] += v / DRAWS
                if stream == "own":
                    per["every order"].append(len(value))
                key = f"{rule}|{ch}|{stream}"
                out[key] = {"spikes": {k: [statistics.fmean(v), statistics.stdev(v)] for k, v in spikes.items()}, "seen": [[*k, n] for k, n in seen.items()],
                            "per": {k: statistics.fmean(v) for k, v in per.items()}, "accounts": [[*k, v] for k, v in acc.items()],
                            "carried": dict(carried)}
                if stream == "own":
                    out["sizes|" + key] = hash(str(sizes))
        if out[f"sizes|day again|{ch}|own"] != out[f"sizes|day once|{ch}|own"]:
            raise SystemExit("the two rules did not place the same amounts")
    print(json.dumps(out))


def one(seed: int) -> dict:
    r = subprocess.run([sys.executable, __file__, "--world"], capture_output=True, text=True, env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise SystemExit(f"seed {seed}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def main() -> None:
    with ThreadPoolExecutor(AT_ONCE) as pool:
        worlds = list(pool.map(one, SEEDS))
    avg = statistics.fmean
    print(f"{len(worlds)} made-up worlds, {DRAWS} draws of bucket 3 in each, the same amounts under both rules")
    print("\n1. AMOUNTS THAT DREW A SECOND ORDER, AND A SECOND DAY, % (day again / day once)")
    kinds = sorted({k for w in worlds for _, k, _, _ in w["day once|retailer|own"]["seen"]})
    for what in ("second order", "second day"):
        print(f"\n  {what:<24}" + "".join(f"{c[:6]} {y}".rjust(16) for c in CHANNELS for y in YEARS))
        for k in kinds:
            cells = []
            for c in CHANNELS:
                for y in YEARS:
                    pair = []
                    for rule in RULES:
                        n = Counter()
                        for w in worlds:
                            for x, kind, year, v in w[f"{rule}|{c}|own"]["seen"]:
                                n[x] += v * (kind == k and year == y)
                        pair.append(100 * n[what] / n["amounts"])
                    cells.append(f"{pair[0]:.1f} / {pair[1]:.2f}".rjust(16))
            print(f"  {k:<24}" + "".join(cells))
    print("\n2. BUCKET 3 OVER THE ORDER'S VALUE, among orders that carry any, % (average of each draw's; day again / day once)")
    for name in ("every type", "short_ship"):
        for c in CHANNELS:
            print(f"  {name:<12}{c:<14}" + "".join(
                f"{x}: " + " / ".join(f"{100 * avg(w[f'{r}|{c}|own']['per'][f'{name}|{x}'] for w in worlds):.2f}" for r in RULES) + "   "
                for x in ("orders with any", "middle", "99th", "largest")))
    print("  Orders that lose over half their value, three years: how many, the middle one's value, and how many lose it to one deduction, %")
    for c in CHANNELS:
        print(f"    {c:<14}" + "   ".join(f"{r}: " + ", ".join(f"{m * avg(w[f'{r}|{c}|own']['per'][f'every type|{x}'] for w in worlds):,.0f}" for x, m in (
            ("orders over half", 1), ("their value", 1), ("on one deduction", 100))) for r in RULES))
        print("      of all orders, and those that take several to pass half: " + "   ".join(
            f"{r}: " + ", ".join(f"{avg(w[f'{r}|{c}|own']['per'][x] for w in worlds):,.1f} {y}" for x, y in (
                ("every order", "orders"), ("every type|stacks", "by a stack"), ("every type|with a type twice", "of them with a type twice"),
                ("every type|mostly one type", "mostly one type's dollars"))) for r in RULES))
        got = {r: sum((Counter(w[f"{r}|{c}|own"]["carried"]) for w in worlds), Counter()) for r in RULES}
        print("      by type, % of the dollars on them: " + ", ".join(
            f"{k} " + " / ".join(f"{100 * got[r][k] / got[r].total():.0f}" for r in RULES) for k, _ in got["day once"].most_common()))
    print("\n  ALL ORDERS, three years, average of each draw's (day again / day once)")
    for c in CHANNELS:
        got = {r: {x: avg(w[f"{r}|{c}|own"]["per"].get(x, 0) for w in worlds) for x in ("every order", "all|deductions", "all|two or more", "all|a type twice",
               "every type|stacks", "every type|in the stacks", *(f"twice|{k}" for k in kinds))} for r in RULES}
        print(f"    {c:<14}" + "   ".join(f"{t}: " + " / ".join(f"{got[r][x]:,.0f}" + (f" ({100 * got[r][x] / got[r]['every order']:.1f}%)" if x != "all|deductions" else "")
                                                             for r in RULES) for x, t in (("all|deductions", "bucket 3's deductions"),
                                                                                          ("all|two or more", "orders with two or more"),
                                                                                          ("all|a type twice", "orders with one type twice or more"))))
        print("      deductions on an order that takes a stack to pass half: " + " / ".join(f"{got[r]['every type|in the stacks'] / got[r]['every type|stacks']:.1f}" for r in RULES))
        print("      orders with it twice or more, by type: " + ", ".join(
            f"{k} " + " / ".join(f"{got[r][f'twice|{k}']:,.1f}" for r in RULES) for k in sorted(kinds, key=lambda k: -got["day once"][f"twice|{k}"])))
    print("\n3. EACH TYPE'S DOLLARS BY ACCOUNT, % of the type's in its channel over three years (day again / day once)")
    for c in CHANNELS:
        got = {r: Counter() for r in RULES}
        for r in RULES:
            for w in worlds:
                for k, a, v in w[f"{r}|{c}|own"]["accounts"]:
                    got[r][k, a] += v
        names = sorted({a for _, a in got["day once"]})
        print(f"  {c:<22}" + "".join(f"{a[-14:]:>16}" for a in names))
        for k in kinds:
            print(f"  {k:<22}" + "".join(" / ".join(f"{100 * got[r][k, a] / sum(got[r][k, x] for x in names):.1f}" for r in RULES).rjust(16) for a in names))
    for stream, title in (("own", "4. JANUARY AND FEBRUARY OVER THE AVERAGE MONTH, each world on its own draws: mean (standard error; one world's stray)"),
                          ("shared", "   THE SAME, every world on the SAME 20 draws, as the question's table was made")):
        print("\n" + title)
        for name in ("every type", "short_ship"):
            for c in CHANNELS:
                for y in (2024, 2025):
                    cells = []
                    for r in RULES:
                        v = [avg(w[f"{r}|{c}|{stream}"]["spikes"][f"{name}|{y}|{m}"][0] for m in (1, 2)) for w in worlds]
                        cells.append(f"{r}: {avg(v):.3f} ({statistics.stdev(v) / len(v) ** 0.5:.3f}; {statistics.stdev(v):.3f})")
                    print(f"  {name:<12}{c:<13}{y}  " + "   ".join(cells))
    print("\n5. 2023, JANUARY AND FEBRUARY APART, over the average month (day again / day once)")
    for name in ("every type", "short_ship"):
        for c in CHANNELS:
            print(f"  {name:<12}{c:<13}" + "   ".join(f"{t}: " + " / ".join(
                f"{avg(w[f'{r}|{c}|own']['spikes'][f'{name}|2023|{m}'][0] for w in worlds):.2f}" for r in RULES) for m, t in ((1, "January"), (2, "February"))))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    child() if sys.argv[1:] == ["--world"] else main()
