#!/usr/bin/env python3
"""Canonical drift gate.

Fails the build if any retired Cinderhaven figure/string appears in tracked
source or rendered output. The retired tokens are read from the vendored
reference/supersedes.txt (generated from the cinderhaven-data-platform canon by
verify_canonical.py, copied here by scripts/refresh_canonical.py).

Excluded from the scan:
  - the canon/supersedes files themselves,
  - history / audit / decision docs (they cite retired figures BY DESIGN),
  - per-repo legitimate uses listed in .canonical-allowlist.

A retired figure can never deploy again: if this exits non-zero, a superseded
value slipped into a live surface. Fix the value (reconcile to
reference/canonical_values.json) or, if the use is legitimately historical,
allowlist it.

It also fails when this repo is the named producer of a canon figure (the
canon's `producers` block) and its committed export no longer gives the
documented value at the canon's precision. Added 2026-12-20 after
where-the-money-comes-from's DTC contribution per unit moved from 8.73 to 5.56
on 2026-12-05 and nothing failed for 15 days.

Usage:  python scripts/check_canonical_drift.py
Exit:   0 = clean, 1 = drift found, 2 = misconfigured (no supersedes.txt).
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

# Hit lines can contain non-cp1252 characters (en-dashes, "≠", ¢). Force UTF-8
# so printing the drift report doesn't crash on a Windows console (cp1252
# default) — matches verify_canonical.py. A gate that dies mid-report exits
# non-zero with no actionable output.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parent.parent
SUPERSEDES = ROOT / "reference" / "supersedes.txt"
ALLOWLIST = ROOT / ".canonical-allowlist"

# Files that legitimately contain retired figures as history / provenance and
# are never a deployed surface. Matched by BASENAME anywhere in the tree
# (a project's history/decision/audit logs cite retired figures by design).
EXCLUDE_BASENAMES = {
    "supersedes.txt",
    "canonical_values.json",
    "canonical_values.yml",
    "CINDERHAVEN_CANONICAL.md",
    "DECISIONS.md",
    "HANDOFF.md",
    "FAILURES.md",
    "PLAN.md",
    "canonical_propagation.md",
    "data_generation_log.md",
    "check_canonical_drift.py",
    "refresh_canonical.py",
    ".canonical-allowlist",
}
EXCLUDE_BASENAME_GLOBS = [
    "AUDIT*.md", "*-AUDIT*.md", "TRIAGE*.md", "RE-AUDIT*.md", "FIX-LOG*.md",
    "*SUPERSEDE*", "*.min.js", "*.min.css", "*.map",
]

# Directory parts never scanned even if a stray file is tracked.
SKIP_DIR_PARTS = {
    ".git", "node_modules", ".venv", "venv", "env", "renv", "__pycache__",
    ".claude", ".pytest_cache", ".mypy_cache",
}

MAX_BYTES = 2_000_000  # skip anything larger (data dumps, binaries)


def load_tokens() -> list[str]:
    if not SUPERSEDES.exists():
        print(
            f"ERROR: {SUPERSEDES.relative_to(ROOT)} not found. The drift gate "
            f"cannot run without the retired-token list. Run "
            f"scripts/refresh_canonical.py to vendor it from the platform.",
            file=sys.stderr,
        )
        sys.exit(2)
    tokens = []
    for line in SUPERSEDES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            tokens.append(line)
    if not tokens:
        print("ERROR: supersedes.txt has no tokens — refusing to pass a gate "
              "that checks nothing.", file=sys.stderr)
        sys.exit(2)
    return tokens


def load_allowlist() -> tuple[list[str], list[tuple[str, str]]]:
    """Return (file_globs_to_skip, [(token, path_glob), ...])."""
    file_globs: list[str] = []
    token_excepts: list[tuple[str, str]] = []
    if not ALLOWLIST.exists():
        return file_globs, token_excepts
    for raw in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        # "TOKEN @ path/glob" excepts one token in matching files;
        # a bare "path/glob" skips the whole file.
        if " @ " in line:
            tok, glob = line.split(" @ ", 1)
            token_excepts.append((tok.strip(), glob.strip()))
        else:
            file_globs.append(line)
    return file_globs, token_excepts


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files"],
        capture_output=True, text=True, check=True,
    )
    return [p for p in out.stdout.splitlines() if p]


def _glob_match(path: str, glob: str) -> bool:
    """True if `glob` matches the full posix path or its basename, case-
    insensitively. Uses fnmatchcase on lowercased operands so the result is the
    SAME on Windows and Linux (bare fnmatch is case-insensitive on Windows but
    case-sensitive on Linux — a gate that passed locally would then fail CI).
    fnmatch's `*` spans `/`, so a path glob like 'a/research/*' also matches
    deeper files."""
    p, g = path.lower(), glob.lower()
    name = Path(path).name.lower()
    return fnmatch.fnmatchcase(p, g) or fnmatch.fnmatchcase(name, g)


def excluded(path: str, extra_globs: list[str]) -> bool:
    if set(Path(path).parts) & SKIP_DIR_PARTS:
        return True
    name = Path(path).name
    if name.lower() in {b.lower() for b in EXCLUDE_BASENAMES}:
        return True
    if any(fnmatch.fnmatchcase(name.lower(), g.lower()) for g in EXCLUDE_BASENAME_GLOBS):
        return True
    if any(_glob_match(path, g) for g in extra_globs):
        return True
    return False


CANON_JSON = ROOT / "reference" / "canonical_values.json"


def this_repo() -> str:
    """This repo's name: GitHub's in CI, else the origin remote's, else the folder's (a worktree's folder differs)."""
    gh = os.environ.get("GITHUB_REPOSITORY", "")
    if gh:
        return gh.rsplit("/", 1)[-1]
    out = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True)
    url = out.stdout.strip()
    if out.returncode == 0 and url:
        return url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
    return ROOT.name


def read_produced(spec: dict) -> Decimal:
    """The value a producers entry points at, in this repo's committed file (same rules as verify_canonical.py)."""
    text = (ROOT / spec["file"]).read_text(encoding="utf-8")
    if "json" in spec:
        node = json.loads(text, parse_float=Decimal)
        for part in str(spec["json"]).split("."):
            node = node[int(part)] if isinstance(node, list) else node[part]
        raw = str(node)
    else:
        m = re.search(spec["regex"], text)
        if not m:
            raise ValueError(f"regex {spec['regex']!r} matches nothing")
        raw = m.group(1).replace(",", "").replace("_", "")
    value = Decimal(raw)
    if "divide_by" in spec:
        value = value / Decimal(spec["divide_by"])
    return value


def produced_mismatches() -> list[str]:
    """The canon figures this repo produces (the canon's `producers` block) whose export no longer gives the
    documented value, compared at the canon's precision. A repo that produces nothing has nothing to compare."""
    if not CANON_JSON.exists():
        return []
    canon = json.loads(CANON_JSON.read_text(encoding="utf-8"))
    if "producers" not in canon:
        return []  # a canon vendored before producers existed; the next refresh brings the block
    repo = this_repo()
    bad = []
    for key, spec in sorted(canon["producers"].items()):
        if not isinstance(spec, dict) or spec.get("repo") != repo:
            continue
        if "documented" not in spec:
            bad.append(f"  {key}: the vendored canon has no documented value; run scripts/refresh_canonical.py")
            continue
        doc = Decimal(spec["documented"])
        try:
            got = read_produced(spec)
        except (OSError, KeyError, IndexError, ValueError, ArithmeticError) as e:
            bad.append(f"  {key}: {spec['file']} unreadable: {e}")
            continue
        if got.quantize(Decimal(1).scaleb(doc.as_tuple().exponent), rounding=ROUND_HALF_UP) != doc:
            bad.append(f"  {key}: canon {doc}, {spec['file']} gives {got}")
    return bad


def main() -> int:
    produced = produced_mismatches()
    if produced:
        print("CANONICAL DRIFT — this repo produces a canon figure and its export no longer gives it:\n")
        print("\n".join(produced))
        print("\nEither the export is wrong (fix it) or the canon must restate to it (the platform's "
              "canonical_values.yml, its history block, then refresh_canonical.py here).\n")
    tokens = load_tokens()
    skip_globs, token_excepts = load_allowlist()
    hits: list[str] = []

    for rel in tracked_files():
        if excluded(rel, skip_globs):
            continue
        p = ROOT / rel
        try:
            if not p.is_file() or p.stat().st_size > MAX_BYTES:
                continue
            text = p.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable — not a text surface
        # Case-insensitive: EDI renders sender names uppercase ("CINDERHAVEN
        # FOODS") and prose may lowercase a token — both must still be caught.
        # casefold() is the aggressive-fold Unicode form; compare fold-to-fold.
        text_cf = text.casefold()
        for tok in tokens:
            tok_cf = tok.casefold()
            if tok_cf in text_cf:
                if any(t == tok and _glob_match(rel, g)
                       for t, g in token_excepts):
                    continue
                for i, ln in enumerate(text.splitlines(), 1):
                    if tok_cf in ln.casefold():
                        hits.append(f"  {rel}:{i}: [{tok}]  {ln.strip()[:100]}")

    if hits:
        print("CANONICAL DRIFT — retired figures found in live surfaces:\n")
        print("\n".join(hits))
        print(f"\n{len(hits)} hit(s). Reconcile to reference/canonical_values.json, "
              f"or allowlist a legitimate historical use in .canonical-allowlist.")
        return 1
    if produced:
        return 1
    print(f"canonical drift gate: clean ({len(tokens)} retired tokens checked).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
