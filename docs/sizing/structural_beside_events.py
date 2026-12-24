"""How many events shared a PO with a bucket-3 deduction of their own type before bucket 3 kept off every real event (owner queue 20261223-2015).

Expectations only, on test_seed_ladder's made-up sales: no database, no built world, no drawn error. A year's bucket-3 rows of a type are its
dollars over A10.17's mean, and each falls on an order by the order's dollars, so an event's chance is those rows times its order's
part of the year's dollars. Since the ruling the answer is none, by construction (seed_assessment.happened).

    python docs/sizing/structural_beside_events.py      about a minute
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment as s  # noqa: E402  (it puts tests/ and generation/ on the path)
import realism_bundle  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_plant_stockouts  # noqa: E402
from a622_feasibility import N, YEARS, checked, placed  # noqa: E402
from seed_ladder import CENTS, MILLION, PERCENT  # noqa: E402


def main() -> None:
    b, r, p = realism_bundle.load(), checked(), c.A622_START
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    mix, third = g10("within_bucket_mix")()["mix"]["b3"], g10("bucket_split")()["operational"][-1] / PERCENT
    rows = lambda t, kind: g10("GROSS")[t] * MILLION * g10("OPDED")[t] * third * mix[kind] / PERCENT / g10("A1017_MEAN")[kind]  # noqa: E731
    pos, year = [], [0.0] * N
    for account, retail, o in placed():
        t = o.day.year - YEARS[0]
        if t in range(N) and not o.cancel and o.arrives <= inj.LEDGER_END:
            sent = [ln for ln in o.lines if not ln.cancelled and not seed_plant_stockouts.out(ln.sku, o.day)]
            value = sum(ln.planned * ln.price for ln in sent) / CENTS
            year[t] += value
            pos.append((account, retail, o, t, sent, value))
    slip = sa.A602_KEYSTROKE / PERCENT * sa.A619_KEYED_PRICE["tier_confusion"] / PERCENT
    drew, beside = defaultdict(float), defaultdict(float)
    for account, retail, o, t, sent, value in pos:
        P = lambda k: min(1.0, p[k] * (c.A622_LIFT if account in s.LIFTED else 1))  # noqa: E731
        over = sum(slip * (inj.HALF if under else 1) for ln in sent if retail and sa.hand_keyed(s.ID[account], o.day)
                   for under, up in [sa.next_tiers(s.ID[account], ln.sku, o.day)] if up)
        late = 1.0 if account == "Regional" else p["late_shipment"] if account in ("Walmart", "Kroger") else 0.0
        for what, kind, events, chance in (
                ("late load", "late_otif", bool(o.late and sent), late), ("failed ship notice", "label_pallet_asn", r["ASN"] if retail and sent else 0, P("asn_error")),
                ("miscounted line", "receiving_miscount", len(sent) * (r["miscount"] if retail else r["distributor receipt"]), P("miscount")),
                ("damaged load", "damaged_unsaleables", r["damage"] if sent else 0, P("unsaleable_at_receipt")),
                ("overbilled line", "pricing_error", over, p["price_mismatch"])):
            hit = min(1.0, rows(t, kind) * value / year[t])
            for charged, n in ((True, events * chance), (False, events * (1 - chance))):
                drew[what, charged] += n
                beside[what, charged] += n * hit
    print(f"THREE YEARS, expected{'':<20}{'nobody charged':>16}{'beside bucket 3':>17}{'charged':>12}{'beside bucket 3':>17}")
    for what in dict.fromkeys(w for w, _ in drew):
        note = "" if what in ("damaged load", "overbilled line") else "  (it already kept off the charged)"
        print(f"  {what:<38}{drew[what, False]:>16,.0f}{beside[what, False]:>17,.1f}{drew[what, True]:>12,.0f}{beside[what, True]:>17,.1f}{note}")
    none = [w for w, charged in drew if not charged and w != "damaged load"]
    print(f"  {'listed in truth.uncharged_events':<38}{sum(drew[w, False] for w in none):>16,.0f}{sum(beside[w, False] for w in none):>17,.1f}")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
