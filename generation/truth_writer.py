"""The one way rows reach the truth schema (plan U4's hard condition, built 2026-11-30).

A superuser reads truth whatever the roles say. So before any row is written, this
refuses if a superuser exists that the scoped ruling does not allow (owner, 2026-11-11):

  - on the shared production host: only `postgres`, `flypgadmin` and `repmgr`, by name.
    All three are Fly-managed; `repmgr` is Fly's replication manager, and removing its
    superuser would break replication (owner, 2026-11-30). No consumer may connect as
    any of them: scripts/check_consumer_credentials.py fails a repo whose credential
    names one;
  - off it (harness, CI service container): only the instance's own bootstrap
    superuser, the administrator that made the instance.

The shared host is recognised by a property of the database, not of the connection
route: it is the cluster that has the Fly-managed `flypgadmin` role. A writer run
inside the Fly machine, or through a proxy, sees the same answer.

Every superuser role counts, LOGIN or NOLOGIN: a login that is a member of a NOLOGIN
superuser role can SET ROLE to it. Production had two foreign superusers,
`cinderhaven_demand_forecast` and `retail_velocity_decision_tool`; U12 demoted both on
2026-11-30 (spec DECISIONS#u4-custody-shape).

The writers arrive with U9 and U11. tests/test_truth_writer.py fails if any code
outside this module writes rows to truth.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from psycopg2 import sql
from psycopg2.extras import execute_values

SHARED_HOST_MARKER = "flypgadmin"
SHARED_HOST_ALLOWED = frozenset({"postgres", "flypgadmin", "repmgr"})


class TruthWriteRefused(RuntimeError):
    pass


def foreign_superusers(cur) -> list[str]:
    """Superuser roles the scoped ruling does not allow on this host, sorted."""
    cur.execute("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = %s)", (SHARED_HOST_MARKER,))
    shared = cur.fetchone()[0]
    if shared:
        allowed = set(SHARED_HOST_ALLOWED)
    else:
        cur.execute("SELECT rolname FROM pg_roles WHERE oid = 10")  # BOOTSTRAP_SUPERUSERID
        allowed = {cur.fetchone()[0]}
    cur.execute("SELECT rolname FROM pg_roles WHERE rolsuper ORDER BY 1")
    return [r for (r,) in cur.fetchall() if r not in allowed]


def _refuse(cur, table: str) -> None:
    """Refuse a write to truth.<table> if a foreign superuser exists, or if it is no table."""
    bad = foreign_superusers(cur)
    if bad:
        raise TruthWriteRefused(
            "refusing to write truth: superuser role(s) other than the allowed administrator exist on this "
            f"host: {', '.join(bad)}. A superuser reads truth whatever the roles say; remove the attribute "
            "first (spec DECISIONS#u4-custody-shape).")
    cur.execute("SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'truth' AND c.relname = %s AND c.relkind IN ('r', 'p')", (table,))
    if cur.fetchone() is None:
        raise TruthWriteRefused(f"truth.{table} is not a table")


def populate_truth(conn, table: str, columns: Sequence[str], rows: Iterable[Sequence]) -> int:
    """Insert rows into truth.<table> inside the caller's transaction; refuse first if a
    foreign superuser exists. Returns the number of rows written. Never commits."""
    rows = list(rows)
    with conn.cursor() as cur:
        _refuse(cur, table)
        if not rows:
            return 0
        query = sql.SQL("INSERT INTO truth.{} ({}) VALUES %s").format(
            sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)))
        execute_values(cur, query, rows)
    return len(rows)


def link_truth(conn, table: str, key: Sequence[str], column: str, rows: Iterable[Sequence]) -> None:
    """Fill one empty column of truth.<table>, for rows [(*key, value)], inside the caller's transaction. Refused unless every
    one finds exactly one row that has no value yet. Never commits."""
    rows = list(rows)
    with conn.cursor() as cur:
        _refuse(cur, table)
        if not rows:
            return
        names = [sql.Identifier(k) for k in key]
        query = sql.SQL("UPDATE truth.{} t SET {} = v.new_value FROM (VALUES %s) v ({}, new_value) WHERE t.{} IS NULL AND {}").format(
            sql.Identifier(table), sql.Identifier(column), sql.SQL(", ").join(names), sql.Identifier(column),
            sql.SQL(" AND ").join(sql.SQL("t.{0} = v.{0}").format(n) for n in names))
        execute_values(cur, query, rows, page_size=len(rows))
        if cur.rowcount != len(rows):
            raise TruthWriteRefused(f"truth.{table}: a value for {column} does not find exactly one empty row")
