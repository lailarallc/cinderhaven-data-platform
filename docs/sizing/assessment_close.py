"""What slice 6a's close-table lines rest on (plan U11; owner queue 20261223-1700): the pool against what is built, to the hold date,
the typed charges on receipts it retired, and what the events nobody charged for would do to A6.07.

Expectations only, on test_seed_ladder's made-up sales: no database, no built world, no drawn error. assessment.py prices the events
by year; this reads the same purchase orders by day, and prints no year's total again.

    python docs/sizing/assessment_close.py              about a minute
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment as s  # noqa: E402  (it puts tests/ and generation/ on the path)
import realism_bundle  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_config as c  # noqa: E402
import seed_deductions  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_over_ship  # noqa: E402
import seed_plant_stockouts  # noqa: E402
from a622_feasibility import N, YEARS, checked, placed  # noqa: E402
from deduction_solve import needed  # noqa: E402
from seed_ladder import CENTS, MILLION, PERCENT, SHARE_ACCOUNT  # noqa: E402
from seed_retailer import RETAILER_KEY  # noqa: E402

print, row = s.print, s.row
HOLD = date(2024, 11, 30)                          # the month of the first supplier hold, 2024-11-28
SETUPS = 75                                        # setups with a registered day (DECISIONS 2026-12-23), at A6.01's 25%
OWN_ENTRIES = 9                                    # expected own-file entries (DECISIONS 2026-12-23)
MADE_UP = 7                                        # the seed of the made-up ledger the solve is tried on


def retired_receipts(ln, key: str) -> tuple[float, float]:
    """(the 1.2x chargeback on carrier damage, the short-pay of a miscount) this line was expected to draw before slice 6a: the typed rates
    seed_config still holds for quality rejections, and the unit draws of the old receipt writer."""
    price, units, rate = ln.price / CENTS, ln.planned, c.RECEIVING_DISCREPANCY_RATE[key]
    mix = c.RECEIVING_DISCREPANCY_MIX.get(key, c.RECEIVING_DISCREPANCY_MIX["default"])
    low, high = c.CHARGEBACK_CLAMP["receiving_discrepancy"]
    lost = [max(1, math.ceil(units * (0.05 + 0.20 * (i + 0.5) / 25))) for i in range(25)]
    fine = s.average(min(high, max(low, c.RECEIVING_CB_FEE_MULT * x * price)) for x in lost)
    return rate * mix["carrier_damage"] * c.RECEIVING_CB_ASSESS[key] * fine, rate * mix["receiving_miscount"] * price * (1 + max(1, units // 10)) / 2


def main() -> None:
    b, r = realism_bundle.load(), checked()
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    pays, mean, p, pos = b.constant("group9_ledger", "DAYS_TO_PAY"), g10("A1017_MEAN"), c.A622_START, placed()
    stale = s.stale_file(pos, b)
    key = {SHARE_ACCOUNT[a]: k for a, k in RETAILER_KEY.items()}
    slip = sa.A602_KEYSTROKE / PERCENT * sa.A619_KEYED_PRICE["tier_confusion"] / PERCENT
    out = defaultdict(list)                        # {what: [(day, window year, dollars)]}, on the day the load ships
    events, charged = defaultdict(lambda: [0.0] * N), defaultdict(lambda: [0.0] * N)
    lines = [0.0] * N
    for account, retail, o in pos:
        t = o.day.year - YEARS[0]
        if t not in range(N) or o.cancel or o.arrives > inj.LEDGER_END:
            continue
        live = [ln for ln in o.lines if not ln.cancelled]
        gone = [ln for ln in live if seed_plant_stockouts.out(ln.sku, o.day)]
        sent = [ln for ln in live if ln not in gone]
        if not sent:
            continue
        P = lambda k: min(1.0, p[k] * (c.A622_LIFT if account in s.LIFTED else 1))  # noqa: E731
        value = lambda x: sum(ln.planned * ln.price for ln in x) / CENTS  # noqa: E731
        put = lambda what, dollars: out[what].append((o.ship, t, dollars))  # noqa: E731
        out["invoiced"].append((o.ship, t, value(sent)))
        out["paid"].append((o.ship + timedelta(days=pays[account]), t, value(sent)))
        lines[t] += len(sent)

        def event(name, count, chance, dollars):
            events[name][t] += count
            charged[name][t] += count * chance
            put("built", count * chance * dollars)

        if o.late:
            fee = {"Walmart": g10("WM_FINE") * value(sent), "Kroger": g10("KROGER_PER_DAY") * o.late, "Regional": sum(g10("REGIONAL_LATE")) / 2}
            event("late load", 1, 1.0 if account == "Regional" else p["late_shipment"] if account in fee else 0.0, fee.get(account, 0))
            chance, share = s.OLD_LATE[account]
            put("retired late", chance * s.clamp(share * value(sent), s.OLD_CLAMP[retail]))
            chance, share, ends = s.OLD_DEDUCTION[retail]
            put("retired late", chance * s.clamp(share * value(live), ends))
        if retail:
            event("failed ship notice", r["ASN"], P("asn_error"), mean["label_pallet_asn"])
            for ln in sent:
                damage, miscount = retired_receipts(ln, key[account])
                put("retired damage", damage)
                put("retired miscounts", miscount)
        event("miscounted line", len(sent) * (r["miscount"] if retail else r["distributor receipt"]), P("miscount"), mean["receiving_miscount"])
        event("damaged load", r["damage"], P("unsaleable_at_receipt"), mean["damaged_unsaleables"])
        put("built", (g10("WM_FINE") if account == "Walmart" else g10("FINE_SHORT").get(account, 0)) * value(gone))
        for ln in sent if retail and sa.hand_keyed(s.ID[account], o.day) else ():
            under, over = sa.next_tiers(s.ID[account], ln.sku, o.day)
            if over:
                event("overbilled line", slip * (inj.HALF if under else 1), p["price_mismatch"],
                      (over - sa.wholesale_price(s.ID[account], ln.sku, o.day)) * ln.planned)

    def upto(what, day=HOLD):
        """[each window year's part of `what` that falls by `day`]."""
        total, done = [0.0] * N, [0.0] * N
        for when, t, v in out[what]:
            total[t] += v
            done[t] += v * (when <= day)
        return [x / y if y else 0.0 for x, y in zip(done, total)], sum(done)

    gross = [v * MILLION for v in g10("GROSS")]
    pool = [v * rate for v, rate in zip(gross, g10("OPDED"))]
    need = needed(gross, b)
    third = g10("bucket_split")()["operational"][-1] / PERCENT
    by_year = [x * third + d["short_ship", 2] / CENTS + setup + n * dollars + sum(
        v / CENTS for k, v in d.items() if k[1] == 1 and k[0] not in ("receiving_miscount", "pricing_error"))
        for x, d, setup, (n, _, dollars) in zip(pool, need, s.SETUP, stale)]
    built = [x + sum(v for _, y, v in out["built"] if y == t) for t, x in enumerate(by_year)]
    shipped, paid = upto("invoiced")[0], upto("paid")[0]
    cut = lambda years, part: sum(x * y for x, y in zip(years, part))  # noqa: E731
    print(f"THE POOL AGAINST WHAT IS BUILT, dollars. Every type inside A4.01's pool, the overage fee off\n{'':<62}" + "".join(f"{y:>12}" for y in YEARS))
    row("  A4.01's pool", pool)
    row("  built", built)
    row("  built, % of gross", [100 * x / g for x, g in zip(built, gross)], ".2f")
    row("  room left in the pool", [x - y for x, y in zip(pool, built)])
    print(f"\nTO {HOLD}")
    row("  the pool, on what shipped by then", [cut(pool, shipped)])
    row("  built, on what shipped by then", [cut(by_year, shipped) + upto("built")[1]])
    row("  the strictest: the pool only on what was paid for by then", [cut(pool, paid)])
    print("\n  beside the built world before slice 6a's charges")
    fell = {k: upto(k)[1] for k in ("retired late", "retired damage", "retired miscounts")}
    file = [n * dollars for n, _, dollars in stale]
    own = cut([x - y * third - d["short_ship", 2] / CENTS - setup - z for x, y, d, setup, z in zip(by_year, pool, need, s.SETUP, file)], shipped)
    file = cut(file, shipped)
    for name, v in (("fines, damage, miscounts and overbilled lines", upto("built")[1]), ("the partners' own errors", own),
                    ("the retailers' stale price file", file),
                    *((f"less: {k}, typed", -v) for k, v in fell.items())):
        row(f"  {name}", [v])
    row("  more cash out by then, net", [upto("built")[1] + own + file - sum(fell.values())])

    print("\nBY YEAR, the typed charges on receipts this slice retired")
    for k in ("retired damage", "retired miscounts"):
        row(f"  {k}", [sum(v for _, y, v in out[k] if y == t) for t in range(N)])

    print("\nEVENTS NOBODY CHARGED FOR (no row in raw, so no error named; needed before LEDGER_ON)\n" + f"{'':<62}" + "".join(f"{y:>12}" for y in YEARS))
    none = {k: [x - y for x, y in zip(events[k], charged[k])] for k in events}
    for k, v in none.items():
        row(f"  {k}" + (" (A6.12 has no caught cost: owed)" if k == "damaged load" else ""), v, ",.1f")
    zero = sum(sum(v) for k, v in none.items() if k != "damaged load")
    kinds = [k for k in need[0] if k[1] == 1 and k[0] not in ("receiving_miscount", "pricing_error")]
    over = sum(x * seed_over_ship.lines_over(t) / PERCENT * (1 - seed_over_ship.A513_MIX["other"] / PERCENT) for t, x in enumerate(lines))
    parts = {"charged events, less damage": sum(sum(v) for k, v in charged.items() if k != "damaged load"),
             "partners' own errors": sum(d[k] / CENTS / mean[k[0]] for d in need for k in kinds), "stale retailer POs": sum(n for n, *_ in stale),
             "over-shipped lines, less small shops'": over, "setup errors": SETUPS * r["setup"], "own-file entries": OWN_ENTRIES}
    print("\nTHE LEDGER'S COUNT, three years, expected")
    for k, v in parts.items():
        row(f"  {k}", [v], ",.0f")
    whole = sum(parts.values())
    row("  named today", [whole], ",.0f")
    row("  $0 rows the uncharged events would add", [zero], ",.0f")
    row("  their share of the whole, %", [100 * zero / (whole + zero)], ".1f")
    count = c.A607_NEVER_DETECTED[0]
    row("  A6.07's count share if they join after the solve as found, %", [count * whole / (whole + zero)], ".1f")
    row("  ... and if they all join as never found, %", [(count / PERCENT * whole + zero) / (whole + zero) * PERCENT], ".1f")
    row("  share of the charged errors that must hide to keep 30%", [count * (whole + zero) / whole], ".1f")
    try_the_solve(round(whole), round(zero), b)


def try_the_solve(n: int, zero: int, b) -> None:
    """The frame's own solve on a made-up ledger of this size: A10.17's miscounts, late loads and a few dear ones, each at made-up dates."""
    rng = random.Random(MADE_UP)
    kinds = [("receiving_miscount", 5), ("label_pallet_asn", 2), ("late_otif", 3)]
    error = lambda i, cost, **k: inj.Error("partner_deduction", date(2023, 1, 1) + timedelta(days=rng.randrange(1000)), "retailer",  # noqa: E731
                                           "receiving_miscount", "deduction", f"X{i}", cost, "receiving_miscount", "duplicate_deduction",
                                           "cinderhaven", drawn_on=f"X{i}", **k)
    batch = [error(i, sa.size(rng, rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0], b)) for i in range(n)]

    def told(what, errors):
        try:
            chances = inj.hidden_chances(errors)
            say = f"solved; a charged error's chance of hiding averages {s.average(chances[:n]):.0%}"
        except (ValueError, ZeroDivisionError) as why:
            say = f"{type(why).__name__}: {str(why)[:90]}"
        print(f"  {what:<74}{say}")
    print("\nTHE SOLVE ON A MADE-UP LEDGER OF THAT SIZE")
    told("no $0 row", batch)
    told("the $0 rows as they are", batch + [error(f"z{i}", 0.0) for i in range(zero)])
    told("the $0 rows each always found", batch + [error(f"z{i}", 0.0, always_found=inj.LEDGER_END) for i in range(zero)])
    told("the $0 rows each always hidden", batch + [error(f"z{i}", 0.0, always_hidden=True) for i in range(zero)])
    try:
        inj.check_error(error("z", 0.0))
        print("  check_error takes a $0 error")
    except ValueError as why:
        print(f"  check_error refuses it before the solve: {str(why).split(': ', 1)[1]}")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
