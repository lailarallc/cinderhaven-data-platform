"""What does disaster 1, an event of 2024, move in the orders of other years and other accounts? Seed 0 built twice at one commit, the switch off and on,
read as the role that cannot read truth. Four rules, each pass or fail, written before the run they judge (ruling 20261225-1500). They replace the three
of rulings 20261225-1230 and -1300 after run 51734481490 failed two of them: a rewrite after a red, for the reasons in DECISIONS. One that fails comes back.

- PLACED: the dollars placed are the same, to the cent, for every account and year but the disaster's three accounts in 2024. seed_orders.plan_account fits
  a year's dollars on the plan's own units. Raw holds those as the lines not cancelled at their current units: a kept cancel's units are ordered again on
  another PO of the year, with no row for it, and units first asked for are worked back from the plan through drawn revisions.
- OTHER_YEARS: in 2023 and 2025 the POs are the same ones on the same days, and only Walmart's differ. Nothing here judges which sizes or units they hold.
- ALONE: no PO of any account but Walmart differs, in its sizes or the units first asked for, in any year. Each is planned on its own sales with a stream
  of its own; Kroger's and Sprouts' cuts come after their lines are written.
- CAUSE: why Walmart's 2023 moves. Its last POs of 2023 cover early 2024, whose sales the disaster's surge takes units from; the year is fitted again to
  the same dollars. So Walmart, planned on the switched-on sales with the switched-off units put back in the weeks a 2023 PO covers, has the 2023 lines
  of the switched-off plan. What is put back comes off the surge's own week, so the size's average week, which ranks the sizes, stands.

What ships and is invoiced follows from the orders and from the plant's stock: a PO placed the same and invoiced otherwise is counted, not judged.

    gh workflow run seed-runs.yml --ref <branch> -f tier=costing -f switch=seed_case_pack.CASE_PACK_ON"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

GENERATION = str(Path(__file__).resolve().parents[2] / "generation")
THREE = ("RET-WALMART", "RET-KROGER", "RET-SPROUTS")
ITS_YEAR = 2024
OTHERS = (2023, 2025)                       # the window's years that are not the disaster's
SMALL = "small accounts"
LINES = """SELECT o.order_id, o.{account}, o.po_date, l.sku, l.units_originally_requested, l.unit_price,
                  coalesce((SELECT sum(least(s.units_shipped, l.units_current)) FROM raw.{c}_shipment_lines s JOIN raw.{c}_shipments h USING (shipment_id)
                            WHERE h.order_id = o.order_id AND s.sku = l.sku), 0)::int,
                  CASE WHEN l.is_cancelled THEN 0 ELSE l.units_current END
           FROM raw.{c}_orders o JOIN raw.{c}_order_lines l USING (order_id) WHERE o.po_date <= DATE '2025-12-31'"""
READS = {c: LINES.format(c=c, account=a) for c, a in
         (("retailer", "retailer_id"), ("distributor", "distributor_id"), ("small_account", "small_account_id"))}
PLACED = "the dollars placed are the same for every account and year but the disaster's three accounts in 2024"
OTHER_YEARS = "in 2023 and 2025 the POs are the same ones on the same days, and only Walmart's differ"
ALONE = "no order of any account but Walmart differs in sizes or in units first asked for, in any year"
CAUSE = "Walmart's 2023 moves only through the early 2024 sales its last orders cover"
CHECKS = (PLACED, OTHER_YEARS, ALONE, CAUSE)
SALES = "sales"                              # Walmart's, as seed_orders reads them


def read(cur) -> dict[str, list[tuple]]:
    world = {}
    for name, sql in READS.items():
        cur.execute(sql)
        world[name] = [tuple(r) for r in cur.fetchall()]
    sys.path.insert(0, GENERATION)
    import seed_orders
    return world | {SALES: seed_orders.load_sales(cur)[THREE[0]]}


def planned_at():
    """(account, size, day) -> the price in cents the plan was priced at. Not raw's own: a wrong tier keyed after the plan is on that one."""
    sys.path.insert(0, GENERATION)
    import seed_retailer
    from seed_ladder import cents
    drift = seed_retailer.stale_cells()
    return lambda channel, account, sku, day: cents(seed_retailer.invoiced_price(account, sku, day, drift if channel == "retailer" else ()))


def placed(world: dict, price) -> dict[tuple, int]:
    """{(account, year): cents placed} on the lines not cancelled, the small accounts together, at their lines' own price: no plan of theirs is fitted to a year's dollars."""
    out = defaultdict(int)
    for channel in READS:
        for _id, account, day, sku, units, paid, _shipped, live in world[channel]:
            if channel == "small_account":
                out[SMALL, day.year] += int(units * Decimal(paid) * 100)
            else:
                out[account, day.year] += live * price(channel, account, sku, day)
    return dict(out)


def pos(world: dict) -> dict[tuple, dict]:
    """{(channel, account, year): {(order, day): {size: units first asked for}}}."""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for channel in READS:
        for i, account, day, sku, units, *_ in world[channel]:
            out[channel, account, day.year][i, day][sku] = units
    return out


