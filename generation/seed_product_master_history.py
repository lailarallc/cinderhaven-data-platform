"""Seed product_master_history: monthly snapshots of what each size's product file holds, from its start through SNAPSHOT_END.

The gaps are the product file's own (seed_config.compute_defect_profile, A2.14), so the two tables tell one story: a field
blank in raw.product_master is blank in every snapshot, because no row says the file is put right inside the window. UPC and
case weight have no A2.14 class, so both are present throughout. data_quality_score counts the four flags; it is not A4.34's score.

Usage (from project root or scripts/ directory):
    python generation/seed_product_master_history.py
"""
from __future__ import annotations

import io
import os
import sys
from datetime import date, timedelta

# Allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from seed_config import (
    CLUB_SKUS, DATABASE_URL, DISCONTINUED, IN_CATALOGUE_FROM, LAUNCH_SKUS, PRODUCT_MASTER_HISTORY_SKUS, compute_defect_profile,
)

import psycopg2

SNAPSHOT_END = date(2026, 2, 1)

# seed_config, this path's order; the club packs and the launches follow, and their history starts on the day they enter the catalogue
ALL_SKUS = PRODUCT_MASTER_HISTORY_SKUS + [p["sku"] for p in CLUB_SKUS + LAUNCH_SKUS]


def months_range(start: date, end: date):
    """Yield the first of each month from start through end (inclusive)."""
    current = date(start.year, start.month, 1)
    while current <= end:
        yield current
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)


#: the product_master field each flag reads
FLAGS = {"gtin14_present": "gtin14", "upc_present": "upc", "case_dims_present": "case_length_in", "case_weight_present": "case_weight_lbs"}


def generate_rows(profile: dict[str, dict]) -> list[tuple]:
    rows = []
    for sku in ALL_SKUS:
        blank = profile[sku]["missing_fields"]
        flags = [not blank.get(field, False) for field in FLAGS.values()]
        # from the size's first month in the catalogue, A7.09's year before the window included, to its last
        for snap in months_range(IN_CATALOGUE_FROM[sku], min(SNAPSHOT_END, DISCONTINUED.get(sku, date.max) - timedelta(days=1))):
            rows.append((sku, snap.isoformat(), *flags, sum(flags)))
    return rows


def load_rows(rows: list[tuple]) -> None:
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE raw.product_master_history")
            sql = (
                "COPY raw.product_master_history "
                "(sku, snapshot_date, gtin14_present, upc_present, "
                "case_dims_present, case_weight_present, data_quality_score) "
                "FROM STDIN WITH (FORMAT text, NULL '\\N')"
            )
            buf = io.StringIO()
            for row in rows:
                line = "\t".join("\\N" if v is None else str(v) for v in row)
                buf.write(line + "\n")
            buf.seek(0)
            cur.copy_expert(sql, buf)
        conn.commit()
        print(f"Loaded {len(rows):,} rows into raw.product_master_history")
    finally:
        conn.close()


def main() -> None:
    rows = generate_rows(compute_defect_profile())
    print(f"Generating {len(rows):,} snapshots ({len(ALL_SKUS)} SKUs, monthly from each one's start)")
    load_rows(rows)
    print("Done.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
