"""What a dispute recovers once its outcome depends on whether the deduction was valid (plan U11 slice 7; the owner's Option 1).

Expectations only: made-up deductions at the registry's rates and A10.17's sizes, filed by seed_disputes' own clerk, each priced at its
expected recovery. No database, no built world, no drawn error. Nothing here is fitted to A4.07.

    python docs/sizing/dispute_validity.py              about a minute

The pools: the registry's whole pool; that with slice 9's invalid trade claims (A4.31), sized two ways because no row gives a claim's
dollars; what slice 6a builds; and that with the old promo billbacks, which are still written until slice 9. No trade claim has a claim
factor. The last tables are A11.11's: A4.22's backup rates beside A4.21's 20%, the dollars named later, and how many disputes are filed
before the day their deduction's type was named.

Three rules: before U11, no validity; slice 7's first build, which left a deserved deduction with no claim factor its papers' tier and is
refused (owner, 2026-12-23); and option 1 as built, every deserved deduction weak. A trade claim's size is slice 9's (promo_claims.py).
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import realism_bundle  # noqa: E402
import seed_deduction_types as types  # noqa: E402
import seed_disputes as sd  # noqa: E402
from deduction_solve import needed  # noqa: E402
from seed_deductions import _day_weight  # noqa: E402
from seed_ladder import CENTS, MILLION, PERCENT, SHARE_ACCOUNT  # noqa: E402

QUEUES = 12                              # made-up windows averaged; a year's blend moves about half a point between two runs of 12
YEARS = (2023, 2024, 2025)
HOLD = date(2024, 11, 30)
ID = {name: rid for rid, name in SHARE_ACCOUNT.items()}
#: expected, from docs/sizing/assessment.py: rows and dollars by year
MISCOUNTS = ((132.6, 147.4, 160.8), (19_897, 22_110, 24_124))
STALE_FILE = ((0, 182.7, 240.1), (0, 37_927, 51_968))
DAMAGE = ((8.8, 10.6, 12.5), (3_075, 3_694, 4_364))
#: made-up orders a year and their mean dollars (assessment's sales), at the old draw's rates: P(order) x mean rows x the type's part, % range
PROMO = {True: ((742, 954, 1229), (31_244, 30_274, 26_761), 0.25 * 1.25 / 9, (0.02, 0.15)),
         False: ((490, 515, 516), (13_645, 17_536, 21_686), 0.20 * 1.2 / 5, (0.02, 0.10))}
#: slice 9: retailers' billback events and distributors' MCB windows a year, from seed_promo_calendar's own calendar, offline. A4.18's phantom and
#: double-funded events and A4.33's wrong rates are shares of these
CLAIMS = (176 + 742, 223 + 446, 213 + 447)
DRAWS = 4                                # change days averaged a deduction
RULES = ("before U11", "first build, refused", "option 1")


def rows_of(rng, dollars: float, mean: float, band, z: float) -> list[float]:
    sigma = math.log(band[1] / band[0]) / z
    n = int(dollars / mean + rng.random())
    raw = [rng.lognormvariate(0, sigma) for _ in range(n)]
    return [dollars * x / sum(raw) for x in raw]


def pools(b) -> dict[str, list[tuple]]:
    """{pool: [(year index, type, invalid, dollars, mean dollars)]}."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    gross, mean, weight, share = [v * MILLION for v in g10("GROSS")], g10("A1017_MEAN"), g10("A432_WEIGHTS"), g10("A405_SHARE")
    pool = [v * r for v, r in zip(gross, g10("OPDED"))]
    whole, built = [], []
    for t, (p, need) in enumerate(zip(pool, needed(gross, b))):
        for k, s in share.items():
            for bucket, w in enumerate(weight[k], 1):
                whole.append((t, k, bucket == 1, p * s * w / PERCENT ** 2, mean[k]))
            built.append((t, k, False, p * s * weight[k][2] / PERCENT ** 2, mean[k]))
            if k not in ("receiving_miscount", "pricing_error"):
                built.append((t, k, True, need[k, 1] / CENTS, mean[k]))
        built.append((t, "short_ship", False, need["short_ship", 2] / CENTS, mean["short_ship"]))
        for k, invalid, (n, dollars) in (("receiving_miscount", True, MISCOUNTS), ("pricing_error", True, STALE_FILE),
                                         ("damaged_unsaleables", False, DAMAGE)):
            if n[t]:
                built.append((t, k, invalid, dollars[t], dollars[t] / n[t]))
    return {"the registry's whole pool": whole, "built so far": built}


