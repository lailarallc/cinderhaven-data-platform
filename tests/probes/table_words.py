"""Did the misprints and the over-shipped loads move anything a customer ordered, on seed 0 (ruling 20261227-0100, point 4)? Seed 0 built twice, at the last commit
before both and at the one with both, read as the role that cannot read truth. Words only. A branch never merged.

The first commit is before the misprints as well, so a table that moved is not shown to be the loads' alone."""
from __future__ import annotations

BEFORE, AFTER = "73e6740", "4976335"
#: {table: the columns left out, each ruled free to move}
LESS = {"raw.retailer_orders": ("trade_allowance",), "raw.distributor_orders": ("trade_allowance",), "raw.small_account_orders": ("trade_allowance",),
        "raw.retailer_post_audit_claims": ("deduction_id",), "raw.placement_costs": ("deduction_id",),
        "raw.retailer_order_lines": ("po_unit_price", "units_current")}
CURRENT = "raw.retailer_order_lines: units_current is the same (it may move with the calendar)"
ORPHANS = "raw.deduction_type_changes: every row points at a deduction that exists"
SAME = {t: f"{t}: the same with {' and '.join(less)} left out" for t, less in LESS.items()}
CHECKS = (*SAME.values(), CURRENT, ORPHANS)


def _hash(cur, table: str, row: str) -> tuple:
    cur.execute(f"SELECT count(*), md5(string_agg(r, '|' ORDER BY r)) FROM (SELECT ({row})::text r FROM {table} t) s")
    return tuple(cur.fetchone())


def read(cur) -> dict:
    found = {t: _hash(cur, t, "to_jsonb(t)" + "".join(f" - '{c}'" for c in less)) for t, less in LESS.items()}
    for t, less in LESS.items():
        for c in less:
            cur.execute(f"SELECT {c} FROM {t} LIMIT 0")        # a column that is not there would be left out in silence
    found["current"] = _hash(cur, "raw.retailer_order_lines", "jsonb_build_array(t.order_id, t.sku, t.units_current)")
    cur.execute("""SELECT (SELECT count(*) FROM raw.deduction_type_changes), (SELECT count(*) FROM raw.deduction_type_changes c WHERE c.deduction_id NOT IN
        (SELECT deduction_id FROM raw.retailer_deductions UNION ALL SELECT deduction_id FROM raw.distributor_deductions))""")
    found["changes"], found["orphans"] = cur.fetchone()
    return found


def figures(was: dict, now: dict) -> dict[str, int]:
    if not all(w["changes"] and all(w[t][0] for t in LESS) for w in (was, now)):
        raise ValueError("a table that is compared is empty")
    return {**{SAME[t]: int(was[t] == now[t]) for t in LESS}, CURRENT: int(was["current"] == now["current"]), ORPHANS: int(not now["orphans"])}
