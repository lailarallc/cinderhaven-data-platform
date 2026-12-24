"""U11 slice 9: every billback and MCB claim as a deduction, right and wrong alike, inside its payment's trade allowance (owner queue
20261223-2245 point 3, and 20261223-2316, ruled by the reviewer, for owner review).

    python docs/sizing/all_claims.py [run seeds]        six run seeds, about four minutes a seed, three at a time

Everything twice: on the seeders' old payment days, and on A9.11's (docs/sizing/pay_days.py). The claims are the same under both.

The rule sized: claims are placed in claim-day order, all alike; each goes on its account's first payment from its day on that has room for it,
else the next; one that finds none before the ledger or the account ends is not written. A wrong rate is one whole row, a double-funded event is
two rows. How many claims roll, how far, how many land later than A4.30's 60 days after their event, and what is never placed, with its dollars; then A4.07's blend on the claims so placed, beside the same claims under the
rule before it (the wrong ones alone, first payment, no room asked). Expectations only: the events, their costs and the orders are
promo_response.py's. The payments' days and the wrong claims are made up here, DRAWS times a seed, so nothing printed is a count of what a world
injected. Shipped dollars are the orders' at A5.11's yearly fill, not its months."""
import json
import os
import random
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "docs" / "sizing")]
import dispute_validity as dv
import pay_days
import realism_bundle
import seed_disputes as sd
import seed_trade_claims as tc
from seed_error_injection import LEDGER_END
from seed_ladder import SHARE_ACCOUNT, cents

DRAWS = 40
RIGHT = "right"
NONE_LEFT, NO_ROOM, TOO_BIG = "no payment left", "every payment left is full", "more than any payment left could hold"


def world(seed):
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("promo_response.py")), "--claims"], capture_output=True, text=True, check=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    return json.loads(r.stdout.splitlines()[-1])


def made(claims, rng, rates):
    """[(day, event, copy, account, amount, reason, its errors' dollars)], every claim a row. Two errors on one claim are one row."""
    phantom, double, wrong_rate, over = rates
    for event, account, _sku, _first, last, funding, due in claims:
        day = date.fromisoformat(last) + timedelta(days=rng.randint(*tc.A430_LAG_DAYS) if funding == "mcb" else 0)
        u, bad = rng.random(), rng.random() < wrong_rate
        whole = due * (1 + over * bad)
        extra = (due * over,) * bad
        reason, wrong = (tc.PHANTOM, (due, *extra)) if u < phantom else (tc.WRONG, extra) if bad else (RIGHT, ())
        yield day, event, 0, account, whole, reason, wrong
        if phantom <= u < phantom + double:
            yield day, event, 1, account, due, tc.DOUBLE, (due,)


def place(rows, paid, allowance):
    """[(row, the payment's day or None, its first payment's day, why not)]. Reads a claim's day and amount, never its reason."""
    room = dict(allowance)
    for row in sorted(rows, key=lambda r: r[:3]):
        days = [p for p in paid[row[3]] if p[0] >= row[0]]
        lands = next((p for p in days if room[p[1]] >= row[4]), None)
        if lands:
            room[lands[1]] -= row[4]
        why = NONE_LEFT if not days else TOO_BIG if row[4] > max(allowance[p[1]] for p in days) else NO_ROOM
        yield row, lands and lands[0], days[0][0] if days else None, None if lands else why


def blend(seed, filed, pool, cap, b):
    """[(disputed $, recovered $)], a draw each, of the pool with these trade claims in the clerk's queue: (name, account, day, $). A claim's evidence takes as
    long to assemble under either rule: its delay is drawn on its own name."""
    out = []
    for draw, claims in enumerate(filed):
        every = dv.deductions(random.Random(draw), pool, False, b)
        every += [dict(id=f"T{i:06d}", key=f"T{i:06d}", type="trade claim", invalid=True, amount=v, day=day, account=a, retail=a.startswith("RET"),
                       ready=day + timedelta(days=sd.filing_delay(random.Random(f"{seed}-{draw}-{name}").random())))
                  for i, (name, a, day, v) in enumerate(claims)]
        queue = sd.file_queue(every, cap)
        out.append((sum(d["amount"] for d, _on in queue), sum(d["amount"] * dv.recovery(d, (on - d["day"]).days, dv.RULES[2], b)[1] for d, on in queue)))
    return out


def rate(pairs):
    return 100 * sum(p[1] for p in pairs) / sum(p[0] for p in pairs)


def spread(pairs):
    """The standard error of `rate`, in points."""
    k, mean = rate(pairs) / 100, statistics.fmean(p[0] for p in pairs)
    return 100 * statistics.stdev((y - k * x) / mean for x, y in pairs) / len(pairs) ** .5


def main(seeds):
    with ThreadPoolExecutor(3) as threads:
        worlds = list(threads.map(world, seeds))
    for clock in pay_days.CLOCKS:
        print(f"\n== payment days: {clock}")
        size(clock, seeds, worlds, realism_bundle.load())


