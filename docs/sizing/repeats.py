"""What A6.17's repeats would add if they were planted, and how many errors already strike again without them (plan U11, slice 6a's leftovers).

Made-up worlds on test_seed_ladder's made-up sales: no database, no built world, no error the platform draws. Every rate is the registry's.
Dates and dollars are this script's own draws, so a figure here says nothing about a built world.

    python docs/sizing/repeats.py               about two minutes
"""
from __future__ import annotations

import random
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment as s  # noqa: E402  (it puts tests/ and generation/ on the path)
import realism_bundle  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_over_ship  # noqa: E402
import seed_plant_stockouts  # noqa: E402
from a622_feasibility import N, YEARS, checked, placed  # noqa: E402
from assessment_close import HOLD, SETUPS  # noqa: E402
from deduction_solve import needed  # noqa: E402
from seed_ladder import CENTS, MILLION, PERCENT  # noqa: E402

WORLDS, WITHIN = 20, timedelta(days=c.A617_RECURS_WITHIN_DAYS)
HIDDEN = c.A607_NEVER_DETECTED[0] / PERCENT      # by count, the same for every error: the solve hides the small ones, so the dollars found here are low


def chances(b, r) -> list[tuple]:
    """[(what, chance, day, dollars, lag, the partner it is at, and the size or None)] of every error a wholesale load or line may carry."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mean, p, out = g10("A1017_MEAN"), c.A622_START, []
    slip = sa.A602_KEYSTROKE / PERCENT * sa.A619_KEYED_PRICE["tier_confusion"] / PERCENT
    for account, retail, o in placed():
        t = o.day.year - YEARS[0]
        sent = [ln for ln in o.lines if not ln.cancelled and not seed_plant_stockouts.out(ln.sku, o.day)]
        if t not in range(N) or o.cancel or o.arrives > inj.LEDGER_END or not sent:
            continue
        P = lambda k: min(1.0, p[k] * (c.A622_LIFT if account in s.LIFTED else 1))  # noqa: E731
        fee = {"Walmart": g10("WM_FINE") * sum(ln.planned * ln.price for ln in sent) / CENTS, "Kroger": g10("KROGER_PER_DAY") * o.late,
               "Regional": sum(g10("REGIONAL_LATE")) / 2}
        if o.late and account in fee:
            out.append(("late load", 1.0 if account == "Regional" else p["late_shipment"], o.arrives, fee[account], "asn_label", account, None))
        if retail:
            out.append(("ship notice", r["ASN"] * P("asn_error"), o.ship, mean["label_pallet_asn"], "asn_label", account, None))
        for ln in sent:
            out.append(("miscount", (r["miscount"] if retail else r["distributor receipt"]) * P("miscount"), o.arrives, mean["receiving_miscount"],
                        "duplicate_deduction", account, ln.sku))
            out.append(("over-shipped line", seed_over_ship.lines_over(t) / PERCENT * (1 - seed_over_ship.A513_MIX["other"] / PERCENT), o.arrives,
                        0.0, "uom_keying", account, ln.sku))     # its goods are not priced here
            under, over = sa.next_tiers(s.ID[account], ln.sku, o.day) if retail and sa.hand_keyed(s.ID[account], o.day) else (None, None)
            if over:
                out.append(("wrong tier", slip * (inj.HALF if under else 1) * p["price_mismatch"], o.day,
                            (over - sa.wholesale_price(s.ID[account], ln.sku, o.day)) * ln.planned, "pricing", account, ln.sku))
    return out


def world(rng, may: list[tuple], need, stale, mean) -> list[tuple]:
    """One made-up world's errors: [(what, day, dollars, lag, partner, size)]."""
    out = [(what, day, v, lag, a, sku) for what, chance, day, v, lag, a, sku in may if rng.random() < chance]
    loads = [[x for x in may if x[0] == "miscount" and x[2].year == y] for y in YEARS]        # a partner's own error falls where the lines do
    whole = lambda x: int(x) + (rng.random() < x % 1)  # noqa: E731
    for t, d in enumerate(need):
        for (kind, bucket), v in d.items():
            if bucket == 1 and kind not in ("receiving_miscount", "pricing_error"):
                for x in rng.choices(loads[t], k=whole(v / CENTS / mean[kind])):
                    out.append((f"own error: {kind}", x[2], mean[kind], "duplicate_deduction", x[5], None))
        for x in rng.choices([x for x in loads[t] if x[5] in RETAIL], k=whole(stale[t][0])):
            out.append(("stale file PO", x[2], stale[t][2], "pricing", x[5], None))
    days = (inj.LEDGER_END - date(YEARS[0], 1, 1)).days
    for i in range(whole(SETUPS * c.A601_LAUNCH_DEFECTS / PERCENT)):       # every setup is its own partner and size
        out.append(("setup error", date(YEARS[0], 1, 1) + timedelta(days=rng.randrange(days)), sum(s.SETUP) / SETUPS * PERCENT / c.A601_LAUNCH_DEFECTS,
                    "item_setup", f"P{i % 8}", f"new {i}"))
    return out


