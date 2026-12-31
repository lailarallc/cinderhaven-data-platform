"""One meaning of gross (owner, 2026-12-21): wholesale revenue is what shipped and was invoiced, in every model, the canon
gather and each export script. An order's total_value stays an order figure: the readers allowed it are listed."""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
MODELS = ROOT / "cinderhaven" / "models"
#: Each model that sums what was ordered, under a name that says so.
ORDER_FIGURES = {"dim_retailers.sql": "total_order_value", "dim_distributors.sql": "total_order_value",
                 "mart_retailer_reconciliation.sql": "total_order_value", "mart_distributor_reconciliation.sql": "total_order_value"}
SUMMED = re.compile(r"sum\(\s*(?:\w+\.)?(?:total_value|line_total)\s*\)[^,\n]*?as\s+(\w+)", re.I)


def ordered_sums(sql: str) -> list[str]:
    """The name each sum of an ordered column is given, but Amazon's, whose orders ship whole."""
    sql = re.sub(r"--[^\n]*", "", sql).replace("from {{ ref('stg_amazon_orders') }}", "AMAZON")
    return [m[1] for m in SUMMED.finditer(sql) if "AMAZON" not in m[0]]


@pytest.mark.parametrize("path", sorted(p for d in ("intermediate", "marts") for p in (MODELS / d).glob("*.sql")), ids=lambda p: p.name)
def test_no_model_reads_revenue_off_what_was_ordered(path):
    assert set(ordered_sums(path.read_text(encoding="utf-8"))) <= {ORDER_FIGURES.get(path.name)}


@pytest.mark.parametrize("path", sorted(p for d in ("intermediate", "marts") for p in (MODELS / d).glob("*.sql")), ids=lambda p: p.name)
def test_no_model_values_an_invoice_at_the_pos_own_price(path):
    """The price on the retailer's PO explains a deduction. An invoiced dollar is unit_price's, so int_invoiced_lines never names the other,
    and a model that does names both."""
    sql = re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8"))
    assert "po_unit_price" not in sql or path.name != "int_invoiced_lines.sql" and re.search(r"(?<!po_)unit_price", sql)


def test_staging_carries_both_prices_of_a_retailers_line():
    sql = (MODELS / "staging" / "stg_retailer_order_lines.sql").read_text(encoding="utf-8")
    assert re.search(r"^    unit_price,$", sql, re.M) and re.search(r"^    po_unit_price,$", sql, re.M)


def test_a_planted_ordered_sum_is_seen():
    assert ordered_sums("(select sum(total_value) from {{ ref('stg_retailer_orders') }}) as gross_revenue") == ["gross_revenue"]
    assert ordered_sums("(select sum(line_total) from {{ ref('stg_amazon_orders') }}) as gross_revenue") == []


@pytest.mark.parametrize("name", ("mart_channel_contribution", "int_loaded_contribution_by_sku", "int_all_orders", "fct_retailer_orders",
                                  "fct_distributor_orders", "dim_retailers", "dim_distributors", "mart_retailer_reconciliation",
                                  "mart_distributor_reconciliation"))
def test_every_reader_of_gross_reads_the_one_definition(name):
    [path] = MODELS.rglob(f"{name}.sql")
    assert "ref('int_invoiced_lines')" in path.read_text(encoding="utf-8")


def test_the_revenue_export_reads_no_ordered_value():
    code = (ROOT / "scripts" / "export_revenue_truth.py").read_text(encoding="utf-8")
    assert "total_value" not in code and code.count("SUM(fo.invoiced_value)") == 4


def _baseline() -> sqlite3.Cursor:
    cur = sqlite3.connect(":memory:").cursor()
    cur.executescript("""
        CREATE TABLE orders (order_id, retailer_id, po_date, requested_ship_date, total_units, total_value);
        CREATE TABLE order_lines (order_id, sku, units_ordered, unit_price);
        CREATE TABLE shipments (shipment_id, order_id);
        CREATE TABLE shipment_lines (shipment_id, sku, units_shipped);
        INSERT INTO orders VALUES ('O2', 'R', '2024-02-01', '2024-02-05', 10, 20.0), ('O1', 'R', '2024-01-01', '2024-01-05', 30, 70.0),
                                  ('O3', 'R', '2024-03-01', '2024-03-05', 10, 20.0), ('O4', 'R', '2024-04-01', '2024-04-05', 10, 20.0);
        INSERT INTO order_lines VALUES ('O1', 'A', 20, 2.0), ('O1', 'B', 10, 3.0), ('O2', 'A', 10, 2.0), ('O3', 'A', 10, 2.0), ('O4', 'A', 10, 2.0);
        INSERT INTO shipments VALUES ('S1', 'O1'), ('S2', 'O2'), ('S3', 'O3');
        INSERT INTO shipment_lines VALUES ('S1', 'A', 20), ('S1', 'B', 0), ('S2', 'A', 10), ('S3', 'A', 0);""")
    return cur


def test_the_distressed_scenario_deducts_from_the_invoice():
    """O1's second size was out, O3 shipped nothing and O4 never shipped: neither of the last two has an invoice."""
    from generate_distressed_scenario import invoiced_orders
    assert [(o[0], o[4], o[5]) for o in invoiced_orders(_baseline())] == [("O1", 20, 40.0), ("O2", 10, 20.0)]


def test_the_distressed_scenario_deducts_from_no_unit_shipped_over():
    from generate_distressed_scenario import invoiced_orders
    cur = _baseline()
    cur.execute("UPDATE shipment_lines SET units_shipped = 14 WHERE shipment_id = 'S2'")
    assert [(o[0], o[4], o[5]) for o in invoiced_orders(cur)] == [("O1", 20, 40.0), ("O2", 10, 20.0)]
