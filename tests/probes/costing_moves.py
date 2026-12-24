"""Did build c move costing only by moving Amazon orders to other days (ruling 20261225-0330, condition 1)? Two builds of seed 0, one at the commit before build c and
one at it, read as the role that cannot read truth. Four checks, each pass or fail. tests/ci_seeds.py compare builds the two and prints `figures`: no row, no size, no
dollar. Written before either result was read; a check that fails is a defect and comes back, and no check is changed after it.

    gh workflow run seed-runs.yml --ref <branch> -f tier=compare"""
from __future__ import annotations

from collections import Counter

BEFORE, AFTER = "283f97abfab3c78633eed1c09214b85a19bafbe8", "2d2529f61b5470ecb0e0f0c502bb9ebdabfcfd55"

#: What is read of a world, the row's own name first. Left out of the invoices: invoice_amount and days_vs_terms, which the database works out from the columns
#: here. Left out of the lots: their dates, one of which the damage pass changes.
READS = {
    "basis": "SELECT sku, cost_period, units_basis FROM costing.fct_product_costs",
    "runs": "SELECT run_id, sku, supplier_id, scheduled_date, completed_date, units_produced, lot_cost, run_reason FROM costing.fct_production_runs",
    "lots": "SELECT lot_code, sku, run_id FROM costing.dim_inventory_lots",
    "invoices": """SELECT invoice_id, supplier_id, invoice_type, invoice_date, due_date, paid_date, goods_amount, moq_fee, run_id, freight_surcharge,
                   short_ship_credit FROM costing.fct_supplier_invoices""",
    "orders": """SELECT l.sku, o.order_date, l.quantity, count(*) FROM raw.amazon_orders o JOIN raw.amazon_order_lines l USING (order_id) GROUP BY 1, 2, 3""",
}
MAY_DIFFER = 3                # the invoice columns ruled free to move, last in READS: run_id, freight_surcharge, short_ship_credit
SKU, ORDERED = 1, 3           # in a run

BASIS = "every size and month has the same units basis"
SIZES = "every run that differs is on a size with a moved Amazon order"
INVOICES = "supplier invoices differ only in run, freight surcharge and short-ship credit"
COUNTS = "no run, lot or invoice was added or dropped"
CHECKS = (BASIS, SIZES, INVOICES, COUNTS)


def read(cur) -> dict[str, list[tuple]]:
    world = {}
    for name, sql in READS.items():
        cur.execute(sql)
        world[name] = [tuple(r) for r in cur.fetchall()]
    return world


def moved(was: dict, now: dict) -> set[str]:
    """The sizes with an Amazon order on another day."""
    return {r[0] for r in set(was["orders"]) ^ set(now["orders"])}


def differing(was: dict, now: dict) -> list[tuple]:
    """Every run's row that is not in both worlds, from either."""
    return list(set(was["runs"]) ^ set(now["runs"]))


def made(world: dict) -> Counter:
    """Every run, lot and invoice by its number and what it is: a run by its size, a lot by its size and run, an invoice by its supplier and type. A run is its
    size's nth, so one made in another week is the same run; `figures` counts those apart."""
    return Counter([("run", *r[:2]) for r in world["runs"]] + [("lot", *r) for r in world["lots"]] + [("invoice", *r[:3]) for r in world["invoices"]])


def checks(was: dict, now: dict) -> dict[str, bool]:
    """{each of CHECKS: whether it holds}. An empty table, or two worlds with no moved order between them, is no evidence: it stops here."""
    if not all(world[name] for world in (was, now) for name in READS):
        raise ValueError("a table that is compared is empty")
    if not moved(was, now):
        raise ValueError("no Amazon order moved: these are not the two worlds")
    fixed = [Counter(r[:-MAY_DIFFER] for r in world["invoices"]) for world in (was, now)]
    return {BASIS: Counter(was["basis"]) == Counter(now["basis"]),
            SIZES: {r[SKU] for r in differing(was, now)} <= moved(was, now),
            INVOICES: fixed[0] == fixed[1],
            COUNTS: made(was) == made(now)}


def figures(was: dict, now: dict) -> dict[str, int]:
    """The checks as 1 or 0, then how much there was to check: counts of costing's own rows, no verdict in them."""
    ordered = [{r[0]: r[ORDERED] for r in world["runs"]} for world in (was, now)]
    return {**{name: int(ok) for name, ok in checks(was, now).items()},
            "sizes with a moved Amazon order": len(moved(was, now)),
            "sizes with a run that differs": len({r[SKU] for r in differing(was, now)}),
            "runs that differ": len({r[0] for r in differing(was, now)}),
            "of them, ordered on another day": sum(ordered[1].get(i) != day for i, day in ordered[0].items())}
