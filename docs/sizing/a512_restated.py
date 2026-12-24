"""The owner's answer on A5.12 (2026-12-21, conditions 2 and 4), offline: the registry and measured terms only, no database.

    python docs/sizing/a512_restated.py RR1,RR2,RR3 RI1,RI2,RI3

RR and RI are the built world's retailer reductions and increases, % of original units by window year, as a run's cross-seed
means print them (tests/po_terms.py). Prints:
1. A5.18's scored in-full and A5.11's internal fill re-derived on them (group10_floors.scored_infull and A5.12's identity),
   Cinderhaven's reductions and fill failure held at A5.12's signed values (Cinderhaven's term stays open until U11, and
   fill is the next slice's), beside the signed series. Signed by the owner 2026-12-22.
2. The whole-order cancel split both ways: A5.07's 1.0 and 0.5% of POs (66.7 / 33.3), which the generator reads, and
   group10_floors.A503_ORDER_CANCEL_RETAILER's 70 / 30 at the same 1.5%: the rows a year by initiator and kind, and what
   the registry derives from the constant.
"""
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "generation")]
import realism_bundle  # noqa: E402
import seed_po_revisions as po  # noqa: E402


def scored(b, rr, ri):
    """A5.18's series and A5.11's internal fill on the given y1 and y3 terms, y2 their midpoint (A5.17)."""
    g = b._m["group10_floors"]
    ends = []
    for t, signed, r, i in ((0, g.A512_Y1, rr[0], ri[0]), (2, g.A512_Y3, rr[2], ri[2])):
        c = dict(signed, rr=r, ri=i)
        internal = 100 * (1 - c["ff"] / (100 - r - c["cr"] + i))
        ends.append((g.scored_infull(t, c)[0], internal))
    mid = tuple((a + z) / 2 for a, z in zip(*ends))
    return [ends[0], mid, ends[1]]


def rows(b, cancel=None):
    """Rows a year by (year, initiator, kind), on A5.02's POs at each account's rates; `cancel` overrides A5.07's order rates."""
    if cancel:
        b._overrides[("constant", "group10_floors", "A507_RATE")] = cancel
    try:
        out = Counter()
        for name, pos in b.constant("group10_floors", "POS").items():
            for t, n in enumerate(pos):
                if n:
                    for (who, kind), x in po.rates(name, t, b)["expected"].items():
                        out[t + 1, who, kind] += n * x
        return out
    finally:
        b._overrides.pop(("constant", "group10_floors", "A507_RATE"), None)


def main(rr, ri):
    b = realism_bundle.load()
    g = b._m["group10_floors"]
    print("1. A5.18's scored in-full / A5.11's internal fill, %, y1 / y2 / y3")
    print("  signed: " + " / ".join(f"{s:.4f}" for s in g.INFULL) + "  |  " + " / ".join(f"{x:.4f}" for x in g.A511_INTERNAL))
    got = scored(b, rr, ri)
    print("  on the mechanism's retailer terms: " + " / ".join(f"{s:.4f}" for s, _ in got) + "  |  "
          + " / ".join(f"{x:.4f}" for _, x in got))

    print("2. Whole-order cancels, retailer / Cinderhaven: A5.07's 66.7 / 33.3 against the constant's "
          f"{g.A503_ORDER_CANCEL_RETAILER} / {100 - g.A503_ORDER_CANCEL_RETAILER}, at A5.07's total")
    rate = b.constant("group10_floors", "A507_RATE")
    total, share = sum(rate.values()), Fraction(g.A503_ORDER_CANCEL_RETAILER, 100)
    a507, constant = rows(b), rows(b, {"order_retailer": float(total * share), "order_cinderhaven": float(total * (1 - share))})
    print("  rows a year, year initiator kind: A5.07's / the constant's (moves)")
    for k in sorted(a507):
        if abs(a507[k] - constant[k]) > 0.005 or k[2] == "cancel_order":
            print(f"    y{k[0]} {k[1]} {k[2]}: {a507[k]:.2f} / {constant[k]:.2f} ({constant[k] - a507[k]:+.2f})")
    for y, signed in ((0, g.A512_Y1), (1, g.A512_Y3)):
        saved = g.A503_ORDER_CANCEL_RETAILER
        try:
            g.A503_ORDER_CANCEL_RETAILER = Fraction(200, 3)
            at = g._a512_ri(signed["rr"], y)
        finally:
            g.A503_ORDER_CANCEL_RETAILER = saved
        print(f"  A5.12's retailer_increase y{1 + 2 * y}: {signed['ri']} = {float(signed['ri']):.4f} on 70 / 30, "
              f"{at} = {float(at):.4f} on 66.7 / 33.3")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main(*([float(x) for x in a.split(",")] for a in sys.argv[1:3]))
