"""What A10.07's co-packer hold would leave short in the worlds as they are built, before any cut is (U10, the co-packer hold). A run
completing from the hold to the release plus A5.29's co-pack lead lands the week after that day instead. What a size sells by then, less
what was made of it before the hold, has nothing to ship from. Nothing is written, nothing is judged."""
from datetime import timedelta

SOLD = """SELECT sku, sold_on, channel IN ('retailer', 'distributor', 'small_account'), sum(units)::float8
          FROM costing.fct_lot_shipments WHERE sku = ANY(%s) GROUP BY 1, 2, 3 ORDER BY 1, 2"""
MADE = """SELECT sku, sum(units_produced)::float8 FROM costing.fct_production_runs WHERE sku = ANY(%s) AND completed_date < %s
          GROUP BY 1"""


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing
    from seed_config import ALL_PRODUCTS
    windows = seed_costing.slip_windows(realism_bundle.load(), {p["sku"]: p for p in ALL_PRODUCTS})
    sizes = list(windows)
    hold = min(on for on, _ in windows.values())
    lead = seed_costing.A529_LEAD_WEEKS["co"]
    cur.execute(MADE, (sizes, hold))
    made = dict(cur.fetchall())
    cur.execute(SOLD, (sizes,))
    sold = cur.fetchall()
    cur.execute("SELECT sum(units)::float8 FROM costing.fct_lot_shipments WHERE sold_on BETWEEN '2025-01-01' AND '2025-12-31'")
    year = cur.fetchone()[0]
    out = {}
    before, after = 0.0, 0.0
    for sku, day, _w, units in sold:
        before += units if day < hold else 0.0
        after += units if hold <= day < hold + timedelta(days=30) else 0.0
    out["co-packed stock at the hold, days of the next 30 days' sales"] = 30 * (sum(made.values()) - before) / after
    for weeks in (6, 7, 8):
        for wait in (0, 1):               # sold from the day it completes, or from the week after, as costing receives a run
            left, short = dict(made), 0.0
            for sku, day, _w, units in sold:
                back = windows[sku][1] + timedelta(weeks=weeks - lead)
                if day > back + timedelta(days=(5 - back.weekday()) % 7 if wait else 0):
                    continue
                have = left.get(sku, 0.0)
                short += max(0.0, units - max(0.0, have)) if day >= hold else 0.0
                left[sku] = have - units
            out[f"short at {weeks} weeks, {'received the week after' if wait else 'received that day'}, % of 2025's units"] = 100 * short / year
    pooled = sum(made.values()) - before
    need = sum(u for sku, day, _w, u in sold if hold <= day <= windows[sku][1])
    out["short at 8 weeks if every size shared one stock, % of 2025's units"] = 100 * max(0.0, need - pooled) / year
    return {k: round(float(v), 3) for k, v in out.items()}
