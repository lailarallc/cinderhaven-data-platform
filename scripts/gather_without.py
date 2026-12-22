"""Print sql/canonical_gather.sql for an instance that does not hold U8's new channel tables yet.

Production is pre-U8 until U12 rebuilds it. verify-production-figures.yml names the tables production lacks, and each
is read here as an empty table, so the new channels add nothing. Any table outside EMPTY is refused, never emptied.
U12 removes this step in the change that rebuilds production.

    python scripts/gather_without.py raw.amazon_orders ... > gather.sql
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SQL = Path(__file__).resolve().parent.parent / "sql" / "canonical_gather.sql"
EMPTY = {
    "raw.small_account_orders":
        "(SELECT NULL::text AS order_id, NULL::text AS small_account_id, NULL::date AS po_date WHERE false)",
    "raw.small_account_shipments": "(SELECT NULL::text AS shipment_id, NULL::text AS order_id WHERE false)",
    "raw.small_account_shipment_lines":
        "(SELECT NULL::text AS shipment_id, NULL::text AS sku, NULL::integer AS units_shipped WHERE false)",
    "raw.small_account_order_lines":
        "(SELECT NULL::text AS order_id, NULL::text AS sku, NULL::numeric AS unit_price WHERE false)",
    "raw.amazon_orders": "(SELECT NULL::numeric AS total_value, NULL::date AS order_date WHERE false)",
    "raw.small_account_remittances":
        "(SELECT NULL::numeric AS gross_amount, NULL::numeric AS net_amount WHERE false)",
}


def without(sql: str, missing: list[str]) -> str:
    for t in missing:
        if t not in EMPTY:
            raise SystemExit(f"{t} is not a table this step may empty")
        # a table read with its own alias keeps it; one read without gets a name, which a subquery must have
        sql = re.sub(rf"\b(FROM|JOIN) {re.escape(t)}\b( AS \w+)?",
                     lambda m, t=t: f"{m[1]} {EMPTY[t]}{m[2] or ' AS empty'}", sql)
    return sql


if __name__ == "__main__":
    sys.stdout.write(without(SQL.read_text(encoding="utf-8"), sys.argv[1:]))
