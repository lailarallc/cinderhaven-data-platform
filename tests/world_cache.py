"""The world cache: each built seed saved as a database dump, restored when nothing that makes the world has changed.

A seed's world is a pure function of its run seed and the files that build it (WORLD_INPUTS), as committed, on the
same Python, dbt and Postgres. `world_key()` hashes those; a saved world is restored only under the same key, so a
change to a generator, the DDL, a dbt model or the vendored bundle rebuilds every seed, and a change to tests or
measures alone re-runs them on the saved worlds (owner, 2026-12-17).

What is saved per seed, under output/world_cache/<key[:16]>/ in the main checkout (every lane shares it):
- seed-<n>.dump  the whole harness database, pg_dump custom format, zstd;
- seed-<n>.json  the key, the world as sql/world_hashes.sql hashed it at build time, every table's row count in
                 every user schema (truth included), the guard trip if the build was refused, and the dump's SHA-256.

A restore drops every user schema, restores the dump, then proves itself: the dump's SHA-256 before, and after it the
world hashes and every table's row count equal to what was saved. Any difference raises; nothing is restored silently.
The determinism verdict never reads the cache: seed_runs.py's repeat is always a fresh rebuild.

Only the harness databases are touched: every call checks the port is one of the harness's and runs prod_guard.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import time
from importlib import metadata
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
#: Bump when the save or restore format changes: every saved world under the old version is then a miss.
FORMAT = 1
#: The files that determine a seed's world: the seeders and what they import, the DDL and roles, dbt's project and its
#: profiles, the vendored bundle, the anchor-coverage gate seed_all.py runs first, the harness's rebuild steps, and
#: this file. Tests, measures and gates are NOT here: changing them alone keeps every saved world.
WORLD_INPUTS = ("generation", "sql", "cinderhaven", "orchestration", "vendor/realism", "requirements.txt",
                "scripts", "reference", "tests/harness.py", "tests/harness_dbt", "tests/world_cache.py")
#: The schemas the seed builds. A restore drops these (and any other non-system schema) first.
SYSTEM_SCHEMAS = ("pg_catalog", "information_schema", "pg_toast")
KEEP_KEYS = 2  # saved worlds under this many most recent keys are kept; older keys' dumps are deleted


class CacheMismatch(RuntimeError):
    """A restored world that does not read back as saved."""


def _common_root() -> Path:
    """The main checkout: lanes run in worktrees beside it and must share one cache."""
    r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT,
                       capture_output=True, text=True, check=True)
    return Path(r.stdout.strip()).parent


def cache_dir() -> Path:
    env = os.environ.get("CINDERHAVEN_WORLD_CACHE")
    return Path(env) if env else _common_root() / "output" / "world_cache"


def _toolchain(server_version: str) -> dict:
    vers = {}
    for pkg in ("dbt-core", "dbt-postgres", "psycopg2", "psycopg2-binary"):
        try:
            vers[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            pass
    return {"python": platform.python_version(), "postgres": server_version, **vers, "format": FORMAT}


def world_key(server_version: str, root: Path = ROOT) -> str:
    """SHA-256 over WORLD_INPUTS as committed (paths and blob ids) and the toolchain. An input missing from the
    commit is an error, so a rename cannot drop a file out of the key unseen."""
    r = subprocess.run(["git", "ls-tree", "-r", "-z", "HEAD", "--", *WORLD_INPUTS], cwd=root, capture_output=True,
                       check=True)
    files = [line.split("\t", 1)[1] for line in r.stdout.decode().split("\0")[:-1]]
    gone = [p for p in WORLD_INPUTS if not any(f == p or f.startswith(p + "/") for f in files)]
    if gone:
        raise ValueError(f"world inputs not in the commit: {gone}; correct WORLD_INPUTS")
    h = hashlib.sha256(r.stdout)
    h.update(json.dumps(_toolchain(server_version), sort_keys=True).encode())
    return h.hexdigest()


def dirty_world_inputs(root: Path = ROOT) -> list[str]:
    r = subprocess.run(["git", "status", "--porcelain", "--", *WORLD_INPUTS], cwd=root, capture_output=True, text=True)
    return [line[3:] for line in r.stdout.splitlines() if line.strip()]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def container_for_port(port: str) -> str:
    """The harness container publishing `port` on 127.0.0.1. Exactly one, or an error."""
    r = subprocess.run(["docker", "ps", "--filter", f"publish={port}", "--format", "{{.Names}}"],
                       capture_output=True, text=True, check=True)
    names = [n for n in r.stdout.split() if n]
    if len(names) != 1 or "harness" not in names[0]:
        raise RuntimeError(f"port {port}: expected one harness container, found {names}")
    return names[0]


def _psql_env(vals: dict) -> list[str]:
    return ["-e", f"PGPASSWORD={vals['HARNESS_PG_PASSWORD']}"]


def table_counts(cur) -> dict[str, int]:
    """Every ordinary table's exact row count in every user schema: the restore's second proof."""
    cur.execute("""select n.nspname, c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
                   where c.relkind in ('r', 'p') and n.nspname not in %s and n.nspname not like 'pg_temp%%'
                   order by 1, 2""", (SYSTEM_SCHEMAS,))
    out = {}
    for s, t in cur.fetchall():
        cur.execute(f'select count(*) from "{s}"."{t}"')
        out[f"{s}.{t}"] = cur.fetchone()[0]
    return out


class WorldCache:
    """Saved worlds for one key. `vals` are the lane's harness values (HARNESS_PG_PORT is the lane's port)."""

    def __init__(self, vals: dict, key: str, directory: Optional[Path] = None):
        self.vals, self.key = vals, key
        self.dir = (directory or cache_dir()) / key[:16]

    def _paths(self, seed: int) -> tuple[Path, Path]:
        return self.dir / f"seed-{seed}.dump", self.dir / f"seed-{seed}.json"

    def has(self, seed: int) -> bool:
        dump, meta = self._paths(seed)
        if not (dump.exists() and meta.exists()):
            return False
        return json.loads(meta.read_text(encoding="utf-8")).get("key") == self.key

    def meta(self, seed: int) -> dict:
        return json.loads(self._paths(seed)[1].read_text(encoding="utf-8"))

    def _connect(self):
        import psycopg2
        import harness
        harness.guard(self.vals)
        return psycopg2.connect(harness.dsn(self.vals), connect_timeout=5)

    def save(self, seed: int, world: dict, not_built: Optional[dict], commit: str) -> Path:
        """Dump the lane's database as it stands after `seed`'s build. Written beside, then renamed, so a cut
        leaves no half-saved world."""
        import harness
        harness.guard(self.vals)
        self.dir.mkdir(parents=True, exist_ok=True)
        dump, meta = self._paths(seed)
        tmp = dump.with_suffix(".dump.part")
        t0 = time.time()
        box = container_for_port(self.vals["HARNESS_PG_PORT"])
        with tmp.open("wb") as f:
            r = subprocess.run(["docker", "exec", *_psql_env(self.vals), box, "pg_dump", "-Fc", "--compress=zstd:3",
                                "-U", self.vals["HARNESS_PG_USER"], "-d", self.vals["HARNESS_PG_DB"]],
                               stdout=f, stderr=subprocess.PIPE)
        if r.returncode != 0:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"pg_dump of seed {seed} failed: {r.stderr.decode(errors='replace')[-500:]}")
        with self._connect() as conn, conn.cursor() as cur:
            counts = table_counts(cur)
        conn.close()
        record = {"key": self.key, "seed": seed, "commit": commit, "world": world, "counts": counts,
                  "not_built": not_built, "sha256": _sha256(tmp), "bytes": tmp.stat().st_size,
                  "saved_in_s": round(time.time() - t0, 1)}
        os.replace(tmp, dump)
        meta.write_text(json.dumps(record, indent=1), encoding="utf-8")
        self._evict_old_keys()
        return dump

    def restore(self, seed: int, world_of) -> dict:
        """Restore `seed`'s saved world into the lane's database and prove it: `world_of()` (sql/world_hashes.sql)
        and every table's count must equal the saved ones. Returns the saved record."""
        import harness
        record = self.meta(seed)
        dump, _ = self._paths(seed)
        if record.get("key") != self.key:
            raise CacheMismatch(f"seed {seed}: saved under another key")
        if _sha256(dump) != record["sha256"]:
            raise CacheMismatch(f"seed {seed}: the dump's SHA-256 does not match what was saved")
        harness.guard(self.vals)
        box = container_for_port(self.vals["HARNESS_PG_PORT"])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("select nspname from pg_namespace where nspname not in %s and nspname not like 'pg_%%'",
                        (SYSTEM_SCHEMAS,))
            for (s,) in cur.fetchall():
                cur.execute(f'drop schema "{s}" cascade')
            cur.execute("create schema public")
        conn.close()
        inside = f"/tmp/world-seed-{seed}.dump"
        subprocess.run(["docker", "cp", str(dump), f"{box}:{inside}"], check=True, capture_output=True)
        try:
            r = subprocess.run(["docker", "exec", *_psql_env(self.vals), box, "pg_restore", "--exit-on-error",
                                "-j", "4", "-U", self.vals["HARNESS_PG_USER"], "-d", self.vals["HARNESS_PG_DB"],
                                inside], capture_output=True)
        finally:
            subprocess.run(["docker", "exec", box, "rm", "-f", inside], capture_output=True)
        if r.returncode != 0:
            raise CacheMismatch(f"seed {seed}: pg_restore failed: {r.stderr.decode(errors='replace')[-800:]}")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("analyze")
            counts = table_counts(cur)
        conn.close()
        if counts != record["counts"]:
            diff = sorted(t for t in set(counts) | set(record["counts"]) if counts.get(t) != record["counts"].get(t))
            raise CacheMismatch(f"seed {seed}: restored row counts differ from saved at {diff[:10]}")
        if world_of() != record["world"]:
            raise CacheMismatch(f"seed {seed}: restored world hashes differ from the saved world")
        return record

    def _evict_old_keys(self) -> None:
        """Keep the KEEP_KEYS most recently written keys' worlds; delete older keys' directories (the cache's own
        files only)."""
        root = self.dir.parent
        keys = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
        for old in keys[KEEP_KEYS:]:
            if old != self.dir and all(p.suffix in (".dump", ".json", ".part") for p in old.iterdir()):
                shutil.rmtree(old)
