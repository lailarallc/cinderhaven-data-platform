"""What reaches 2023 and 2024 when disaster 2, a 2025 event, is switched on (ruling 20261225-1200, condition 2)? Seed 0 built twice at one commit, the switch
off and on, read as the role that cannot read truth. Three rules, each pass or fail, written before the run; one that fails comes back, and none is changed after it.

The ruling's reading: two settings of costing are fixed on the whole window's volume and rounded to the fourth decimal of a unit (seed_costing.bill_prices' scale
effect; build_product_costs' freight scale), so more jars in 2025 move an earlier year's unit cost or unit freight by one step. A run planned on the year ahead
may also change size (simulate's safety stock): those are counted, and any that moves a month's unit cost by more than a step fails the rule.

    gh workflow run seed-runs.yml --ref <branch> -f tier=costing -f switch=seed_price_inversion.INVERSION_ON"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal

SINCE = date(2025, 1, 1)                      # the disaster's year: what is before it is what is judged
STEP = Decimal("0.0001")                      # the fourth decimal of a unit's price
READS = {
    "costs": """SELECT sku, cost_period, units_basis, standard_cost_per_unit, overhead_per_unit, manufactured_cost_per_unit,
                       freight_in_cost_per_unit
                FROM costing.fct_product_costs""",
    "runs": "SELECT run_id, sku, scheduled_date, completed_date, units_produced, run_reason, lot_cost FROM costing.fct_production_runs",
    "sold": "SELECT sku, sold_on, lot_code, channel, order_id, units FROM costing.fct_lot_shipments",
    "payments": """SELECT remittance_id, received_date, gross_amount, net_amount, trade_allowance, chargebacks_applied FROM raw.retailer_remittances""",
    "deductions": "SELECT remittance_id, deduction_type, deduction_date, amount FROM raw.retailer_deductions",
}
UNITS = "every size sold the same units in every month of 2023 and 2024"
PRICES = "every 2023 and 2024 cost difference is one step of a size's unit cost or unit freight in a month"
PAID = "every 2023 and 2024 payment that moved, moved by its own deduction rows, trade and fines"
CHECKS = (UNITS, PRICES, PAID)


def read(cur) -> dict[str, list[tuple]]:
    world = {}
    for name, sql in READS.items():
        cur.execute(sql)
        world[name] = [tuple(r) for r in cur.fetchall()]
    return world


def units(world: dict) -> dict:
    return {(sku, month): n for sku, month, n, *_ in world["costs"] if month < SINCE}


def runs(world: dict) -> dict:
    """{run: (what it is, its unit price to the fourth decimal)} of the runs made before the disaster's year. A run is its size, days, units and reason."""
    out = {}
    for _id, sku, planned, made, n, why, cost in world["runs"]:
        if made < SINCE:
            out[sku, planned, made, n, why] = (Decimal(cost) / n).quantize(STEP)
    return out


def issued(world: dict) -> Counter:
    """The units each sale before the disaster's year took from each lot, the own site's apart."""
    return Counter({(sku, day, lot, channel, order): n for sku, day, lot, channel, order, n in world["sold"] if day < SINCE and channel != "dtc"})


def stepped(was: dict, now: dict) -> bool:
    """Standard cost and overhead a unit are the same in every earlier month; manufactured cost and freight a unit differ by a step or nothing."""
    old, new = ({r[:2]: [Decimal(x) for x in r[3:]] for r in w["costs"] if r[1] < SINCE} for w in (was, now))
    return old.keys() == new.keys() and all(old[k][:2] == new[k][:2] and all(abs(x - y) <= STEP for x, y in zip(old[k][2:], new[k][2:])) for k in old)


def moved_payments(was: dict, now: dict) -> list[tuple[str, date, Decimal, Decimal]]:
    """[(payment, day, the cents its net moved, the cents its rows, trade and fines moved)] before the disaster's year."""
    taken = []
    for w in (was, now):
        by = defaultdict(Decimal)
        for of, _kind, _day, amount in w["deductions"]:
            by[of] += Decimal(amount)
        taken.append(by)
    old, new = ({r[0]: r for r in w["payments"]} for w in (was, now))
    out = []
    for i in sorted(old.keys() | new.keys()):
        a, b = old.get(i), new.get(i)
        if min(r[1] for r in (a, b) if r) >= SINCE or a == b:
            continue
        if not a or not b or a[1:3] != b[1:3]:
            raise ValueError("a payment before the disaster's year is another payment")
        lines = (taken[1][i] - taken[0][i]) + sum(Decimal(b[n]) - Decimal(a[n]) for n in (4, 5))
        out.append((i, a[1], Decimal(b[3]) - Decimal(a[3]), -lines))
    return out


def differing(was: dict, now: dict) -> Counter:
    """The deduction rows on those payments that are not in both worlds."""
    on = {i for i, *_ in moved_payments(was, now)}
    old, new = (Counter(r for r in w["deductions"] if r[0] in on) for w in (was, now))
    return (old - new) + (new - old)


def checks(was: dict, now: dict) -> dict[str, bool]:
    if not all(world[name] for world in (was, now) for name in READS):
        raise ValueError("a table that is compared is empty")
    if sum(r[2] for r in was["costs"] if r[1] >= SINCE) == sum(r[2] for r in now["costs"] if r[1] >= SINCE):
        raise ValueError("the disaster's year sold the same units: these are not the two worlds")
    return {UNITS: units(was) == units(now), PRICES: stepped(was, now),
            PAID: all(net == rows for _i, _day, net, rows in moved_payments(was, now))}


def figures(was: dict, now: dict) -> dict[str, int]:
    """The rules as 1 or 0, then how much there was to judge. No row, no size, no dollar."""
    a, b = runs(was), runs(now)
    rows = differing(was, now)
    out = {**{name: int(ok) for name, ok in checks(was, now).items()},
           "runs of 2023 and 2024": len(a), "of them, of another size or day": len(a.keys() - b.keys()),
           "of them, at another unit price": sum(a[k] != b[k] for k in a.keys() & b.keys()),
           "sales of 2023 and 2024 off another lot, the own site's apart": len(issued(was) - issued(now))}
    paid = moved_payments(was, now)
    for year in (2023, 2024):
        out[f"payments of {year} that moved"] = sum(day.year == year for _i, day, *_ in paid)
    for kind, year in sorted({(r[1], r[2].year) for r in rows}):
        out[f"deduction rows that differ on them: {kind}, dated {year}"] = sum(n for r, n in rows.items() if (r[1], r[2].year) == (kind, year))
    return out
