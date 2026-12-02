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
COSTED = ("raw.retailer_orders", "raw.distributor_orders", "raw.shopify_orders", "raw.small_account_orders",
          "raw.amazon_orders")
SUMS = {"margin.loaded_actual_pct": COSTED, "margin.loaded_standard_pct": COSTED, "revenue.combined_invoiced": COSTED,
        "revenue.b2b_invoiced": ("raw.retailer_orders", "raw.distributor_orders", "raw.small_account_orders"),
        "revenue.wholesale_small": ("raw.small_account_orders",)}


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
def test_the_gather_runs_the_same_with_the_channel_tables_empty(db):
    """Until U13 writes them, the real tables and the stand-ins give the same figures."""
    import verify_canonical as vc

    def run(sql):
        out = []
        with db.cursor() as cur:
            for s in vc.gather_statements(sql):
                cur.execute(s)
                out += [str(r[0]) for r in cur.fetchall()]
        return sorted(out)
    with db.cursor() as cur:
        cur.execute("SELECT (SELECT count(*) FROM raw.small_account_orders) + (SELECT count(*) FROM raw.amazon_orders)")
        if cur.fetchone()[0]:
            pytest.skip("the channels are written; the stand-in is U12's to remove")
    assert run(SQL) == run(gather_without.without(SQL, list(gather_without.EMPTY)))
