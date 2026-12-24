"""Seed the copack schema's five co-packer tables (plan U2).

Ported from production-demand-forecast's db/seed_copack.py: same tables, same
columns. Draws nothing at random. The SKU-keyed config and schedule come from
seed_config.py (the one catalog); on-hand stock is each size's weeks of cover
times its generated demand (U9 R1 step 3c), read from the order lines this run
wrote. The co-packer and its two lines stay here.

seed_all.py's DDL step applies sql/copack_schema.sql, which drops and recreates
only these five tables (that repo's forecast snapshot tables in copack are left
alone); this module inserts their rows and checks them. seed_all.py runs it.
"""
from __future__ import annotations

from datetime import timedelta

import psycopg2

from seed_config import (
    COPACK_COVER_WEEKS, COPACK_PRODUCTION_SCHEDULE, COPACK_SKU_PRODUCTION_CONFIG, COPACK_STOCK_AS_OF,
    DATABASE_URL, HEALTHY_COVER_WEEKS, catalogue_on,
)

DEMAND_WEEKS = 13   # the trailing quarter of orders, to the as-of date, sets a size's weekly demand

CO_PACKERS = [
    ("COPACK-001", "Midwest Production Partners, LLC", "Racine, WI",
     "Single co-packer for all Cinderhaven product lines in v1"),
]

PRODUCTION_LINES = [
    # Line A: Artisan Sauces + top 5 Specialty Condiments (SHARED): the conflict story.
    ("LINE-A", "COPACK-001", "Line A — Wet/Sauce",
     "Artisan Sauces; Specialty Condiments (top 5)",
     "Shared line. Artisan Sauces top 5 SKUs and Condiments top 5 SKUs "
     "compete for the same production window."),
    # Line B: remaining Condiments + Pantry, Dried Goods, Snack Bites (DEDICATED).
    ("LINE-B", "COPACK-001", "Line B — Condiments/Dry",
     "Specialty Condiments (remaining); Pantry Staples",
     "Dedicated line. No shared-line conflicts in v1."),
]

INSERTS = [
    ("copack.co_packers (co_packer_id, name, location, notes)", CO_PACKERS),
    ("copack.production_lines (line_id, co_packer_id, line_name, product_line_affinity, notes)", PRODUCTION_LINES),
    ("copack.sku_production_config (sku, line_id, lead_time_weeks, min_run_cases, notes)",
     COPACK_SKU_PRODUCTION_CONFIG),
    ("copack.production_schedule (run_id, sku, line_id, scheduled_week, quantity_cases, status)",
     COPACK_PRODUCTION_SCHEDULE),
]
INVENTORY_TARGET = "copack.sku_inventory (sku, as_of_date, on_hand_cases, notes)"


def inventory_rows(cur) -> list[tuple]:
    """One row per size on sale that day: weeks of cover times the size's weekly demand in cases, the units its retailer and
    distributor orders asked for in the DEMAND_WEEKS before the as-of date."""
    start = COPACK_STOCK_AS_OF - timedelta(weeks=DEMAND_WEEKS)
    cur.execute(
        "SELECT sku, sum(units) FROM ("
        " SELECT l.sku, l.units_ordered AS units FROM raw.retailer_order_lines l"
        " JOIN raw.retailer_orders o USING (order_id) WHERE o.po_date >= %(s)s AND o.po_date < %(e)s"
        " UNION ALL"
        " SELECT l.sku, l.units_ordered FROM raw.distributor_order_lines l"
        " JOIN raw.distributor_orders o USING (order_id) WHERE o.po_date >= %(s)s AND o.po_date < %(e)s"
        ") d GROUP BY sku", {"s": start, "e": COPACK_STOCK_AS_OF})
    units = dict(cur.fetchall())
    rows = []
    for p in catalogue_on(COPACK_STOCK_AS_OF):
        weekly_cases = units.get(p["sku"], 0) / DEMAND_WEEKS / p["case_pack_qty"]
        cover = COPACK_COVER_WEEKS[p["sku"]]
        note = "healthy" if cover == HEALTHY_COVER_WEEKS else f"stocks out ~week {cover}"
        rows.append((p["sku"], COPACK_STOCK_AS_OF.isoformat(), round(cover * weekly_cases), note))
    return rows


def seed(cur) -> list[tuple]:
    inventory = inventory_rows(cur)
    for target, rows in INSERTS + [(INVENTORY_TARGET, inventory)]:
        n_cols = len(rows[0])
        cur.executemany(f"INSERT INTO {target} VALUES ({', '.join(['%s'] * n_cols)})", rows)
        print(f"  {target.split(' ')[0]}: {len(rows)} rows")
    return inventory


def verify(cur, inventory: list[tuple]) -> None:
    """The original seeder's checks, against the qualified tables."""
    checks = [
        ("SELECT count(*) FROM copack.sku_production_config", len(COPACK_SKU_PRODUCTION_CONFIG)),
        ("SELECT count(*) FROM copack.production_schedule", len(COPACK_PRODUCTION_SCHEDULE)),
        ("SELECT count(*) FROM copack.sku_inventory", len(inventory)),
        # U9 R1 step 3c: every size on sale that day has stock
        ("SELECT count(*) FROM raw.product_master p LEFT JOIN copack.sku_inventory i "
         "ON i.sku = p.sku WHERE i.sku IS NULL AND p.pack_format = 'each' "
         f"AND p.available_from <= '{COPACK_STOCK_AS_OF}' "
         f"AND coalesce(p.discontinued_date > '{COPACK_STOCK_AS_OF}', true)", 0),
        # every catalog SKU has a production config row
        ("SELECT count(*) FROM raw.product_master p LEFT JOIN copack.sku_production_config c "
         "ON c.sku = p.sku WHERE c.sku IS NULL", 0),
        # the hero SKU has exactly one booked run
        ("SELECT count(*) FROM copack.production_schedule WHERE sku = 'CHP-AS-001-S'", 1),
    ]
    for sql, want in checks:
        cur.execute(sql)
        got = cur.fetchone()[0]
        if got != want:
            raise SystemExit(f"copack check failed: {sql!r} returned {got}, expected {want}")
    # at least one week with two or more Line-A SKUs scheduled (the conflict story)
    cur.execute("SELECT count(*) FROM (SELECT scheduled_week FROM copack.production_schedule "
                "WHERE line_id = 'LINE-A' GROUP BY scheduled_week HAVING count(DISTINCT sku) >= 2) t")
    if cur.fetchone()[0] < 1:
        raise SystemExit("copack check failed: no week with 2+ Line-A SKUs scheduled")


def main() -> None:
    print("Seeding copack...")
    with psycopg2.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        verify(cur, seed(cur))
    conn.close()
    print("copack seeded and verified.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
