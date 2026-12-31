"""U11 slice 9: the invalid trade claims (A4.31), by what one claim is worth, by the flow they are a share of, and by their evidence.

Expectations only, on docs/sizing/dispute_validity.py's made-up deductions and seed_disputes' own clerk. No database, no built
world, no drawn error. Nothing here is fitted to A4.07. Prints only, about a minute:
    python docs/sizing/promo_claims.py          what is ruled: one claim a wrong event at its own event's cost, each on its own kind of account
    python docs/sizing/promo_claims.py all      with the readings not taken
The third row is the same claims under owner queue 20261223-2316, points 1 to 4: a claim that never should have been made and is at the wrong
rate too is one claim, a wrong rate is disputed at its excess, and a claim whose payment is full waits for the next (ROLLED).
The owner's answer (2026-12-23) is weak evidence on every valid deduction; the rule as built is printed beside it.

One claim is worth: one a wrong event, all alike; one a wrong event, each at its own event's billback; or sized like the pool.
The flow is A4.31's 9% of gross, or what the calendar makes at A4.13's middle rates (docs/sizing/promo_response.py).
The evidence is A4.34's five factors as they stand, or the promotion agreement and the filing day alone, the agreement always there and
always proving the partner wrong. A dispute's evidence is its weakest factor, so a sixth factor beside the five can only lower the figure.
"""
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dispute_validity as dv
import realism_bundle
import seed_disputes as sd

#: docs/sizing/promo_response.py seeds: the mean of 12 run seeds, by year. Expected, from rates
FLOW = ((1_380_350, 400_870), (1_787_660, 536_450), (1_927_870, 657_810))      # billback and MCB dollars; MCB's part
EVENTS = ((163.4, 742.3), (218.8, 447.1), (230.8, 447.0))                      # billback events; MCB windows
#: docs/sizing/all_claims.py, six run seeds: the share of the wrong claims that wait for a payment with room, and the days in the middle
ROLLED = (0.009, 25)
EVEN, OWN, POOL = "one an event, alike", "one an event, its own size", "sized like the pool"
RULED = "one an event, its own size, as ruled"
NINE, BUILT = "A4.31's dollars", "7.90% of the built flow"
FIVE, ALONE = "the five factors", "the agreement and the day"
CASES = [(None, None), (OWN, BUILT), (RULED, BUILT)] + [(size, flow) for flow in (NINE, BUILT) for size in (EVEN, OWN, POOL)] * (sys.argv[1:] == ["all"])
YEARS = dv.YEARS


def claims(size, flow, b):
    """[(year index, type, invalid, dollars, mean dollars)] for dispute_validity.deductions."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    wrong = (sum(g10("A418_PHANTOM")) + sum(g10("A418_DOUBLE"))) / 2
    rate, few, out = g10("INVALID_SHARE") - wrong, g10("WRONG_RATE"), []
    for t, ((both, mcb), (events, windows)) in enumerate(zip(FLOW, EVENTS)):
        base = both if flow == BUILT else g10("GROSS")[t] * dv.MILLION * g10("INVALID_TRADE") / g10("INVALID_SHARE")
        if size == POOL:
            out.append((t, "trade claim", True, base * (wrong + rate), g10("deduction_amounts")()["mean"]))
        elif size == EVEN:
            out += [(t, "trade claim", True, base * part, base * part / (n * (events + windows))) for n, part in ((wrong, wrong), (few, rate))]
        else:
            for dollars, count, retail in (((both - mcb) * base / both, events, True), (mcb * base / both, windows, False)):
                kinds = ((wrong, wrong), (few, rate))
                if size == RULED:                       # (share of the claims, share of the dollars): a phantom at the wrong rate is one claim
                    over, both_ways = rate / few, sum(g10("A418_PHANTOM")) / 2 * few
                    kinds = ((wrong - both_ways, wrong - both_ways), (few - both_ways, (few - both_ways) * over), (both_ways, both_ways * (1 + over)))
                out += [(t, "trade claim", True, dollars * part, dollars * part / (n * count), retail) for n, part in kinds]
    return out


def recovered(d, days, rule, evidence, b):
    if d["type"] != "trade claim" or evidence == FIVE:
        return dv.recovery(d, days, rule, b)[1]
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    w = g10("A407_WEIGHTS")[sd.filing_tier(days)]
    return 0.0 if sd.is_late(d["account"], days) else (w[0] + w[1] * g10("A407_PARTIAL") / 100) / 100


def one(case):
    size, flow = case
    b = realism_bundle.load()
    parts = dv.pools(b)["the registry's whole pool"] + (claims(size, flow, b) if size else [])
    cap, got, n = sd.month_capacity(b), defaultdict(float), defaultdict(float)
    for q in range(dv.QUEUES):
        every, waits = dv.deductions(random.Random(q), parts, False, b), random.Random(f"wait-{q}")
        for d in every if size == RULED else ():
            if d["type"] == "trade claim" and waits.random() < ROLLED[0]:
                d.update(day=d["day"] + timedelta(days=ROLLED[1]), ready=d["ready"] + timedelta(days=ROLLED[1]))
        for d in every:
            n["claims", d["day"].year] += (d["type"] == "trade claim") / dv.QUEUES
        for d, filed in sd.file_queue(every, cap):
            days, trade = (filed - d["day"]).days, d["type"] == "trade claim"
            got["$"] += d["amount"]
            got["trade $"] += d["amount"] * trade
            got["partner $"] += d["amount"] * d["invalid"]
            for rule in dv.RULES[1:]:
                for evidence in (FIVE, ALONE):
                    back = d["amount"] * recovered(d, days, rule, evidence, b)
                    got[rule, evidence] += back
                    got[rule, evidence, filed.year] += back / dv.QUEUES
                    got[rule, evidence, "partner"] += back * d["invalid"]
    return case, dict(got), dict(n), sum(p[3] for p in parts if p[1] == "trade claim") / 3


def main():
    print(f"{'':52}{'claims a year':>20}{'$/yr':>10}{'disputed $':>12}{'trade %':>9}{'partner %':>10}   A4.07 blended, partner's own, recovered $000 a year")
    with ProcessPoolExecutor(4) as pool:
        for (size, flow), got, n, dollars in pool.map(one, CASES):
            count = "/".join(f"{n.get(('claims', y), 0):.0f}" for y in YEARS)
            print(f"{(size or 'no trade claim') + (', ' + flow if flow else ''):52}{count:>20}{dollars:10,.0f}{got['$'] / dv.QUEUES:12,.0f}"
                  f"{100 * got['trade $'] / got['$']:9.1f}{100 * got['partner $'] / got['$']:10.1f}")
            for rule, label in ((dv.RULES[2], "every valid deduction weak"), (dv.RULES[1], "as built")):
                for evidence in (FIVE, ALONE):
                    print(f"      {label:28}{evidence:30}{100 * got[rule, evidence] / got['$']:7.1f}{100 * got[rule, evidence, 'partner'] / got['partner $']:7.1f}   "
                          + " ".join(f"{got[rule, evidence, y] / 1e3:5.0f}" for y in YEARS), flush=True)


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
