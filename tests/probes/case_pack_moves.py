"""What does disaster 1, an event of 2024, move in the orders of other years and other accounts (ruling 20261225-1230, condition 3)? Seed 0 built twice at one
commit, the switch off and on, read as the role that cannot read truth. Three rules, each pass or fail, written before the run; one that fails comes back,
and none is changed after it.

The ruling's reading: seed_orders.plan_account ranks the sizes a PO may take by what is owed over a size's average week, which is taken over the whole
window, and carries what is owed from year to year. The surge changes both. So a PO of any year can take another size; the year's units are then fitted
again to the same dollars, so other lines of that account-year move by cases; and a later year starts from what the one before still owes.

- PLACED: the dollars placed, the units first asked for at the price the plan was priced at, are the same to the cent for each account and year, but for
  the disaster's three accounts in 2024.
- SIZES: the POs of 2023 and 2025 are the same ones, on the same days. Where an account's lines of such a year are not the same, one of its POs of that
  year takes another size, or the account's lines already moved in an earlier year.
- ALONE (ruling 20261225-1300): no PO of any account but those three differs, in its sizes or the units first asked for, in any year. An account is planned
  on its own sales with a stream of its own, so one the disaster's sales do not touch places what it did. If this fails, that reading of the cause is wrong.

What they do not judge: once Walmart's 2024 has moved, its 2025 is held only to the same POs on the same days at the same dollars.

What ships and is invoiced follows from the orders and from the plant's stock: a PO placed the same and invoiced otherwise is counted, not judged.

    gh workflow run seed-runs.yml --ref <branch> -f tier=costing -f switch=seed_case_pack.CASE_PACK_ON"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

THREE = ("RET-WALMART", "RET-KROGER", "RET-SPROUTS")
ITS_YEAR = 2024
OTHERS = (2023, 2025)                       # the window's years that are not the disaster's
SMALL = "small accounts"
LINES = """SELECT o.order_id, o.{account}, o.po_date, l.sku, l.units_originally_requested, l.unit_price,
                  coalesce((SELECT sum(least(s.units_shipped, l.units_current)) FROM raw.{c}_shipment_lines s JOIN raw.{c}_shipments h USING (shipment_id)
                            WHERE h.order_id = o.order_id AND s.sku = l.sku), 0)::int
           FROM raw.{c}_orders o JOIN raw.{c}_order_lines l USING (order_id) WHERE o.po_date <= DATE '2025-12-31'"""
READS = {c: LINES.format(c=c, account=a) for c, a in
         (("retailer", "retailer_id"), ("distributor", "distributor_id"), ("small_account", "small_account_id"))}
PLACED = "the dollars placed are the same for every account and year but the disaster's three accounts in 2024"
SIZES = "every 2023 and 2025 difference in an order is a PO taking another size, or that carried forward"
ALONE = "no order of any other account differs in sizes or in units first asked for, in any year"
CHECKS = (PLACED, SIZES, ALONE)


def read(cur) -> dict[str, list[tuple]]:
    world = {}
    for name, sql in READS.items():
        cur.execute(sql)
        world[name] = [tuple(r) for r in cur.fetchall()]
    return world


def planned_at():
    """(account, size, day) -> the price in cents the plan was priced at. Not raw's own: a wrong tier keyed after the plan is on that one."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "generation"))
    import seed_retailer
    from seed_ladder import cents
    drift = seed_retailer.stale_cells()
    return lambda channel, account, sku, day: cents(seed_retailer.invoiced_price(account, sku, day, drift if channel == "retailer" else ()))


def placed(world: dict, price) -> dict[tuple, int]:
    """{(account, year): cents placed}, the small accounts together, at their lines' own price: no plan of theirs is fitted to a year's dollars."""
    out = defaultdict(int)
    for channel, rows in world.items():
        for _id, account, day, sku, units, paid, _shipped in rows:
            if channel == "small_account":
                out[SMALL, day.year] += int(units * Decimal(paid) * 100)
            else:
                out[account, day.year] += units * price(channel, account, sku, day)
    return dict(out)


def pos(world: dict) -> dict[tuple, dict]:
    """{(channel, account, year): {(order, day): {size: units first asked for}}}."""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for channel, rows in world.items():
        for i, account, day, sku, units, *_ in rows:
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


def explained(found: dict[tuple, Counter]) -> bool:
    """SIZES, on moved()'s."""
    return all(not n["not the same PO"] and (n["another size"] > 0 or any((channel, account, y) in found for y in range(OTHERS[0], year)))
               for (channel, account, year), n in found.items() if year in OTHERS)


def checks(was: dict, now: dict, price=None) -> dict[str, bool]:
    if not all(world[name] for world in (was, now) for name in READS):
        raise ValueError("a table that is compared is empty")
    found = moved(was, now)
    if not any(account == THREE[0] and year == ITS_YEAR for _c, account, year in found):
        raise ValueError("the disaster's own account placed the same orders that year: these are not the two worlds")
    price = price or planned_at()
    a, b = ({at: v for at, v in placed(w, price).items() if not (at[0] in THREE and at[1] == ITS_YEAR)} for w in (was, now))
    return {PLACED: a == b, SIZES: explained(found), ALONE: not any(account not in THREE for _c, account, _y in found)}


def others(was: dict, now: dict) -> int:
    """How many accounts ALONE judges."""
    return len({(channel, account) for w in (was, now) for channel, account, _y in pos(w) if account not in THREE})


def otherwise(was: dict, now: dict) -> Counter:
    """{year: the POs placed the same in both worlds whose lines were not invoiced the same}, outside the disaster's year."""
    a, b = pos(was), pos(now)
    same = {i for at in a.keys() & b.keys() if at[2] in OTHERS for i in a[at].keys() & b[at].keys() if a[at][i] == b[at][i]}
    old, new = ({(r[0], r[3]): (r[2], r[5], r[6]) for rows in w.values() for r in rows} for w in (was, now))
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
