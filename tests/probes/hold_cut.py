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
    cur.execute(MADE, (sizes, hold))
    left = dict(cur.fetchall())
    cur.execute(SOLD, (sizes,))
    short = {True: 0.0, False: 0.0}
    by_month, first, hit = {}, None, set()
    for sku, day, wholesale, units in cur.fetchall():
        if day > windows[sku][1] + timedelta(days=(5 - windows[sku][1].weekday()) % 7):   # received the week after
            continue
        have = left.get(sku, 0.0)
        cut = max(0.0, units - max(0.0, have))
        left[sku] = have - units
        if cut and day >= hold:
            short[wholesale] += cut
            by_month[day.month] = by_month.get(day.month, 0.0) + cut
            hit.add(sku)
            first = min(first or day, day)
    cur.execute("SELECT sum(units)::float8 FROM costing.fct_lot_shipments WHERE sold_on BETWEEN '2025-01-01' AND '2025-12-31'")
    year = cur.fetchone()[0]
    return {k: round(float(v), 3) for k, v in {
        "wholesale units short": short[True], "online units short": short[False], "sizes short, of the co-packed": len(hit),
        "short, % of 2025's units": 100 * sum(short.values()) / year, "of it in December 2024, %": 100 * by_month.get(12, 0) / year,
        "of it in January 2025, %": 100 * by_month.get(1, 0) / year,
        "days from the hold to the first short": (first - hold).days if first else -1}.items()}
