"""U11 slice 12's hold test: disaster 2's cost alone, and after every cost in the close table's section 1a, in order.

    python docs/sizing/price_inversion_hold.py vendor/realism          on a runner, about two minutes

Expected dollars at the registry's rates: no database, no built world, no drawn order. The cost is the ledger's own entry (seed_price_inversion.error) on
the script's days: each resale order's displaced margin on the first day of its window, and each shop's lost orders evenly from the day they stop. The two
later shops move on the first day they can, which costs most. What the code's orders bring in is left out, so the cash is the worst case. No figure here
is a limit to be met: the hold is printed after each cost, whatever it is (owner, 2026-12-23)."""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import promo_cash  # noqa: E402

#: Section 1a's costs in its order, $ by year, expected (spec DECISIONS#u11-hold-test-per-cost and the close table)
EARLIER = (("order changes on data errors, a ceiling", (1250, 1250, 1250)), ("return freight", (9496, 17304, 21805)),
           ("cases partners keep, at cost", (716, 1038, 1398)), ("sales lost on short orders, a ceiling", (7300, 18348, 32227)),
           ("wrong tier billed too low", (443, 609, 661)))
NAME = "disaster 2, the price inversion"


def expected(b, G) -> dict[date, float]:
    """{day: $ the disaster costs that day}, its three parts together."""
    import own_site_slice12 as sizing
    import seed_error_injection as injection
    import seed_price_inversion as p
    s, jar = p.SCRIPTED, sizing.per_jar(G, sizing.PARCEL[1])
    jars, trade = s.resale_cases * sizing.CASE, float(G.trade_rate_card(2)["small"])
    goods = sizing.cost(G, 2)
    moved = [s.moved] + [s.windows[1][0] + timedelta(days=i) for i in range(p.SHOPS - 1)]
    days = [w[0] for m in moved for w in [w for w in s.windows if w[0] > m][:s.resale_orders]]
    resale = [p.Resale(f"order {i}", jars * sizing.TIER_3 * (1 - trade), jars * (jar["on the promo"] + goods)) for i in range(len(days))]
    n = p.error(b, [(f"shop {i}", m) for i, m in enumerate(moved)], "the Faire shop", resale, [])
    out: dict[date, float] = {}
    stops = [max(m, s.called) for m in moved] + [s.complaint]
    lost = [q for q in n.consequences if q.not_in_raw]
    for day, q in zip(days, [q for q in n.consequences if not q.not_in_raw], strict=True):
        out[day] = out.get(day, 0.0) + q.amount
    for since, q in zip(stops, lost, strict=True):
        span = (injection.LEDGER_END - since).days + 1
        for i in range(span):
            day = since + timedelta(days=i)
            out[day] = out.get(day, 0.0) + q.amount / span
    return out


def case(job):
    """(name, first hold, the note and its day, EBITDA) with `earlier` spread as the freight line is and `dated` on its own days."""
    name, earlier, dated = job
    G, F = promo_cash.setup()
    signed, extra = G.opex, [sum(c[t] for c in earlier) / 1e6 for t in range(3)]

    def with_costs(more):
        def opex():
            o = signed()
            total = [a + x for a, x in zip(o["total"], more)]
            return dict(o, lines=[(k, [a + x for a, x in zip(v, more)] if k == "freight" else v) for k, v in o["lines"]], total=total,
                        pct=[x / g * 100 for x, g in zip(total, G.GROSS)])
        G.opex = opex
        F._CACHE.clear()
    with_costs(extra)
    holds = F.holds(G.daily_ledger(call=promo_cash.Paid({d: v / 1e6 for d, v in dated.items()}))) if dated else [F.hold_day()]
    with_costs([x + sum(v for d, v in dated.items() if d.year == 2023 + t) / 1e6 for t, x in enumerate(extra)])
    when = F.call_date()
    return name, holds[0] if holds else None, f"{F.call_size(when):.3f} on {when}", " / ".join(f"{x:.4f}" for x in G.pnl()["ebitda"])


def jobs(dated):
    out = [("signed rows", (), {}), (f"{NAME}, alone", (), dated), (f"{NAME}, alone, all of it on its first day", (), {min(dated): sum(dated.values())})]
    out += [(f"+ {name}", tuple(c for _, c in EARLIER[:i]), {}) for i, (name, _) in enumerate(EARLIER, 1)]
    return [*out, (f"+ {NAME}", tuple(c for _, c in EARLIER), dated)]


def main() -> None:
    import realism_bundle
    G, _F = promo_cash.setup()
    dated = expected(realism_bundle.load(), G)
    print(f"{NAME}: expected ${sum(dated.values()):,.0f}, all in 2025, the first of it on {min(dated)}\n")
    print(f"{'after adding':66}{'first hold':14}{'note, $M':24}EBITDA, $M")
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:                  # a job changes the ledger's inputs, so none shares a process
        for name, hold, note, ebitda in pool.map(case, jobs(dated)):
            print(f"{name:66}{str(hold):14}{note:24}{ebitda}", flush=True)


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
