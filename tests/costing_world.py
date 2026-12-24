"""What seed_costing wrote, as rows and an MD5 a table: tests/fixtures/costing_world_u9.json's form. The recorded damage is taken back first, in
the caller's transaction, so it is the pre-corruption world (ruling 20261223-1300). The acceptance test compares it; seed 0's job sends it, so
the fixture is recorded from GitHub."""
from __future__ import annotations

import json
from pathlib import Path

import corruption_reversal

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "costing_world_u9.json"
INVOICES = "costing.fct_supplier_invoices"      # hashed on the fixture's columns: paid dates are left out


def recorded() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def read(conn) -> dict[str, dict]:
    """{table: rows and hash}, the invoices' among them. Never commits."""
    from psycopg2 import sql
    corruption_reversal.revert(conn)
    kept, found = recorded(), {}
    with conn.cursor() as cur:
        for table in (INVOICES, *kept["tables"]):
            row = sql.SQL("t::text") if table != INVOICES else sql.SQL("ROW({})::text").format(
                sql.SQL(", ").join(sql.SQL("t.") + sql.Identifier(c) for c in kept["columns"]))
            cur.execute(sql.SQL("SELECT count(*), md5(coalesce(string_agg(r, '|' ORDER BY r), '')) FROM (SELECT {} r FROM {} t) s").format(
                row, sql.Identifier(*table.split("."))))
            rows, digest = cur.fetchone()
            found[table] = {"rows": rows, "hash": digest}
    return found
