"""Two words on the online orders an over-shipped load made wait beside the co-packers' hold (ruling 20261227-0500, condition 2). PYTEST_DONT_REWRITE

Yes or no and nothing else: never a count, a week, a size or an order. An online row of costing.fct_lot_shipments has a `ship_date` only where its order waited,
the first day of the week it left in (DECISIONS, 2026-12-23, "U11 slice 5, round 2")."""
from __future__ import annotations

from datetime import timedelta

LONGEST = 3         # weeks: the longest wait DECISIONS records from the sizing that ruling 20261223-1345 let the loads' rule stand on
WAITED = "SELECT sku, sold_on, ship_date FROM costing.fct_lot_shipments WHERE channel IN ('dtc', 'amazon') AND ship_date IS NOT NULL"
INSIDE, OVER = "an online order waits from inside the hold", f"the longest online wait is over {LONGEST} weeks"


def words(rows, slip: dict, first, last) -> dict[str, str]:
    """`rows` WAITED's. `slip` the held sizes, `first` and `last` the hold's weeks (seed_plant_hold.window). From inside: a held size's order was still
    waiting at the end of one of those weeks, whenever it was placed."""
    from seed_plant_stockouts import WEEK_DAYS, week_ending         # here, for tests/one_job.py reads the words alone and must load no seeder
    waits = [(sku, week_ending(sold), week_ending(left)) for sku, sold, left in rows]
    return {INSIDE: "yes" if any(sku in slip and sold <= last and left > first for sku, sold, left in waits) else "no",
            OVER: "yes" if any(left - sold > timedelta(days=LONGEST * WEEK_DAYS) for _sku, sold, left in waits) else "no"}


def read(cur) -> dict[str, str]:
    """The two words on the world `cur` reads; none where no run is held."""
    import realism_bundle
    import seed_costing
    import seed_plant_hold
    from seed_config import ALL_PRODUCTS
    if not seed_costing.SLIP_HELD_RUNS:
        return {}
    hold = seed_plant_hold.window(seed_costing.slip_windows(realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS}))
    cur.execute(WAITED)
    return words(cur.fetchall(), hold.slip, hold.first, hold.last)