def trade_claims(b, as_pool: bool) -> list[tuple]:
    """A4.31's invalid trade claims: one a wrong event at the dollars that makes, or `as_pool` sized like A10.17's types, as A9.06 counts them."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    events = (sum(g10("A418_PHANTOM")) + sum(g10("A418_DOUBLE"))) / 2
    rate = g10("INVALID_SHARE") - events                                   # A4.33's wrong-rate billbacks, of the claims' dollars
    out = []
    for t, (v, n) in enumerate(zip(g10("GROSS"), CLAIMS)):
        whole = v * MILLION * g10("INVALID_TRADE")
        for count, part in ((events * n, events), (0.02 * n, rate)):       # A4.33: 2% of claims
            dollars = whole * part / g10("INVALID_SHARE")
            out.append((t, "trade claim", True, dollars, g10("deduction_amounts")()["mean"] if as_pool else dollars / count))
    return out


def deductions(rng, parts, promo: bool, b) -> list[dict]:
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    share, distributors, out = g10("SHARE"), g10("A110_DISTRIBUTORS"), []
    names = {True: list(g10("A110_RETAILERS")), False: list(distributors)}
    days = {y: [date(y, 1, 1) + timedelta(days=i) for i in range((date(y + 1, 1, 1) - date(y, 1, 1)).days)] for y in YEARS}
    spike = {y: [_day_weight(d, g10("A719_SPIKE")) for d in days[y]] for y in YEARS}

    def add(t, kind, invalid, amount, accounts):
        y = YEARS[t]
        day, account = rng.choices(days[y], spike[y])[0], rng.choices(accounts, [share[a][t] for a in accounts])[0]
        out.append(dict(id=f"{len(out):06d}", key=f"{len(out):06d}", type=kind, invalid=invalid, amount=amount, day=day, account=ID[account],
                        retail=account not in distributors, ready=day + timedelta(days=sd.filing_delay(rng.random()))))

    for t, kind, invalid, dollars, mean, *side in parts:              # side: True for retailers only, False for distributors only
        # a trade claim has no band: the claims are alike, or as wide as short_ship's when sized like the pool
        band = g10("A1017_BAND").get(kind) or (g10("A1017_BAND")["short_ship"] if mean < 500 else (1, 1))
        for amount in rows_of(rng, dollars, mean, band, g10("P10_P90_Z")):
            add(t, kind, invalid, amount, names[side[0]] if side else names[True] + names[False])
    for retail, (orders, value, rate, (lo, hi)) in PROMO.items() if promo else ():
        for t in range(len(YEARS)):
            for _ in range(int(orders[t] * rate + rng.random())):
                add(t, "promo_billback", False, value[t] * rng.uniform(lo, hi), names[retail])
    return out


def recovery(d: dict, days: int, rule: str, b) -> tuple[tuple, float]:
    """(a dispute's chance of each tier, the expected share of its dollars that comes back). A late filing recovers nothing."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    ltl = g10("A434_LTL") / PERCENT
    late, never = (x / PERCENT for x in g10("A434_ASN"))
    hand = g10("A434_HAND")[0] / g10("A434_HAND")[1]
    f = {"data": [x / PERCENT for x in g10("A434_DATA")],
         "pod": [(ltl * x + (1 - ltl) * y) / PERCENT for x, y in zip(g10("A434_POD")["ltl"], g10("A434_POD")["parcel"])]}
    if d["retail"]:
        f.update(asn=(1 - late - never, late, never), pack=(1 - hand, hand, 0))
    claim = sd.CLAIM_FACTOR.get(d["type"])
    if rule != RULES[0] and claim in f:
        lost = f[claim][-1] if claim != "data" else 0          # a paper that is not there beats nothing; the product data always is
        f[claim] = (1 - lost, 0, lost) if d["invalid"] else (0, 0, 1)
    if rule == RULES[2] and not d["invalid"]:
        f["pod"] = (0, 0, 1)
    timely = {"strong": (1, 0, 0), "moderate": (0, 1, 0), "weak": (0, 0, 1)}[sd.filing_tier(days)]
    mix, w, half = g10("weakest_mix")(timely, *f.values()), g10("A407_WEIGHTS"), g10("A407_PARTIAL") / PERCENT
    back = 0.0 if sd.is_late(d["account"], days) else sum(m * (w[k][0] + w[k][1] * half) / PERCENT for m, k in zip(mix, sd.TIERS))
    return mix, back


def filed_too_early(parts, cap, b) -> tuple[float, float]:
    """(% of disputes filed before the day their deduction's type was named, % of the disputes on such a deduction), at seed_deduction_types' own rule."""
    chance, pool = types.chances(b), b.constant("group10_floors", "A405_SHARE")
    disputes = changed = early = 0
    for q in range(QUEUES):
        for d, filed in sd.file_queue(deductions(random.Random(q), parts, False, b), cap):
            disputes += 1
            if day := types.change_day(f"{q}-{d['id']}", d["type"], d["amount"], d["day"], chance[d["account"]], pool):
                changed += 1
                early += filed < day
    return 100 * early / disputes, 100 * early / changed


def itemized_late(parts, b) -> dict[str, list[float]]:
    """{what: expected dollars by the deduction's year}. No change drawn: each deduction counts at its account's chance."""
    chance, pool = types.chances(b), b.constant("group10_floors", "A405_SHARE")
    out = {k: [0.0] * len(YEARS) for k in ("the pool", "unitemized on arrival", "of it, named later", "of it, `other`: never named",
                                           "of it, under the floor", "of it, named after the window")}
    for q in range(QUEUES):
        for d in deductions(random.Random(q), parts, False, b):
            t, late = d["day"].year - YEARS[0], d["amount"] * chance[d["account"]] / QUEUES
            shown = (types.change_day(f"{q}-{d['id']}-{n}", d["type"], d["amount"], d["day"], 1.0, pool) for n in range(DRAWS))
            named = sum(day is not None for day in shown) / DRAWS
            out["the pool"][t] += d["amount"] / QUEUES
            out["unitemized on arrival"][t] += late
            if d["type"] == types.NEVER_NAMED:
                out["of it, `other`: never named"][t] += late
            elif d["amount"] < types.A1111_FLOOR:
                out["of it, under the floor"][t] += late
            else:
                out["of it, named later"][t] += late * named
                out["of it, named after the window"][t] += late * (1 - named)
    return out


def main() -> None:
    b = realism_bundle.load()
    row = lambda name, v, spec: print(f"  {name:<58}" + "".join(f"{x:>11{spec}}" for x in v), flush=True)  # noqa: E731
    whole, built = pools(b).values()
    cases = {"the registry's whole pool": (whole, False), "with slice 9, one claim an event": (whole + trade_claims(b, False), False),
             "with slice 9, claims sized like the pool": (whole + trade_claims(b, True), False), "built so far": (built, False),
             "built so far, with the old promo billbacks": (built, True)}
    cap = sd.month_capacity(b)
    middle = round(math.sqrt(math.prod(sd.DISPUTE_CLOSE_DAYS)))
    print("RECOVERED PER DISPUTED DOLLAR, %, by the year filed. A4.07 prints 32.8% blended and 51% on bucket 1; the design 16.6 / 36.3 / 11.7%")
    cash, by_hold = {}, {}
    for name, (parts, promo) in cases.items():
        got, months, kinds = defaultdict(lambda: [0.0] * 4), defaultdict(float), defaultdict(float)
        in_hand = [0.0] * len(YEARS)             # option 1's dollars of each filing year that are paid by HOLD
        tiers = {rule: [0.0] * len(sd.TIERS) for rule in RULES}
        for q in range(QUEUES):
            for d, filed in sd.file_queue(deductions(random.Random(q), parts, promo, b), cap):
                t, side = filed.year - YEARS[0], "invalid" if d["invalid"] else "valid"
                kinds[d["type"], d["invalid"]] += d["amount"]
                for i in (t, 3):
                    got["$", side][i] += d["amount"]
                    got["$", "blended"][i] += d["amount"]
                for rule in RULES:
                    days = (filed - d["day"]).days
                    mix, part = recovery(d, days, rule, b)
                    back = d["amount"] * part
                    if not sd.is_late(d["account"], days):
                        tiers[rule] = [n + m / QUEUES for n, m in zip(tiers[rule], mix)]
                    for i in (t, 3):
                        got[rule, side][i] += back
                        got[rule, "blended"][i] += back
                    paid = filed + timedelta(days=middle)
                    months[rule, paid.year, paid.month] += back / QUEUES
                    in_hand[t] += back / QUEUES * (rule == RULES[2] and paid <= HOLD)
        print(f"\n{name.upper():<60}" + "".join(f"{y:>11}" for y in (*YEARS, "all")))
        row("disputed dollars", [x / QUEUES for x in got["$", "blended"]], ",.0f")
        row("of them on a partner's own error, %", [100 * x / y for x, y in zip(got["$", "invalid"], got["$", "blended"])], ".1f")
        total = sum(kinds.values())
        for label, kind in (("valid, type `other`", ("other", False)), ("the old promo billbacks", ("promo_billback", False)),
                            ("slice 9's trade claims", ("trade claim", True))):
            row(f"of them {label}, %", [100 * kinds[kind] / total], ".1f")
        for rule in RULES:
            for side in ("blended", "invalid", "valid"):
                row(f"{rule}: {side}", [100 * x / y for x, y in zip(got[rule, side], got["$", side])], ".1f")
            row(f"{rule}: dollars recovered", [x / QUEUES for x in got[rule, "blended"]], ",.0f")
            print(f"  {rule + ': disputes filed in time, by tier':<58}" + "".join(f"{n:>11,.0f}" for n in tiers[rule]) + "   strong, moderate, weak")
        cash[name] = months
        by_hold[name] = in_hand, [x / QUEUES for x in got[RULES[2], "blended"]]

    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    pool = [v * MILLION * r for v, r in zip(g10("GROSS"), g10("OPDED"))]
    print("\nA4.22 BESIDE A4.21: % of deduction dollars with no backup document, and % unitemized on arrival by account")
    row("A4.22's rates on A5.38's shares; A4.21", [100 * types.implied(b), 100 * g10("A421_UNITEMIZED")], ".1f")
    for account, chance in types.chances(b).items():
        row(f"  {account}: as A4.22 has it, as planted", [100 - types.A422_BACKUP[account], 100 * chance] if account in types.A422_BACKUP
            else [math.nan, 100 * chance], ".1f")
    print(f"\n{'A11.11: DEDUCTIONS NAMED LATER, expected dollars':<60}" + "".join(f"{y:>11}" for y in YEARS))
    for what, dollars in itemized_late(whole, b).items():
        row(what, dollars, ",.0f")
    print("\nA11.11: DISPUTES FILED BEFORE THEIR DEDUCTION'S TYPE WAS NAMED")
    every, those = filed_too_early(whole, cap, b)
    row("% of all disputes", [every], ".1f")
    row("% of the disputes on a deduction named later", [those], ".1f")
    print(f"\n{'THE ROWS OWN RECOVERY, dollars: A4.08 current x the pool':<60}" + "".join(f"{y:>11}" for y in YEARS))
    signed = [p * r for p, r in zip(pool, g10("filing_cascade")()["current"])]
    row("as signed", signed, ",.0f")
    for name in list(cases)[-2:]:
        paid, year = by_hold[name]
        row(f"{name}, option 1", year[:3], ",.0f")
        print(f"    in hand by {HOLD}: signed ${sum(s * p / y for s, p, y in zip(signed, paid, year)):,.0f}, this build ${sum(paid):,.0f}")
    print(f"\nCASH RECOVERED BY MONTH, built so far with the old promo billbacks, paid {middle} days after filing (A4.12)")
    months, run = cash["built so far, with the old promo billbacks"], [0.0] * 3
    print(f"  {'':<20}" + "".join(f"{r:>26}" for r in (RULES[0], RULES[2], "less cash, to date")))
    for y, m in ((y, m) for y in YEARS[:2] for m in sd.MONTHS):
        if date(y, m, 1) <= HOLD:
            a, z = (months[r, y, m] for r in (RULES[0], RULES[2]))
            run[2] += a - z
            print(f"  {y}-{m:02d}{'':<13}{a:>26,.0f}{z:>26,.0f}{run[2]:>26,.0f}")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
