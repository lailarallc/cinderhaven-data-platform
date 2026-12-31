"""U11: who sends a ship notice, against A4.07's recovery; and what A6.12's missing caught-cost ratios would move. Offline.

    python docs/sizing/notices_and_caught_cost.py             about a minute; prints only

Registry rows alone, run through the vendored group 9 and 10 generators in memory. No world, no database, nothing from truth, and
no ratio is proposed: each missing one is shown at the lowest and the highest ratio A6.12 registers, and at the labor of one dispute.
"""
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "vendor" / "realism")]
import group9_ledger as G
import group10_floors as F
from seed_config import A612_CAUGHT
from seed_error_injection import caught_ratio

DISTRIBUTORS = ("UNFI", "KeHE", "DPI")
BY_HAND = ("WF", "Sprouts", "Regional")          # A6.03: keyed from email or a portal. Costco has no share before y3, when it is EDI
FACTOR, NO_FACTOR, NEVER = "scored at 2% late, 4% never", "no notice, not scored", "no notice, scored as never sent"
#: {reading: (retailers on EDI, retailers off it, distributors)}
READINGS = {"A4.34 and the code: every retailer, no distributor": (FACTOR, FACTOR, NO_FACTOR),
            "A5.20: every partner on the roster": (FACTOR, FACTOR, FACTOR),
            "A6.03's EDI partners; the others are not scored on one": (FACTOR, NO_FACTOR, FACTOR),
            "A6.03's retailers only; no distributor scored": (FACTOR, NO_FACTOR, NO_FACTOR),
            "A6.03's EDI partners; the others scored as never sent": (FACTOR, NEVER, FACTOR)}
LOW, HIGH = min(A612_CAUGHT.values()), max(A612_CAUGHT.values())
MISSING = [("receiving_audit", "damaged_unsaleables"), ("receiving_audit", "spoilage_shortdated"), ("receiving_audit", "receiving_miscount"),
           ("receiving_audit", "overage"), ("po_acknowledgment", "late_otif"), ("po_acknowledgment", "overage")]
#: the clerk's time on one dispute over the deduction's mean: A4.12's hours, A9.05's loaded cost an hour, A10.17's mean. A reading:
#: it takes catching an error to cost what disputing it does, and leaves out goods that are lost either way
HOURS, AN_HOUR = 1.5, 42.14
LABOR = {pair: HOURS * AN_HOUR / F.A1017_MEAN[pair[1]] for pair in MISSING}


def queue(i: int) -> list:
    return F._filed(random.Random(F.MIX_SEED + i))


def mix(queues: list, edi: str, by_hand: str, dist: str) -> list[float]:
    """group10_floors.dispute_mix(), with the ship notice scored as asked: strong, moderate, weak, won, partial, recovery, %."""
    pays = [(F.A407_WEIGHTS[k][0] + F.A407_WEIGHTS[k][1] * F.A407_PARTIAL / 100) / 100 for k in ("strong", "moderate", "weak")]
    ltl, hand = F.A434_LTL / 100, F.A434_HAND[0] / F.A434_HAND[1]
    pod = [(ltl * a + (1 - ltl) * b) / 100 for a, b in zip(F.A434_POD["ltl"], F.A434_POD["parcel"])]
    late, never = (x / 100 for x in F.A434_ASN)
    notice = {FACTOR: [(1 - late - never, late, never)], NO_FACTOR: [], NEVER: [(0, 0, 1)]}
    runs = []
    for q in queues:
        got, back = [0.0] * 5, 0.0
        for account, amount, days in q:
            timely = (1, 0, 0) if days <= F.A434_DAYS[0] else (0, 1, 0) if days <= F.A434_DAYS[1] else (0, 0, 1)
            kind = dist if account in DISTRIBUTORS else by_hand if account in BY_HAND else edi
            packs = [] if account in DISTRIBUTORS else [(1 - hand, hand, 0)]
            m = F.weakest_mix(timely, pod, [x / 100 for x in F.A434_DATA], *notice[kind], *packs)
            got[:3] = [a + b for a, b in zip(got, m)]
            window = round(F.A410_UNFI_MONTHS * 365 / 12) if account == "UNFI" else F.A410_WINDOW.get(account)
            if window is None or days <= window:
                for j in (0, 1):
                    got[3 + j] += sum(z * F.A407_WEIGHTS[k][j] for z, k in zip(m, ("strong", "moderate", "weak")))
                back += amount * sum(z * r for z, r in zip(m, pays))
        runs.append([100 * x / len(q) for x in got[:3]] + [x / len(q) for x in got[3:]] + [100 * back / sum(x[1] for x in q)])
    return [sum(c) / len(runs) for c in zip(*runs)]


