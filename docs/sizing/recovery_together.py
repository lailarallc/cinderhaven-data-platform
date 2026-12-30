"""U11's close, run R3: what a dispute recovers with the evidence score, the owner's validity rule and the trade claims together, and what
that does to A4.07, A4.08, A4.09, A6.15, A9.02's well-run brand and A9.08.

    python docs/sizing/recovery_together.py          on GitHub, about ten minutes

Expectations only: dispute_validity.py's made-up deductions at the registry's rates, seed_disputes' own clerk, promo_claims.py's claims as ruled.
No database, no built world, no drawn error. The claims' dollars and counts are read from promo_response.py on the calendar as it stands,
never typed. A rate, band or centre is changed nowhere, and nothing is fitted: the vendored ledger is read with four rates swapped in memory.

The three pieces, each on or off, so a move can be named:
- validity: the owner's option 1, every deserved deduction on weak evidence (2026-12-20 and 2026-12-23);
- score: A4.34's product shares on the corrected file, 87.4 / 12.1 / 0.5 (DECISIONS, slice 6a), for 63.7 / 34.6 / 1.7;
- claims: A4.31's wrong trade claims, one a wrong event at its own event's cost (owner queues 20261223-2022 and 2316).

How the rows read it: A4.08 and A4.09 are group 10's own functions, bucket 1 at what a partner's error recovers, trade claims included, and
buckets 2 and 3 at what a deserved deduction recovers. A4.08's achievable has no bucket-3 term, so its gain is printed with today's term taken
off as well.

Two readings of the owner's words on deserved deductions, side by side, all three pieces on; neither is chosen here:
- `weak`: every deserved deduction on A4.07's weak weights, structural ones (bucket 3) included, as seed_disputes builds it;
- `settled`: bucket 2 at the 15% A4.08 is signed on, structural ones at nothing. The blend is printed with them filed and lost, and with them
  never filed, the clerk's time going to the rest.

Achievable is good papers and no queue: A4.34's delays on A4.07's weights. Neither the score nor the claims are in it.
"""
import json
import os
import random
import statistics
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import timedelta
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dispute_validity as dv
import promo_claims as pc
import realism_bundle
import seed_disputes as sd

QUEUES, SEEDS, AT_ONCE = 48, 12, 4
SCORE = [87.4, 12.1, 0.5]                                            # DECISIONS, slice 6a: the corrected file's products, strong / moderate / weak
SETTLES = 0.15                                                       # A4.08, signed: bucket 2's settlement, a share of filed dollars
PARTNER = "partner's"
OFF, ON = dv.RULES[0], dv.RULES[2]
ALL = (True, True, True)
STEPS = {"with validity": (True, False, False), "and the score": (True, True, False), "and the claims: all three": ALL}
SETTLED = "all three, settled reading"


class Scored:
    """The bundle with A4.34's product shares swapped."""
    def __init__(self, b):
        self._b = b

    def __getattr__(self, name):
        return getattr(self._b, name)

    def constant(self, module, name):
        return SCORE if name == "A434_DATA" else self._b.constant(module, name)


def basis(b) -> None:
    """Stop on a ledger signed since: the run is of A4.08's rate and A4.34's products before 2026-12-29."""
    if b.constant("group10_floors", "A434_DATA") == SCORE or b.constant("group10_floors", "B2_SETTLE") != SETTLES:
        raise SystemExit("A4.08 and A4.34 are signed on this run's own result: nothing is run")


def flow():
    """promo_claims' FLOW and EVENTS, the mean of the run seeds promo_response.py's headline uses."""
    def headline(seed):
        r = subprocess.run([sys.executable, str(Path(__file__).with_name("promo_response.py")), "--headline"], capture_output=True, text=True, check=True,
                           env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        return json.loads(r.stdout.splitlines()[-1])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(headline, range(SEEDS)))
    mean = lambda k, t: statistics.fmean(f[k][t] for f in found)  # noqa: E731
    return (tuple((1e3 * mean("billback and MCB, $000", t), 1e3 * mean("of it MCB, $000", t)) for t in range(3)),
            tuple((mean("billback events", t), mean("MCB windows", t)) for t in range(3)))


def marked(parts):
    """dispute_validity's whole pool, three rows a type in bucket order, with a structural row's `invalid` None for False: as false, and told apart."""
    assert all(p[2] == (i % 3 == 0) for i, p in enumerate(parts))
    return [(t, k, None if i % 3 == 2 else invalid, *rest) for i, (t, k, invalid, *rest) in enumerate(parts)]


def structural(d):
    return d["invalid"] is None


