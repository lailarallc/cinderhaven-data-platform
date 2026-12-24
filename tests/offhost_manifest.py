"""The off-host world's manifest: what the production rebuild must reproduce (plan U2 Step 3, committed in U12).

    python tests/offhost_manifest.py --out output/harness/manifest.json   # a rehearsal's
    python tests/offhost_manifest.py                                      # reference/offhost_world_manifest.json
    python tests/offhost_manifest.py --check                              # is the committed one this commit's?

It builds the seed-0 world itself, on the harness instance and from committed files only, then records each generated
table's row count and hash (sql/world_hashes.sql). So a manifest can never describe a world some other commit built.
The files that make the world are recorded by one hash, not by commit: a squash merge changes the commit and not them.
The committed manifest is the final world's, so it is refused until U10 and U11 are done (vendor/realism/unit_status.json).
Truth is never in it: world_hashes.sql does not read truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

import harness

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "reference" / "offhost_world_manifest.json"
#: What the generated tables are made from. A change to any of them makes a committed manifest stale.
WORLD_FILES = ("generation", "sql", "cinderhaven", "vendor/realism", "requirements.txt")
PYTHON = "3.13"  # deploy-costing.yml's
WRITERS = ("U10", "U11")


class ManifestError(RuntimeError):
    pass


def world_files(root: Path = ROOT) -> str:
    """SHA-256 over WORLD_FILES' paths and committed content."""
    r = subprocess.run(["git", "ls-tree", "-r", "-z", "HEAD", "--", *WORLD_FILES], cwd=root, capture_output=True, check=True)
    names = [line.split("\t", 1)[1] for line in r.stdout.decode().split("\0")[:-1]]
    gone = [p for p in WORLD_FILES if not any(n == p or n.startswith(p + "/") for n in names)]
    if gone:
        raise ManifestError(f"not in the commit: {', '.join(gone)}")
    return hashlib.sha256(r.stdout).hexdigest()


def uncommitted(root: Path = ROOT) -> list[str]:
    r = subprocess.run(["git", "status", "--porcelain", "--", *WORLD_FILES], cwd=root, capture_output=True, text=True, check=True)
    return [line[3:] for line in r.stdout.splitlines()]


def unfinished(units: dict) -> list[str]:
    return [u for u in WRITERS if not units[u]["done"]]


def make(rows: list[tuple[str, int, str]], files: str) -> dict:
    if not rows:
        raise ManifestError("no generated table was hashed")
    return {"run_seed": 0, "python": platform.python_version(), "world_files": files,
            "tables": [{"table": t, "rows": n, "hash": h} for t, n, h in sorted(rows)]}


def differences(manifest: dict, rows: list[tuple[str, int, str]]) -> list[str]:
    """The tables that differ, either way: deploy-costing.yml's Step 3 comparison."""
    want = {t["table"]: (t["rows"], t["hash"]) for t in manifest["tables"]}
    got = {t: (n, h) for t, n, h in rows}
    return sorted(t for t in want.keys() | got.keys() if want.get(t) != got.get(t))


def problems(manifest: dict, files: str) -> list[str]:
    """Why a manifest is not this commit's; empty when it is."""
    out = []
    if manifest.get("world_files") != files:
        out.append(f"the files that make the world ({', '.join(WORLD_FILES)}) have changed since it was written")
    if manifest.get("run_seed") != 0:
        out.append("it is not run seed 0's")
    if not str(manifest.get("python", "")).startswith(PYTHON + "."):
        out.append(f"it was not built on Python {PYTHON}")
    if not manifest.get("tables"):
        out.append("it names no table")
    return out


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=MANIFEST)
    p.add_argument("--check", action="store_true", help="connect to nothing; say whether the manifest is this commit's")
    args = p.parse_args(argv)
    try:
        if args.check:
            if not args.out.exists():
                raise ManifestError(f"{args.out} does not exist")
            bad = problems(json.loads(args.out.read_text(encoding="utf-8")), world_files())
            if bad:
                raise ManifestError("stale: " + "; ".join(bad))
            print("The manifest is this commit's.")
            return 0
        if args.out.resolve() == MANIFEST:
            units = json.loads((ROOT / "vendor" / "realism" / "unit_status.json").read_text(encoding="utf-8"))
            if left := unfinished(units):
                raise ManifestError(f"the final world does not exist yet: {' and '.join(left)} not done. "
                                    "For a rehearsal, pass --out")
        if dirty := uncommitted():
            raise ManifestError(f"uncommitted: {', '.join(dirty[:5])}; the manifest describes committed files only")
        if platform.python_version_tuple()[:2] != tuple(PYTHON.split(".")):
            raise ManifestError(f"Python {platform.python_version()}; the rebuild runs on {PYTHON}")
        files = world_files()
        harness.run_seed(0)
        if world_files() != files or uncommitted():
            raise ManifestError("the files changed while the world was built; run it again")
        manifest = make(harness.world_hashes(harness.harness_values()), files)
    except (ManifestError, harness.HarnessError) as e:
        print(f"offhost_manifest: {e}", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(manifest['tables'])} tables -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    if "--check" not in sys.argv:
        pc_guard.require("a world build")
    sys.exit(main(sys.argv[1:]))
