"""The canon gather counts every channel (plan U7): its denominators, its combined sums and its production stand-in."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import gather_without  # noqa: E402

SQL = (ROOT / "sql" / "canonical_gather.sql").read_text(encoding="utf-8")
#: The order tables of every channel whose units U13's costing base reads.
COSTED = ("inv_retailer", "inv_distributor", "raw.shopify_orders", "inv_small_account", "raw.amazon_orders")
SUMS = {"margin.loaded_actual_pct": COSTED, "margin.loaded_standard_pct": COSTED, "revenue.combined_invoiced": COSTED,
        "revenue.b2b_invoiced": ("inv_retailer", "inv_distributor", "inv_small_account"),
        "revenue.wholesale_small": ("inv_small_account",)}


def branches(sql: str, key: str) -> list[str]:
    """Every UNION branch or statement that emits `key`."""
    parts = re.split(r"\bUNION ALL\b|;", re.sub(r"--[^\n]*", "", sql))
    return [p for p in parts if f"'{key}." in p]


def missing_channels(sql: str) -> list[str]:
    bad = []
    for key, tables in SUMS.items():
        found = branches(sql, key)
        if not found:
            bad.append(f"{key}: no query")
        bad += [f"{key}: leaves out {t}" for b in found for t in tables if not re.search(rf"\b{re.escape(t)}\b", b)]
    return bad


def test_every_sum_carries_every_channel():
    assert missing_channels(SQL) == []


@pytest.mark.parametrize("key,table", [(k, t) for k, ts in SUMS.items() for t in ts])
def test_a_channel_left_out_of_a_sum_fails(key, table):
    [first, *_] = branches(SQL, key)
    assert f"{key}: leaves out {table}" in missing_channels(SQL.replace(first, first.replace(table, "raw.gone")))


def ordered_reads(sql: str) -> list[str]:
    """Each line that sums an order's own total_value, but Amazon's."""
    return [line for line in re.sub(r"--[^\n]*", "", sql).splitlines()
            if "total_value" in line and "FROM raw.amazon_orders" not in line]


def test_no_wholesale_figure_reads_what_was_ordered():
    assert ordered_reads(SQL) == []
    planted = ordered_reads(SQL.replace("SUM(value) FROM inv_retailer", "SUM(total_value) FROM raw.retailer_orders", 1))
    assert planted and all("raw.retailer_orders" in line for line in planted)


@pytest.mark.parametrize("ch", ("retailer", "distributor", "small_account"))
def test_every_statement_defines_a_channels_gross_as_shipped_units_at_the_lines_price(ch):
    code = re.sub(r"--[^\n]*", "", SQL)
    using = [s for s in code.split(";") if f"inv_{ch}" in s]
    assert using
    for s in using:
        [body] = re.findall(rf"inv_{ch} AS \((.*?)GROUP BY 1, 2, 3\)", s, re.S)
        assert "SUM(l.units_shipped * ol.unit_price) AS value" in body
        assert all(f"raw.{ch}_{t} AS" in body for t in ("orders", "shipments", "shipment_lines", "order_lines"))


def test_the_roster_stays_the_six_retailers():
    assert "'universe.retailers.all_time|'||(SELECT COUNT(*) FROM raw.retailers)" in SQL


def test_a_table_production_lacks_is_read_as_empty_everywhere():
    out = re.sub(r"--[^\n]*", "", gather_without.without(SQL, list(gather_without.EMPTY)))
    assert [t for t in gather_without.EMPTY if t in out] == []
    assert gather_without.without(SQL, []) == SQL


def test_a_table_that_holds_todays_figures_is_never_emptied():
    with pytest.raises(SystemExit):
        gather_without.without(SQL, ["raw.retailer_orders"])


@pytest.mark.db
def test_the_marts_wholesale_gross_and_cogs_are_what_shipped(db):
    """Owner, 2026-12-21: each wholesale channel's gross is its shipped units, none above what its line ordered, at their prices, and its COGS is on
    the same units; the order facts, the partner totals and the size table each sum to the same dollars. The small
    accounts have no fact or partner table, so their dollars are held to the one definition and the mart.
    Every invoiced size has a cost: the read here keeps a line with none, so its dollars could not leave both sides."""
    with db.cursor() as cur:
        for ch, label in (("retailer", "Retailer"), ("distributor", "Distributor"), ("small_account", "Small account")):
            cur.execute(f"""SELECT sum(least(l.units_shipped, ol.units_current) * ol.unit_price),
                sum(least(l.units_shipped, ol.units_current) * c.cogs_per_unit)
                FROM raw.{ch}_shipment_lines l JOIN raw.{ch}_shipments s USING (shipment_id)
                JOIN raw.{ch}_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku LEFT JOIN raw.sku_costs c ON c.sku = l.sku""")
            want = cur.fetchone()
            cur.execute(f"""SELECT DISTINCT l.sku FROM raw.{ch}_shipment_lines l LEFT JOIN raw.sku_costs c USING (sku)
                WHERE c.cogs_per_unit IS NULL""")
            assert cur.fetchall() == [], f"{ch}: shipped sizes with no cost"
            cur.execute("SELECT sum(invoiced_value) FROM public_intermediate.int_invoiced_lines WHERE channel_type = %s", (ch,))
            assert cur.fetchone()[0] == want[0], f"{ch}: the one definition"
            cur.execute("SELECT gross_revenue, total_cogs FROM public_marts.mart_channel_contribution WHERE channel = %s", (label,))
            assert cur.fetchone() == want, ch
            if ch == "small_account":
                continue
            for table, column in ((f"fct_{ch}_orders", "invoiced_value"), (f"dim_{ch}s", "total_invoiced_value"),
                                  (f"mart_{ch}_reconciliation", "total_invoiced_value")):
                cur.execute(f"SELECT sum({column}) FROM public_marts.{table}")
                assert cur.fetchone()[0] == want[0], table
        cur.execute("""SELECT (SELECT sum(gross_revenue) FROM public_intermediate.int_loaded_contribution_by_sku),
                              (SELECT sum(invoiced_value) FROM public_marts.fct_retailer_orders)""")
        by_size, by_order = cur.fetchone()
        assert by_size == by_order