def settled(every, filed, scored, b):
    """The `settled` reading of the three pieces together: {("$" or "back", "lost" or "not filed", "all" or year): dollars}, and what each files."""
    got = defaultdict(float)
    kept = sd.file_queue([d for d in every if not structural(d)], sd.month_capacity(b))
    for way, queue in (("lost", filed), ("not filed", [(d, (day - d["day"]).days, day.year) for d, day in kept])):
        for d, days, year in queue:
            share = dv.recovery(d, days, ON, scored)[1] if d["invalid"] else 0 if structural(d) else SETTLES
            got["n", way] += 1
            got["n structural", way] += structural(d)
            for k in ("all", year) + ((PARTNER,) if d["invalid"] else ()):
                got["$", way, k] += d["amount"]
                got["back", way, k] += share * d["amount"]
    return dict(got)


def tally(q, flows):
    """{(validity, score, claims): {what: dollars}} over one made-up window, and SETTLED's."""
    b, (pc.FLOW, pc.EVENTS), out = realism_bundle.load(), flows, {}
    scored, whole = Scored(b), marked(dv.pools(b)["the registry's whole pool"])
    for claims in (False, True):
        parts = whole + (pc.claims(pc.RULED, pc.BUILT, b) if claims else [])
        every, waits = dv.deductions(random.Random(q), parts, False, b), random.Random(f"wait-{q}")
        for d in every:
            if d["type"] == "trade claim" and waits.random() < pc.ROLLED[0]:
                d.update(day=d["day"] + timedelta(days=pc.ROLLED[1]), ready=d["ready"] + timedelta(days=pc.ROLLED[1]))
        filed = [(d, (day - d["day"]).days, day.year) for d, day in sd.file_queue(every, sd.month_capacity(b))]
        for validity, score in product((False, True), repeat=2):
            got, rule, on = defaultdict(float), ON if validity else OFF, scored if score else b
            for d, days, year in filed:
                side, back = PARTNER if d["invalid"] else "deserved", d["amount"] * dv.recovery(d, days, rule, on)[1]
                for k in ("all", side, year) + (("claims",) if d["type"] == "trade claim" else ()):
                    got["$", k] += d["amount"]
                    got["back", k] += back
            for d in every:
                got["pool", d["day"].year] += d["amount"]
                if d["invalid"]:                                     # a hired analyst: today's papers, no queue
                    got["$", "no queue"] += d["amount"]
                    got["back", "no queue"] += d["amount"] * dv.recovery(d, (d["ready"] - d["day"]).days, rule, on)[1]
            out[validity, score, claims] = dict(got)
        if claims:
            out[SETTLED] = settled(every, filed, scored, b)
    return out


