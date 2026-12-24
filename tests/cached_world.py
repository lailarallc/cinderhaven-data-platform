"""A world restored from the cache, for CI's truth-role tests: roles, DDL and dbt models with no generated rows, saved and restored by
tests/world_cache.py as a seed's world is.

    python tests/cached_world.py      # refuses a harness database that holds anything
    python -m pytest -m db tests/test_truth_roles.py

The roles tests pass on a freshly built database whatever a restore does, so they are run on a restored one too (owner, 2026-12-23).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import psycopg2

import harness
import world_cache

ROOT = Path(__file__).resolve().parent.parent
DDL = ("raw_schema.sql", "costing_schema.sql", "truth_schema.sql")


def main() -> int:
    vals = harness.harness_values()
    harness.guard(vals)
    conn = psycopg2.connect(harness.dsn(vals), connect_timeout=5)
    with conn, conn.cursor() as cur:
        if world_cache.table_counts(cur):
            print("cached_world: the harness database holds tables; this needs an empty one", file=sys.stderr)
            return 1
        version = cur.connection.server_version
    harness.apply_roles(vals)
    sys.path.insert(0, str(ROOT / "generation"))
    import seed_void_patterns
    with conn, conn.cursor() as cur:
        for f in DDL:
            cur.execute((ROOT / "sql" / f).read_text(encoding="utf-8"))
        seed_void_patterns.seed_addresses(cur)
    conn.close()
    harness.run_models(0)

    def world() -> dict:
        conn = psycopg2.connect(harness.dsn(vals), connect_timeout=5)
        with conn, conn.cursor() as cur:
            counts = world_cache.table_counts(cur)
        conn.close()
        return counts

    with tempfile.TemporaryDirectory() as tmp:
        cache = world_cache.WorldCache(vals, world_cache.world_key(str(version)), Path(tmp))
        cache.save(0, world, None, "cached_world")
        cache.restore(0, world)
    print(f"cached world restored: {len(world())} tables")
    return 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a world build")
    sys.exit(main())
