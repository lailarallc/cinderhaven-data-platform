"""Build tests/acceptance/competitor_blocklist.json without any name being typed or printed (owner, 2026-12-02).

Two sources: the hashed denylist competitive-shelf-intelligence's check carries (SHA-256 of normalized names), and the
brands price-point-architecture's 2026-09-02 gate run listed, read from that repo's history and hashed in memory. Each
entry is SHA-256(salt + SHA-256(normalized name)), so both sources take the one form. Only counts are printed.

    python scripts/build_competitor_blocklist.py
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from check_export_allowlist import FLEET_ROOT, find_repo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "acceptance" / "competitor_blocklist.json"
SALT = "cinderhaven-name-scan-2026-12-02"
#: The scan's own test token. It is no brand: the fixtures use it and the tree arm skips it.
CANARY = "zzcanary testbrand"
PPA_RUN = ("0311c77", "analysis/output/gate0-run-2026-09-02.txt")


def norm(s: str) -> list[str]:
    """competitive-shelf-intelligence's normalization: lowercase, apostrophes dropped, other punctuation a space."""
    return re.sub(r"[^a-z0-9]+", " ", re.sub("['’]", "", s.lower())).split()


def plain(name: str) -> str:
    return hashlib.sha256(" ".join(norm(name)).encode()).hexdigest()


def salted(plain_hash: str, salt: str = SALT) -> str:
    return hashlib.sha256((salt + plain_hash).encode()).hexdigest()


def git_show(repo: str, ref: str, path: str) -> str:
    where = find_repo(repo, FLEET_ROOT)
    if where is None:
        raise SystemExit(f"no checkout of {repo}")
    r = subprocess.run(["git", "-C", str(where), "show", f"{ref}:{path}"], capture_output=True)
    if r.returncode:
        raise SystemExit(f"{repo}: cannot read {path} at {ref}")
    return r.stdout.decode("utf-8")


def csi_hashes() -> set[str]:
    tree = ast.parse(git_show("competitive-shelf-intelligence", "origin/main", "scripts/check_brand_names.py"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "DENIED" for t in node.targets):
            return set(ast.literal_eval(node.value.args[0]))
    raise SystemExit("competitive-shelf-intelligence's check holds no DENIED list")


def ppa_hashes() -> set[str]:
    m = re.search(r"brands in the catalogue: (.+)", git_show("price-point-architecture", *PPA_RUN))
    names = re.findall(r"(.+?) \(\d+\)(?:, |$)", m.group(1).strip()) if m else []
    if not names:
        raise SystemExit("price-point-architecture's run lists no brand")
    return {plain(n) for n in names if norm(n) != ["cinderhaven"]}


def main() -> int:
    csi, ppa = csi_hashes(), ppa_hashes()
    entries = [{"hash": h} for h in sorted(salted(h) for h in csi | ppa)]
    entries.append({"hash": salted(plain(CANARY)), "test": True})
    OUT.write_text(json.dumps({"salt": SALT, "form": "sha256(salt + sha256(normalized name))", "entries": entries},
                              indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"denylist {len(csi)}, scraped {len(ppa)}, scraped not already on the denylist {len(ppa - csi)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