def achievable(b):
    """A4.07's achievable: every paper strong, no queue."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    w = [g10("A407_WEIGHTS")[k] for k in sd.TIERS]
    return sum(p * (x[0] + x[1] * g10("A407_PARTIAL") / 100) for p, x in zip(g10("A434_DELAY"), w)) / 1e4


def rows(case):
    """{line: figures} from the vendored ledger, `case` = (name, None or (bucket 1's rate, bucket 2's, bucket 3's, achievable, no queue))."""
    name, rates = case
    realism_bundle.load()
    F, G = sys.modules["group10_floors"], sys.modules["group9_ledger"]
    r1, r2, r3, best, hired = rates or (F.R1_CURRENT, SETTLES, 0, F.R1_ACHIEVABLE, None)
    b3, signed = 1 - F.B1_SHARE - F.B2_SHARE, F.filing_cascade
    third = [b3 * d * r3 for d in signed()["by_dollar"]]
    if rates:
        def cascade(sigma=None):
            o = signed(sigma)
            return {**o, "current": [d * (F.B1_SHARE * r1 + F.B2_SHARE * r2 + b3 * r3) for d in o["by_dollar"]]}
        F.filing_cascade, F.R1_CURRENT, F.R1_ACHIEVABLE = cascade, r1, best
        F._CACHE.clear()
    R, W, P, H = F.recovery(), F.write_off(), F.well_run_pool(), F.hire_return()
    hour = lambda r: H["rate"]["achievable"] / best * r  # noqa: E731
    well, call = {k: G.achievable(k) for k in ("controls", "full")}, F.equity_call()
    return name, {
        "A4.07 bucket 1, bucket 2, bucket 3; achievable": f"{r1:.4f}, {r2:.4f}, {r3:.4f}; {best:.4f}",
        "A4.08 recovered a pool dollar": " / ".join(f"{x:.4f}" for x in R["current"]),
        "A4.08 achievable, controls and full": " / ".join(f"{x:.4f}" for x in R["achievable"].values()),
        "A4.08 the y3 gain, $K": " / ".join(f"{1e3 * x:.0f}" for x in R["delta_usd"].values()),
        "      with today's bucket-3 term off, $K": " / ".join(f"{1e3 * (x + third[2] * R['pool_usd']):.0f}" for x in R["delta_usd"].values()),
        "      on the row's own two buckets": " / ".join(f"{x - y:.4f}" for x, y in zip(R["current"], third)),
        "A4.09 written off, % of gross": " / ".join(f"{100 * x:.3f}" for x in W["current"]),
        "A4.09 achievable, controls and full": " / ".join(f"{100 * x:.3f}" for x in W["achievable"].values()),
        "A6.15 bucket-1 residual, % of gross": f"{P['b1']:.3f}",
        "A6.15 well-run pool, controls and full": " / ".join(f"{x:.3f}" for x in P["total"].values()),
        "A6.15 dispute-loss residual": f"{1 - best:.3f}",
        "A9.02 EBITDA, $M": " / ".join(f"{x:.4f}" for x in G.pnl()["ebitda"]),
        "A9.02 well-run y3, controls and full": " / ".join(f"${v['ebitda']:.4f}M {v['pct']:.3f}%" for v in well.values()),
        "A9.08 today's process": f"{H['multiple']:.3f}x, ${hour(r1):.1f} an hour",
        "A9.08 a hired analyst, no queue": "none registered" if hired is None else f"{hour(hired) / H['hourly']:.3f}x, ${hour(hired):.1f} an hour",
        "A9.08 with well-run papers": f"{hour(best) / H['hourly']:.3f}x, ${hour(best):.1f} an hour",
        "the first hold, and the note": f"{F.hold_day()}, ${call['size']:.2f}M on {call['date']}"}


def main():
    b = realism_bundle.load()
    basis(b)
    flows = flow()
    print(f"billback and MCB $ and MCB's part, by year: {[tuple(round(x) for x in v) for v in flows[0]]}; events and windows {[tuple(round(x, 1) for x in v) for v in flows[1]]}")
    with ProcessPoolExecutor(AT_ONCE) as pool:
        found = list(pool.map(tally, range(QUEUES), [flows] * QUEUES))
        total = {k: {x: sum(f[k].get(x, 0.0) for f in found) for x in found[0][k]} for k in found[0]}
        other = total.pop(SETTLED)
        rate = lambda k, x: total[k]["back", x] / total[k]["$", x]  # noqa: E731
        print(f"\n{QUEUES} made-up windows. The spec's own function on its own queue, no validity: {b.constant('group10_floors', 'dispute_mix')()['blended']:.2f}%")
        print(f"{'validity, score, claims':28}{'blend %':>9}{'s.e.':>6}{'partner':>9}{'deserved':>9}{'claims':>8}{'no queue':>9}{'partner % of $':>15}{'2023':>7}{'2024':>7}{'2025':>7}   back over the pool by year")
        for k, t in total.items():
            each = [100 * f[k]["back", "all"] / f[k]["$", "all"] for f in found]
            print(f"{', '.join('on' if x else 'off' for x in k):28}{100 * rate(k, 'all'):9.2f}{statistics.stdev(each) / QUEUES ** .5:6.2f}{100 * rate(k, PARTNER):9.2f}"
                  f"{100 * rate(k, 'deserved'):9.2f}{100 * rate(k, 'claims') if k[2] else 0:8.2f}{100 * rate(k, 'no queue'):9.2f}{100 * t['$', PARTNER] / t['$', 'all']:15.1f}"
                  + "".join(f"{100 * rate(k, y):7.2f}" for y in dv.YEARS) + "   " + " / ".join(f"{t['back', y] / t['pool', y]:.4f}" for y in dv.YEARS))
        t = total[ALL]
        print("\nThe two readings of deserved deductions, all three pieces on: A4.07's blend %, then 2023 / 2024 / 2025, partner's % of disputed $, disputes filed, structural % of them")
        years = lambda one: " / ".join(f"{100 * one(y):.2f}" for y in dv.YEARS)  # noqa: E731
        print(f"   {'weak: structural ones as the rest':38}{100 * rate(ALL, 'all'):6.2f}   {years(lambda y: rate(ALL, y))}   {100 * t['$', PARTNER] / t['$', 'all']:.1f}"
              f"   {other['n', 'lost'] / QUEUES:.0f}   {100 * other['n structural', 'lost'] / other['n', 'lost']:.1f}")
        for way in ("lost", "not filed"):
            back = lambda x: other["back", way, x] / other["$", way, x]  # noqa: B023, E731
            print(f"   {'settled: structural ones ' + way:38}{100 * back('all'):6.2f}   {years(back)}   {100 * other['$', way, PARTNER] / other['$', way, 'all']:.1f}"
                  f"   {other['n', way] / QUEUES:.0f}   {100 * other['n structural', way] / other['n', way]:.1f}")
        best = achievable(b)
        cases = [("signed", None)] + [(n, (rate(k, PARTNER), rate(k, "deserved"), rate(k, "deserved"), best, rate(k, "no queue"))) for n, k in STEPS.items()]
        cases.append((SETTLED, (rate(ALL, PARTNER), SETTLES, 0, best, rate(ALL, "no queue"))))
    with ProcessPoolExecutor(AT_ONCE, max_tasks_per_child=1) as pool:                 # `rows` swaps rates in its process: one case a process
        done = dict(pool.map(rows, cases))
    for line in done["signed"]:
        print(f"\n{line}")
        for name, _ in cases:
            print(f"   {name:28}{done[name][line]}")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
