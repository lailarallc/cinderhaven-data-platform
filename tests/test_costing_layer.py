"""Plan U20 (N15): dbt staging and marts over the `costing` schema.

The first block reads files only (fast tier): the models and their tests match
sql/costing_schema.sql, and nothing outside the costing layer depends on it.
The second needs a rebuilt world (python tests/harness.py rebuild): the layer
builds clean, each mart reconciles to its source, and each planted orphan fails
`dbt build`. A plant is committed so dbt can see it, then deleted.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
import yaml

import harness
from quarantine.dbt_lineage import check_compiled, check_lineage

ROOT = Path(__file__).resolve().parent.parent
DBT = ROOT / "cinderhaven"
STAGING = DBT / "models" / "staging" / "costing"
MARTS = ("mart_product_costs", "mart_inventory_position", "mart_supplier_invoices")


def ddl_tables() -> dict[str, list[str]]:
    """{table: [column, ...]} from sql/costing_schema.sql, the list every check here is held to."""
    ddl = (ROOT / "sql" / "costing_schema.sql").read_text(encoding="utf-8")
    tables = {}
    for m in re.finditer(r"^CREATE TABLE costing\.(\w+) \((.*?)^\);", ddl, re.S | re.M):
        tables[m.group(1)] = re.findall(r"^    ([a-z_0-9]+)\s", m.group(2), re.M)
    assert len(tables) == ddl.count("CREATE TABLE costing."), "a CREATE TABLE this parser did not read"
    return tables


def staging_models() -> dict[str, str]:
    """{costing table: staging model}, read from each model's source() call."""
    out = {}
    for f in sorted(STAGING.glob("*.sql")):
        tables = re.findall(r"source\('costing', '(\w+)'\)", f.read_text(encoding="utf-8"))
        assert len(tables) == 1, f"{f.name} reads {tables}; one view per table"
        assert tables[0] not in out, f"two staging models read costing.{tables[0]}"
        out[tables[0]] = f.stem
    return out


def relationships() -> set[tuple[str, str, str, str]]:
    """{(model, column, parent model, parent column)} declared as relationships tests."""
    out = set()
    for model in yaml.safe_load((STAGING / "schema.yml").read_text(encoding="utf-8"))["models"]:
        for col in model.get("columns", []):
            for t in col.get("tests", []):
                if isinstance(t, dict) and "relationships" in t:
                    a = t["relationships"]["arguments"]
                    parent = re.fullmatch(r"ref\('(\w+)'\)", a["to"]).group(1)
                    out.add((model["name"], col["name"], parent, a["field"]))
    return out


#: The links the database does not hold: every sku column, plus the two on fct_lot_shipments.
def required_links() -> list[tuple[str, str, str, str]]:
    links = [(t, "sku", "stg_product_master", "sku") for t, cols in ddl_tables().items() if "sku" in cols]
    return links + [("fct_lot_shipments", "store_id", "stg_stores", "store_id"),
                    ("fct_lot_shipments", "shipment_id", "stg_retailer_shipments", "shipment_id")]


# -- files only ----------------------------------------------------------------

def test_the_ddl_parser_reads_the_known_tables():
    tables = ddl_tables()
    assert "sku" in tables["fct_production_runs"] and "paid_date" in tables["fct_supplier_invoices"], tables


def test_every_costing_table_has_exactly_one_staging_model():
    assert sorted(staging_models()) == sorted(ddl_tables())


def test_the_declared_source_is_the_ddl():
    src = yaml.safe_load((STAGING / "sources.yml").read_text(encoding="utf-8"))["sources"]
    assert [s["name"] for s in src] == ["costing"]
    assert sorted(t["name"] for t in src[0]["tables"]) == sorted(ddl_tables())