def moved(was: dict, now: dict) -> dict[tuple, Counter]:
    """{(channel, account, year): Counter of its POs that differ: "not the same PO", "another size", "other units"}, those with none left out."""
    old, new, out = pos(was), pos(now), {}
    for at in old.keys() | new.keys():
        a, b, n = old.get(at, {}), new.get(at, {}), Counter()
        n["not the same PO"] = len(a.keys() ^ b.keys())
        for i in a.keys() & b.keys():
            if a[i] != b[i]:
                n["another size" if a[i].keys() != b[i].keys() else "other units"] += 1
        if +n:
            out[at] = +n
    return out


def plan_2023(sales, price) -> list[tuple]:
    """[(day, ship-to, the last day it covers, its lines)] of Walmart's 2023 POs, by the seeder's own planner and stream."""
    import contextlib
    import io
    import seed_orders
    from seed_config import init_rng
    with contextlib.redirect_stdout(io.StringIO()):
        plan = seed_orders.plan_account(init_rng(seed_orders.STREAMS[THREE[0]]), THREE[0], sales, lambda sku, day: price("retailer", THREE[0], sku, day) / 100)
    return [(po.day, po.ship_to, po.until, list(po.lines)) for po in plan if po.day.year == OTHERS[0]]


def put_back(off, on, until: date):
    """The switched-on `on` with `off`'s units in the 2024 weeks a day up to `until` is in, each size's year held on its own largest week of difference.
    None where the two are not the disaster's pair: a week outside its year differs, a size's year does not hold, or that week cannot take it."""
    units = {}
    for sku in on.units.keys() | off.units.keys():
        a, b = off.units.get(sku, {}), on.units.get(sku, {})
        apart = [w for w in a.keys() | b.keys() if a.get(w, 0) != b.get(w, 0)]
        if not apart:
            units[sku] = b
            continue
        if any(w.year != ITS_YEAR for w in apart) or a.keys() != b.keys() or sum(a.values()) != sum(b.values()):
            return None
        surge = max(apart, key=lambda w: b[w] - a[w])
        new = {w: a[w] if w.year == ITS_YEAR and w - timedelta(6) <= until else n for w, n in b.items()}
        new[surge] -= sum(new.values()) - sum(b.values())
        if surge - timedelta(6) <= until or new[surge] <= 0:
            return None
        units[sku] = {w: new[w] for w in b}
    return replace(on, units={sku: units[sku] for sku in on.units})


def by_january(was: dict, now: dict, price, found: dict) -> bool:
    """CAUSE. False too where raw's 2023 moved and the plan's did not, or the reverse, so it cannot pass on nothing."""
    off, on = (plan_2023(w[SALES], price) for w in (was, now))
    if (off != on) != (("retailer", THREE[0], OTHERS[0]) in found):
        return False
    back = put_back(was[SALES], now[SALES], max(until for *_, until, _lines in off))
    return back is not None and plan_2023(back, price) == off


def checks(was: dict, now: dict, price=None) -> dict[str, bool]:
    if not all(world[name] for world in (was, now) for name in READS):
        raise ValueError("a table that is compared is empty")
    found = moved(was, now)
    if not any(account == THREE[0] and year == ITS_YEAR for _c, account, year in found):
        raise ValueError("the disaster's own account placed the same orders that year: these are not the two worlds")
    price = price or planned_at()
    a, b = ({at: v for at, v in placed(w, price).items() if not (at[0] in THREE and at[1] == ITS_YEAR)} for w in (was, now))
    return {PLACED: a == b,
            OTHER_YEARS: all(account == THREE[0] and not n["not the same PO"] for (_c, account, year), n in found.items() if year in OTHERS),
            ALONE: not any(account != THREE[0] for _c, account, _y in found),
            CAUSE: by_january(was, now, price, found)}


def others(was: dict, now: dict) -> int:
    """How many accounts ALONE judges."""
    return len({(channel, account) for w in (was, now) for channel, account, _y in pos(w) if account != THREE[0]})


def otherwise(was: dict, now: dict) -> Counter:
    """{year: the POs placed the same in both worlds whose lines were not invoiced the same}, outside the disaster's year."""
    a, b = pos(was), pos(now)
    same = {i for at in a.keys() & b.keys() if at[2] in OTHERS for i in a[at].keys() & b[at].keys() if a[at][i] == b[at][i]}
    old, new = ({(r[0], r[3]): (r[2], r[5], r[6]) for name in READS for r in w[name]} for w in (was, now))
    ids = {i for i, _day in same}
    return Counter(day.year for i, day in {(i, old[i, s][0]) for i, s in old if i in ids and old[i, s] != new[i, s]})


def figures(was: dict, now: dict, price=None) -> dict[str, int]:
    """The rules as 1 or 0, then how many POs of the two other years there were to judge. No size, no dollar, and nothing of the disaster's own year."""
    found, invoiced = moved(was, now), otherwise(was, now)
    out = {name: int(ok) for name, ok in checks(was, now, price).items()}
    out["other accounts judged"] = others(was, now)
    for year in OTHERS:
        n = sum((c for at, c in found.items() if at[2] == year), Counter())
        out |= {f"POs of {year} that take another size": n["another size"], f"POs of {year} with the same sizes and other units": n["other units"],
                f"POs of {year} in one world only": n["not the same PO"], f"accounts whose {year} POs moved": sum(at[2] == year for at in found),
                f"POs of {year} placed the same and invoiced otherwise": invoiced[year]}
    return out
