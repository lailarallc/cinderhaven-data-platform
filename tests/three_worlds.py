"""Do two of U11's worlds hold the same rows? (plan U11: pre-injection, pre-corruption, final)

    python tests/harness.py seed pre_injection                   build a world on the harness
    python tests/three_worlds.py keep pre_injection              note every table it holds
    python tests/three_worlds.py compare pre_injection final     exit 1 and the names of the tables that differ
    python tests/three_worlds.py reversal pre_corruption         is the built final world that one, once the corruption ledger
                                                                 is taken back? Reverts, compares, and rolls back
    python tests/three_worlds.py drop                            forget every noted world

`truth` is compared too, and a hash of it is an aggregate of it. So the notes stay inside the harness instance, in a
database of their own, and only table names are printed: same or not, never a hash or a count. sql/world_hashes.sql, whose
output is saved to files, leaves truth out for that reason.

`canonical_gather` stands beside the tables: what sql/canonical_gather.sql answers on that world.

A table that gained a column is compared on the columns it had: `keep` also hashes it on every set of columns an earlier
note has for it.
"""
from __future__ import annotations

import hashlib
import sys
from contextlib import closing

import psycopg2
from psycopg2 import sql

import corruption_reversal
import gather_reads
import harness

NOTES = "u11_world_notes"
#: What the reversal cannot give back: the ledger itself, and the marts, which dbt built from the damaged records.
NOT_REVERTED = ("truth.corruption_ledger", "canonical_gather", "public_intermediate.", "public_marts.")
SCHEMAS = ("raw", "costing", "copack", "voidfinder", "truth", "public_intermediate", "public_marts")


def connect(vals: dict[str, str], db: str | None = None):
    conn = psycopg2.connect(harness.dsn({**vals, "HARNESS_PG_DB": db} if db else vals), connect_timeout=5)
    conn.autocommit = True
    return conn


def columns_of(cur) -> dict[str, tuple[str, ...]]:
    cur.execute("""SELECT n.nspname || '.' || c.relname, array_agg(a.attname::text ORDER BY a.attname)
                   FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                   JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
                   WHERE c.relkind = 'r' AND n.nspname = ANY (%s) GROUP BY 1""", (list(SCHEMAS),))
    return {t: tuple(cols) for t, cols in cur.fetchall()}


def table_hash(cur, table: str, columns: tuple[str, ...]) -> str:
    cur.execute(sql.SQL("SELECT count(*) || ':' || md5(coalesce(string_agg(h, '' ORDER BY h), '')) "
                        "FROM (SELECT md5(ROW({})::text) h FROM {}) s")
                .format(sql.SQL(", ").join(map(sql.Identifier, columns)), sql.Identifier(*table.split("."))))
    return cur.fetchone()[0]


def keep(vals: dict[str, str], name: str) -> None:
    with closing(connect(vals)) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (NOTES,))
        if cur.fetchone() is None:
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(NOTES)))
        with closing(connect(vals, NOTES)) as notes, notes.cursor() as note:
            note.execute("CREATE TABLE IF NOT EXISTS world (name text, tab text, cols text[], hash text)")
            note.execute("DELETE FROM world WHERE name = %s", (name,))
            note.execute("SELECT DISTINCT tab, cols FROM world")
            earlier = note.fetchall()
            for table, columns in sorted(columns_of(cur).items()):
                sets = {columns} | {tuple(c) for t, c in earlier if t == table and set(c) <= set(columns)}
                for cols in sorted(sets):
                    note.execute("INSERT INTO world VALUES (%s, %s, %s, %s)", (name, table, list(cols), table_hash(cur, table, cols)))
            answers = hashlib.md5("\n".join(gather_reads.gathered(cur)).encode()).hexdigest()
            note.execute("INSERT INTO world VALUES (%s, 'canonical_gather', '{line}', %s)", (name, answers))
    print(f"{name}: noted")


def differences(a: dict, b: dict) -> list[str]:
    """`a` and `b` are {table: {columns: hash}}. The tables only one world has, and those whose rows differ on the widest set
    of columns both were hashed on."""
    out = [f"{t}: only in one world" for t in sorted(a.keys() ^ b.keys())]
    for t in sorted(a.keys() & b.keys()):
        shared = a[t].keys() & b[t].keys()
        if not shared:
            out.append(f"{t}: no columns in common")
        elif a[t][max(shared, key=len)] != b[t][max(shared, key=len)]:
            out.append(f"{t}: rows differ")
    return out


def noted(vals: dict[str, str], name: str) -> dict:
    out: dict = {}
    with closing(connect(vals, NOTES)) as notes, notes.cursor() as note:
        note.execute("SELECT tab, cols, hash FROM world WHERE name = %s", (name,))
        for t, cols, h in note.fetchall():
            out.setdefault(t, {})[tuple(cols)] = h
    if not out:
        raise SystemExit(f"no world noted as {name}")
    return out


def reversal(conn, before: dict) -> list[str]:
    """The tables that still differ from `before` once every recorded change is taken back. Leaves the world as it was."""
    conn.autocommit = False
    try:
        corruption_reversal.revert(conn)
        with conn.cursor() as cur:
            now = {t: {cols: table_hash(cur, t, cols)} for t, cols in columns_of(cur).items() if not t.startswith(NOT_REVERTED)}
    finally:
        conn.rollback()
    return differences({t: h for t, h in before.items() if not t.startswith(NOT_REVERTED)}, now)


def main(argv: list[str]) -> int:
    if [len(argv), *argv[:1]] not in ([2, "keep"], [3, "compare"], [2, "reversal"], [1, "drop"]):
        print(__doc__)
        return 2
    vals = harness.harness_values()
    harness.guard(vals)
    if argv[0] == "keep":
        keep(vals, argv[1])
    elif argv[0] == "reversal":
        with closing(connect(vals)) as conn:
            found = reversal(conn, noted(vals, argv[1]))
        for line in found:
            print(f"  {line}")
        print(f"reverted, the built world is {'not ' if found else ''}{argv[1]}")
        return 1 if found else 0
    elif argv[0] == "drop":
        with closing(connect(vals)) as conn, conn.cursor() as cur:
            cur.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(NOTES)))
    else:
        a, b = noted(vals, argv[1]), noted(vals, argv[2])
        found = differences(a, b)
        for line in found:
            print(f"  {line}")
        print(f"{argv[1]} and {argv[2]}: {len(a.keys() | b.keys())} tables, {len(found)} differ")
        return 1 if found else 0
    return 0


if __name__ == "__main__":
    from pathlib import Path
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a comparison of built worlds")
    sys.exit(main(sys.argv[1:]))