def size(clock, seeds, worlds, b):
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    rates = tc._middle(g10("A418_PHANTOM")), tc._middle(g10("A418_DOUBLE")), g10("WRONG_RATE"), tc.overbilled(b)
    fill = [f / 100 for f in g10("A511_INTERNAL")]
    card = [b.constant("group9_ledger", "trade_rate_card")(t) for t in range(3)]
    pool, cap = dv.pools(b)["the registry's whole pool"], sd.month_capacity(b)
    rows, dollars, whole = defaultdict(float), defaultdict(float), defaultdict(list)
    waits = []
    for seed, w in zip(seeds, worlds):
        gross, pos, ends = defaultdict(float), defaultdict(list), {e: date.fromisoformat(last) for e, _a, _s, _f, last, *_ in w["claims"]}
        for account, day, value in w["orders"]:
            key = account, int(day[:4]), int(day[5:7])
            gross[key] += value * fill[min(max(key[1] - 2023, 0), 2)]
            pos[key].append((date.fromisoformat(day), cents(value)))
        allowance = {k: v * float(card[k[1] - 2023].get(SHARE_ACCOUNT[k[0]], card[k[1] - 2023]["Walmart"])) for k, v in gross.items() if k[1] <= 2025}
        n, rolled, mine, missed, unplaced, slow, late, before, after = Counter(), Counter(), [], Counter(), Counter(), Counter(), 0, [], []
        for draw in range(DRAWS):
            rng, days, paid = random.Random(f"{seed}-{draw}"), random.Random(f"{seed}-{draw}-days"), defaultdict(list)
            for k in sorted(allowance):
                day = pay_days.paid(clock, days, SHARE_ACCOUNT[k[0]], k[1], k[2], pos[k], b)
                if day and day <= LEDGER_END:
                    paid[k[0]].append((day, k))
            for v in paid.values():
                v.sort()
            old, new = [], []
            for (_d, event, copy, account, amount, reason, wrong), lands, first, why in place(made(w["claims"], rng, rates), paid, allowance):
                n[reason] += 1
                old += [(f"{event}-{copy}-{i}", account, first, v) for i, v in enumerate(wrong) if first]
                if why:
                    missed[why, reason] += 1
                    unplaced[why, account.split("-")[0]] += amount
                    continue
                if (lands - ends[event]).days > tc.A430_LAG_DAYS[1]:
                    slow[account.split("-")[0]] += 1
                    slow[account.split("-")[0], "$"] += amount
                if lands != first:
                    rolled[reason] += 1
                    mine.append((lands - first).days)
                    late += lands.year != first.year
                rows[account.split("-")[0], lands.year] += 1
                dollars[account.split("-")[0], lands.year] += amount
                if wrong:
                    new.append((f"{event}-{copy}-0", account, lands, sum(wrong)))
            before.append(old)
            after.append(new)
        waits += mine
        got = {k: blend(seed, v, pool, cap, b) for k, v in (("before", before), ("ruled", after))}
        for k, v in got.items():
            whole[k] += v
        print(f"seed {seed}: {sum(n.values()) / DRAWS:,.0f} claims a world, {sum(rolled.values()) / DRAWS:.2f} roll "
              f"({ {k: round(v / DRAWS, 2) for k, v in rolled.items()} }), {statistics.median(mine or [0]):.0f} days in the middle, {max(mine or [0])} at most, "
              f"{late / DRAWS:.2f} into another year; not written "
              f"{ {f'{why}, {r}': round(v / DRAWS, 2) for (why, r), v in sorted(missed.items())} }, $ "
              f"{ {f'{why}, {ch}': round(v / DRAWS) for (why, ch), v in sorted(unplaced.items())} }; "
              f"later than {tc.A430_LAG_DAYS[1]} days after the event "
              f"{ {ch: (round(slow[ch] / DRAWS, 2), round(slow[ch, '$'] / DRAWS)) for ch in ('RET', 'DIST')} } (claims, $); "
              f"A4.07's blend {', '.join(f'{k} {rate(v):.2f}%' for k, v in got.items())}", flush=True)
    print(f"all seeds: rolls {len(waits) / DRAWS / len(seeds):.2f} a world, {statistics.median(waits or [0]):.0f} days in the middle, {max(waits or [0])} at most; "
          f"blend {', '.join(f'{k} {rate(v):.2f}% (standard error {spread(v):.2f})' for k, v in whole.items())}")
    for ch in ("RET", "DIST"):
        print(f"every claim, {ch:5}" + "".join(f"  {y}: {rows[ch, y] / DRAWS / len(seeds):6.1f} rows ${dollars[ch, y] / DRAWS / len(seeds):11,.0f}" for y in (2023, 2024, 2025)))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main([int(s) for s in sys.argv[1:]] or list(range(6)))