def with_ratios(extra: dict[tuple, float], registered: bool) -> dict:
    """A6.15 and A9.02's achievable P&L when a caught error still costs its ratio: the ones in `extra`, and A6.12's own if asked."""
    types, kept = F.within_bucket_mix()["mix"]["b2"], F.prevention
    still = 0.0
    for kind, shares in F.A626_MAP.items():
        for control, w in shares.items():
            if control == "none":
                continue
            ratio = extra.get((control, kind), 0.0)
            if registered and (control, kind) not in MISSING:
                ratio = caught_ratio(control, kind, "")
            still += types[kind] * w / 100 * F.A613_RATE[control] * ratio / 100
    try:
        F.prevention = lambda: {k: v - still for k, v in kept().items()}
        W = F.well_run_pool()
        return dict(still=100 * still, b2=W["b2"], total=W["total"], ebitda={k: G.achievable(k) for k in ("controls", "full")})
    finally:
        F.prevention = kept


def main() -> None:
    print("1. WHO SENDS A SHIP NOTICE, AND A4.07")
    with ProcessPoolExecutor(6) as pool:
        queues = list(pool.map(queue, range(F.MIX_QUEUES)))
    print(f"  {'% of disputes; recovery % of disputed dollars':<62}" + "".join(f"{x:>10}" for x in (
        "strong", "moderate", "weak", "won", "partial", "recovery")))
    for what, how in READINGS.items():
        print(f"  {what:<62}" + "".join(f"{x:>10.2f}" for x in mix(queues, *how)))
    share = lambda who, t: sum(G.SHARE[k][t] for k in who)  # noqa: E731
    print("  share of wholesale dollars, 2023 / 2024 / 2025, %: hand-keyed retailers "
          + " / ".join(f"{share(BY_HAND, t):.1f}" for t in range(3)) + "; distributors "
          + " / ".join(f"{share(DISTRIBUTORS, t):.1f}" for t in range(3)))

    print("\n2. A6.12'S MISSING CAUGHT-COST RATIOS")
    base = with_ratios({}, False)
    print("  Neither A6.15 nor A9.02 reads A6.12: a prevented dollar is taken as saved whole. Below, what each would print if the")
    print(f"  cost of catching were charged, each missing ratio at A6.12's floor {LOW} and at its highest registered, {HIGH}")
    print(f"  {'':<60}{'still paid':>12}{'A6.15, % of gross':>22}{'achievable EBITDA, $M':>26}{'% of gross':>18}")
    print(f"  {'':<60}{'% of b2 $':>12}{'controls':>12}{'full':>10}{'controls':>14}{'full':>12}{'controls':>10}{'full':>8}")

    def show(what: str, w: dict) -> None:
        e = w["ebitda"]
        print(f"  {what:<60}{w['still']:>12.3f}{w['total']['controls']:>12.3f}{w['total']['full']:>10.3f}{e['controls']['ebitda']:>14.3f}"
              f"{e['full']['ebitda']:>12.3f}{e['controls']['pct']:>10.2f}{e['full']['pct']:>8.2f}")

    show("as signed: nothing charged", base)
    for pair in MISSING:
        for ratio in (LOW, HIGH):
            show(f"{pair[1]}, {pair[0]}, {ratio}", with_ratios({pair: ratio}, False))
    for ratio in (LOW, HIGH):
        show(f"all six at {ratio}", with_ratios(dict.fromkeys(MISSING, ratio), False))
    show("all six at the labor of one dispute", with_ratios(LABOR, False))
    show("A6.12's registered ratios charged, the six at nothing", with_ratios({}, True))
    for ratio in (LOW, HIGH):
        show(f"A6.12's registered ratios, and the six at {ratio}", with_ratios(dict.fromkeys(MISSING, ratio), True))
    print("\n  The labor of one dispute over the mean deduction: "
          + "; ".join(f"{kind}, {control} {v:.2f}" for (control, kind), v in LABOR.items()))
    types = F.within_bucket_mix()["mix"]["b2"]
    pool = [F.OPDED[t] * G.GROSS[t] * F.B2_SHARE * 1e6 for t in range(3)]
    print("\n  Cinderhaven-caused deduction dollars behind each pair, 2023 / 2024 / 2025, $K")
    for control, kind in MISSING:
        print(f"  {kind + ', ' + control:<60}" + " / ".join(f"{x * types[kind] * F.A626_MAP[kind][control] / 1e7:,.1f}" for x in pool))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
