"""The owner's answer on A5.12 (2026-12-21, condition 1), offline: why retailer increases run at about a sixth of A5.12's.

    python docs/sizing/a512_increase_trace.py [REDRAWS]

A5.12 sizes retailer_increase as a ratio to retailer_reduction (group10_floors._a512_ri): per 100 revision rows, increase
units over retailer-reduction units, every row weighing one line's units_before. This rebuilds that ratio from the
registered rows, then puts the generator's own factors beside each, taken from both seeders run on made-up sales
(tests/po_world.py) and redrawn REDRAWS times on the revision streams, terms read line by line as R6 reads them
(r6_reconciliation.terms: a whole-order cancel takes every line still open). Each step swaps one factor, in order:
1. a whole-order cancel weighs its PO's open lines, not one line;
2. each kind's share of all rows is the generator's;
3. the line a row sits on, against the mean original line, and the depth it moves, are the generator's.
Nothing is read from a database or from truth.
"""
import contextlib
import io
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation"), str(ROOT / "scripts")]
import pytest  # noqa: E402

import po_world  # noqa: E402
import r6_reconciliation as r6  # noqa: E402
import realism_bundle  # noqa: E402
import seed_po_revisions as po  # noqa: E402

KINDS = ("increase", "cut", "cancel_line", "cancel_order")
STREAMS = ("TIMING_SEED", "REVISION_SEED", "LATE_SEED")
STEP = 7919  # contract: not a registry value -- moves each redraw's streams clear of every other's


def world(shift: int) -> dict:
    with pytest.MonkeyPatch.context() as mp:
        for k in STREAMS:
            mp.setattr(po, k, getattr(po, k) + STEP * shift)
        with contextlib.redirect_stdout(io.StringIO()):
            return po_world.build(mp)


def factors(w: dict, into: dict) -> None:
    """Adds, by window year: all rows; the retailer's rows, units moved and lines' units_before by kind; original units
    and lines; and for whole-order cancels the open lines they took."""
    for channel, key in r6.CHANNELS:
        lines, revs = po_world.channel_lines(w, channel, key)
        year = {r["order_id"]: int(r["po_date"][:4]) - po.WINDOW_START.year for r in w[f"raw.{channel}_orders"]}
        for o, rv in revs.items():
            for r in rv:
                into[year[o]]["rows"] += 1
                if r.initiated_by == po.RETAILER and r.revision_type in KINDS:
                    into[year[o]]["rows", r.revision_type] += 1
        for ln in lines:
            c = into[year[ln.po]]
            c["orig"] += ln.units_originally_requested
            c["lines"] += 1
            at = ln.units_originally_requested
            for r in sorted((r for r in revs.get(ln.po, []) if r.sku in (None, ln.sku)),
                            key=lambda r: (r.revision_date, r.sku is None)):
                if r.sku is not None:
                    delta = r.units_after - r.units_before
                    if r.initiated_by == po.RETAILER:
                        c["before", r.revision_type] += r.units_before
                elif r.revision_type == "cancel_order" and at > 0 and r6._shipped_by(ln, r.revision_date) < at:
                    delta = -at
                    if r.initiated_by == po.RETAILER:
                        c["taken"] += 1
                        c["before", "cancel_order"] += at
                else:
                    continue
                if r.initiated_by == po.RETAILER:
                    c["units", r.revision_type] += abs(delta)
                at += delta


def ratio(share: dict, weight: dict) -> float:
    """Increase units over retailer-reduction units: each kind's share of rows times the mean line units it moves."""
    return share["increase"] * weight["increase"] / sum(share[k] * weight[k] for k in KINDS[1:])


def main(redraws: int) -> None:
    g = realism_bundle.load()._m["group10_floors"]
    into = defaultdict(Counter)
    for s in range(redraws):
        factors(world(s), into)
    m = {k: Fraction(v) for k, v in g.A508_MIX.items()}
    for t, c in sorted(into.items()):
        first, last = g.A503_RETAILER
        retailer = first + (last - first) * Fraction(t, 2)
        order = m["cancel_order"] * Fraction(g.A503_ORDER_CANCEL_RETAILER, 100)
        other = (retailer - m["increase"] - order) / (m["cut"] + m["date_change"] + m["cancel_line"])
        share = {"increase": m["increase"], "cut": other * m["cut"], "cancel_line": other * m["cancel_line"], "cancel_order": order}
        depth = {"increase": Fraction(sum(g.A504_INCREASE), 200), "cut": Fraction(str(g.CUT_DEPTH[1])), "cancel_line": 1, "cancel_order": 1}
        mean = c["orig"] / c["lines"]
        n = {k: c["rows", k] for k in KINDS}
        drawn_share = {k: 100 * n[k] / c["rows"] for k in KINDS}
        size = {k: c["before", k] / n[k] / mean for k in KINDS}               # a whole-order cancel: all its open lines
        moved = {k: c["units", k] / n[k] / mean for k in KINDS}
        steps = [("A5.12's arithmetic (_a512_ri)", share, depth)]
        steps.append(("1. a whole-order cancel weighs its PO's open lines", share, {**depth, "cancel_order": size["cancel_order"]}))
        steps.append(("2. each kind's share of rows, drawn", drawn_share, steps[-1][2]))
        steps.append(("3. line size and depth, drawn", drawn_share, moved))
        print(f"y{t + 1}, {redraws} redraws: increase / retailer-reduction units")
        for label, s, w in steps:
            print(f"  {label}: {float(ratio(s, w)):.4f}")
        print("  the retailer's rows, drawn: kind, % of all rows (A5.12's), line before / mean original line, units moved / "
              "mean original line (A5.12's)")
        for k in KINDS:
            per = c["taken"] / n[k] if k == "cancel_order" else 1
            lines = f" x {per:.2f} open lines" if k == "cancel_order" else ""
            print(f"    {k}: {drawn_share[k]:.2f} ({float(share[k]):.2f}), {size[k] / per:.3f}{lines},"
                  f" {moved[k]:.3f} ({float(depth[k]):.3f})")
        print(f"  the terms: retailer reductions {100 * sum(c['units', k] for k in KINDS[1:]) / c['orig']:.3f}%, "
              f"increases {100 * c['units', 'increase'] / c['orig']:.3f}% of original units")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 24)