@pytest.mark.parametrize("table", sorted(ddl_tables()))
def test_a_staging_model_selects_every_column_and_changes_none(table):
    sql = (STAGING / f"{staging_models()[table]}.sql").read_text(encoding="utf-8")
    selected = re.search(r"^select\n(.*)^from source", sql, re.S | re.M).group(1)
    assert [c.strip() for c in selected.split(",")] == ddl_tables()[table]


@pytest.mark.parametrize("link", required_links(), ids=lambda x: f"{x[0]}.{x[1]}")
def test_every_unenforced_link_has_a_relationships_test(link):
    table, column, parent, field = link
    assert (staging_models()[table], column, parent, field) in relationships()


# -- a built world ---------------------------------------------------------------

def dbt(tmp_path: Path, *args: str) -> tuple[int, dict[str, str], str]:
    """Run dbt on the harness instance: (exit code, {node: status}, output)."""
    vals = harness.harness_values()
    harness.guard(vals)
    r = subprocess.run([*harness.dbt_cmd(*args), "--target-path", str(tmp_path / "target"),
                        "--log-path", str(tmp_path / "logs")],
                       cwd=DBT, env=harness.child_env(vals), capture_output=True, text=True, encoding="utf-8")
    results = tmp_path / "target" / "run_results.json"
    rows = json.loads(results.read_text(encoding="utf-8"))["results"] if results.exists() else []
    return r.returncode, {x["unique_id"]: x["status"] for x in rows}, r.stdout + r.stderr


@pytest.mark.db
def test_the_costing_selection_builds_and_passes(db, tmp_path):
    code, status, out = dbt(tmp_path, "build", "--select", "tag:costing")
    assert code == 0, out
    models = {u.split(".")[-1] for u in status if u.startswith("model.")}
    assert models == set(staging_models().values()) | set(MARTS)
    tested = [u for u in status if u.startswith("test.")]
    assert sum("relationships_" in u for u in tested) == len(required_links())
    assert set(status.values()) == {"success", "pass"}, status


@pytest.mark.db
def test_no_costing_model_reaches_truth_and_nothing_outside_the_layer_reads_it(db, tmp_path):
    code, _, out = dbt(tmp_path, "compile")
    assert code == 0, out
    manifest = json.loads((tmp_path / "target" / "manifest.json").read_text(encoding="utf-8"))
    check_lineage(manifest)
    check_compiled(tmp_path / "target" / "compiled")
    layer = {u for u, n in manifest["nodes"].items() if n["resource_type"] == "model" and "costing" in n["tags"]}
    assert len(layer) == len(ddl_tables()) + len(MARTS), layer
    outside = {u: sorted(set(n["depends_on"]["nodes"]) & layer) for u, n in manifest["nodes"].items()
               if n["resource_type"] == "model" and u not in layer}
    assert {u: d for u, d in outside.items() if d} == {}


RECONCILES = {
    "purchase price variance": (
        "SELECT SUM(purchase_price_variance), COUNT(*) FROM public_marts.mart_product_costs",
        "SELECT SUM(purchase_price_variance), COUNT(*) FROM costing.fct_product_costs"),
    "inventory value at actual per snapshot date": (
        "SELECT snapshot_date, SUM(value_at_actual), COUNT(*) FROM public_marts.mart_inventory_position "
        "GROUP BY 1 ORDER BY 1",
        "SELECT snapshot_date, SUM(value_at_actual), COUNT(*) FROM costing.fct_inventory_snapshot "
        "GROUP BY 1 ORDER BY 1"),
    "stockout SKU-weeks": (
        "SELECT COUNT(*) FROM public_marts.mart_inventory_position WHERE is_stockout",
        "SELECT COUNT(*) FROM costing.fct_inventory_snapshot WHERE is_stockout"),
    "supplier invoices and their dates": (
        "SELECT COUNT(*), SUM(invoice_amount), COUNT(paid_date), SUM(days_vs_terms), MIN(invoice_date), MAX(due_date) "
        "FROM public_marts.mart_supplier_invoices",
        "SELECT COUNT(*), SUM(invoice_amount), COUNT(paid_date), SUM(days_vs_terms), MIN(invoice_date), MAX(due_date) "
        "FROM costing.fct_supplier_invoices"),
}


