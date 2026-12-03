"""Refuse a commit that changes a file's line endings, in either direction (owner, 2026-12-02).

It compares what is staged with the last commit, because some files here are stored with CRLF and some with LF:
- a file stored with LF may not gain a CRLF, and one stored with CRLF may not lose one (a whole-file flip, or part of it);
- a new file is stored with LF, so it may hold no CRLF;
- a file already mixed may not be flipped whole, and may gain neither kind it had none of.
Files marked `-text` in .gitattributes and binary files are left alone. A rename is compared with its old name.

    python scripts/check_line_endings.py          # staged against HEAD, the pre-commit hook
    python scripts/check_line_endings.py BASE     # HEAD against BASE
"""
from __future__ import annotations

import subprocess
import sys


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def endings(blob: bytes) -> tuple[int, int]:
    """(lines ending CRLF, lines ending LF alone)."""
    crlf = blob.count(b"\r\n")
    return crlf, blob.count(b"\n") - crlf


def problem(old: bytes | None, new: bytes) -> str | None:
    if b"\0" in new or (old is not None and b"\0" in old):
        return None
    crlf, lf = endings(new)
    was_crlf, was_lf = endings(old) if old is not None else (0, 0)
    if was_crlf + was_lf == 0:
        return "a new file with CRLF; store it with LF" if crlf else None
    if crlf and not was_crlf:
        return f"LF to CRLF on {crlf} line(s)"
    if lf and not was_lf:
        return f"CRLF to LF on {lf} line(s)"
    if was_crlf and was_lf and not crlf * lf:
        return "a mixed file flipped whole"
    return None


def untouched(path: str) -> bool:
    """Marked `-text`: git never rewrites it, and its bytes are its own."""
    return git("check-attr", "text", "--", path).decode().rstrip().endswith(": unset")


def check(base: str | None = None) -> list[str]:
    diff = ["diff", "--name-status", "-z", "-M", "--diff-filter=AMR"]
    out = git(*diff, *([base, "HEAD"] if base else ["--cached"])).decode().split("\0")[:-1]
    bad, i = [], 0
    while i < len(out):
        status = out[i][0]
        old, new = (out[i + 1], out[i + 2]) if status == "R" else (out[i + 1], out[i + 1])
        i += 3 if status == "R" else 2
        if untouched(new):
            continue
        before = None if status == "A" else git("show", f"{base or 'HEAD'}:{old}")
        why = problem(before, git("show", f"{'HEAD' if base else ''}:{new}"))
        if why:
            bad.append(f"{new}: {why}")
    return bad


def main(argv: list[str]) -> int:
    bad = check(argv[0] if argv else None)
    if bad:
        print("line endings changed:\n  " + "\n  ".join(bad))
        print("Keep the endings the file was committed with. On a CRLF file, stage with: git -c core.autocrlf=false add")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