def repeats(rng, errors: list[tuple], rate: float) -> tuple[int, list[tuple]]:
    """(errors found inside the window, the repeats those plant and the repeats' own repeats) with each found error striking again at `rate`."""
    found, again, batch = 0, [], errors
    while batch:
        new = []
        for what, day, v, lag, a, sku in batch:
            seen = day + timedelta(days=inj.lag_days(lag, rng.random()))
            if rng.random() < HIDDEN or seen > inj.LEDGER_END:
                continue
            found += 1
            back = seen + timedelta(days=1 + rng.randrange(WITHIN.days))
            if rng.random() < rate and back <= inj.LEDGER_END:
                new.append((what, back, v, lag, a, sku))
        again += new
        batch = new
    return found, again


def already(rng, errors: list[tuple], key) -> dict[str, list[int]]:
    """{what: [found errors followed within A6.17's 90 days by another with the same `key`, found errors]}."""
    days, out = defaultdict(list), defaultdict(lambda: [0, 0])
    for e in errors:
        days[key(e)].append(e[1])
    for e in errors:
        seen = e[1] + timedelta(days=inj.lag_days(e[3], rng.random()))
        if rng.random() >= HIDDEN and seen <= inj.LEDGER_END:
            out[e[0]][0] += any(seen < d <= seen + WITHIN for d in days[key(e)])         # not itself: some are found the day they happen
            out[e[0]][1] += 1
    return out


RETAIL = {a for a in s.ID if s.ID[a].startswith("RET-")}


def main() -> None:
    b, r = realism_bundle.load(), checked()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    gross, mean = [v * MILLION for v in g10("GROSS")], g10("A1017_MEAN")
    may, need, stale = chances(b, r), needed(gross, b), s.stale_file(placed(), b)
    rate = c.DEFECT_RECURRENCE_RATE
    count, found, more = defaultdict(list), [], defaultdict(list)
    dollars, by_hold, same = [[] for _ in YEARS], [], {k: defaultdict(lambda: [0, 0]) for k in ("partner", "size")}
    for i in range(WORLDS):
        rng = random.Random(i)
        errors = world(rng, may, need, stale, mean)
        n, again = repeats(rng, errors, rate)
        found.append(n)
        for what in {e[0] for e in errors}:
            count[what].append(sum(e[0] == what for e in errors))
            more[what].append(sum(e[0] == what for e in again))
        for t, y in enumerate(YEARS):
            dollars[t].append(sum(e[2] for e in again if e[1].year == y))
        by_hold.append(sum(e[2] for e in again if e[1] <= HOLD))
        for name, key in (("partner", lambda e: (e[0], e[4])), ("size", lambda e: (e[0], e[4], e[5]))):
            for what, (hit, seen) in already(rng, errors, key).items():
                same[name][what][0] += hit
                same[name][what][1] += seen
    avg = statistics.fmean
    whole = sum(avg(v) for v in count.values())
    extra = sum(avg(v) for v in more.values())
    print(f"THREE YEARS, {WORLDS} made-up worlds on average{'':<8}{'errors':>9}{'repeats planted':>17}{'already strike again within 90 days, %':>42}\n"
          f"{'':<73}{'same partner':>22}{'and same size':>15}")
    for what in sorted(count, key=lambda w: -avg(count[w])):
        at = [100 * same[k][what][0] / same[k][what][1] if same[k][what][1] else 0.0 for k in ("partner", "size")]
        sized = any(x[0] == what and x[6] for x in may) or what == "setup error"
        print(f"  {what:<44}{avg(count[what]):>10,.0f}{avg(more[what]):>17,.0f}{at[0]:>22.0f}{f'{at[1]:.0f}' if sized else 'no size':>15}")
    pooled = [100 * sum(h for h, _ in same[k].values()) / sum(n for _, n in same[k].values()) for k in ("partner", "size")]
    print(f"  {'all':<44}{whole:>10,.0f}{extra:>17,.0f}{pooled[0]:>22.0f}")
    print(f"  errors found inside the window, repeats included: {avg(found):,.0f}. A6.17 asks {100 * rate:.0f}% of those not fixed at source")
    print(f"\nTHE PLANTED REPEATS' DOLLARS, at each first error's own amount\n{'':<30}" + "".join(f"{y:>12}" for y in YEARS))
    print(f"{'  dollars':<30}" + "".join(f"{avg(v):>12,.0f}" for v in dollars))
    print(f"{'  points of gross':<30}" + "".join(f"{100 * avg(v) / g:>12.2f}" for v, g in zip(dollars, gross)))
    print(f"  by {HOLD}: {avg(by_hold):,.0f}")
    print(f"\nTHE RATES THE FIRST ERRORS HOLD, if repeats are added: every rate times {(whole + extra) / whole:.2f} on average")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