@pytest.mark.db
@pytest.mark.parametrize("name", sorted(RECONCILES))
def test_a_mart_reconciles_to_its_source(db, name):
    mart, source = RECONCILES[name]
    with db.cursor() as cur:
        cur.execute(mart)
        got = cur.fetchall()
        cur.execute(source)
        want = cur.fetchall()
    assert want and want[0][0], f"{name}: the source is empty, so equality proves nothing"
    assert got == want


# One planted row per link, copied from a real row with the key broken. Values are
# SQL expressions over the row `t`; the primary key is made new where it must be.
NEW_LOT = ("(SELECT l.lot_code FROM costing.dim_inventory_lots l WHERE NOT EXISTS (SELECT 1 FROM "
           "costing.fct_lot_shipments s WHERE s.lot_code = l.lot_code AND s.order_id = t.order_id) LIMIT 1)")
BAD = "'U20-ORPHAN'"
PLANTS = {
    ("fct_product_costs", "sku"): {"sku": BAD},
    ("fct_production_runs", "sku"): {"sku": BAD, "run_id": BAD},
    ("dim_inventory_lots", "sku"): {"sku": BAD, "lot_code": BAD},
    ("fct_lot_balances", "sku"): {"sku": BAD, "snapshot_date": "DATE '1900-01-01'"},
    ("fct_inventory_snapshot", "sku"): {"sku": BAD},
    ("fct_lot_shipments", "sku"): {"sku": BAD, "lot_code": NEW_LOT},
    ("fct_lot_shipments", "store_id"): {"store_id": BAD, "lot_code": NEW_LOT, "channel": "'retailer'"},
    ("fct_lot_shipments", "shipment_id"): {"shipment_id": BAD, "lot_code": NEW_LOT, "channel": "'retailer'"},
}


def test_every_unenforced_link_has_a_plant():
    assert sorted(PLANTS) == sorted((t, c) for t, c, _, _ in required_links())


def _plant(conn, table: str, broken: dict[str, str]) -> str:
    with conn.cursor() as cur:
        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'costing' "
                    "AND table_name = %s AND is_generated = 'NEVER' ORDER BY ordinal_position", (table,))
        cols = [c for (c,) in cur.fetchall()]
        assert set(broken) <= set(cols)
        cur.execute(f"INSERT INTO costing.{table} ({', '.join(cols)}) "
                    f"SELECT {', '.join(broken.get(c, 't.' + c) for c in cols)} "
                    f"FROM (SELECT * FROM costing.{table} LIMIT 1) t RETURNING ctid::text")
        return cur.fetchone()[0]


@pytest.mark.db
@pytest.mark.parametrize("table,column", sorted(PLANTS), ids=lambda x: x)
def test_a_planted_orphan_fails_dbt_build(db, tmp_path, table, column):
    import psycopg2

    model = staging_models()[table]
    conn = psycopg2.connect(db.dsn, password=harness.harness_values()["HARNESS_PG_PASSWORD"])
    try:
        ctid = _plant(conn, table, PLANTS[(table, column)])
        conn.commit()
        try:
            code, status, out = dbt(tmp_path, "build", "--select", model)
        finally:
            with conn.cursor() as cur:
                cur.execute(f"DELETE FROM costing.{table} WHERE ctid = %s::tid", (ctid,))
                deleted = cur.rowcount
            conn.commit()
    finally:
        conn.close()
    assert deleted == 1, f"the planted row in costing.{table} was not removed; rebuild the world"
    failed = [u.split(".")[2] for u, s in status.items() if s == "fail"]
    assert code != 0 and len(failed) == 1, (failed, out)
    assert failed[0].startswith(f"relationships_{model}_{column}__"), failed
